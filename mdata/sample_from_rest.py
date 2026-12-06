"""Build a small raw sample in the exact flat-file layout using the REST API.

For testing the pipeline without S3 credentials (or spot-checking a few names).
Writes data/raw/us_stocks_sip/minute_aggs_v1/YYYY/MM/YYYY-MM-DD.csv.gz containing
only the requested tickers - do NOT mix with a real flat-file mirror.

Usage: python -m mdata.sample_from_rest --tickers AAPL SNDK --start 2026-11-10 --end 2026-11-30
"""
from __future__ import annotations

import argparse
from datetime import date

import polars as pl

from . import config as C
from .rest import MassiveREST


def fetch_minutes(api: MassiveREST, ticker: str, start: date, end: date) -> pl.DataFrame:
    rows = list(api.paginate(f"/v2/aggs/ticker/{ticker}/range/1/minute/{start}/{end}",
                             {"adjusted": "false", "sort": "asc", "limit": 50000}))
    if not rows:
        return pl.DataFrame()
    df = pl.DataFrame(rows, infer_schema_length=None)
    return df.select(
        pl.lit(ticker).alias("ticker"), pl.col("v").cast(pl.Float64).alias("volume"),
        pl.col("o").alias("open"), pl.col("c").alias("close"), pl.col("h").alias("high"),
        pl.col("l").alias("low"), (pl.col("t").cast(pl.Int64) * 1_000_000).alias("window_start"),
        pl.col("n").cast(pl.Int64).alias("transactions"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="+", required=True)
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, required=True)
    a = ap.parse_args()
    api = MassiveREST()
    frames = []
    for t in a.tickers:
        df = fetch_minutes(api, t, a.start, a.end)
        print(f"  {t}: {df.height} minute bars")
        frames.append(df)
    df = pl.concat([f for f in frames if f.height])
    # Assign each bar to its trading-day file the same way flat files do (ET date;
    # bars from 20:00 ET onward belong to the next session's file).
    et = pl.from_epoch("window_start", time_unit="ns").dt.replace_time_zone("UTC") \
        .dt.convert_time_zone(C.TZ)
    df = df.with_columns(_d=et.dt.date())
    for (d,), part in df.group_by("_d"):
        p = C.RAW_DIR / C.MINUTE_PREFIX / f"{d.year}" / f"{d.month:02d}" / f"{d}.csv.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        import gzip
        with gzip.open(p, "wb") as fh:
            part.drop("_d").sort("ticker", "window_start").write_csv(fh)
    print(f"wrote {df['_d'].n_unique()} day files under {C.RAW_DIR / C.MINUTE_PREFIX}")


if __name__ == "__main__":
    main()
