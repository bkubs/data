"""Evaluate the frozen candidate setups (results/validation_plan.md) on a period.

  A. Low-volume gap-up fade: short gap >= +4% with pre-market rel. volume < 1x
  B. Large gap-down continuation: short gap <= -10%
  Entry ~09:31 (close of the 09:30 bar), exit at the RTH close, equal weight.

Usage: python -m mdata.studies.candidates --period explore|validate
"""
from __future__ import annotations

import argparse
import math
from datetime import datetime

import polars as pl

from . import common, gap

SETUPS = {
    "A_lowvol_gapup_fade": (pl.col("gap") >= 0.04) & (pl.col("relvol_pre").fill_null(0) < 1),
    "B_big_gapdown_cont": pl.col("gap") <= -0.10,
}


def evaluate(r: pl.DataFrame, name: str, cond: pl.Expr) -> dict:
    t = r.filter(cond).with_columns(
        pnl=-(pl.col("close") / pl.col("entry") - 1),
    ).with_columns(net=pl.col("pnl") - pl.col("rt_cost"))
    lo, hi = t["pnl"].quantile(0.01), t["pnl"].quantile(0.99)
    daily = t.group_by("date").agg(pl.col("net").mean().alias("d")).sort("date")
    dm, ds, nd = daily["d"].mean(), daily["d"].std(), daily.height
    top = t.sort("pnl", descending=True).head(max(1, t.height // 100))["pnl"].sum()
    return {
        "setup": name, "trades": t.height, "days": nd,
        "mean_bp": round(t["pnl"].mean() * 1e4, 1),
        "clipped_mean_bp": round(t["pnl"].clip(lo, hi).mean() * 1e4, 1),
        "median_bp": round(t["pnl"].median() * 1e4, 1),
        "hit": round((t["pnl"] > 0).mean(), 3),
        "net_mean_bp": round(t["net"].mean() * 1e4, 1),
        "t_daily_net": round(dm / (ds / math.sqrt(nd)), 2),
        "sharpe_ann": round(dm / ds * math.sqrt(252), 2),
        "worst_trade_pct": round(t["pnl"].min() * 100, 1),
        "worst_day_bp": round(daily["d"].min() * 1e4, 0),
        "top1pct_share_of_pnl": round(top / t["pnl"].sum(), 2) if t["pnl"].sum() else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()
    r = gap.returns(gap.events(a.period))
    rows = [evaluate(r, n, c) for n, c in SETUPS.items()]
    df = pl.DataFrame(rows)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    lo, hi = common.PERIODS[a.period]
    print(f"{a.period}: {lo} .. {hi}")
    print(df)
    out = common.RESULTS_DIR / f"candidates_{a.period}.md"
    out.write_text(f"# Frozen candidates on {a.period} ({lo} .. {hi})\n\nGenerated "
                   f"{datetime.now():%Y-%m-%d %H:%M}. Short P&L per trade (bp), equal "
                   "weight, 09:31 -> close. Net = after round-trip spread/slippage, "
                   "before borrow fees.\n\n" + common.to_markdown(df))
    common.log_variant("candidates", {"period": a.period, "setups": list(SETUPS)})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
