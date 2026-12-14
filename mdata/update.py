"""Incremental data update: append new trading days without re-downloading history.

python -m mdata.update --start 2026-12-07 --end 2026-12-11

Steps (all resumable):
  1. reference: append new ticker rows, new dividends and new earnings 8-Ks; refresh splits (full list)
  2. grouped daily bars for the new weekdays
  3. select tickers for minute bars on the same rule as rest_ingest.select, applied to the new range,
     plus every previously selected ticker that traded in the new range
  4. minute bars for the new range only -> data/raw_rest_upd/<start>_<end>/<ticker>.parquet
  5. build clean per-day bars for the new days, then rebuild daily.parquet and daily_long.parquet
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import multiprocessing as mp
from datetime import date, timedelta

import duckdb
import polars as pl

from . import clean
from . import config as C
from . import fetch_reference as FR
from . import rest_ingest as RI
from .rest import MassiveREST


def reference(start: date) -> None:
    api = MassiveREST()
    since = str(start - timedelta(14))
    t_old = pl.read_parquet(C.REF_DIR / "tickers.parquet")
    t_new = FR.fetch_tickers(api, since)
    add = t_new.join(t_old.select("ticker").unique(), on="ticker", how="anti")
    pl.concat([t_old, add], how="diagonal_relaxed").write_parquet(C.REF_DIR / "tickers.parquet")
    print(f"tickers: +{add.height} new symbols")
    FR.fetch_splits(api).write_parquet(C.REF_DIR / "splits.parquet")
    d_old = pl.read_parquet(C.REF_DIR / "dividends.parquet")
    d_new = FR.fetch_dividends(api, since)
    d = pl.concat([d_old, d_new], how="diagonal_relaxed").unique("id", keep="last")
    d.write_parquet(C.REF_DIR / "dividends.parquet")
    print(f"dividends: {d_old.height} -> {d.height}")
    e_old = pl.read_parquet(C.REF_DIR / "earnings.parquet")
    e_new = FR.fetch_earnings(api, str(start - timedelta(3)))
    e = pl.concat([e_old, e_new], how="diagonal_relaxed").unique(["ticker", "filing_date"])
    e.write_parquet(C.REF_DIR / "earnings.parquet")
    print(f"earnings: {e_old.height} -> {e.height}")


def select(start: date, end: date) -> list[str]:
    g = RI.load_grouped(start, end)
    t = pl.read_parquet(C.REF_DIR / "tickers.parquet")
    types = t.sort("delisted_date", nulls_last=True).group_by("ticker").agg(pl.last("type"))
    s = g.group_by("ticker").agg(
        ((pl.col("c") >= RI.MIN_PRICE) & (pl.col("c") * pl.col("v") >= RI.MIN_DOLLAR_VOL)).sum().alias("liquid_days"),
        (pl.col("c") * pl.col("v")).median().alias("median_dollar_vol")).join(types, on="ticker", how="left")
    new = s.filter((pl.col("liquid_days") > 0) & ~pl.col("type").fill_null("").is_in(list(RI.EXCLUDE_TYPES))
                   & ~pl.col("ticker").is_in(list(C.TEST_TICKERS))
                   & (~pl.col("type").fill_null("").is_in(list(C.ETF_TYPES)) | (pl.col("median_dollar_vol") >= RI.ETF_MIN_MEDIAN_DOLLAR_VOL)))
    prev = pl.read_parquet(RI.SELECT_PATH).select("ticker")
    traded = s.select("ticker")
    keep = sorted(set(new["ticker"]) | set(prev.join(traded, on="ticker")["ticker"]))
    print(f"select: {len(keep):,} tickers ({new.height:,} by the liquidity rule)")
    return keep


def _one(args):
    tk, start, end, out_dir = args
    RI.RAW_REST_DIR = out_dir  # used by RI._path inside the worker
    return RI._minutes_one(tk, start, end)


def minutes(tickers, start, end, out_dir, workers=16):
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [(t, start, end, out_dir) for t in tickers]
    done = 0
    with cf.ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as ex:
        for _ in ex.map(_one, todo, chunksize=20):
            done += 1
            if done % 1000 == 0:
                print(f"  minutes {done}/{len(todo)}", flush=True)


def build(start, end, src_dir):
    con = duckdb.connect()
    con.sql("set memory_limit='4GB'")
    df = con.sql(f"select * exclude (date), date from read_parquet('{src_dir}/*.parquet') "
                 f"where date between '{start}' and '{end}'").pl()
    for (d,), part in sorted(df.partition_by("date", as_dict=True).items()):
        if clean.outputs_exist(d) or part.height == 0:
            continue
        st = clean.process_frame(part.drop("date"), d)
        clean.append_log([st])
        print(f"  {d} rows={st['rows_clean']:,} tickers={st['tickers']:,}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, required=True)
    ap.add_argument("--skip-reference", action="store_true")
    a = ap.parse_args()
    if not a.skip_reference:
        reference(a.start)
    RI.grouped(a.start, a.end)
    tks = select(a.start, a.end)
    out_dir = C.DATA_DIR / "raw_rest_upd" / f"{a.start}_{a.end}"
    minutes(tks, a.start, a.end, out_dir)
    build(a.start, a.end, out_dir)
    print("next: python -m mdata.build_daily && python -m mdata.daily_long")


if __name__ == "__main__":
    main()
