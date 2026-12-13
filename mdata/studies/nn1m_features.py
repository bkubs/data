"""Build the sampled feature panel for the next-minute classifier (results/nn1m_plan.md).

python -m mdata.studies.nn1m_features            -> data/nn1m/<date>.parquet
All features use bar t and earlier (plus prior-day daily data); labels use bar t+1.
"""
from __future__ import annotations

import multiprocessing as mp
import sys
import zlib
from datetime import date

import numpy as np
import polars as pl

from .. import config as C
from .common import PERIODS

OUT = C.DATA_DIR / "nn1m"
RATE = {"explore": 0.05, "validate": 0.10, "holdout": 0.10}
KS = (1, 2, 3, 5, 10, 15, 30)


def period_of(d: date) -> str | None:
    for k, (lo, hi) in PERIODS.items():
        if lo <= d <= hi:
            return k
    return None


def grid(b: pl.DataFrame) -> pl.DataFrame:
    """Full minute grid from each ticker's first RTH bar to 15:59; prices forward-filled."""
    first = b.group_by("ticker").agg(pl.col("m").min().alias("m0"))
    g = first.with_columns(m=pl.int_ranges("m0", 960)).explode("m").select("ticker", pl.col("m").cast(pl.Int16))
    g = g.join(b, on=["ticker", "m"], how="left").sort("ticker", "m").with_columns(
        has=pl.col("close").is_not_null(), volume=pl.col("volume").fill_null(0), transactions=pl.col("transactions").fill_null(0))
    return g.with_columns(cf=pl.col("close").forward_fill().over("ticker"))


def day(path) -> None:
    dt = date.fromisoformat(path.stem)
    per = period_of(dt)
    if per is None or (OUT / f"{dt}.parquet").exists():
        return
    meta = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "prev_close_raw_today",
                                                                    "near_earnings", "early_close", "adv20", "vol20"]) \
        .sort("ticker", "date").with_columns(adv=pl.col("adv20").shift(1).over("ticker"), v20=pl.col("vol20").shift(1).over("ticker")) \
        .filter(pl.col("date") == dt)
    if meta.height == 0 or meta["early_close"].any():
        return
    uni = meta.filter(pl.col("type") == "CS", pl.col("prev_close_raw_today") >= 20, ~pl.col("near_earnings").fill_null(False))
    b = pl.read_parquet(path, columns=["ticker", "minute_of_day", "session", "open", "high", "low", "close", "volume", "vwap", "transactions"]) \
        .filter(pl.col("session") == "rth").drop("session").rename({"minute_of_day": "m"}).with_columns(pl.col("m").cast(pl.Int16))
    # market
    mk = grid(b.filter(pl.col("ticker").is_in(["SPY", "QQQ"])))
    mk = mk.with_columns([(pl.col("cf") / pl.col("cf").shift(k).over("ticker")).log().alias(f"r{k}") for k in (1, 5)]) \
        .pivot(on="ticker", index="m", values=["r1", "r5"])
    mk = mk.rename({c: "mkt_" + c for c in mk.columns if c != "m"})
    g = grid(b.join(uni.select("ticker"), on="ticker"))
    t, cf = "ticker", pl.col("cf")
    g = g.with_columns(lr1=(cf / cf.shift(1).over(t)).log().fill_null(0.0),
                       cum_pv=(pl.col("vwap").fill_null(0) * pl.col("volume")).cum_sum().over(t),
                       cum_v=pl.col("volume").cum_sum().over(t),
                       dhi=pl.col("high").cum_max().over(t), dlo=pl.col("low").cum_min().over(t),
                       dopen=pl.col("open").first().over(t),
                       last_bar=pl.when(pl.col("has")).then(pl.col("m")).forward_fill().over(t))
    g = g.with_columns(sd30=pl.col("lr1").rolling_std(30, min_samples=10).over(t),
                       vrel=pl.col("volume") / pl.col("volume").rolling_mean(30, min_samples=5).over(t),
                       trel=pl.col("transactions") / pl.col("transactions").rolling_mean(30, min_samples=5).over(t),
                       stale=(pl.col("m") - pl.col("last_bar").shift(1).over(t)).cast(pl.Float32),
                       # labels (bar t+1 must exist)
                       n_has=pl.col("has").shift(-1).over(t), n_c=pl.col("close").shift(-1).over(t), n_o=pl.col("open").shift(-1).over(t))
    sd = pl.max_horizontal(pl.col("sd30"), pl.lit(1e-5))
    rets = [(cf / cf.shift(k).over(t)).log().alias(f"r{k}") for k in KS]
    g = g.with_columns(rets + [(cf / pl.col("dopen")).log().alias("r_open")])
    g = g.with_columns([(pl.col(f"r{k}") / sd).alias(f"z{k}") for k in KS] + [(pl.col("r_open") / sd).alias("z_open")])
    rng = pl.col("high") - pl.col("low")
    svwap = pl.col("cum_pv") / pl.col("cum_v")
    g = g.filter(pl.col("has"), pl.col("m").is_between(575, 958), pl.col("n_has").fill_null(False))
    # cross-section at minute t over bars that printed at t
    g = g.with_columns(xs_mean=pl.col("lr1").mean().over("m"), xs_disp=pl.col("lr1").std().over("m"))
    g = g.join(mk, on="m", how="left").join(uni.select("ticker", "prev_close_raw_today", "adv", "v20"), on="ticker")
    g = g.with_columns(
        clv=pl.when(rng > 0).then((pl.col("close") - pl.col("low")) / rng).otherwise(0.5),
        body=pl.when(rng > 0).then((pl.col("close") - pl.col("open")) / rng).otherwise(0.0),
        rng_rel=rng / pl.col("close"), c_bvwap=(pl.col("close") / pl.col("vwap")).log(),
        d_svwap=(pl.col("close") / svwap).log(), d_hi=(pl.col("close") / pl.col("dhi")).log(), d_lo=(pl.col("close") / pl.col("dlo")).log(),
        gap=(pl.col("dopen") / pl.col("prev_close_raw_today")).log(), r1_rel=pl.col("lr1") - pl.col("xs_mean"),
        ldv=(pl.col("close") * pl.col("volume")).log1p(), lprice=pl.col("close").log(), ladv=pl.col("adv").log1p(),
        tod=pl.col("m").cast(pl.Float32), dow=pl.lit(dt.weekday(), pl.Float32),
        y_cc=pl.when(pl.col("n_c") > pl.col("close")).then(1).when(pl.col("n_c") < pl.col("close")).then(0),
        y_oc=pl.when(pl.col("n_c") > pl.col("n_o")).then(1).when(pl.col("n_c") < pl.col("n_o")).then(0),
        ret_cc=(pl.col("n_c") / pl.col("close")).log(), ret_oc=(pl.col("n_c") / pl.col("n_o")).log(),
        ret_gap=(pl.col("n_o") / pl.col("close")).log())
    seed = zlib.crc32(str(dt).encode())
    g = g.filter(pl.Series(np.random.default_rng(seed).random(g.height) < RATE[per]))
    feats = [f"r{k}" for k in KS] + [f"z{k}" for k in KS] + ["r_open", "z_open", "sd30", "vrel", "trel", "stale", "clv", "body",
             "rng_rel", "c_bvwap", "d_svwap", "d_hi", "d_lo", "gap", "r1_rel", "xs_mean", "xs_disp", "ldv", "lprice", "ladv", "v20",
             "tod", "dow"] + [c for c in g.columns if c.startswith("mkt_")]
    out = g.select(pl.lit(dt).alias("date"), "ticker", pl.col("m"), *[pl.col(c).cast(pl.Float32) for c in feats],
                   pl.col("y_cc").cast(pl.Int8), pl.col("y_oc").cast(pl.Int8),
                   *[pl.col(c).cast(pl.Float32) for c in ("ret_cc", "ret_oc", "ret_gap", "adv")])
    out = out.with_columns([pl.when(pl.col(c).is_infinite()).then(None).otherwise(pl.col(c)).alias(c) for c in feats])
    out.write_parquet(OUT / f"{dt}.parquet", compression="zstd")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files = sorted((C.CLEAN_DIR / "bars_1m").glob("*.parquet"))
    if len(sys.argv) > 1:
        files = [f for f in files if f.stem in sys.argv[1:]]
    with mp.get_context("spawn").Pool(4) as p:
        for i, _ in enumerate(p.imap_unordered(day, files)):
            if i % 50 == 0:
                print(i, flush=True)


if __name__ == "__main__":
    main()
