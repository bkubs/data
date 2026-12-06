"""Convenience loaders for the cleaned data (used by the research scripts).

    from mdata.io import daily, bars, duck
    d  = daily(universe=True)                                  # polars DataFrame
    b5 = bars("5m", start="2025-01-02", end="2025-01-31", tickers=["AAPL"], session="rth")
    con = duck()   # DuckDB with views: bars_1m, bars_5m, daily, calendar
    con.sql("select date, count(*) from bars_5m group by 1 order by 1").show()
"""
from __future__ import annotations

from datetime import date

import duckdb
import polars as pl

from . import config as C


def daily(universe: bool = False) -> pl.DataFrame:
    d = pl.read_parquet(C.DAILY_PATH)
    return d.filter("universe_equity") if universe else d


def calendar() -> pl.DataFrame:
    return pl.read_parquet(C.CALENDAR_PATH)


def _files(freq: str, start, end) -> list[str]:
    root = {"1m": C.BARS_1M_DIR, "5m": C.BARS_5M_DIR}[freq]
    start = date.fromisoformat(str(start)) if start else date.min
    end = date.fromisoformat(str(end)) if end else date.max
    return [str(p) for p in sorted(root.glob("*.parquet"))
            if start <= date.fromisoformat(p.stem) <= end]


def bars(freq: str = "5m", start=None, end=None, tickers: list[str] | None = None,
         session: str | list[str] | None = "rth", adjust: bool = False) -> pl.DataFrame:
    """Load clean bars. adjust=True applies split factors (prices *, volume /) so
    multi-day series line up; intraday-only work can use raw prices."""
    files = _files(freq, start, end)
    if not files:
        return pl.DataFrame()
    lf = pl.scan_parquet(files)
    if tickers:
        lf = lf.filter(pl.col("ticker").is_in(tickers))
    if session:
        lf = lf.filter(pl.col("session").cast(pl.Utf8).is_in([session] if isinstance(session, str) else session))
    df = lf.collect()
    if adjust:
        f = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "split_factor"])
        df = df.join(f, on=["ticker", "date"], how="left").with_columns(
            pl.col("split_factor").fill_null(1.0))
        df = df.with_columns(*[pl.col(c) * pl.col("split_factor") for c in ("open", "high", "low", "close")],
                             pl.col("volume") / pl.col("split_factor"))
    return df


def duck() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.sql(f"create view bars_1m as select * from read_parquet('{C.BARS_1M_DIR}/*.parquet')")
    con.sql(f"create view bars_5m as select * from read_parquet('{C.BARS_5M_DIR}/*.parquet')")
    con.sql(f"create view daily as select * from read_parquet('{C.DAILY_PATH}')")
    con.sql(f"create view calendar as select * from read_parquet('{C.CALENDAR_PATH}')")
    return con
