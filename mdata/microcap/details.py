"""Point-in-time ticker details (SIC, shares outstanding, market cap) for each
speculative candidate ticker-month, via /v3/reference/tickers/{t}?date=D.

Massive returns the reference record as of D; shares outstanding come from the
company's SEC filings as known on D (verified in the report on reverse-split
names). Free float is NOT available point-in-time (the float endpoint is
current-only), so share count is used as an upper bound on float.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import polars as pl

from ..rest import MassiveREST
from .panel import MC

OUT = MC / "details.parquet"
FIELDS = ["sic_code", "share_class_shares_outstanding", "weighted_shares_outstanding",
          "market_cap", "primary_exchange", "type", "list_date", "cik"]


def candidates() -> pl.DataFrame:
    f = pl.read_parquet(MC / "formation.parquet")
    return f.filter((pl.col("close") <= 5) & (pl.col("vol30") >= 0.8)
                    & (pl.col("adv20") >= 100_000)).select("ticker", "date").unique()


def run(workers: int = 16) -> None:
    c = candidates()
    done = pl.read_parquet(OUT) if OUT.exists() else None
    if done is not None:
        c = c.join(done.select("ticker", "date"), on=["ticker", "date"], how="anti")
    api = MassiveREST()
    rows = c.rows()
    print("to fetch", len(rows), flush=True)

    def one(td):
        t, d = td
        try:
            js = api.get(f"/v3/reference/tickers/{t}", {"date": str(d)}, retries=4)
        except Exception:
            js = {}
        r = js.get("results") or {}
        out = {"ticker": t, "date": d}
        for k in FIELDS:
            out[k] = r.get(k)
        return out

    out = []
    with ThreadPoolExecutor(workers) as ex:
        for i, r in enumerate(ex.map(one, rows)):
            out.append(r)
            if i % 5000 == 0:
                print(i, flush=True)
    schema = {"ticker": pl.Utf8, "date": pl.Date, "sic_code": pl.Utf8,
              "share_class_shares_outstanding": pl.Float64,
              "weighted_shares_outstanding": pl.Float64, "market_cap": pl.Float64,
              "primary_exchange": pl.Utf8, "type": pl.Utf8, "list_date": pl.Utf8, "cik": pl.Utf8}
    df = pl.DataFrame(out, schema=schema)
    if done is not None:
        df = pl.concat([done, df])
    df.write_parquet(OUT)
    print("details", df.height, "found", df["type"].is_not_null().sum())


if __name__ == "__main__":
    run()
