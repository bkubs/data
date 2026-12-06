"""Event study 3: VWAP reversion vs. VWAP-hold trend.

Every universe_equity ticker-day is sampled at fixed checkpoints
(10:00, 11:00, 12:00, 13:00, 14:00, 15:00):
  price       close of the last 1m bar at/before the checkpoint
  vwap        session VWAP since 09:30 (from per-bar VWAP x volume)
  dev_sig     (price / vwap - 1) / vol20, i.e. distance from VWAP in units of the
              stock's normal DAILY volatility (comparable across names)
  frac_above  share of 1m bars since 09:45 that closed above the running VWAP
              ("VWAP hold": > 90% = held above all session, < 10% = held below)
Outcome       long return minus SPY (NOT sign-adjusted) from the checkpoint to
              +30m, +60m and the close. Reversion shows up as negative returns for
              high dev_sig and positive for low dev_sig; trend as the opposite.
Costs         `net` in the tables = |mean| - round trip (5/15/30 bp per side).

Usage: python -m mdata.studies.vwap [--period explore]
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
CHECKPOINTS = [600, 660, 720, 780, 840, 900]  # 10:00 .. 15:00
HORIZONS = [30, 60]
O = C.RTH_START


def month(con, lo, hi) -> pl.DataFrame:
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    con.sql(f"""
        create or replace temp table u as
        select date, ticker, close day_close, vol20, gap
        from read_parquet('{C.DAILY_PATH}')
        where universe_equity and open_minute = {O} and vol20 > 0
          and date between '{lo}' and '{hi}'""")
    con.sql(f"""
        create or replace temp table b as
        select date, ticker, m, close, cvwap,
               avg(case when m >= {O + 15} then (close > cvwap)::int end)
                   over (partition by date, ticker order by m) frac_above
        from (
          select b.date, b.ticker, b.minute_of_day m, b.close,
                 sum(coalesce(b.vwap, b.close) * b.volume) over w / sum(b.volume) over w cvwap
          from {src} b join u using (date, ticker)
          where b.session = 'rth' and b.date between '{lo}' and '{hi}'
          window w as (partition by b.date, b.ticker order by b.minute_of_day)
        )""")
    con.sql(f"""
        create or replace temp table spy as
        select date, minute_of_day m, close from {src}
        where ticker = 'SPY' and session = 'rth' and date between '{lo}' and '{hi}'""")
    cps = ", ".join(f"({c - 1})" for c in CHECKPOINTS)
    con.sql(f"""create or replace temp table k as
                select u.date, u.ticker, c.t from u cross join (values {cps}) c(t)""")
    df = con.sql("""
        select k.date, k.ticker, k.t + 1 checkpoint, b.m bm, b.close px, b.cvwap, b.frac_above,
               s.close spx
        from k asof left join b on k.date = b.date and k.ticker = b.ticker and k.t >= b.m
               asof left join spy s on k.date = s.date and k.t >= s.m""").pl()
    for h in HORIZONS:
        con.register("cur", df.select("date", "ticker", "checkpoint",
                                      (pl.col("checkpoint") - 1 + h).alias("t")).to_arrow())
        px = con.sql("""select c.date, c.ticker, c.checkpoint, x.close px, s.close spx from cur c
                        asof left join b x on c.date = x.date and c.ticker = x.ticker and c.t >= x.m
                        asof left join spy s on c.date = s.date and c.t >= s.m""").pl()
        df = df.join(px.rename({"px": f"px_{h}", "spx": f"spy_{h}"}),
                     on=["date", "ticker", "checkpoint"], how="left")
    spy_close = con.sql("select date, arg_max(close, m) spy_close from spy group by date").pl()
    u = con.sql("select date, ticker, day_close, vol20, gap from u").pl()
    return df.join(u, on=["date", "ticker"], how="left").join(spy_close, on="date", how="left")


def build(period: str) -> pl.DataFrame:
    lo, hi = common.PERIODS[period]
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    parts = []
    for a, b in _months(lo, hi):
        parts.append(month(con, a, b))
        print(f"  {a:%Y-%m}: {parts[-1].height:,} samples", flush=True)
    df = pl.concat(parts).filter(pl.col("px").is_not_null(),
                                 pl.col("bm") >= pl.col("checkpoint") - 15)  # traded recently
    cols = []
    for h in HORIZONS:
        r = pl.col(f"px_{h}") / pl.col("px") - 1
        m = pl.col(f"spy_{h}") / pl.col("spx") - 1
        cols += [(r - m).alias(f"abn_{h}m")]
    cols += [(pl.col("day_close") / pl.col("px") - 1 - (pl.col("spy_close") / pl.col("spx") - 1))
             .alias("abn_close")]
    cost_side = pl.when(pl.col("px") < 5).then(0.0030).when(pl.col("px") < 20).then(0.0015) \
        .otherwise(0.0005)
    t = pl.col("checkpoint")
    return df.with_columns(*cols, rt_cost=2 * cost_side).with_columns(
        time=pl.format("{}:00", (t // 60).cast(pl.Utf8)),
        dev_sig=(pl.col("px") / pl.col("cvwap") - 1) / pl.col("vol20"),
    ).with_columns(
        dev_bucket=pl.col("dev_sig").cut([-1, -0.5, -0.2, 0.2, 0.5, 1],
                                         labels=["<-1", "-1..-.5", "-.5..-.2", "-.2..+.2",
                                                 "+.2..+.5", "+.5..+1", ">+1"]),
        hold=pl.col("frac_above").cut([0.1, 0.5, 0.9], left_closed=True,
                                      labels=["below <10%", "10-50%", "50-90%", "above >=90%"]),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(common.PERIODS))
    a = ap.parse_args()
    if a.period == "holdout":
        common.confirm_holdout()
    lo, hi = common.PERIODS[a.period]
    mid = lo + (hi - lo) / 2
    r = build(a.period)
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    head = f"{r.height:,} checkpoint samples, {r['date'].n_unique()} days ({a.period}; halves at {mid})"
    print(head)
    md = [f"# VWAP reversion vs. hold: {a.period} period\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {head}.\n",
          "Long return minus SPY from the checkpoint, in bp (**not** sign-adjusted). "
          "`dev_sig` = distance from session VWAP in units of daily volatility. "
          "`hold` = share of bars since 09:45 closing above VWAP. `mean` clips 1%/99%; "
          "`t` on daily averages; `net` = |mean| - round-trip cost.\n"]

    def section(title, keys, col):
        tbl = common.stats(r, keys, col, "rt_cost", mid)
        print(f"\n== {title}  [{col}]")
        print(tbl)
        md.extend([f"\n## {title} ({col})\n", common.to_markdown(tbl)])

    for col in ("abn_30m", "abn_60m", "abn_close"):
        section("dev from VWAP", ["dev_bucket"], col)
    for col in ("abn_60m", "abn_close"):
        section("time x dev from VWAP", ["time", "dev_bucket"], col)
        section("time x VWAP hold", ["time", "hold"], col)
    out = common.RESULTS_DIR / f"vwap_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("vwap", {"period": a.period, "checkpoints": CHECKPOINTS,
                                "horizons": HORIZONS + ["close"], "market_adj": "SPY",
                                "splits": ["dev_bucket", "time x dev", "time x hold"]})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
