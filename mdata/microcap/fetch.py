"""Download everything the microcap study needs from Massive REST.

  python -m mdata.microcap.fetch grouped --start 2012-01-01 --end 2026-12-04
  python -m mdata.microcap.fetch splits
  python -m mdata.microcap.fetch tickers

Grouped daily bars are fetched UNADJUSTED (adjusted=false) so that split handling
is explicit and auditable; every ticker that traded that day is included, which
means delisted names are present for the days they traded (no survivorship bias
in the price data itself).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from ..config import DATA_DIR
from ..rest import MassiveREST

MC_DIR = DATA_DIR / "microcap"
GROUPED_DIR = MC_DIR / "grouped"


def _days(start: date, end: date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def fetch_grouped(start: date, end: date, workers: int = 16) -> None:
    GROUPED_DIR.mkdir(parents=True, exist_ok=True)
    api = MassiveREST()
    todo = [d for d in _days(start, end) if not (GROUPED_DIR / f"{d}.parquet").exists()
            and not (GROUPED_DIR / f"{d}.empty").exists()]

    def one(d: date):
        js = api.get(f"/v2/aggs/grouped/locale/us/market/stocks/{d}",
                     {"adjusted": "false"})
        rows = js.get("results") or []
        if not rows:
            (GROUPED_DIR / f"{d}.empty").touch()
            return d, 0
        df = pl.DataFrame(rows).select(
            pl.col("T").alias("ticker"),
            *[pl.col(c).cast(pl.Float64).alias(n) for c, n in
              [("o", "open"), ("h", "high"), ("l", "low"), ("c", "close"), ("v", "volume")]],
            pl.col("vw").cast(pl.Float64).alias("vwap"),
        ).with_columns(pl.lit(d).alias("date"))
        df.write_parquet(GROUPED_DIR / f"{d}.parquet")
        return d, len(df)

    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(one, d) for d in todo]
        for i, f in enumerate(as_completed(futs)):
            d, n = f.result()
            if i % 200 == 0:
                print(f"{i}/{len(todo)} {d} rows={n}", flush=True)


def fetch_splits() -> None:
    MC_DIR.mkdir(parents=True, exist_ok=True)
    api = MassiveREST()
    rows = list(api.paginate("/v3/reference/splits", {"limit": 1000}))
    df = pl.DataFrame(rows).select("ticker", pl.col("execution_date").str.to_date(),
                                   pl.col("split_from").cast(pl.Float64),
                                   pl.col("split_to").cast(pl.Float64))
    df.unique().write_parquet(MC_DIR / "splits.parquet")
    print("splits", df.shape)


def fetch_tickers() -> None:
    MC_DIR.mkdir(parents=True, exist_ok=True)
    api = MassiveREST()
    out = []
    for active in ("true", "false"):
        out += list(api.paginate("/v3/reference/tickers",
                                 {"market": "stocks", "active": active, "limit": 1000}))
    cols = ["ticker", "name", "primary_exchange", "type", "active", "cik",
            "composite_figi", "share_class_figi", "delisted_utc", "last_updated_utc"]
    df = pl.DataFrame([{c: r.get(c) for c in cols} for r in out],
                      schema={c: (pl.Boolean if c == "active" else pl.Utf8) for c in cols})
    df.write_parquet(MC_DIR / "tickers.parquet")
    print("tickers", df.shape)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["grouped", "splits", "tickers"])
    ap.add_argument("--start", default="2012-01-01")
    ap.add_argument("--end", default=str(date.today()))
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    if a.what == "grouped":
        fetch_grouped(date.fromisoformat(a.start), date.fromisoformat(a.end), a.workers)
    elif a.what == "splits":
        fetch_splits()
    else:
        fetch_tickers()
