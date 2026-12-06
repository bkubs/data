"""Point-in-time details for loosened-scope events whose issue has no SIC yet:
one call per issue (its first sub-$1 formation), plus every formation month of
issues with no share count, kept separate from details.parquet so the main
report stays reproducible."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import polars as pl

from ..rest import MassiveREST
from .details import FIELDS
from .panel import MC


def run() -> None:
    ev = pl.read_parquet(MC / "events_sub1.parquet").select("key", "ticker", "date")
    det = pl.read_parquet(MC / "details.parquet")
    have = ev.join(det.select("ticker", "date", "sic_code"), on=["ticker", "date"], how="left")
    keys_sic = have.group_by("key").agg(pl.col("sic_code").is_not_null().any().alias("ok"))
    need = have.join(keys_sic.filter(~pl.col("ok")), on="key").sort("date").unique("key", keep="first")
    todo = need.select("ticker", "date").join(det.select("ticker", "date"), on=["ticker", "date"], how="anti").rows()
    print("to fetch", len(todo), flush=True)
    api = MassiveREST()

    def one(td):
        t, dt = td
        try:
            r = api.get(f"/v3/reference/tickers/{t}", {"date": str(dt)}, retries=4).get("results") or {}
        except Exception:
            r = {}
        return {"ticker": t, "date": dt, **{k: r.get(k) for k in FIELDS}}

    with ThreadPoolExecutor(16) as ex:
        rows = list(ex.map(one, todo))
    schema = {"ticker": pl.Utf8, "date": pl.Date, "sic_code": pl.Utf8,
              "share_class_shares_outstanding": pl.Float64, "weighted_shares_outstanding": pl.Float64,
              "market_cap": pl.Float64, "primary_exchange": pl.Utf8, "type": pl.Utf8,
              "list_date": pl.Utf8, "cik": pl.Utf8}
    df = pl.DataFrame(rows, schema=schema)
    df.write_parquet(MC / "details_extra.parquet")
    print("fetched", df.height, "with sic", df["sic_code"].is_not_null().sum())


if __name__ == "__main__":
    run()
