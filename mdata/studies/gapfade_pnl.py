"""Dollar P&L of setup A (short gap-ups >= 4% with pre-market rel. volume < 1x, earnings
days excluded, 09:31 -> close) on explore and validate. Size per trade capped at 0.5% of
20-day ADV. Costs = round-trip spread/slippage by price tier (as in the gap study).
Locate/borrow fees are shown as a separate sensitivity (not knowable historically).

Usage: python -m mdata.studies.gapfade_pnl
"""
from __future__ import annotations

import math
import warnings

import polars as pl

from . import common, gap

warnings.filterwarnings("ignore")
SIZES = [5_000, 10_000, 25_000]
MAX_PER_DAY = [None, 10, 20]  # cap on new shorts per day (largest gaps first)
CAP_ADV = 0.005


def main() -> None:
    rows, worst = [], []
    for per in ("explore", "validate"):
        r = gap.returns(gap.events(per)).filter(pl.col("gap") >= 0.04, pl.col("relvol_pre").fill_null(0) < 1)
        r = r.with_columns(pnl=-(pl.col("close") / pl.col("entry") - 1) - pl.col("rt_cost"))
        cal = gap.events(per).select("date").unique()
        if per == "explore":
            top = r.group_by("date").agg(pl.len().alias("trades"), (pl.col("pnl").mean() * 1e4).round(0).alias("avg_bp")) \
                .sort("trades", descending=True).head(8)
            print("busiest days:\n", top)
            worst.append(None)
        for cap in MAX_PER_DAY:
          rc = r if cap is None else r.sort("gap", descending=True).group_by("date").head(cap)
          for n in SIZES:
            for locate_bp in (0, 25):
                x = rc.with_columns(size=pl.min_horizontal(pl.lit(float(n)), pl.col("adv20") * CAP_ADV))
                x = x.with_columns(usd=pl.col("size") * (pl.col("pnl") - locate_bp / 1e4))
                d = cal.join(x.group_by("date").agg(pl.col("usd").sum(), pl.len().alias("n"),
                                                    pl.col("size").sum().alias("gross")), on="date", how="left") \
                    .with_columns(pl.col("usd").fill_null(0), pl.col("n").fill_null(0)).sort("date")
                eq = d["usd"].cum_sum()
                dd = (eq - eq.cum_max()).min()
                rows.append({"period": per, "max_trades_day": cap or "none", "size": n, "locate_bp": locate_bp, "days": d.height,
                             "trades_day": round(d["n"].mean(), 1), "avg_size": round(x["size"].mean()),
                             "max_short_book": round(d["gross"].max()),
                             "mean_day": round(d["usd"].mean()), "median_day": round(d["usd"].median()),
                             "stdev_day": round(d["usd"].std()), "worst_day": round(d["usd"].min()),
                             "best_day": round(d["usd"].max()), "up_days": round((d["usd"] > 0).mean(), 2),
                             "max_drawdown": round(dd), "per_year": round(d["usd"].mean() * 252),
                             "sharpe": round(d["usd"].mean() / d["usd"].std() * math.sqrt(252), 2)})
                if n == 10_000 and locate_bp == 0 and cap is None:
                    worst.append(x.sort("usd").head(5).select(pl.lit(per).alias("period"), "date", "ticker", "gap",
                                                              "entry", "close", (pl.col("usd")).round(0)))
    t = pl.DataFrame(rows)
    pl.Config.set_tbl_rows(30)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(t)
    w = pl.concat([x for x in worst if x is not None])
    print(w)
    (common.RESULTS_DIR / "gapfade_pnl.md").write_text(
        "# Gap-up fade (setup A, ex-earnings): daily dollar P&L\n\n"
        "Short at ~09:31, cover at the close; size = min(size, 0.5% of 20d ADV); spread/slippage "
        "costs by price tier; `locate_bp` = extra cost per trade for borrowing/locates; "
        "`max_trades_day` = cap on new shorts per day, largest gaps first (a few market-wide "
        "gap-up days otherwise produce hundreds of signals).\n\n"
        + common.to_markdown(t) + "\n## Five worst trades per period ($10k size)\n\n" + common.to_markdown(w))
    print("wrote results/gapfade_pnl.md")


if __name__ == "__main__":
    main()
