"""Build the daily reference table from per-day summaries + reference data.

Output: data/clean/daily.parquet  (one row per ticker per day it traded)
        data/clean/calendar.parquet

Columns added on top of the raw daily summary:
  type, name, primary_exchange, active, composite_figi   (point-in-time ticker ref)
  split_factor     multiply raw prices (divide volumes) by this to put them on the
                   share basis of the dataset's last day. 1.0 if no later split.
  *_adj            split-adjusted open/high/low/close/vwap/pre_last/volume
  prev_date, prev_close_adj      previous TRADING day for the market; null if the
                                 ticker did not trade that day
  prev_close_raw_today           prev close expressed in today's share basis
                                 (use for price filters on the actual quote)
  gap                            open_adj / prev_close_adj - 1
  div_cash_adj                   cash dividend going ex today (split-adjusted)
  adv20, avg_vol20, avg_pre_vol20, vol20, n_hist
                                 rolling stats over the PRIOR 20 trading days
                                 (today excluded -> safe to use at today's open);
                                 days with no trades count as zero volume
  universe_equity                default tradable-universe flag, prior-day info only:
                                 equity type, prev close >= $2 (today's basis),
                                 adv20 >= $2M, n_hist >= 20

Usage: python -m mdata.build_daily [--min-price 2] [--min-adv 2e6]
"""
from __future__ import annotations

import argparse
import math
import warnings

import polars as pl

from . import config as C

FAR_FUTURE = pl.date(2100, 1, 1)
# join_asof with by= can't verify sortedness; inputs are sorted on the key explicitly.
warnings.filterwarnings("ignore", message="Sortedness of columns cannot be checked")


def load_parts() -> pl.DataFrame:
    files = sorted(C.DAILY_PARTS_DIR.glob("*.parquet"))
    if not files:
        raise SystemExit("No daily parts found - run `python -m mdata.clean` first.")
    return pl.concat([pl.read_parquet(f) for f in files], how="diagonal_relaxed")


def validate_splits(sp: pl.DataFrame, daily: pl.DataFrame) -> pl.DataFrame:
    """Drop split records that the raw prices contradict.

    Massive's split list has occasional bad entries (e.g. NEXN 2025-02-18 "1-for-2
    reverse split" with no price jump), and applying one fabricates a huge fake gap.
    For each split we compare the raw jump (first open on/after the execution date
    vs. the previous trading day's close) with the split ratio: keep the split if the
    jump is closer, in log terms, to the ratio than to 1 (no split). Splits with no
    trading on both sides within 5 days, or a ratio under 1.5x either way (small
    stock dividends, where normal price moves swamp the effect), are kept.
    Rejected splits are written to clean/rejected_splits.parquet for review."""
    rows = (daily.select("ticker", "date", "open", "close").sort("ticker", "date")
                 .with_columns(prev_close=pl.col("close").shift(1).over("ticker"),
                               prev_date=pl.col("date").shift(1).over("ticker"))
                 .sort("date"))
    j = sp.sort("execution_date").join_asof(
        rows.select("ticker", "date", "open", "prev_close", "prev_date"),
        left_on="execution_date", right_on="date", by="ticker", strategy="forward")
    # ratio = from/to converts old prices to the new basis, so the raw price is
    # expected to jump by `ratio` (e.g. 1-for-10 reverse split: ratio 10, price x10).
    lj = (pl.col("open") / pl.col("prev_close")).log()
    le = pl.col("ratio").log()
    evidence = ((le.abs() >= math.log(1.5))  # small stock dividends: price noise dominates
                & pl.col("open").is_not_null() & pl.col("prev_close").is_not_null()
                & ((pl.col("date") - pl.col("execution_date")).dt.total_days() <= 5)
                & ((pl.col("execution_date") - pl.col("prev_date")).dt.total_days() <= 5))
    j = j.with_columns(raw_jump=pl.col("open") / pl.col("prev_close"),
                       reject=(evidence & ((lj - le).abs() >= lj.abs())).fill_null(False))
    rej = j.filter("reject")
    rej.select("ticker", "execution_date", "ratio", "prev_close", "open", "raw_jump") \
       .write_parquet(C.CLEAN_DIR / "rejected_splits.parquet")
    print(f"splits in range: {j.height:,}; rejected as contradicted by raw prices: {rej.height}")
    return j.filter(~pl.col("reject")).select("ticker", "execution_date", "ratio")


def split_factors(daily: pl.DataFrame, end) -> pl.DataFrame:
    """Per (ticker, date): product of split ratios (from/to) with execution_date > date."""
    sp = pl.read_parquet(C.REF_DIR / "splits.parquet").filter(
        (pl.col("execution_date") <= end) & (pl.col("split_to") > 0) & (pl.col("split_from") > 0))
    sp = sp.group_by("ticker", "execution_date").agg(
        (pl.col("split_from") / pl.col("split_to")).product().alias("ratio"))
    sp = validate_splits(sp, daily)
    sp = (sp.sort("ticker", pl.col("execution_date"), descending=[False, True])
            .with_columns(cum=pl.col("ratio").cum_prod().over("ticker"))
            # a row dated D needs the first split with execution_date > D
            .with_columns(key=pl.col("execution_date") - pl.duration(days=1))
            .sort("key"))
    left = daily.select("ticker", "date").sort("date")
    j = left.join_asof(sp.select("ticker", "key", "cum"), left_on="date", right_on="key",
                       by="ticker", strategy="forward")
    return j.select("ticker", "date", pl.col("cum").fill_null(1.0).alias("split_factor"))


def ticker_ref(daily: pl.DataFrame) -> pl.DataFrame:
    """Point-in-time ticker attributes: the ticker row whose delisting date is the
    first one on/after the trading date (active rows count as never delisted)."""
    t = pl.read_parquet(C.REF_DIR / "tickers.parquet").with_columns(
        key=pl.col("delisted_date").fill_null(FAR_FUTURE)).sort("key")
    left = daily.select("ticker", "date").sort("date")
    j = left.join_asof(t.select("ticker", "key", "type", "name", "primary_exchange", "active",
                                "composite_figi"),
                       left_on="date", right_on="key", by="ticker", strategy="forward")
    return j.drop("key")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-price", type=float, default=2.0)
    ap.add_argument("--min-adv", type=float, default=2e6)
    a = ap.parse_args()

    d = load_parts()
    cal = (d.group_by("date").agg(pl.first("early_close"), pl.len().alias("n_tickers"))
             .sort("date").with_row_index("day_idx"))
    cal.write_parquet(C.CALENDAR_PATH)
    end = cal["date"].max()
    print(f"{d.height:,} ticker-days, {cal.height} trading days, "
          f"{d['ticker'].n_unique():,} tickers, {cal['date'].min()} .. {end}")

    d = (d.join(split_factors(d, end), on=["ticker", "date"], how="left")
          .join(ticker_ref(d), on=["ticker", "date"], how="left")
          .join(cal.select("date", "day_idx"), on="date"))
    f = pl.col("split_factor")
    d = d.with_columns(
        *[(pl.col(c) * f).alias(f"{c}_adj") for c in
          ("open", "high", "low", "close", "vwap", "pre_last", "pre_high", "pre_low")],
        (pl.col("volume") / f).alias("volume_adj"),
        (pl.col("pre_volume") / f).alias("pre_volume_adj"),
    )

    # Dividends going ex today (USD cash only), split-adjusted.
    dv = pl.read_parquet(C.REF_DIR / "dividends.parquet")
    if dv.height:
        dv = (dv.filter(pl.col("currency").fill_null("USD") == "USD")
                .group_by("ticker", pl.col("ex_dividend_date").alias("date"))
                .agg(pl.col("cash_amount").sum().alias("div_cash")))
        d = d.join(dv, on=["ticker", "date"], how="left").with_columns(
            div_cash_adj=pl.col("div_cash") * f)

    # Full ticker x trading-day grid (between each ticker's first and last day) so that
    # rolling windows and "previous day" are measured in market days, not ticker rows.
    span = d.group_by("ticker").agg(pl.min("day_idx").alias("a"), pl.max("day_idx").alias("b"))
    grid = (span.with_columns(day_idx=pl.int_ranges("a", pl.col("b") + 1))
                .explode("day_idx").select("ticker", pl.col("day_idx").cast(pl.UInt32)))
    g = (grid.join(d.select("ticker", "day_idx", "close_adj", "dollar_volume", "volume_adj",
                            "pre_volume_adj"),
                   on=["ticker", "day_idx"], how="left")
             .sort("ticker", "day_idx")
             .with_columns(traded=pl.col("close_adj").is_not_null()))
    zero = lambda c: pl.col(c).fill_null(0.0)  # noqa: E731
    lr = (pl.col("close_adj") / pl.col("close_adj").shift(1)).log()
    g = g.with_columns(
        prev_close_adj=pl.col("close_adj").shift(1).over("ticker"),
        adv20=zero("dollar_volume").rolling_mean(20, min_samples=1).shift(1).over("ticker"),
        avg_vol20=zero("volume_adj").rolling_mean(20, min_samples=1).shift(1).over("ticker"),
        avg_pre_vol20=zero("pre_volume_adj").rolling_mean(20, min_samples=1).shift(1).over("ticker"),
        vol20=lr.rolling_std(20, min_samples=10).shift(1).over("ticker"),
        n_hist=pl.col("traded").cast(pl.Int32).cum_sum().shift(1).over("ticker").fill_null(0),
    ).filter(pl.col("traded"))

    d = d.join(g.select("ticker", "day_idx", "prev_close_adj", "adv20", "avg_vol20",
                        "avg_pre_vol20", "vol20", "n_hist"), on=["ticker", "day_idx"], how="left")
    prev_dates = cal.select(pl.col("day_idx") + 1, pl.col("date").alias("prev_date"))
    d = d.join(prev_dates.with_columns(pl.col("day_idx").cast(pl.UInt32)), on="day_idx", how="left")
    d = d.with_columns(
        prev_close_raw_today=pl.col("prev_close_adj") / f,
        gap=pl.col("open_adj") / pl.col("prev_close_adj") - 1,
    ).with_columns(
        universe_equity=(pl.col("type").is_in(list(C.EQUITY_TYPES))
                         & (pl.col("prev_close_raw_today") >= a.min_price)
                         & (pl.col("adv20") >= a.min_adv)
                         & (pl.col("n_hist") >= 20)).fill_null(False),
    )
    d = d.sort("date", "ticker")
    d.write_parquet(C.DAILY_PATH, compression="zstd", statistics=True)

    u = d.filter("universe_equity")
    print(f"saved {C.DAILY_PATH}: {d.height:,} rows; universe_equity has "
          f"{u.height:,} ticker-days (~{u.height / max(cal.height, 1):,.0f} names/day)")
    no_type = d.filter(pl.col("type").is_null())["ticker"].n_unique()
    print(f"tickers with no reference match (type null): {no_type:,}")


if __name__ == "__main__":
    main()
