"""Build the dataset from the Massive REST API (no S3 credentials needed).

Equivalent to download + clean, using REST instead of flat files:

  1. grouped   one call per weekday: daily OHLCV for every U.S. stock
               -> data/ref/grouped/YYYY-MM-DD.parquet (unadjusted)
  2. select    tickers whose minute bars are worth pulling: on at least one day,
               close >= $1 and dollar volume >= $500k, excluding warrants/rights/
               units/preferreds/bonds; ETFs/funds only if median dollar volume
               >= $1M (benchmarks and sector proxies). "Ever liquid" (not "usually liquid") keeps
               names that only trade on their event days.
               -> data/ref/minute_tickers.parquet
  3. minutes   full-range unadjusted 1m bars per selected ticker (incl. per-bar VWAP)
               -> data/raw_rest/<ticker>.parquet
  4. build     re-slice by day (one week in memory at a time) and run the same
               cleaning as mdata.clean -> data/clean/{bars_1m,bars_5m,daily_parts}

Every step is resumable. Usage:
  python -m mdata.rest_ingest all --start 2024-10-01 --end 2026-12-04
  python -m mdata.rest_ingest minutes --workers 16
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import multiprocessing as mp
import time
from datetime import date, timedelta
from urllib.parse import quote

import duckdb
import polars as pl

from . import clean
from . import config as C
from .rest import MassiveREST

GROUPED_DIR = C.REF_DIR / "grouped"
RAW_REST_DIR = C.DATA_DIR / "raw_rest"
SELECT_PATH = C.REF_DIR / "minute_tickers.parquet"
EXCLUDE_TYPES = {"WARRANT", "RIGHT", "UNIT", "PFD", "ADRP", "ADRW", "ADRR", "BOND", "SP",
                 "BASKET", "LT", "AGEN", "EQLK"}
MIN_PRICE, MIN_DOLLAR_VOL = 1.0, 5e5
ETF_MIN_MEDIAN_DOLLAR_VOL = 1e6

api = MassiveREST()


def _weekdays(start: date, end: date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(1)


# ---------------------------------------------------------------- 1. grouped
def _grouped_one(d: date) -> int:
    out = GROUPED_DIR / f"{d}.parquet"
    if out.exists():
        return -1
    res = api.get(f"/v2/aggs/grouped/locale/us/market/stocks/{d}", {"adjusted": "false"})
    rows = res.get("results") or []
    df = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame()
    if df.height:
        df = df.select(pl.lit(d).alias("date"), pl.col("T").alias("ticker"),
                       *[pl.col(c).cast(pl.Float64) for c in ("o", "h", "l", "c", "v")],
                       pl.col("vw").cast(pl.Float64) if "vw" in df.columns else pl.lit(None, pl.Float64).alias("vw"),
                       pl.col("n").cast(pl.Int64) if "n" in df.columns else pl.lit(None, pl.Int64).alias("n"))
    else:  # holiday: keep an empty marker so it isn't re-requested
        df = pl.DataFrame(schema={"date": pl.Date, "ticker": pl.Utf8})
    df.write_parquet(out)
    return df.height


def grouped(start: date, end: date, workers: int = 8) -> None:
    GROUPED_DIR.mkdir(parents=True, exist_ok=True)
    days = list(_weekdays(start, end))
    with cf.ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(_grouped_one, days))
    print(f"[grouped] {len(days)} weekdays: {sum(r > 0 for r in res)} fetched, "
          f"{sum(r == -1 for r in res)} already on disk, {sum(r == 0 for r in res)} holidays")


# ----------------------------------------------------------------- 2. select
def load_grouped(start: date, end: date) -> pl.DataFrame:
    files = [GROUPED_DIR / f"{d}.parquet" for d in _weekdays(start, end)]
    return pl.concat([pl.read_parquet(f) for f in files if f.exists()], how="diagonal_relaxed") \
        .filter(pl.col("ticker").is_not_null())


def select(start: date, end: date) -> pl.DataFrame:
    g = load_grouped(start, end)
    t = pl.read_parquet(C.REF_DIR / "tickers.parquet")
    # A symbol's type: the most recent reference row (types rarely change).
    types = t.sort("delisted_date", nulls_last=True).group_by("ticker").agg(pl.last("type"))
    s = (g.group_by("ticker").agg(
            pl.len().alias("days"),
            ((pl.col("c") >= MIN_PRICE) & (pl.col("c") * pl.col("v") >= MIN_DOLLAR_VOL)).sum().alias("liquid_days"),
            (pl.col("c") * pl.col("v")).median().alias("median_dollar_vol"),
            pl.min("date").alias("first"), pl.max("date").alias("last"))
         .join(types, on="ticker", how="left"))
    keep = s.filter((pl.col("liquid_days") > 0)
                    & ~pl.col("type").fill_null("").is_in(list(EXCLUDE_TYPES))
                    & ~pl.col("ticker").is_in(list(C.TEST_TICKERS))
                    # Funds are only benchmarks/sector proxies here: keep the liquid ones.
                    & (~pl.col("type").fill_null("").is_in(list(C.ETF_TYPES))
                       | (pl.col("median_dollar_vol") >= ETF_MIN_MEDIAN_DOLLAR_VOL)))
    keep.sort("ticker").write_parquet(SELECT_PATH)
    print(f"[select] {s.height:,} tickers traded; {keep.height:,} selected for minute bars")
    print(keep.group_by("type").len().sort("len", descending=True).head(12))
    return keep


# ---------------------------------------------------------------- 3. minutes
def _path(ticker: str):
    return RAW_REST_DIR / f"{quote(ticker, safe='')}.parquet"


def _minutes_one(ticker: str, start: date, end: date) -> int:
    out = _path(ticker)
    if out.exists():
        return -1
    rows = list(api.paginate(f"/v2/aggs/ticker/{quote(ticker, safe='')}/range/1/minute/{start}/{end}",
                             {"adjusted": "false", "sort": "asc", "limit": 50000}))
    if rows:
        df = pl.DataFrame(rows, infer_schema_length=None)
        for c in ("vw", "n"):
            if c not in df.columns:
                df = df.with_columns(pl.lit(None).alias(c))
        df = df.select(
            pl.lit(ticker).alias("ticker"),
            (pl.col("t").cast(pl.Int64) * 1_000_000).alias("window_start"),
            pl.col("o").cast(pl.Float64).alias("open"), pl.col("h").cast(pl.Float64).alias("high"),
            pl.col("l").cast(pl.Float64).alias("low"), pl.col("c").cast(pl.Float64).alias("close"),
            pl.col("v").cast(pl.Float64).alias("volume"), pl.col("vw").cast(pl.Float64).alias("vwap"),
            pl.col("n").cast(pl.Int64).alias("transactions"),
        ).with_columns(
            date=pl.from_epoch("window_start", time_unit="ns").dt.replace_time_zone("UTC")
            .dt.convert_time_zone(C.TZ).dt.date())
    else:
        df = pl.DataFrame(schema={"ticker": pl.Utf8, "window_start": pl.Int64, "open": pl.Float64,
                                  "high": pl.Float64, "low": pl.Float64, "close": pl.Float64,
                                  "volume": pl.Float64, "vwap": pl.Float64,
                                  "transactions": pl.Int64, "date": pl.Date})
    tmp = out.with_suffix(".tmp")
    df.write_parquet(tmp, compression="zstd", row_group_size=100_000, statistics=True)
    tmp.replace(out)
    return df.height


def minutes(start: date, end: date, workers: int = 16) -> None:
    RAW_REST_DIR.mkdir(parents=True, exist_ok=True)
    tickers = pl.read_parquet(SELECT_PATH)["ticker"].to_list()
    todo = [t for t in tickers if not _path(t).exists()]
    print(f"[minutes] {len(tickers):,} selected, {len(todo):,} to download")
    t0, bars, done, failed = time.time(), 0, 0, []
    # Processes, not threads: JSON -> DataFrame conversion is CPU-bound under the GIL.
    # spawn, not fork: forking after polars has started its thread pool can deadlock.
    with cf.ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as ex:
        futs = {ex.submit(_minutes_one, t, start, end): t for t in todo}
        for f in cf.as_completed(futs):
            try:
                bars += max(f.result(), 0)
            except Exception as e:  # noqa: BLE001
                failed.append(futs[f])
                print(f"  FAILED {futs[f]}: {e}")
            done += 1
            if done % 100 == 0 or done == len(todo):
                el = time.time() - t0
                print(f"  {done:,}/{len(todo):,} tickers, {bars / 1e6:,.0f}M bars, "
                      f"{bars / el / 1e3:,.0f}k bars/s, {el / 60:.1f} min", flush=True)
    if failed:
        print(f"[minutes] {len(failed)} failed - re-run to retry: {failed[:20]}")


# ------------------------------------------------------------------ 4. build
def build(start: date, end: date, force: bool = False) -> None:
    con = duckdb.connect()
    con.sql("set memory_limit='6GB'")
    src = f"read_parquet('{RAW_REST_DIR}/*.parquet')"
    log = []
    wk = start - timedelta(start.weekday())
    while wk <= end:
        days = [d for d in _weekdays(max(wk, start), min(wk + timedelta(4), end))
                if force or not clean.outputs_exist(d)]
        wk += timedelta(7)
        if not days:
            continue
        df = con.sql(f"select * exclude (date), date from {src} "
                     f"where date between '{days[0]}' and '{days[-1]}'").pl()
        for (d,), part in df.partition_by("date", as_dict=True).items():
            if d not in days or part.height == 0:
                continue
            st = clean.process_frame(part.drop("date"), d)
            log.append(st)
            print(f"  {d} rows={st['rows_clean']:,} tickers={st['tickers']:,} "
                  f"spike={st['rows_spike']} early_close={st['early_close']}", flush=True)
        del df
        clean.append_log(log)
        log = []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["grouped", "select", "minutes", "build", "all"])
    ap.add_argument("--start", type=date.fromisoformat, default=C.DEFAULT_START)
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(1))
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.step in ("grouped", "all"):
        grouped(a.start, a.end)
    if a.step in ("select", "all"):
        select(a.start, a.end)
    if a.step in ("minutes", "all"):
        minutes(a.start, a.end, a.workers)
    if a.step in ("build", "all"):
        build(a.start, a.end, a.force)


if __name__ == "__main__":
    main()
