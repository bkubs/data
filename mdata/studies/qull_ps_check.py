"""Parabolic-short (intraday) realism check: real NBBO spreads at entry, short-sale restriction (SSR), borrow fees.

python -m mdata.studies.qull_ps_check
"""
import math
from concurrent.futures import ThreadPoolExecutor

import polars as pl

from .. import config as C
from . import qull as Q
from .runners import nbbo


def main():
    d = Q.load()
    lo, hi = Q.PI["explore"][0], Q.PI["validate"][1]
    t = Q.intraday_trades(d, lo, hi).filter(pl.col("setup") == "PS")
    # SSR carried over from the prior day: prior day's low <= 90% of the close two days before (raw prices)
    dl = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "low", "close"]).sort("ticker", "date") \
        .with_columns(pc=pl.col("close").shift(1).over("ticker")).with_columns(ssr_trig=pl.col("low") <= 0.9 * pl.col("pc"))
    dl = dl.with_columns(ssr_carry=pl.col("ssr_trig").shift(1).over("ticker")).select("ticker", pl.col("date").alias("d1"), "ssr_carry")
    t = t.join(dl, on=["ticker", "d1"], how="left").with_columns(ssr_today=pl.col("entry_raw") <= 0.9 * pl.col("prev_raw"),
                                                               ssr=pl.col("ssr_carry").fill_null(False) | (pl.col("entry_raw") <= 0.9 * pl.col("prev_raw")))
    def q(r):
        x = nbbo(r["ticker"], r["d1"], r["entry_min"], 30)
        return (x[1] - x[0]) / ((x[1] + x[0]) / 2) if x else None
    with ThreadPoolExecutor(16) as ex:
        sp = list(ex.map(q, t.select("ticker", "d1", "entry_min").to_dicts()))
    t = t.with_columns(spread=pl.Series(sp, dtype=pl.Float64))
    tr = pl.read_parquet("results/qull_trades_intraday_ev.parquet").filter(pl.col("setup") == "PS").select("ticker", pl.col("date").alias("d1"), "ret", "excess", "hold")
    x = tr.join(t.select("ticker", "d1", "cost", "spread", "ssr", "ssr_today", "close1"), on=["ticker", "d1"], how="inner")
    x = x.with_columns(per=pl.when(pl.col("d1") <= Q.PI["explore"][1]).then(pl.lit("explore")).otherwise(pl.lit("validate")),
                       mo=pl.col("d1").dt.truncate("1mo"))
    for borrow in (0.0, 1.0, 3.0):   # annual borrow fee: 0%, 100%, 300%
        y = x.filter(pl.col("spread").is_not_null()).with_columns(
            adj=pl.col("excess") + 2 * pl.col("cost") - pl.col("spread") - borrow * (pl.col("hold") + 1) / 252)
        for name, z in (("all", y), ("no SSR at entry", y.filter(~pl.col("ssr")))):
            for p in ("explore", "validate"):
                g = z.filter(pl.col("per") == p)
                m = g.group_by("mo").agg(pl.col("adj").mean())["adj"]
                print(f"borrow {int(borrow*100)}%/yr | {name:16s} | {p:8s} | n {g.height:4d} | median spread {g['spread'].median()*100:5.2f}% | "
                      f"model rt cost {(2*g['cost']).mean()*100:4.2f}% | adj excess {g['adj'].mean()*100:5.2f}% | t {m.mean()/m.std()*math.sqrt(m.len()):5.2f}")
    print("share with SSR active at entry:", round(x["ssr"].mean(), 3), "| SSR triggered earlier that day:", round(x["ssr_today"].mean(), 3))
    print("median price", x["close1"].median(), "| share under $10:", round((x["close1"] < 10).mean(), 3), "| spread missing:", x["spread"].null_count())


if __name__ == "__main__":
    main()
