"""FINRA short interest (semi-monthly, from Dec-2017) via Massive /stocks/v1/short-interest.

FINRA publishes each settlement date's figures about 7-8 business days later, so
`avail` = settlement_date + 12 calendar days; features may use a row only from
`avail` onward (no look-ahead).

  python -m mdata.microcap.shortint   ->  data/microcap/short_interest.parquet
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import polars as pl

from ..rest import MassiveREST
from .panel import MC


def run() -> None:
    api = MassiveREST()
    months = [(y, m) for y in range(2017, 2027) for m in range(1, 13) if (y, m) >= (2017, 12) and (y, m) <= (2026, 12)]

    def one(ym):
        y, m = ym
        lo = date(y, m, 1)
        hi = date(y + (m == 12), m % 12 + 1, 1)
        return list(api.paginate("/stocks/v1/short-interest",
                                 {"settlement_date.gte": str(lo), "settlement_date.lt": str(hi), "limit": 50000}))

    rows = []
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(one, months):
            rows += r
    df = pl.DataFrame(rows).select(
        pl.col("ticker"), pl.col("settlement_date").str.to_date(),
        pl.col("short_interest").cast(pl.Float64), pl.col("avg_daily_volume").cast(pl.Float64),
        pl.col("days_to_cover").cast(pl.Float64),
    ).unique(["ticker", "settlement_date"]).with_columns(
        (pl.col("settlement_date") + pl.duration(days=12)).alias("avail"))
    df.write_parquet(MC / "short_interest.parquet")
    print(df.height, df["settlement_date"].min(), df["settlement_date"].max(), df["ticker"].n_unique())


if __name__ == "__main__":
    run()
