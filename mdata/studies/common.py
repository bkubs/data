"""Shared helpers for event studies: periods, summary stats, variant log."""
from __future__ import annotations

import json
import math
import os
from datetime import date, datetime
from pathlib import Path

import polars as pl

# Time split (study window starts after the 2-month warm-up).
#   explore  ~15 months: look at anything here
#   validate ~6 months:  confirm the handful of setups chosen in explore
#   holdout  ~3 months:  touch once, for the final frozen candidates only
PERIODS = {
    "explore": (date(2024, 12, 2), date(2026, 2, 27)),
    "validate": (date(2026, 3, 2), date(2026, 8, 31)),
    "holdout": (date(2026, 9, 1), date(2026, 12, 31)),
}

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"
RESULTS_DIR.mkdir(exist_ok=True)
VARIANT_LOG = RESULTS_DIR / "variants_log.jsonl"


def confirm_holdout() -> None:
    if os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Holdout is locked. Set I_UNDERSTAND_HOLDOUT=1 only for the final, "
                         "frozen strategy test.")


def _t(daily_mean: pl.Expr) -> pl.Expr:
    return daily_mean.mean() / (daily_mean.std() / daily_mean.count().sqrt())


def stats(r: pl.DataFrame, keys: list[str], col: str, cost_col: str, mid) -> pl.DataFrame:
    """One row per group for return column `col` (fractions; reported in bp):
      n, days        events and distinct days
      raw            plain mean
      mean           mean after clipping the column at its 1st/99th percentile
                     (whole sample) so a few huge movers can't drive the result
      t              t-stat of the clipped mean, computed on DAILY averages
      median, hit    median and share > 0
      net            |clipped mean| minus average round-trip cost, i.e. trading in the
                     direction of the effect (fade if mean < 0, follow if > 0)
      t_h1, t_h2     the t-stat separately in each half of the period (stability)
    """
    lo, hi = r[col].quantile(0.01), r[col].quantile(0.99)
    x = r.filter(pl.col(col).is_not_null()).with_columns(w=pl.col(col).clip(lo, hi))
    daily = x.group_by(keys + ["date"]).agg(pl.col("w").mean().alias("m"))
    out = x.group_by(keys).agg(
        pl.len().alias("n"), pl.col("date").n_unique().alias("days"),
        (pl.col(col).mean() * 1e4).round(1).alias("raw"),
        (pl.col("w").mean() * 1e4).round(1).alias("mean"),
        (pl.col(col).median() * 1e4).round(1).alias("median"),
        # net: trade in whichever direction the clipped mean points, minus costs
        ((pl.col("w").mean().abs() - pl.col(cost_col).mean()) * 1e4).round(1).alias("net"),
        (pl.col(col) > 0).mean().round(3).alias("hit"))
    t_all = daily.group_by(keys).agg(_t(pl.col("m")).round(2).alias("t"))
    t_h = daily.group_by(keys).agg(
        _t(pl.col("m").filter(pl.col("date") < mid)).round(2).alias("t_h1"),
        _t(pl.col("m").filter(pl.col("date") >= mid)).round(2).alias("t_h2"))
    return out.join(t_all, on=keys).join(t_h, on=keys).select(
        *keys, "n", "days", "raw", "mean", "t", "median", "hit", "net", "t_h1", "t_h2"
    ).sort(keys)


def to_markdown(df: pl.DataFrame) -> str:
    cols = df.columns
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.iter_rows():
        lines.append("| " + " | ".join("" if v is None or (isinstance(v, float) and math.isnan(v))
                                       else str(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def log_variant(study: str, params: dict) -> None:
    """Append every run to a log so the number of things tried is on record
    (needed later for multiple-comparison / deflated-Sharpe adjustments)."""
    with VARIANT_LOG.open("a") as fh:
        fh.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                             "study": study, **params}, default=str) + "\n")
