"""Event studies 4-6.

4. Relative-volume spike: first 5-minute bar (09:30-09:35) trading at >= 5x the
   stock's normal pace (dollar volume / (20d ADV x 5/390)). Direction = sign of the
   first-5-minute move (09:30 open -> 09:35). Entry 09:35 (close of the 09:34 bar);
   exits +30m, +60m, close. Sign-adjusted vs. SPY: + = continuation.
5. Overnight vs. intraday drift: from the daily table, mean overnight return
   (prev close -> first RTH print) and intraday return (first print -> close), by tier.
6. Intraday momentum: does the first-half-hour move (prev close -> 10:00, gap
   included) or the midday move (10:00 -> 15:30) predict the last half hour
   (15:30 -> close)? Market level (SPY) and cross-sectional (stock minus SPY, by
   quintile of the first-half-hour move scaled by the stock's daily volatility).
   Early-close days excluded.

Usage: python -m mdata.studies.spike_mom [--period explore]
"""
from __future__ import annotations

import argparse
import warnings
from datetime import datetime

import duckdb
import polars as pl

from .. import config as C
from . import common
from .orb import _months

warnings.filterwarnings("ignore", category=DeprecationWarning)
O = C.RTH_START
T = {"c5": O + 4, "c10": 599, "c35": O + 34, "c65": O + 64, "c1530": 929}


def month(con, lo, hi) -> pl.DataFrame:
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    con.sql(f"""
        create or replace temp table u as
        select d.date, d.ticker, d.close day_close, d.open day_open, d.prev_close_raw_today pc,
               d.adv20, d.vol20, d.gap
        from read_parquet('{C.DAILY_PATH}') d
        join read_parquet('{C.CALENDAR_PATH}') c using (date)
        where d.universe_equity and d.open_minute = {O} and not c.early_close
          and d.date between '{lo}' and '{hi}'""")
    con.sql(f"""
        create or replace temp table b as
        select b.date, b.ticker, b.minute_of_day m, b.close,
               coalesce(b.vwap, b.close) * b.volume dv
        from {src} b join u using (date, ticker)
        where b.session = 'rth' and b.date between '{lo}' and '{hi}'""")
    con.sql(f"""
        create or replace temp table spy as
        select date, minute_of_day m, close from {src}
        where ticker = 'SPY' and session = 'rth' and date between '{lo}' and '{hi}'""")
    df = con.sql(f"""select date, ticker, sum(dv) dv5 from b where m < {O + 5} group by all""").pl()
    df = con.sql("select * from u").pl().join(df, on=["date", "ticker"], how="left")
    for name, t in T.items():
        con.register("cur", df.select("date", "ticker", pl.lit(t).alias("t")).to_arrow())
        px = con.sql("""select c.date, c.ticker, x.close px, s.close spx from cur c
                        asof left join b x on c.date = x.date and c.ticker = x.ticker and c.t >= x.m
                        asof left join spy s on c.date = s.date and c.t >= s.m""").pl()
        df = df.join(px.rename({"px": name, "spx": f"spy_{name}"}), on=["date", "ticker"], how="left")
    sp = con.sql("""select date, arg_min(close, m) spy_open1, arg_max(close, m) spy_close from spy
                    group by date""").pl()
    return df.join(sp, on="date", how="left")


def build(period):
    lo, hi = common.PERIODS[period]
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    parts = []
    for a, b in _months(lo, hi):
        parts.append(month(con, a, b))
        print(f"  {a:%Y-%m}: {parts[-1].height:,} ticker-days", flush=True)
    df = pl.concat(parts)
    cost_side = lambda p: pl.when(p < 5).then(0.0030).when(p < 20).then(0.0015).otherwise(0.0005)  # noqa: E731
    return df.with_columns(rt_cost=2 * cost_side(pl.col("day_open")))


def section(md, r, title, keys, col, mid):
    tbl = common.stats(r, keys, col, "rt_cost", mid)
    print(f"\n== {title}  [{col}]")
    print(tbl)
    md.extend([f"\n## {title} ({col})\n", common.to_markdown(tbl)])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()
    lo, hi = common.PERIODS[a.period]
    mid = lo + (hi - lo) / 2
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    df = build(a.period)
    md = [f"# Volume spikes, overnight drift, intraday momentum: {a.period}\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Basis points. `mean` clips 1%/99%; "
          "`t` on daily averages; `net` = |mean| - round-trip cost.\n"]

    # ---- 4. volume spike
    s = df.with_columns(rv5=pl.col("dv5") / (pl.col("adv20") * 5 / 390),
                        r5=pl.col("c5") / pl.col("day_open") - 1).filter(
        pl.col("rv5") >= 5, pl.col("r5") != 0, pl.col("c5").is_not_null())
    dirn = pl.col("r5").sign()
    s = s.with_columns(
        abn_30m=dirn * (pl.col("c35") / pl.col("c5") - pl.col("spy_c35") / pl.col("spy_c5")),
        abn_60m=dirn * (pl.col("c65") / pl.col("c5") - pl.col("spy_c65") / pl.col("spy_c5")),
        abn_close=dirn * (pl.col("day_close") / pl.col("c5") - pl.col("spy_close") / pl.col("spy_c5")),
        side=pl.when(dirn > 0).then(pl.lit("up")).otherwise(pl.lit("down")),
        rv_bucket=pl.col("rv5").cut([10, 25], labels=["5-10x", "10-25x", ">=25x"]),
        move=(pl.col("r5").abs() / pl.col("vol20")).cut([0.5, 1.5], labels=["<0.5sd", "0.5-1.5sd", ">=1.5sd"]),
        gap_align=pl.when(pl.col("gap").abs() < 0.02).then(pl.lit("no gap"))
        .when(pl.col("gap").sign() == dirn).then(pl.lit("with gap")).otherwise(pl.lit("against gap")),
    )
    md.append(f"\n# 4. First-5-minute volume spike (>= 5x normal pace): {s.height:,} events\n"
              "Sign-adjusted vs. SPY from 09:35: + = the first-5-minute move continues.\n")
    print(f"\n#### 4. volume spike: {s.height:,} events")
    for col in ("abn_30m", "abn_60m", "abn_close"):
        section(md, s, "side x rel. volume", ["side", "rv_bucket"], col, mid)
    for k in ("move", "gap_align"):
        section(md, s, f"side x {k}", ["side", k], "abn_close", mid)

    # ---- 5. overnight vs intraday
    d = pl.read_parquet(C.DAILY_PATH).filter(pl.col("universe_equity"),
                                             pl.col("date").is_between(lo, hi))
    spy = pl.read_parquet(C.DAILY_PATH).filter(pl.col("ticker") == "SPY",
                                               pl.col("date").is_between(lo, hi))
    tiers = lambda x: x.with_columns(  # noqa: E731
        overnight=pl.col("open_adj") / pl.col("prev_close_adj") - 1,
        intraday=pl.col("close_adj") / pl.col("open_adj") - 1,
        price_tier=pl.col("prev_close_raw_today").cut([5, 20], labels=["<5", "5-20", ">=20"]),
        liq_tier=pl.col("adv20").cut([1e7, 1e8], labels=["<10M", "10-100M", ">=100M"]),
        rt_cost=pl.lit(0.0))
    d, spy = tiers(d), tiers(spy).with_columns(all=pl.lit("SPY"))
    md.append("\n# 5. Overnight vs. intraday returns (raw, not market-adjusted)\n")
    print("\n#### 5. overnight vs intraday")
    for col in ("overnight", "intraday"):
        section(md, spy, "SPY", ["all"], col, mid)
        section(md, d, "universe by price tier", ["price_tier"], col, mid)
        section(md, d, "universe by liquidity", ["liq_tier"], col, mid)

    # ---- 6. intraday momentum
    m = df.filter(pl.col("c10").is_not_null(), pl.col("c1530").is_not_null()).with_columns(
        first=pl.col("c10") / pl.col("pc") - 1,
        midday=pl.col("c1530") / pl.col("c10") - 1,
        last=pl.col("day_close") / pl.col("c1530") - 1,
        spy_first=pl.col("spy_c10") / pl.col("spy_open1") - 1,  # SPY: 09:30 -> 10:00
        spy_last=pl.col("spy_close") / pl.col("spy_c1530") - 1,
    ).with_columns(abn_last=pl.col("last") - pl.col("spy_last"))
    mk = m.group_by("date").agg(pl.first("spy_first"), pl.first("spy_last")).sort("date")
    c = mk.select(pl.corr("spy_first", "spy_last")).item()
    same = mk.with_columns(sig=pl.col("spy_first").sign() * pl.col("spy_last"))
    md.append("\n# 6. Intraday momentum\n")
    line = (f"Market level (SPY, {mk.height} days): corr(09:30-10:00, 15:30-16:00) = {c:.3f}; "
            f"trading SPY's last 30 min in the direction of its first 30 min averages "
            f"{same['sig'].mean() * 1e4:.1f} bp/day (t = "
            f"{same['sig'].mean() / same['sig'].std() * same.height ** 0.5:.2f}).")
    print("\n#### 6. intraday momentum\n" + line)
    md.append(line + "\n")
    m = m.with_columns(
        first_q=(pl.col("first") / pl.col("vol20")).qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"]).over("date"),
        midday_q=(pl.col("midday") / pl.col("vol20")).qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"]).over("date"),
    )
    md.append("Cross-section: last-30-minute return minus SPY (long, not sign-adjusted), "
              "by quintile of the stock's own move, scaled by its daily volatility.\n")
    section(md, m, "quintile of prev close -> 10:00 move", ["first_q"], "abn_last", mid)
    section(md, m, "quintile of 10:00 -> 15:30 move", ["midday_q"], "abn_last", mid)

    out = common.RESULTS_DIR / f"spike_mom_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("spike_mom", {"period": a.period, "spike_threshold": 5,
                                     "splits": ["side x rv", "side x move", "side x gap",
                                                "overnight/intraday tiers", "momentum quintiles"]})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
