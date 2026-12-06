"""Forward value paths for every candidate position.

An event = (issue, formation date t). Entry at the OPEN of the issue's next
session. For forward session k = 0..K-1 (k=0 is the entry day) we store the
position value per $1 invested at the entry open, for open/high/low/close:

    V_k = price_k * shares_k / entry_open,   shares_k = prod(share_mult_j, 1<=j<=k)

so reverse splits, forward splits and later rallies are all measured against the
ORIGINAL split-adjusted cost.

Path endings (end_type):
  0 alive     path runs the full K sessions
  1 delisted  issue stops trading (no successor within 30 days); last close is
              stored; a haircut is applied at simulation time (scenario)
  2 break     data_break day (unrecorded reverse split / post-bankruptcy
              relisting): frozen at the previous close, no gain credited
  3 censored  data ends (Dec 2026) before K sessions; marked to market
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .panel import MC

K = 756  # 3 years of sessions ("indefinite" holding is capped here)


def build(min_adv: float = 100_000, max_price: float = 5.0, tag: str = "") -> None:
    p = pl.read_parquet(MC / "panel.parquet").sort("key", "date")
    cal = p.select(pl.col("date").unique().sort()).with_row_index("g")
    p = p.join(cal, on="date").sort("key", "date")
    f = pl.read_parquet(MC / "formation.parquet").filter(
        (pl.col("close") <= max_price) & (pl.col("adv20") >= min_adv))
    p = p.with_row_index("row")
    ev = f.join(p.select("key", "date", "row"), on=["key", "date"]).sort("row")
    keys = p["key"].to_physical() if p["key"].dtype == pl.Categorical else p["key"].cast(pl.Categorical).to_physical()
    keyc = keys.to_numpy()
    o, h, l, c = (p[x].to_numpy().astype(np.float64) for x in ("open", "high", "low", "close"))
    sm = p["share_mult"].to_numpy()
    brk = p["data_break"].fill_null(False).to_numpy()
    last = p["last_day"].fill_null(False).to_numpy()
    g = p["g"].to_numpy().astype(np.int32)
    n = len(p)
    gmax = int(g.max())

    start = ev["row"].to_numpy() + 1  # entry session row
    E = len(start)
    idx = start[:, None] + np.arange(K)[None, :]
    valid = idx < n
    idxc = np.minimum(idx, n - 1)
    valid &= keyc[idxc] == keyc[np.minimum(start, n - 1)][:, None]
    valid &= (start < n)[:, None]
    valid &= keyc[np.minimum(start, n - 1)][:, None] == keyc[start - 1][:, None]
    # stop at first data break (k>=1): the break day itself is invalid
    b = brk[idxc] & valid
    b[:, 0] = False
    first_b = np.where(b.any(1), b.argmax(1), K)
    valid &= np.arange(K)[None, :] < first_b[:, None]

    mult = np.where(valid, sm[idxc], 1.0)
    mult[:, 0] = 1.0
    sh = np.cumprod(mult, axis=1)
    entry = o[start.clip(max=n - 1)]
    out = {}
    for name, arr in (("o", o), ("h", h), ("l", l), ("c", c)):
        v = arr[idxc] * sh / entry[:, None]
        out[name] = np.where(valid, v, np.nan).astype(np.float32)
    nvalid = valid.sum(1)
    end_k = nvalid - 1
    last_g = g[idxc[np.arange(E), end_k.clip(min=0)]]
    is_last = last[idxc[np.arange(E), end_k.clip(min=0)]]
    end_type = np.zeros(E, np.int8)
    end_type[(nvalid < K) & is_last & (last_g < gmax)] = 1
    end_type[(nvalid < K) & (first_b < K)] = 2
    end_type[(nvalid < K) & (last_g == gmax)] = 3
    gidx = np.where(valid, g[idxc], -1).astype(np.int32)

    meta = ev.drop("row").with_columns(
        pl.Series("entry_open", entry), pl.Series("end_k", end_k),
        pl.Series("end_type", end_type), pl.Series("entry_g", g[start.clip(max=n - 1)]),
        pl.Series("ok", (nvalid > 0) & (entry > 0)),
    )
    np.savez(MC / f"paths{tag}.npz", **out, gidx=gidx)
    meta.write_parquet(MC / f"events{tag}.parquet")
    cal.write_parquet(MC / "calendar.parquet")
    print("events", E, meta.group_by("end_type").len().sort("end_type"))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "sub1":
        build(min_adv=50_000, max_price=1.0, tag="_sub1")   # loosened sub-$1 scope
    else:
        build()
