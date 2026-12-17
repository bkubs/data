"""Long daily table (2019-06 ... latest) from grouped daily bars, for multi-day studies.

Output: data/clean/daily_long.parquet, one row per ticker per trading day:
  date, day_idx, ticker, open, high, low, close, volume, vw (raw, unadjusted)
  split_factor, close_adj      (same split logic and validation as build_daily)
  ret                          close-to-close adjusted return vs the PREVIOUS trading
                               day (null if the ticker didn't trade that day)
  div, ret_tr                  cash dividend going ex that day (raw $) and total return
                               (price + dividend), split-adjusted
  adv20, vol60                 prior-day-only 20d mean dollar volume, 60d std of ret
  type, name, primary_exchange (point-in-time ticker reference)
close_adj is split-adjusted only; use ret_tr for total returns.

Usage: python -m mdata.daily_long [--start 2019-06-03]
"""
from __future__ import annotations

import argparse
import warnings
from datetime import date

import polars as pl

from . import config as C
from .build_daily import split_factors, ticker_ref
from .rest_ingest import GROUPED_DIR

warnings.filterwarnings("ignore")
OUT = C.CLEAN_DIR / "daily_long.parquet"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=date(2016, 12, 6))  # full grouped history
    a = ap.parse_args()
    files = sorted(p for p in GROUPED_DIR.glob("*.parquet") if date.fromisoformat(p.stem) >= a.start)
    g = pl.concat([pl.read_parquet(p) for p in files], how="diagonal_relaxed").filter(
        pl.col("ticker").is_not_null(), pl.col("c") > 0, pl.col("v") > 0)
    g = g.rename({"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "vw": "vw"}) \
        .select("date", "ticker", "open", "high", "low", "close", "volume", "vw")
    cal = g.select("date").unique().sort("date").with_row_index("day_idx")
    end = cal["date"].max()
    print(f"{g.height:,} rows, {cal.height} days, {g['ticker'].n_unique():,} tickers, "
          f"{cal['date'].min()} .. {end}", flush=True)
    g = (g.join(cal, on="date")
          .join(split_factors(g, end), on=["ticker", "date"], how="left")
          .join(ticker_ref(g), on=["ticker", "date"], how="left")
          .with_columns(close_adj=pl.col("close") * pl.col("split_factor"),
                        dv=pl.col("close") * pl.col("volume"))
          .sort("ticker", "day_idx"))
    # previous trading day's adjusted close only if the ticker traded that day
    g = g.with_columns(
        ret=pl.when(pl.col("day_idx").diff().over("ticker") == 1)
        .then(pl.col("close_adj") / pl.col("close_adj").shift(1).over("ticker") - 1))
    # Total return: add USD cash dividends on the ex-date (split-adjusted like prices).
    dv = pl.read_parquet(C.REF_DIR / "dividends.parquet").filter(
        pl.col("currency").fill_null("USD") == "USD", pl.col("cash_amount") > 0
    ).group_by("ticker", pl.col("ex_dividend_date").alias("date")).agg(pl.col("cash_amount").sum().alias("div"))
    g = g.join(dv, on=["ticker", "date"], how="left").with_columns(pl.col("div").fill_null(0.0))
    g = g.with_columns(
        ret_tr=pl.when(pl.col("day_idx").diff().over("ticker") == 1)
        .then((pl.col("close_adj") + pl.col("div") * pl.col("split_factor"))
              / pl.col("close_adj").shift(1).over("ticker") - 1))
    g = g.with_columns(
        adv20=pl.col("dv").rolling_mean(20, min_samples=10).shift(1).over("ticker"),
        vol60=pl.col("ret").rolling_std(60, min_samples=30).shift(1).over("ticker"),
    ).drop("dv")
    g.write_parquet(OUT, compression="zstd", statistics=True)
    print(f"saved {OUT}: {g.height:,} rows")


if __name__ == "__main__":
    main()
