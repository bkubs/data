"""Quarterly balance sheets and cash-flow statements per issuer (Massive
/stocks/financials/v1), stored with filing_date so features can be built
point-in-time: a value is usable at date t only if filing_date < t.
Where one period appears in several filings, the EARLIEST filing is kept
(the first time the number was public)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import polars as pl

from ..rest import MassiveREST
from .panel import MC

BS = ["cash_and_equivalents", "total_current_assets", "total_current_liabilities", "total_liabilities", "total_assets"]
CF = ["net_cash_from_operating_activities", "net_cash_from_financing_activities"]


def ciks() -> list[str]:
    ev = pl.read_parquet(MC / "events.parquet", columns=["key"])
    c = ev.select(pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik")).unique()
    return [x for x in c["cik"].to_list() if not x.startswith("T:")]


def run() -> None:
    api = MassiveREST()
    cs = ciks()
    print("ciks", len(cs), flush=True)

    def one(cik):
        out = {}
        for ep, cols in (("balance-sheets", BS), ("cash-flow-statements", CF)):
            try:
                rows = list(api.paginate(f"/stocks/financials/v1/{ep}",
                                         {"cik": cik, "timeframe": "quarterly", "limit": 1000}))
            except Exception:
                rows = []
            out[ep] = [{"cik": cik, "period_end": r.get("period_end"), "filing_date": r.get("filing_date"),
                        **{c: r.get(c) for c in cols}} for r in rows]
        return out

    bs, cf = [], []
    with ThreadPoolExecutor(16) as ex:
        for i, o in enumerate(ex.map(one, cs)):
            bs += o["balance-sheets"]; cf += o["cash-flow-statements"]
            if i % 1000 == 0:
                print(i, flush=True)

    def tidy(rows, cols):
        df = pl.DataFrame(rows, schema={"cik": pl.Utf8, "period_end": pl.Utf8, "filing_date": pl.Utf8,
                                        **{c: pl.Float64 for c in cols}}, strict=False)
        return (df.with_columns(pl.col("period_end").str.to_date(), pl.col("filing_date").str.to_date())
                .drop_nulls(["period_end", "filing_date"]).sort("filing_date")
                .unique(["cik", "period_end"], keep="first"))

    tidy(bs, BS).write_parquet(MC / "fund_bs.parquet")
    tidy(cf, CF).write_parquet(MC / "fund_cf.parquet")
    print("bs", len(bs), "cf", len(cf))


if __name__ == "__main__":
    run()
