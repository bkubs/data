"""Event study 1: gap continuation vs. fade.

Event      universe_equity ticker-day with |gap| >= 2% (|gap| < 2% days are kept as the
           "none" bucket: the baseline every gap bucket should be compared with), where
           gap = first RTH print / previous day's close - 1 (split-adjusted),
           and the stock printed in the 09:30 minute.
Entry      close of the 09:30 1-minute bar (~09:31), never the opening auction
           print itself, which is hard to get filled at.
Exits      close of the bar 5 / 15 / 30 / 60 minutes after entry, and the RTH close.
           If a bar is missing (no trades), the last earlier close is used.
Returns    cont_X = sign(gap) * stock return          (+ = continuation, - = fade)
           abn_X  = sign(gap) * (stock - SPY) return  (market-adjusted, beta 1)
Costs      round trip = 2 x per-side cost by price tier (spread + slippage guess):
           <$5: 30 bp, $5-20: 15 bp, >=$20: 5 bp per side. Short borrow/locate is
           NOT modelled yet (matters for fading gap-ups / riding gap-downs).
Stats      see common.stats: clipped means, t-stats on daily averages, medians,
           and t-stats per half-period to check the effect isn't one episode.

Only the EXPLORE period is analysed by default; the holdout is locked.
Usage: python -m mdata.studies.gap [--period explore|validate|holdout]
"""
from __future__ import annotations

import argparse
import warnings
from datetime import datetime

import polars as pl

from .. import config as C
from ..io import duck
from . import common

warnings.filterwarnings("ignore", category=DeprecationWarning)
HORIZONS = [5, 15, 30, 60]
ENTRY_MINUTE = C.RTH_START  # bar 09:30-09:31, use its close
MARKET = "SPY"


def events(period: str) -> pl.DataFrame:
    d = pl.read_parquet(C.DAILY_PATH)
    lo, hi = common.PERIODS[period]
    e = d.filter(pl.col("universe_equity"), pl.col("date").is_between(lo, hi),
                 pl.col("gap").is_not_null(), pl.col("open_minute") == C.RTH_START)
    return e.with_columns(
        relvol_pre=pl.col("pre_volume_adj") / pl.col("avg_pre_vol20"),
        price_tier=pl.col("prev_close_raw_today").cut([5, 20], labels=["<5", "5-20", ">=20"]),
        liq_tier=pl.col("adv20").cut([1e7, 1e8], labels=["<10M", "10-100M", ">=100M"]),
        gap_bucket=pl.col("gap").cut([-0.10, -0.06, -0.04, -0.02, 0.02, 0.04, 0.06, 0.10],
                                     labels=["<-10%", "-10..-6", "-6..-4", "-4..-2", "none",
                                             "2..4", "4..6", "6..10", ">10%"]),
    ).with_columns(
        relvol_bucket=pl.col("relvol_pre").fill_null(0).cut([1, 3, 10],
                                                             labels=["<1x", "1-3x", "3-10x", ">=10x"]),
    )


def _prices_at(con, keys: pl.DataFrame) -> pl.DataFrame:
    """Close at entry and at each horizon (last trade at or before the minute)."""
    con.register("k", keys.to_arrow())
    last = ENTRY_MINUTE + max(HORIZONS)
    b = con.sql(f"""
        select b.date, b.ticker, b.minute_of_day, b.close
        from bars_1m b join k using (date, ticker)
        where b.session = 'rth' and b.minute_of_day between {ENTRY_MINUTE} and {last}
    """).pl()
    out = keys
    for k in [0] + HORIZONS:
        t = ENTRY_MINUTE + k
        out = out.join(b.filter(pl.col("minute_of_day") <= t).sort("minute_of_day")
                       .group_by("date", "ticker").agg(pl.col("close").last().alias(f"px_{k}")),
                       on=["date", "ticker"], how="left")
    return out


def returns(ev: pl.DataFrame) -> pl.DataFrame:
    con = duck()
    px = _prices_at(con, ev.select("date", "ticker"))
    out = ev.join(px, on=["date", "ticker"], how="left").rename({"px_0": "entry"})

    # Market: SPY over the same windows.
    d = pl.read_parquet(C.DAILY_PATH, columns=["date", "ticker", "close"]) \
        .filter(pl.col("ticker") == MARKET).select("date", pl.col("close").alias("m_close"))
    m = _prices_at(con, ev.select("date").unique().with_columns(ticker=pl.lit(MARKET)))
    m = m.join(d, on="date", how="left")
    mk = [(pl.col(f"px_{k}") / pl.col("px_0") - 1).alias(f"m_{k}m") for k in HORIZONS]
    m = m.select("date", *mk, (pl.col("m_close") / pl.col("px_0") - 1).alias("m_close_ret"))
    out = out.join(m, on="date", how="left")

    # Direction: sign of the gap; the no-gap baseline is measured as a long position.
    s = pl.when(pl.col("gap").abs() < 0.02).then(1.0).otherwise(pl.col("gap").sign())
    cost_side = pl.when(pl.col("entry") < 5).then(0.0030).when(pl.col("entry") < 20).then(0.0015) \
        .otherwise(0.0005)
    out = out.with_columns(rt_cost=2 * cost_side)
    for k in HORIZONS:
        r = pl.col(f"px_{k}") / pl.col("entry") - 1
        out = out.with_columns((s * r).alias(f"cont_{k}m"), (s * (r - pl.col(f"m_{k}m"))).alias(f"abn_{k}m"))
    r = pl.col("close") / pl.col("entry") - 1
    out = out.with_columns((s * r).alias("cont_close"), (s * (r - pl.col("m_close_ret"))).alias("abn_close"))
    return out.filter(pl.col("entry").is_not_null())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()
    lo, hi = common.PERIODS[a.period]
    mid = lo + (hi - lo) / 2

    r = returns(events(a.period))
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(200)
    head = (f"{r.height:,} gap events on {r['date'].n_unique()} days ({a.period}: {lo} .. {hi}; "
            f"halves split at {mid})")
    print(head)

    md = [f"# Gap continuation vs. fade: {a.period} period\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {head}.\n",
          "All figures in basis points, sign-adjusted: **+ = gap continues, - = gap fades**. "
          "Entry at ~09:31 (close of the first minute). `abn` = minus SPY over the same window. "
          "`mean` clips the top/bottom 1% of returns; `t` uses daily averages; `t_h1`/`t_h2` "
          "are the t-stat in each half of the period; `net` = |mean| minus round-trip costs, "
          "trading in the direction of the effect (no borrow costs).\n"]

    def section(title, keys, col):
        tbl = common.stats(r, keys, col, "rt_cost", mid)
        print(f"\n== {title}  [{col}]")
        print(tbl)
        md.extend([f"\n## {title} ({col})\n", common.to_markdown(tbl)])

    # Horizon profile for the plain gap buckets, raw vs market-adjusted.
    for col in [f"abn_{k}m" for k in HORIZONS] + ["cont_close", "abn_close"]:
        section("By gap bucket", ["gap_bucket"], col)
    for keys in (["gap_bucket", "price_tier"], ["gap_bucket", "liq_tier"],
                 ["gap_bucket", "relvol_bucket"]):
        section(" x ".join(keys), keys, "abn_close")
        section(" x ".join(keys), keys, "abn_60m")

    out = common.RESULTS_DIR / f"gap_{a.period}.md"
    out.write_text("\n".join(md))
    keep = ["date", "ticker", "gap", "relvol_pre", "price_tier", "liq_tier", "gap_bucket",
            "relvol_bucket", "entry", "rt_cost"] + [c for c in r.columns if c.startswith(("cont_", "abn_"))]
    r.select(keep).write_parquet(C.CLEAN_DIR / f"gap_events_{a.period}.parquet")
    common.log_variant("gap", {"period": a.period, "min_gap": 0.02, "entry": "09:31",
                               "horizons": HORIZONS + ["close"], "market_adj": MARKET,
                               "splits": ["gap", "gap x price", "gap x liq", "gap x relvol"]})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
