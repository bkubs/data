"""Scan: where is the bar-VWAP-vs-close reversion bigger than the spread?

Signal at the close of 1m bar t:  s = bar VWAP / close - 1  (> 0: the last print is
below where the minute's volume traded; expect the price to tick back up).
A bar is a signal bar when |s| is in the ticker's top 10% (threshold set on the
EXPLORE period). Edge = mean of sign(s) x forward log return (close to close) over
1 and 5 minutes, in bp.

Cost proxy (no quote data on this plan): Roll (1984) effective spread from 1m
closes within each day, 2 * sqrt(-cov(r_t, r_t-1)) in bp. A market-order round
trip costs about one full spread, so `edge - spread` approximates the net.
The Roll estimate is noisy and understates spreads when prices trend; treat it as a
floor and calibrate against real fills.

Universe: universe_equity names with median 20d ADV >= $20M and median price >= $10
in the explore period. Both explore (in-sample) and validate (out of sample) are reported.

Usage: python -m mdata.studies.barvw_scan
"""
from __future__ import annotations

import warnings
from datetime import datetime

import duckdb
import polars as pl

from .. import config as C
from . import common
from .orb import _months

warnings.filterwarnings("ignore")


def main() -> None:
    lo_e, hi_e = common.PERIODS["explore"]
    lo_v, hi_v = common.PERIODS["validate"]
    d = pl.read_parquet(C.DAILY_PATH).filter(pl.col("universe_equity"),
                                             pl.col("date").is_between(lo_e, hi_e))
    sel = (d.group_by("ticker").agg(pl.col("adv20").median(), pl.col("close").median().alias("px"),
                                    pl.len().alias("days"))
             .filter(pl.col("adv20") >= 2e7, pl.col("px") >= 10, pl.col("days") >= 200))
    print(f"{sel.height} tickers selected", flush=True)
    con = duckdb.connect()
    con.sql("set memory_limit='9GB'")
    con.register("sel_df", sel.select("ticker").to_arrow())
    con.sql("create table sel as select * from sel_df")
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    base = f"""
        select b.date, b.ticker, b.minute_of_day m, b.close, coalesce(b.vwap, b.close) vw,
               b.transactions
        from {src} b join sel using (ticker)
        where b.session = 'rth' and b.minute_of_day >= {C.RTH_START + 1}"""

    # pass 1: per-ticker signal threshold on explore (90th pct of |s|)
    thr = con.sql(f"""select ticker, approx_quantile(abs(vw / close - 1), 0.9) thr
                      from ({base} and b.date between '{lo_e}' and '{hi_e}') group by ticker""").pl()
    con.register("thr_df", thr.to_arrow())
    con.sql("create table thr as select * from thr_df")
    print("thresholds done", flush=True)

    parts = []
    for a, b in _months(lo_e, hi_v):
        q = f"""
          with x as (
            select ticker, date, m, close, vw / close - 1 s, transactions,
                   ln(close / lag(close) over w) r,
                   ln(lead(close, 1) over w / close) f1,
                   ln(lead(close, 5) over w / close) f5,
                   lead(m, 1) over w - m dm1, lead(m, 5) over w - m dm5
            from ({base} and b.date between '{a}' and '{b}')
            window w as (partition by ticker, date order by m)
          ), y as (select *, lag(r) over (partition by ticker, date order by m) rl from x)
          select y.ticker, '{'explore' if b <= hi_e else 'validate'}' period,
                 count(r) filter (where rl is not null) n_r, sum(r * rl) srr, sum(r) filter (where rl is not null) sr,
                 sum(rl) filter (where r is not null) srl,
                 count(*) filter (where abs(s) >= thr and f1 is not null and dm1 <= 2) n1,
                 sum(sign(s) * f1) filter (where abs(s) >= thr and f1 is not null and dm1 <= 2) e1,
                 count(*) filter (where abs(s) >= thr and f5 is not null and dm5 <= 10) n5,
                 sum(sign(s) * f5) filter (where abs(s) >= thr and f5 is not null and dm5 <= 10) e5,
                 median(transactions) trades_min
          from y join thr using (ticker) group by all"""
        if a > hi_v:
            break
        parts.append(con.sql(q).pl())
        print(f"  {a:%Y-%m}", flush=True)
    p = pl.concat(parts)
    agg = p.group_by("ticker", "period").agg(
        pl.sum("n_r", "srr", "sr", "srl", "n1", "e1", "n5", "e5"), pl.col("trades_min").median())
    agg = agg.with_columns(
        cov=(pl.col("srr") / pl.col("n_r")) - (pl.col("sr") / pl.col("n_r")) * (pl.col("srl") / pl.col("n_r")),
    ).with_columns(
        roll_bp=(2 * (-pl.col("cov")).clip(0, None).sqrt() * 1e4).round(2),
        edge1_bp=(pl.col("e1") / pl.col("n1") * 1e4).round(2),
        edge5_bp=(pl.col("e5") / pl.col("n5") * 1e4).round(2),
    ).with_columns(
        net1_bp=(pl.col("edge1_bp") - pl.col("roll_bp")).round(2),
        net5_bp=(pl.col("edge5_bp") - pl.col("roll_bp")).round(2),
        ratio5=(pl.col("edge5_bp") / pl.col("roll_bp")).round(2),
    )
    w = (agg.select("ticker", "period", "roll_bp", "edge1_bp", "edge5_bp", "net1_bp", "net5_bp",
                    "ratio5", "trades_min", "n5")
           .join(sel.select("ticker", "px", (pl.col("adv20") / 1e6).round(0).alias("adv_m")), on="ticker"))
    w.write_parquet(C.CLEAN_DIR / "barvw_scan.parquet")

    e = w.filter(pl.col("period") == "explore")
    v = w.filter(pl.col("period") == "validate").select(
        "ticker", *[pl.col(c).alias(f"{c}_val") for c in ("roll_bp", "edge5_bp", "net5_bp", "edge1_bp", "net1_bp")])
    j = e.join(v, on="ticker", how="inner").sort("net5_bp", descending=True)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_width_chars(250)
    summ = (f"{j.height} tickers. Share with explore edge5 > roll spread: "
            f"{(j['net5_bp'] > 0).mean():.1%}; with validate edge5 > spread: "
            f"{(j['net5_bp_val'] > 0).mean():.1%}; both: "
            f"{((j['net5_bp'] > 0) & (j['net5_bp_val'] > 0)).mean():.1%}. "
            f"Median edge5/spread ratio (explore): {j['ratio5'].median():.2f}.")
    print(summ)
    print(j.head(30))
    # edge vs spread relationship across tickers
    corr = j.select(pl.corr("edge5_bp", "roll_bp")).item()
    print(f"cross-ticker corr(edge5, roll spread) = {corr:.2f}")
    out = common.RESULTS_DIR / "barvw_scan.md"
    out.write_text(f"# Bar-VWAP reversion vs. spread, {j.height} liquid tickers\n\nGenerated "
                   f"{datetime.now():%Y-%m-%d %H:%M}. {summ} Cross-ticker corr(edge, spread) = "
                   f"{corr:.2f}.\n\nTop 40 by explore net (5-minute edge minus Roll spread), with "
                   "validation (out-of-sample) columns:\n\n" + common.to_markdown(j.head(40)))
    common.log_variant("barvw_scan", {"tickers": j.height, "signal": "top10% |vw/close-1|",
                                      "cost": "Roll spread"})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
