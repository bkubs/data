"""Sanity report on the cleaned data. Read the output before doing research.

Checks:
  1. Calendar: weekdays missing from the data (holidays expected), early-close days.
  2. Cleaning log: dropped / duplicate / spike rows per day, outlier days.
  3. Coverage: tickers per day and universe size over time (look for drops).
  4. Possible missed splits: universe names with |close-to-open gap| > 45%
     and a raw price ratio near a common split ratio.
  5. Optional --rest-check DATE: compare our RTH close/volume with Massive's
     grouped daily bars (unadjusted) for that date.

Usage: python -m mdata.validate [--rest-check 2025-06-02]
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta

import polars as pl

from . import config as C

pl.Config.set_tbl_rows(40)
pl.Config.set_tbl_cols(12)
COMMON_RATIOS = [2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50, 100]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rest-check", type=date.fromisoformat, default=None)
    a = ap.parse_args()

    cal = pl.read_parquet(C.CALENDAR_PATH)
    d = pl.read_parquet(C.DAILY_PATH)
    dates = set(cal["date"].to_list())
    lo, hi = min(dates), max(dates)
    wk = [lo + timedelta(i) for i in range((hi - lo).days + 1)]
    missing = [x for x in wk if x.weekday() < 5 and x not in dates]
    print(f"== 1. Calendar {lo} .. {hi}: {len(dates)} trading days")
    print(f"   weekdays with no data ({len(missing)}; should be exchange holidays only): "
          f"{', '.join(map(str, missing))}")
    print(f"   early-close days: {', '.join(map(str, cal.filter('early_close')['date'].to_list())) or 'none'}")

    lp = C.CLEAN_DIR / "clean_log.parquet"
    if lp.exists():
        log = pl.read_parquet(lp)
        print("\n== 2. Cleaning log (totals)")
        print(log.select(pl.sum("rows_raw", "rows_bad", "rows_dup", "rows_spike",
                                "rows_ohlc_fixed", "rows_clean")))
        med = log["rows_clean"].median()
        odd = log.filter((pl.col("rows_clean") < 0.6 * med) | (pl.col("rows_clean") > 1.6 * med))
        if odd.height:
            print("   days with unusual row counts (check these files):")
            print(odd.select("date", "rows_clean", "tickers", "early_close"))

    print("\n== 3. Coverage per month (avg per day)")
    print(d.group_by(pl.col("date").dt.truncate("1mo").alias("month")).agg(
        (pl.len() / pl.col("date").n_unique()).round(0).alias("tickers"),
        (pl.col("universe_equity").sum() / pl.col("date").n_unique()).round(0).alias("universe"),
        (pl.col("type").is_null().sum() / pl.len()).round(4).alias("share_no_ref"),
    ).sort("month"))

    print("\n== 4. Possible missed splits (|gap| > 45% near a split ratio, no split on file)")
    raw_ratio = pl.col("prev_close_raw_today") / pl.col("open")
    big = d.filter(pl.col("gap").abs() > 0.45, pl.col("adv20") > 1e6).with_columns(
        r=pl.max_horizontal(raw_ratio, 1 / raw_ratio))
    big = big.with_columns(near_ratio=pl.any_horizontal(
        [(pl.col("r") / k - 1).abs() < 0.08 for k in COMMON_RATIOS]))
    sus = big.filter("near_ratio").select("date", "ticker", "type", "prev_close_adj", "open_adj",
                                          "gap", "r")
    print(f"   {big.height} big gaps, {sus.height} look like unadjusted splits")
    if sus.height:
        print(sus.sort("date").head(40))

    if a.rest_check:
        from .rest import MassiveREST
        res = MassiveREST().get(f"/v2/aggs/grouped/locale/us/market/stocks/{a.rest_check}",
                                {"adjusted": "false"})
        g = pl.DataFrame(res.get("results") or []).select(
            pl.col("T").alias("ticker"), pl.col("c").alias("api_close"), pl.col("v").alias("api_volume"))
        m = d.filter(pl.col("date") == a.rest_check).join(g, on="ticker", how="inner")
        m = m.with_columns(close_diff=(pl.col("close") / pl.col("api_close") - 1).abs(),
                           vol_ratio=pl.col("volume") / pl.col("api_volume"))
        print(f"\n== 5. REST check {a.rest_check}: {m.height} tickers matched "
              f"(ours {d.filter(pl.col('date') == a.rest_check).height}, api {g.height})")
        print(m.select(pl.col("close_diff").median().alias("median |close diff|"),
                       (pl.col("close_diff") > 0.01).mean().alias("share > 1%"),
                       pl.col("vol_ratio").median().alias("median vol ratio (rth/all)")))
        print("   (vol ratio < 1 is expected: ours is RTH only, the API's includes extended hours)")


if __name__ == "__main__":
    main()
