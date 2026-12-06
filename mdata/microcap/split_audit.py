"""Second pass for reverse splits missing from the split feed.

panel.py flags unexplained up-gaps only at >= 20x, or >= 4.5x near an integer ratio, so
1:2 to 1:4 reverse splits that the feed misses (often at reverse mergers / ticker changes)
look like real 2-4x gains. Here a one-day split-adjusted move of >= 1.8x (open or close vs
the prior close) is treated as an unrecorded reverse split when, on that day:
  * the ticker changed (typical of a reverse merger), or
  * the issuer's SEC cover-page share count (dei:EntityCommonStockSharesOutstanding, as of
    dates within 200 days either side) fell by >= 1.8x.
Such days are returned as extra data breaks (same treatment as panel.py: the position is
frozen at the prior close and no gain or loss is credited).
"""
from __future__ import annotations

from datetime import timedelta

import polars as pl

from .panel import MC


def extra_breaks() -> pl.DataFrame:
    p = pl.read_parquet(MC / "panel.parquet", columns=["key", "cik", "ticker", "prev_ticker", "date", "open", "close",
                                                       "prev_close", "share_mult", "data_break"])
    j = p.with_columns(pl.max_horizontal(pl.col("close"), pl.col("open")).mul(pl.col("share_mult"))
                       .truediv(pl.col("prev_close")).alias("r")) \
        .filter((pl.col("r") >= 1.8) & ~pl.col("data_break").fill_null(False))
    j = j.with_columns((pl.col("prev_ticker").is_not_null() & (pl.col("ticker") != pl.col("prev_ticker"))).alias("tchg"))
    sh = pl.read_parquet(MC / "edgar_facts.parquet").filter(pl.col("concept") == "EntityCommonStockSharesOutstanding") \
        .drop_nulls(["end"]).group_by("cik", "end").agg(pl.col("val").max()).sort("end")
    j = j.sort("date")
    before = j.join_asof(sh.rename({"end": "e0", "val": "sh0"}), left_on="date", right_on="e0", by="cik",
                         strategy="backward", allow_exact_matches=False, tolerance=timedelta(days=200))
    after = before.join_asof(sh.rename({"end": "e1", "val": "sh1"}), left_on="date", right_on="e1", by="cik",
                             strategy="forward", tolerance=timedelta(days=200))
    after = after.with_columns((pl.col("sh0") / pl.col("sh1") >= 1.8).fill_null(False).alias("shdrop"))
    return after.filter(pl.col("tchg") | pl.col("shdrop")).select("key", "date", "ticker", "prev_ticker", "r", "tchg", "shdrop")


if __name__ == "__main__":
    b = extra_breaks()
    print(b.height, b.select(pl.col("tchg").sum(), pl.col("shdrop").sum()))
    print(b.sort("r", descending=True).head(15))


def apply_to_paths(d):
    """Truncate event paths (sim.Data) at the first extra break: value frozen at the prior
    close, end_type = 2 (break), exactly like panel.py's own data breaks."""
    import numpy as np
    b = extra_breaks()
    cal = pl.read_parquet(MC / "calendar.parquet")
    b = b.join(cal, on="date")
    bk = {}
    for k, g in zip(b["key"].to_list(), b["g"].to_list()):
        bk.setdefault(k, []).append(g)
    keys = d.meta["key"].to_list()
    end_k = d.meta["end_k"].to_numpy().copy()
    end_type = d.meta["end_type"].to_numpy().copy()
    n = 0
    for i, k in enumerate(keys):
        if k not in bk:
            continue
        gi = d.gidx[i]
        hit = np.isin(gi, bk[k]) & (np.arange(len(gi)) > 0)
        if not hit.any():
            continue
        j = int(hit.argmax())
        if j - 1 > end_k[i]:
            continue
        for arr in (d.o, d.h, d.l, d.c):
            arr[i, j:] = np.nan
        d.gidx[i, j:] = -1
        end_k[i] = j - 1
        end_type[i] = 2
        n += 1
    d.meta = d.meta.with_columns(pl.Series("end_k", end_k), pl.Series("end_type", end_type))
    return d, n
