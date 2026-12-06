"""Event study 2: opening-range breakout (ORB).

Opening range (OR)  high/low of the first N minutes of RTH (N = 5, 15, 30), built from
                    1m bars with spike wicks removed.
Event               the FIRST 1m bar after the OR whose close is above the OR high
                    (long, dir = +1) or below the OR low (short, dir = -1), before 15:00.
                    One event per ticker-day per N (whichever side breaks first).
Entry               close of the breakout bar (a market order right after it closes).
Exits               close of the bar 15 / 30 / 60 minutes after entry, and the RTH close.
Returns             cont_X = dir * stock return (+ = breakout follows through,
                    - = it fails/reverses); abn_X = dir * (stock - SPY) over the same
                    minutes.
Buckets             direction; OR relative volume = OR dollar volume / (20d ADV * N/390)
                    (i.e. how fast it traded vs. its normal pace); breakout vs. the day's
                    gap (with / against / no gap); price tier; entry time; OR width.
Universe            universe_equity days whose first trade printed at 09:30.
Costs               as in the gap study: 5 / 15 / 30 bp per side by price tier.

Usage: python -m mdata.studies.orb [--period explore] [--windows 5 15 30]
"""
from __future__ import annotations

import argparse
import warnings
from datetime import date, datetime, timedelta

import duckdb
import polars as pl

from .. import config as C
from . import common

warnings.filterwarnings("ignore", category=DeprecationWarning)
HORIZONS = [15, 30, 60]
LAST_ENTRY = 15 * 60  # entries before 15:00
O = C.RTH_START


def _months(lo: date, hi: date):
    d = date(lo.year, lo.month, 1)
    while d <= hi:
        nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        yield max(d, lo), min(nxt - timedelta(1), hi)
        d = nxt


def events_month(con, lo: date, hi: date, windows: list[int]) -> pl.DataFrame:
    src1m = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    con.sql(f"""
        create or replace temp table u as
        select date, ticker, close as day_close, gap, adv20
        from read_parquet('{C.DAILY_PATH}')
        where universe_equity and open_minute = {O} and date between '{lo}' and '{hi}'""")
    con.sql(f"""
        create or replace temp table b as
        select b.date, b.ticker, b.minute_of_day m, b.close, b.volume,
               case when b.spike then greatest(b.open, b.close) else b.high end hi,
               case when b.spike then least(b.open, b.close) else b.low end lo
        from {src1m} b join u using (date, ticker)
        where b.session = 'rth' and b.date between '{lo}' and '{hi}'""")
    con.sql(f"""
        create or replace temp table spy as
        select date, minute_of_day m, close from {src1m}
        where ticker = 'SPY' and session = 'rth' and date between '{lo}' and '{hi}'""")
    out = []
    for n in windows:
        con.sql(f"""
            create or replace temp table orr as
            select date, ticker, max(hi) orh, min(lo) orl, sum(close * volume) or_dv
            from b where m < {O + n} group by all""")
        con.sql(f"""
            create or replace temp table ev as
            select distinct on (b.date, b.ticker)
                   b.date, b.ticker, b.m em, b.close entry,
                   case when b.close > o.orh then 1 else -1 end dir,
                   o.orh, o.orl, o.or_dv
            from b join orr o using (date, ticker)
            where b.m >= {O + n} and b.m < {LAST_ENTRY} and (b.close > o.orh or b.close < o.orl)
            order by b.date, b.ticker, b.m""")
        # SPY at entry, and stock + SPY at each horizon: last close at or before the minute.
        q = """select ev.*, s.close spy_entry from ev
               asof left join spy s on ev.date = s.date and ev.em >= s.m"""
        df = con.sql(q).pl()
        for h in HORIZONS:
            con.register("cur", df.select("date", "ticker", (pl.col("em") + h).alias("t")).to_arrow())
            px = con.sql("""select c.date, c.ticker, x.close px, s.close spx from cur c
                            asof left join b x on c.date = x.date and c.ticker = x.ticker and c.t >= x.m
                            asof left join spy s on c.date = s.date and c.t >= s.m""").pl()
            df = df.join(px.rename({"px": f"px_{h}", "spx": f"spy_{h}"}), on=["date", "ticker"], how="left")
        spy_close = con.sql("select date, arg_max(close, m) spy_close from spy group by date").pl()
        u = con.sql("select date, ticker, day_close, gap, adv20 from u").pl()
        df = df.join(u, on=["date", "ticker"], how="left").join(spy_close, on="date", how="left")
        out.append(df.with_columns(window=pl.lit(n)))
    return pl.concat(out)


def build(period: str, windows: list[int]) -> pl.DataFrame:
    lo, hi = common.PERIODS[period]
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    con.sql("set threads=4")
    parts = []
    for a, b in _months(lo, hi):
        parts.append(events_month(con, a, b, windows))
        print(f"  {a:%Y-%m}: {parts[-1].height:,} events", flush=True)
    df = pl.concat(parts)

    d = pl.col("dir")
    cols = []
    for h in HORIZONS:
        r = pl.col(f"px_{h}") / pl.col("entry") - 1
        m = pl.col(f"spy_{h}") / pl.col("spy_entry") - 1
        cols += [(d * r).alias(f"cont_{h}m"), (d * (r - m)).alias(f"abn_{h}m")]
    r = pl.col("day_close") / pl.col("entry") - 1
    m = pl.col("spy_close") / pl.col("spy_entry") - 1
    cols += [(d * r).alias("cont_close"), (d * (r - m)).alias("abn_close")]
    cost_side = pl.when(pl.col("entry") < 5).then(0.0030).when(pl.col("entry") < 20).then(0.0015) \
        .otherwise(0.0005)
    df = df.with_columns(*cols, rt_cost=2 * cost_side)

    gap_dir = pl.when(pl.col("gap").abs() < 0.02).then(pl.lit("no gap")) \
        .when(pl.col("gap").sign() == d).then(pl.lit("with gap")).otherwise(pl.lit("against gap"))
    return df.with_columns(
        side=pl.when(d > 0).then(pl.lit("long")).otherwise(pl.lit("short")),
        gap_align=gap_dir,
        or_relvol=(pl.col("or_dv") / (pl.col("adv20") * pl.col("window") / 390))
        .cut([1, 3, 10], labels=["<1x", "1-3x", "3-10x", ">=10x"]),
        price_tier=pl.col("entry").cut([5, 20], labels=["<5", "5-20", ">=20"]),
        entry_time=pl.col("em").cut([10 * 60 + 30 - 1, 12 * 60 - 1],
                                    labels=["<10:30", "10:30-12:00", ">=12:00"]),
        or_width=((pl.col("orh") - pl.col("orl")) / pl.col("orl"))
        .cut([0.01, 0.03], labels=["<1%", "1-3%", ">=3%"]),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    ap.add_argument("--windows", nargs="+", type=int, default=[5, 15, 30])
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()
    lo, hi = common.PERIODS[a.period]
    mid = lo + (hi - lo) / 2

    r = build(a.period, a.windows)
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    head = (f"{r.height:,} breakout events, {r['date'].n_unique()} days ({a.period}: {lo} .. {hi}; "
            f"halves split at {mid})")
    print(head)
    md = [f"# Opening-range breakout: {a.period} period\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {head}.\n",
          "Basis points, sign-adjusted: **+ = breakout follows through, - = it fails**. "
          "Entry at the close of the first 1m bar closing outside the opening range. "
          "`abn` = minus SPY over the same minutes. `mean` clips the top/bottom 1%; `t` uses "
          "daily averages; `t_h1`/`t_h2` per half; `net` = |mean| - round-trip cost.\n"]

    def section(title, keys, col):
        tbl = common.stats(r, keys, col, "rt_cost", mid)
        print(f"\n== {title}  [{col}]")
        print(tbl)
        md.extend([f"\n## {title} ({col})\n", common.to_markdown(tbl)])

    for col in [f"abn_{h}m" for h in HORIZONS] + ["abn_close"]:
        section("window x side", ["window", "side"], col)
    for extra in ("or_relvol", "gap_align", "price_tier", "entry_time", "or_width"):
        section(f"window x side x {extra}", ["window", "side", extra], "abn_close")
        section(f"window x side x {extra}", ["window", "side", extra], "abn_60m")

    out = common.RESULTS_DIR / f"orb_{a.period}.md"
    out.write_text("\n".join(md))
    r.drop("orh", "orl").write_parquet(C.CLEAN_DIR / f"orb_events_{a.period}.parquet")
    common.log_variant("orb", {"period": a.period, "windows": a.windows, "entry": "breakout bar close",
                               "last_entry": "15:00", "horizons": HORIZONS + ["close"],
                               "market_adj": "SPY",
                               "splits": ["side", "or_relvol", "gap_align", "price_tier",
                                          "entry_time", "or_width"]})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
