"""Pull reference data from the REST API into data/ref/*.parquet.

  tickers.parquet    active AND delisted stock tickers (survivorship-safe)
  splits.parquet     all split / stock-dividend events
  dividends.parquet  cash dividends (for overnight/gap adjustments)
  earnings.parquet   earnings release dates: filing dates of SEC 8-Ks that contain
                     Item 2.02 (Results of Operations). Foreign issuers file 6-K
                     instead and are NOT covered.

Usage: python -m mdata.fetch_reference [--since 2024-01-01]
"""
from __future__ import annotations

import argparse
import re

import polars as pl

from . import config
from .rest import MassiveREST

TICKER_COLS = ["ticker", "name", "type", "primary_exchange", "active", "currency_name",
               "cik", "composite_figi", "share_class_figi", "delisted_utc",
               "last_updated_utc"]


def fetch_tickers(api: MassiveREST, since: str) -> pl.DataFrame:
    rows = []
    for active in ("true", "false"):
        n0 = len(rows)
        for r in api.paginate("/v3/reference/tickers",
                              {"market": "stocks", "active": active, "limit": 1000,
                               "sort": "ticker", "order": "asc"}):
            rows.append({c: r.get(c) for c in TICKER_COLS})
        print(f"  tickers active={active}: {len(rows) - n0}")
    df = pl.DataFrame(rows, schema={c: pl.Utf8 for c in TICKER_COLS} | {"active": pl.Boolean},
                      strict=False)
    df = df.with_columns(
        pl.col("delisted_utc").str.slice(0, 10).str.to_date(strict=False).alias("delisted_date")
    )
    # Delisted before our window can't appear in the data; drop to keep joins small.
    df = df.filter(pl.col("active") | (pl.col("delisted_date") >= pl.lit(since).str.to_date()))
    return df.unique(subset=["ticker", "delisted_date", "composite_figi"], keep="first")


def fetch_splits(api: MassiveREST) -> pl.DataFrame:
    rows = list(api.paginate("/stocks/v1/splits", {"limit": 5000, "sort": "execution_date.asc"}))
    df = pl.DataFrame(rows, infer_schema_length=None)
    return df.with_columns(pl.col("execution_date").str.to_date()).select(
        "ticker", "execution_date", "adjustment_type", "split_from", "split_to",
        "historical_adjustment_factor", "id")


def fetch_dividends(api: MassiveREST, since: str) -> pl.DataFrame:
    rows = list(api.paginate("/stocks/v1/dividends",
                             {"limit": 5000, "ex_dividend_date.gte": since}))
    df = pl.DataFrame(rows, infer_schema_length=None)
    for c in ("ex_dividend_date", "record_date", "pay_date"):
        if c in df.columns:
            df = df.with_columns(pl.col(c).str.to_date(strict=False))
    return df


ITEM_202 = re.compile(r"Item\s*2\.02", re.I)


def _earnings_day(api: MassiveREST, d: str) -> list[dict]:
    """All 8-Ks filed on date d whose Items include 2.02 (Results of Operations)."""
    out = []
    for r in api.paginate("/stocks/filings/8-K/vX/text",
                          {"filing_date": d, "limit": 100,
                           "fields": "ticker,cik,filing_date,accession_number,form_type,items_text"}):
        if r.get("ticker") and ITEM_202.search(r.get("items_text") or ""):
            out.append({"ticker": r["ticker"], "cik": r.get("cik"), "filing_date": r["filing_date"],
                        "form_type": r.get("form_type"), "accession_number": r.get("accession_number")})
    return out


def fetch_earnings(api: MassiveREST, since: str, until: str | None = None) -> pl.DataFrame:
    """Earnings release dates = filing dates of 8-Ks containing Item 2.02.
    (The categorized /disclosures feed misses most of them, so the item text is used.)"""
    import concurrent.futures as cf
    from datetime import date, timedelta
    d0 = date.fromisoformat(since)
    d1 = date.fromisoformat(until) if until else date.today()
    days = [str(d0 + timedelta(i)) for i in range((d1 - d0).days + 1)
            if (d0 + timedelta(i)).weekday() < 5]
    rows = []
    with cf.ThreadPoolExecutor(16) as ex:
        for i, res in enumerate(ex.map(lambda d: _earnings_day(api, d), days), 1):
            rows += res
            if i % 100 == 0:
                print(f"  {i}/{len(days)} days, {len(rows)} earnings 8-Ks", flush=True)
    df = pl.DataFrame(rows, schema={"ticker": pl.Utf8, "cik": pl.Utf8, "filing_date": pl.Utf8,
                                    "form_type": pl.Utf8, "accession_number": pl.Utf8})
    return df.with_columns(pl.col("filing_date").str.to_date()).unique(["ticker", "filing_date"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=str(config.DEFAULT_START))
    a = ap.parse_args()
    config.REF_DIR.mkdir(parents=True, exist_ok=True)
    api = MassiveREST()

    print("Fetching tickers ...")
    t = fetch_tickers(api, a.since)
    t.write_parquet(config.REF_DIR / "tickers.parquet")
    print(f"  saved {t.height} ticker rows")

    print("Fetching splits ...")
    s = fetch_splits(api)
    s.write_parquet(config.REF_DIR / "splits.parquet")
    print(f"  saved {s.height} split rows")

    print("Fetching dividends ...")
    d = fetch_dividends(api, a.since)
    d.write_parquet(config.REF_DIR / "dividends.parquet")
    print(f"  saved {d.height} dividend rows")

    print("Fetching earnings dates (8-K) ...")
    e = fetch_earnings(api, a.since)
    e.write_parquet(config.REF_DIR / "earnings.parquet")
    print(f"  saved {e.height} ticker-earnings dates")


if __name__ == "__main__":
    main()
