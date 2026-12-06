"""Event study 1: gap continuation vs. fade.

Event      universe_equity ticker-day with |gap| >= 2%, where
           gap = first RTH print / previous day's close - 1 (split-adjusted).
Entry      close of the 09:30 1-minute bar (i.e. ~09:31), never the opening
           auction print itself, which is hard to get filled at.
Exits      close of the bar 5 / 15 / 30 / 60 minutes after entry, and the RTH close.
           If a bar is missing (no trades), the last earlier close is used.
Sign       "cont" return = sign(gap) * (exit / entry - 1): positive = continuation,
           negative = fade.
Costs      round trip = 2 x per-side cost by price tier (spread + slippage guess):
           <$5: 30 bp, $5-20: 15 bp, >=$20: 5 bp per side. Shorting costs/borrow
           availability are NOT modelled yet (matters for gap-ups faded / gap-downs
           continued).
Stats      t-stats use one average per DAY (events on the same day are correlated),
           i.e. t = mean(daily means) / (std / sqrt(n_days)).
Buckets    gap size, pre-market relative volume (pre vol / 20d avg pre vol),
           price tier, liquidity tier (20d ADV).

Only the EXPLORE period is analysed unless --period says otherwise. The holdout is
not to be touched until a final candidate is frozen.

Usage: python -m mdata.studies.gap [--period explore|validate|holdout]
"""
from __future__ import annotations

import argparse
from datetime import datetime

import polars as pl

from .. import config as C
from ..io import duck
from . import common

HORIZONS = [5, 15, 30, 60]
ENTRY_MINUTE = C.RTH_START  # bar 09:30-09:31, use its close


def events(period: str) -> pl.DataFrame:
    d = pl.read_parquet(C.DAILY_PATH)
    lo, hi = common.PERIODS[period]
    e = d.filter(pl.col("universe_equity"), pl.col("date").is_between(lo, hi),
                 pl.col("gap").abs() >= 0.02, pl.col("open_minute") == C.RTH_START)
    return e.with_columns(
        relvol_pre=pl.col("pre_volume_adj") / pl.col("avg_pre_vol20"),
        price_tier=pl.col("prev_close_raw_today").cut([5, 20], labels=["<5", "5-20", ">=20"]),
        liq_tier=pl.col("adv20").cut([1e7, 1e8], labels=["<10M", "10-100M", ">=100M"]),
        gap_bucket=pl.col("gap").cut([-0.10, -0.06, -0.04, -0.02, 0.02, 0.04, 0.06, 0.10],
                                     labels=["<-10%", "-10..-6", "-6..-4", "-4..-2", "none",
                                             "2..4", "4..6", "6..10", ">10%"]),
    ).with_columns(
        relvol_bucket=pl.col("relvol_pre").fill_null(0).cut([1, 3, 10], labels=["<1x", "1-3x", "3-10x", ">=10x"]),
    )


def returns(ev: pl.DataFrame) -> pl.DataFrame:
    con = duck()
    con.register("ev", ev.select("date", "ticker").to_arrow())
    last = ENTRY_MINUTE + max(HORIZONS)
    b = con.sql(f"""
        select b.date, b.ticker, b.minute_of_day, b.close
        from bars_1m b join ev using (date, ticker)
        where b.session = 'rth' and b.minute_of_day between {ENTRY_MINUTE} and {last}
    """).pl()
    piv = []
    for k in [0] + HORIZONS:
        t = ENTRY_MINUTE + k
        piv.append(b.filter(pl.col("minute_of_day") <= t).sort("minute_of_day")
                   .group_by("date", "ticker").agg(pl.col("close").last().alias(f"px_{k}")))
    out = ev
    for p in piv:
        out = out.join(p, on=["date", "ticker"], how="left")
    out = out.rename({"px_0": "entry"})
    s = pl.col("gap").sign()
    cost_side = pl.when(pl.col("entry") < 5).then(0.0030).when(pl.col("entry") < 20).then(0.0015) \
        .otherwise(0.0005)
    out = out.with_columns(rt_cost=2 * cost_side)
    for k in HORIZONS:
        out = out.with_columns((s * (pl.col(f"px_{k}") / pl.col("entry") - 1)).alias(f"cont_{k}m"))
    out = out.with_columns((s * (pl.col("close") / pl.col("entry") - 1)).alias("cont_close"))
    return out.filter(pl.col("entry").is_not_null())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()

    ev = events(a.period)
    r = returns(ev)
    cols = [f"cont_{k}m" for k in HORIZONS] + ["cont_close"]
    print(f"{r.height:,} gap events on {r['date'].n_unique()} days ({a.period}: "
          f"{common.PERIODS[a.period][0]} .. {common.PERIODS[a.period][1]})")

    sections = {
        "by gap bucket": ["gap_bucket"],
        "by gap bucket x price tier": ["gap_bucket", "price_tier"],
        "by gap bucket x pre-market rel. volume": ["gap_bucket", "relvol_bucket"],
        "by gap bucket x liquidity": ["gap_bucket", "liq_tier"],
    }
    md = [f"# Gap continuation vs. fade: {a.period} period\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {r.height:,} events, "
          f"{r['date'].n_unique()} days. Returns in basis points, sign-adjusted "
          "(+ = continuation, - = fade). Entry ~09:31. `net` subtracts round-trip "
          "cost by price tier. t-stats use daily averages.\n"]
    for title, keys in sections.items():
        tbl = common.summarize(r, keys, cols, cost_col="rt_cost")
        print(f"\n== {title}")
        print(tbl)
        md += [f"\n## {title}\n", common.to_markdown(tbl)]

    out = common.RESULTS_DIR / f"gap_{a.period}.md"
    out.write_text("\n".join(md))
    r.select("date", "ticker", "gap", "relvol_pre", "price_tier", "liq_tier", "entry",
             "rt_cost", *cols).write_parquet(C.CLEAN_DIR / f"gap_events_{a.period}.parquet")
    common.log_variant("gap", {"period": a.period, "min_gap": 0.02, "entry": "09:31",
                               "horizons": HORIZONS, "n_cells": sum(1 for _ in sections)})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
