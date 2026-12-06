"""Benchmark total-return series (split-adjusted closes + reinvested cash dividends)."""
from __future__ import annotations

import polars as pl

from ..rest import MassiveREST
from .panel import MC

TICKERS = ["SPY", "IWM", "IWC", "XBI", "IBB", "BIL"]


def run(start="2012-01-01", end="2026-12-04") -> None:
    api = MassiveREST()
    out = []
    for t in TICKERS:
        js = api.get(f"/v2/aggs/ticker/{t}/range/1/day/{start}/{end}",
                     {"adjusted": "true", "limit": 50000})
        px = pl.DataFrame(js["results"]).select(
            pl.from_epoch(pl.col("t"), "ms").dt.convert_time_zone("America/New_York").dt.date().alias("date"),
            pl.col("c").alias("close"))
        dv = list(api.paginate("/v3/reference/dividends", {"ticker": t, "limit": 1000}))
        dv = pl.DataFrame([{"date": r["ex_dividend_date"], "div": r["cash_amount"]} for r in dv]
                          ).with_columns(pl.col("date").str.to_date()) if dv else \
            pl.DataFrame({"date": [], "div": []}, schema={"date": pl.Date, "div": pl.Float64})
        dv = dv.group_by("date").agg(pl.col("div").sum())
        s = px.join(dv, on="date", how="left").sort("date").with_columns(pl.col("div").fill_null(0))
        s = s.with_columns(((pl.col("close") + pl.col("div")) / pl.col("close").shift(1)).fill_null(1)
                           .cum_prod().alias("tr"))
        out.append(s.select("date", pl.lit(t).alias("ticker"), "close", "tr"))
    pl.concat(out).write_parquet(MC / "bench.parquet")
    print(pl.concat(out).group_by("ticker").agg(pl.col("date").min(), pl.col("tr").last()))


if __name__ == "__main__":
    run()
