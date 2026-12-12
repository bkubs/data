"""Pull quarterly fundamentals, short interest and SIC codes for the factor study.

  ref/fund_income.parquet, ref/fund_balance.parquet, ref/fund_cashflow.parquet  (quarterly, since 2015)
  ref/short_interest.parquet   (FINRA, twice monthly)
  ref/ticker_details.parquet   (SIC codes, extended to the factor universe)

Note: Massive returns the latest (possibly restated) values with the filing date of the
most recent filing containing them; the factor study handles availability conservatively.

Usage: python -m mdata.fetch_fundamentals
"""
from __future__ import annotations

import concurrent.futures as cf

import polars as pl

from . import config as C
from .rest import MassiveREST

SPECS = {
    "income": ("/stocks/financials/v1/income-statements",
               "tickers,cik,period_end,filing_date,fiscal_year,fiscal_quarter,revenue,gross_profit,operating_income,"
               "consolidated_net_income_loss,net_income_loss_attributable_common_shareholders,basic_shares_outstanding,"
               "diluted_shares_outstanding"),
    "balance": ("/stocks/financials/v1/balance-sheets",
                "tickers,cik,period_end,filing_date,fiscal_year,fiscal_quarter,total_assets,total_equity,"
                "total_equity_attributable_to_parent,total_liabilities,cash_and_equivalents"),
    "cashflow": ("/stocks/financials/v1/cash-flow-statements",
                 "tickers,cik,period_end,filing_date,fiscal_year,fiscal_quarter,net_cash_from_operating_activities,"
                 "purchase_of_property_plant_and_equipment"),
}


def statements(api: MassiveREST, name: str) -> pl.DataFrame:
    path, fields = SPECS[name]
    rows = []
    for r in api.paginate(path, {"timeframe": "quarterly", "period_end.gte": "2015-01-01", "limit": 50000,
                                 "fields": fields}):
        for t in r.get("tickers") or [None]:
            rows.append({**{k: r.get(k) for k in fields.split(",") if k != "tickers"}, "ticker": t})
    df = pl.DataFrame(rows, infer_schema_length=None).drop_nulls("ticker")
    df = df.with_columns(pl.col("period_end").str.to_date(), pl.col("filing_date").str.to_date(strict=False))
    return df.unique(["ticker", "period_end"], keep="last")


def short_interest(api: MassiveREST) -> pl.DataFrame:
    rows = list(api.paginate("/stocks/v1/short-interest", {"settlement_date.gte": "2017-06-01", "limit": 50000}))
    return pl.DataFrame(rows, infer_schema_length=None).with_columns(pl.col("settlement_date").str.to_date())


def sic_codes(api: MassiveREST, tickers: list[str]) -> None:
    p = C.REF_DIR / "ticker_details.parquet"
    have = pl.read_parquet(p) if p.exists() else pl.DataFrame(schema={"ticker": pl.Utf8, "sic": pl.Utf8})
    todo = sorted(set(tickers) - set(have["ticker"].to_list()))

    def one(t):
        try:
            r = api.get(f"/v3/reference/tickers/{t}").get("results") or {}
        except Exception:  # noqa: BLE001
            r = {}
        return {"ticker": t, "sic": r.get("sic_code")}

    with cf.ThreadPoolExecutor(16) as ex:
        new = pl.DataFrame(list(ex.map(one, todo)), schema={"ticker": pl.Utf8, "sic": pl.Utf8})
    pl.concat([have, new]).unique("ticker").write_parquet(p)
    print(f"  SIC codes: {len(todo)} fetched, {pl.read_parquet(p).height} total")


def main() -> None:
    api = MassiveREST()
    for name in SPECS:
        df = statements(api, name)
        df.write_parquet(C.REF_DIR / f"fund_{name}.parquet")
        print(f"  {name}: {df.height:,} rows, {df['ticker'].n_unique():,} tickers, "
              f"{df['period_end'].min()} .. {df['period_end'].max()}", flush=True)
    si = short_interest(api)
    si.write_parquet(C.REF_DIR / "short_interest.parquet")
    print(f"  short interest: {si.height:,} rows, {si['ticker'].n_unique():,} tickers, "
          f"{si['settlement_date'].min()} .. {si['settlement_date'].max()}", flush=True)
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "close", "adv20", "type"])
    tick = d.filter(pl.col("type") == "CS", pl.col("close") >= 5, pl.col("adv20") >= 5e6)["ticker"].unique().to_list()
    sic_codes(api, tick)


if __name__ == "__main__":
    main()
