"""Point-in-time features on every issue-day, and month-end formation dates.

All features at date t use data through the close of t only; positions formed
at t are entered at the OPEN of the next session (t+1). Nothing from t+1 or
later leaks into the selection.
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .panel import MC


def features() -> pl.DataFrame:
    p = pl.read_parquet(MC / "panel.parquet").sort("key", "date")
    adj_ret = (pl.col("close") * pl.col("share_mult") / pl.col("prev_close")).log()
    p = p.with_columns(
        adj_ret.alias("lr"),
        (pl.col("high") * pl.col("share_mult") / pl.col("prev_close")).alias("hi_mult"),
        (pl.col("close") * pl.col("volume")).alias("dv"),
        pl.int_range(pl.len()).over("key").alias("n_hist"),
        (pl.col("share_mult") < 1).cast(pl.Int8).alias("rs"),
    )
    # Abdi-Ranaldo (2017) close-high-low effective spread estimator, 20 sessions
    eta = (pl.col("high").log() + pl.col("low").log()) / 2
    p = p.with_columns(
        ((pl.col("close").log() - eta)
         * (pl.col("close").log() - (eta.shift(-1) + pl.col("share_mult").shift(-1).log()).over("key"))
         ).shift(1).over("key").alias("_ar"),
    )
    p = p.with_columns(
        pl.col("dv").rolling_median(20).over("key").alias("adv20"),
        (pl.col("lr").rolling_std(21).over("key") * np.sqrt(252)).alias("vol30"),
        (pl.col("hi_mult").rolling_max(252, min_samples=60).over("key")).alias("max_spike_12m"),
        pl.col("rs").rolling_sum(252, min_samples=1).over("key").alias("rs_12m"),
        # trailing 6-month return, split adjusted
        pl.col("lr").rolling_sum(126, min_samples=60).over("key").exp().sub(1).alias("ret_6m"),
        (4 * pl.col("_ar").rolling_mean(20, min_samples=10).over("key")).clip(lower_bound=0).sqrt().alias("spread_ar"),
        pl.col("data_break").cast(pl.Int8).rolling_sum(252, min_samples=1).over("key").alias("brk_12m"),
    )
    return p


def formation_dates(p: pl.DataFrame) -> list:
    d = p.select(pl.col("date").unique().sort())["date"]
    m = pl.DataFrame({"date": d}).with_columns(pl.col("date").dt.strftime("%Y-%m").alias("ym"))
    last = m.group_by("ym").agg(pl.col("date").max()).sort("ym")["date"].to_list()
    return last[:-1]  # final month has no forward data


def build() -> None:
    p = features()
    fds = formation_dates(p)
    f = p.filter(pl.col("date").is_in(fds) & ~pl.col("last_day")).filter(
        (pl.col("n_hist") >= 60) & (pl.col("close") <= 10) & (pl.col("close") >= 0.05)
        & (pl.col("adv20") >= 50_000)
    ).select("key", "ticker", "primary_exchange", "name", "date", "close", "adv20",
             "vol30", "spread_ar", "max_spike_12m", "rs_12m", "ret_6m", "brk_12m", "n_hist")
    f.write_parquet(MC / "formation.parquet")
    print(f.height, f.group_by(pl.col("date").dt.year()).len().sort("date"))


if __name__ == "__main__":
    build()
