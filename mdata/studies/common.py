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


def summarize(r: pl.DataFrame, keys: list[str], cols: list[str], cost_col: str) -> pl.DataFrame:
    """Per group: n events, n days, mean bp (gross), t-stat on daily means, hit rate,
    and net-of-cost mean for each return column."""
    aggs = [pl.len().alias("n"), pl.col("date").n_unique().alias("days")]
    out = r.group_by(keys).agg(aggs)
    for c in cols:
        daily = (r.filter(pl.col(c).is_not_null())
                 .group_by(keys + ["date"]).agg(pl.col(c).mean().alias("m"),
                                               (pl.col(c) - pl.col(cost_col)).mean().alias("mn"),
                                               (pl.col(c) > 0).mean().alias("h")))
        s = daily.group_by(keys).agg(
            (pl.col("m").mean() * 1e4).round(1).alias(f"{c}"),
            (pl.col("m").mean() / (pl.col("m").std() / pl.len().sqrt())).round(2).alias(f"t_{c}"),
            (pl.col("mn").mean() * 1e4).round(1).alias(f"net_{c}"),
        )
        out = out.join(s, on=keys, how="left")
    hit = r.group_by(keys).agg((pl.col(cols[-1]) > 0).mean().round(3).alias(f"hit_{cols[-1]}"))
    return out.join(hit, on=keys, how="left").sort(keys)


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
