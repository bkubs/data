"""Clean one raw minute-aggregate day file -> 1m bars, 5m bars, daily summary.

Input : data/raw/us_stocks_sip/minute_aggs_v1/YYYY/MM/YYYY-MM-DD.csv.gz (flat files)
        or a DataFrame from mdata.rest_ingest (REST source; adds per-bar `vwap`)
Output: data/clean/bars_1m/YYYY-MM-DD.parquet
        data/clean/bars_5m/YYYY-MM-DD.parquet
        data/clean/daily_parts/YYYY-MM-DD.parquet

Prices are left UNADJUSTED here (flat files are unadjusted); split factors are
applied in build_daily, and helpers in mdata.io join them when needed.

Cleaning rules (rows are dropped only when unusable; suspicious rows are flagged):
  drop  test symbols, null/non-positive prices, non-positive volume,
        duplicate (ticker, window_start) rows (last one kept)
  fix   high/low widened to contain open/close  -> ohlc_fixed = True
  flag  spike = isolated wick: high (low) more than K above (below) BOTH the
        median close of the previous 5 bars and of the next 5 bars, i.e. a
        print that the tape immediately rejects. Real breakouts persist and
        are not flagged. K = 10% (20% under $5).
        5m/daily high & low ignore the wicks of spike bars (use max/min(open, close)).
Session (ET clock): overnight [20:00, 04:00), pre [04:00, 09:30),
                    rth [09:30, 16:00 | 13:00 on early-close days), post [..., 20:00)
Early-close days are detected from the data: <20% of 09:30-16:00 volume after 13:00.

Usage: python -m mdata.clean [--start ..] [--end ..] [--workers N] [--force]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import multiprocessing as mp
from datetime import date
from pathlib import Path

import polars as pl

from . import config as C

RAW_SCHEMA = {"ticker": pl.Utf8, "volume": pl.Float64, "open": pl.Float64,
              "close": pl.Float64, "high": pl.Float64, "low": pl.Float64,
              "window_start": pl.Int64, "transactions": pl.Int64}
SESSIONS = pl.Enum(["overnight", "pre", "rth", "post"])
SPIKE_WIN = 5


def raw_files(start: date, end: date | None) -> list[tuple[date, Path]]:
    root = C.RAW_DIR / C.MINUTE_PREFIX
    out = []
    for p in root.glob("*/*/*.csv.gz"):
        d = date.fromisoformat(p.name[:10])
        if d >= start and (end is None or d <= end):
            out.append((d, p))
    return sorted(out)


def detect_early_close(df: pl.DataFrame) -> bool:
    """True on half-day sessions. On normal days ~40-55% of 09:30-16:00 volume trades
    after 13:00; after a 13:00 close only extended-hours trades remain (~5-10%)."""
    w = df.filter(pl.col("mod").is_between(C.RTH_START, C.RTH_END - 1))
    tot = w["volume"].sum()
    late = w.filter(pl.col("mod") >= C.EARLY_CLOSE_END)["volume"].sum()
    return bool(tot and late / tot < 0.20)


def clean_minute(raw: pl.DataFrame, d: date) -> tuple[pl.DataFrame, dict]:
    stats = {"date": d, "rows_raw": raw.height}
    df = raw.filter(
        ~pl.col("ticker").is_in(list(C.TEST_TICKERS))
        & pl.all_horizontal([pl.col(c) > 0 for c in ("open", "high", "low", "close")])
        & (pl.col("volume") > 0)
    )
    stats["rows_bad"] = raw.height - df.height
    n = df.height
    df = df.unique(subset=["ticker", "window_start"], keep="last")
    stats["rows_dup"] = n - df.height

    et = pl.from_epoch("window_start", time_unit="ns").dt.replace_time_zone("UTC") \
        .dt.convert_time_zone(C.TZ)
    df = df.with_columns(ts=et).with_columns(
        mod=(pl.col("ts").dt.hour().cast(pl.Int16) * 60 + pl.col("ts").dt.minute().cast(pl.Int16)),
    ).sort("ticker", "ts")

    # OHLC consistency
    hi = pl.max_horizontal("open", "high", "low", "close")
    lo = pl.min_horizontal("open", "high", "low", "close")
    df = df.with_columns(ohlc_fixed=(pl.col("high") != hi) | (pl.col("low") != lo)) \
           .with_columns(high=hi, low=lo)

    early = detect_early_close(df)
    rth_end = C.EARLY_CLOSE_END if early else C.RTH_END
    stats["early_close"] = early
    m = pl.col("mod")
    df = df.with_columns(session=pl.when((m < C.PRE_START) | (m >= C.POST_END)).then(pl.lit("overnight"))
                         .when(m < C.RTH_START).then(pl.lit("pre"))
                         .when(m < rth_end).then(pl.lit("rth"))
                         .otherwise(pl.lit("post")).cast(SESSIONS))

    # Spike flag: compare each bar's wicks to medians of neighbours on both sides.
    prev_med = pl.col("close").shift(1).rolling_median(SPIKE_WIN, min_samples=3).over("ticker")
    next_med = pl.col("close").reverse().shift(1).rolling_median(SPIKE_WIN, min_samples=3) \
        .reverse().over("ticker")
    k = pl.when(pl.col("close") < 5).then(0.20).otherwise(0.10)
    df = df.with_columns(_pm=prev_med, _nm=next_med).with_columns(
        spike=((pl.col("high") > pl.max_horizontal("_pm", "_nm") * (1 + k))
               | (pl.col("low") < pl.min_horizontal("_pm", "_nm") * (1 - k))).fill_null(False)
    ).drop("_pm", "_nm")
    stats["rows_spike"] = int(df["spike"].sum())
    stats["rows_ohlc_fixed"] = int(df["ohlc_fixed"].sum())

    if "vwap" not in df.columns:
        df = df.with_columns(vwap=pl.lit(None, pl.Float64))
    out = df.select(
        pl.lit(d).alias("date"), "ticker", "ts", pl.col("mod").alias("minute_of_day"), "session",
        "open", "high", "low", "close", "volume", "vwap",
        pl.col("transactions").cast(pl.Int32), "spike", "ohlc_fixed",
    )
    stats["rows_clean"] = out.height
    stats["tickers"] = out["ticker"].n_unique()
    return out, stats


def _clean_hl() -> list[pl.Expr]:
    """High/low with spike-bar wicks removed."""
    return [
        pl.when(pl.col("spike")).then(pl.max_horizontal("open", "close")).otherwise("high").alias("hi_c"),
        pl.when(pl.col("spike")).then(pl.min_horizontal("open", "close")).otherwise("low").alias("lo_c"),
    ]


def make_5m(b1: pl.DataFrame) -> pl.DataFrame:
    # 5-minute buckets aligned to the ET clock (09:30, 09:35, ...). truncate on the
    # tz-aware ts keeps alignment since ET offsets are whole hours.
    return (b1.with_columns(*_clean_hl(), bucket=pl.col("ts").dt.truncate("5m"))
            .group_by("ticker", "bucket", maintain_order=True)
            .agg(pl.first("date"), pl.first("session"),
                 pl.first("open"), pl.max("hi_c").alias("high"), pl.min("lo_c").alias("low"),
                 pl.last("close"), pl.sum("volume"),
                 ((pl.col("vwap") * pl.col("volume")).sum() / pl.col("volume").sum()).alias("vwap"),
                 pl.sum("transactions"),
                 pl.len().cast(pl.Int8).alias("n_1m"), pl.sum("spike").cast(pl.Int8).alias("n_spike"))
            .with_columns(minute_of_day=(pl.col("bucket").dt.hour().cast(pl.Int16) * 60
                                         + pl.col("bucket").dt.minute().cast(pl.Int16)))
            .rename({"bucket": "ts"})
            .with_columns(pl.col("vwap").fill_nan(None))
            .select("date", "ticker", "ts", "minute_of_day", "session", "open", "high", "low",
                    "close", "volume", "vwap", "transactions", "n_1m", "n_spike")
            .sort("ticker", "ts"))


def make_daily_part(b1: pl.DataFrame, early_close: bool) -> pl.DataFrame:
    # Dollar volume: per-bar VWAP when available (REST), else typical price.
    px = pl.coalesce("vwap", (pl.col("high") + pl.col("low") + pl.col("close")) / 3)
    b = b1.with_columns(*_clean_hl(), dv=px * pl.col("volume"))
    s = pl.col("session")
    rth, pre, post, ovn = s == "rth", s == "pre", s == "post", s == "overnight"
    agg = b.group_by("ticker").agg(
        # Regular session. open/close = first/last RTH minute bar (proxy for the
        # official auction prices; open_minute shows when the first trade printed).
        pl.col("open").filter(rth).first().alias("open"),
        pl.col("hi_c").filter(rth).max().alias("high"),
        pl.col("lo_c").filter(rth).min().alias("low"),
        pl.col("close").filter(rth).last().alias("close"),
        pl.col("volume").filter(rth).sum().alias("volume"),
        pl.col("dv").filter(rth).sum().alias("dollar_volume"),
        pl.col("transactions").filter(rth).sum().alias("transactions"),
        rth.sum().cast(pl.Int16).alias("n_bars"),
        pl.col("minute_of_day").filter(rth).min().alias("open_minute"),
        # Pre-market (04:00-09:30)
        pl.col("volume").filter(pre).sum().alias("pre_volume"),
        pl.col("dv").filter(pre).sum().alias("pre_dollar_volume"),
        pl.col("hi_c").filter(pre).max().alias("pre_high"),
        pl.col("lo_c").filter(pre).min().alias("pre_low"),
        pl.col("close").filter(pre).last().alias("pre_last"),
        pre.sum().cast(pl.Int16).alias("pre_bars"),
        # Post-market and overnight
        pl.col("volume").filter(post).sum().alias("post_volume"),
        pl.col("close").filter(post).last().alias("post_last"),
        pl.col("volume").filter(ovn).sum().alias("overnight_volume"),
        pl.col("spike").sum().cast(pl.Int16).alias("n_spike"),
    )
    agg = agg.with_columns(vwap=pl.col("dollar_volume") / pl.col("volume"))
    return agg.with_columns(pl.lit(b1["date"][0]).alias("date"),
                            pl.lit(early_close).alias("early_close")).sort("ticker")


def outputs_exist(d: date) -> bool:
    return all((p / f"{d}.parquet").exists()
               for p in (C.BARS_1M_DIR, C.BARS_5M_DIR, C.DAILY_PARTS_DIR))


def process_day(d: date, path: Path, force: bool = False) -> dict:
    if not force and outputs_exist(d):
        return {"date": d, "skipped": True}
    return process_frame(pl.read_csv(path, schema_overrides=RAW_SCHEMA), d)


def process_frame(raw: pl.DataFrame, d: date) -> dict:
    """Clean one day's raw minute bars (all tickers) and write the three outputs."""
    out1 = C.BARS_1M_DIR / f"{d}.parquet"
    out5 = C.BARS_5M_DIR / f"{d}.parquet"
    outd = C.DAILY_PARTS_DIR / f"{d}.parquet"
    b1, stats = clean_minute(raw, d)
    for p in (out1, out5, outd):
        p.parent.mkdir(parents=True, exist_ok=True)
    kw = dict(compression="zstd", compression_level=6, statistics=True, row_group_size=250_000)
    b1.write_parquet(out1, **kw)
    make_5m(b1).write_parquet(out5, **kw)
    make_daily_part(b1, stats["early_close"]).write_parquet(outd, **kw)
    return stats


def append_log(log: list[dict]) -> None:
    if not log:
        return
    p = C.CLEAN_DIR / "clean_log.parquet"
    new = pl.DataFrame(log)
    if p.exists():
        old = pl.read_parquet(p).filter(~pl.col("date").is_in(new["date"].implode()))
        new = pl.concat([old, new], how="diagonal_relaxed")
    new.sort("date").write_parquet(p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=C.DEFAULT_START)
    ap.add_argument("--end", type=date.fromisoformat, default=C.DEFAULT_END)
    ap.add_argument("--workers", type=int, default=2,
                    help="parallel days; each needs ~2-3 GB RAM")
    ap.add_argument("--force", action="store_true", help="re-clean days already done")
    a = ap.parse_args()

    files = raw_files(a.start, a.end)
    print(f"{len(files)} raw day files to process")
    log = []
    with cf.ProcessPoolExecutor(a.workers, mp_context=mp.get_context("spawn")) as ex:
        futs = {ex.submit(process_day, d, p, a.force): d for d, p in files}
        for i, f in enumerate(cf.as_completed(futs), 1):
            try:
                st = f.result()
            except Exception as e:  # noqa: BLE001
                print(f"  FAILED {futs[f]}: {e}")
                continue
            if not st.get("skipped"):
                log.append(st)
                print(f"  [{i}/{len(files)}] {st['date']} rows={st['rows_clean']:,} "
                      f"tickers={st['tickers']:,} bad={st['rows_bad']} dup={st['rows_dup']} "
                      f"spike={st['rows_spike']} early_close={st['early_close']}")
    append_log(log)


if __name__ == "__main__":
    main()
