"""Capital-constrained monthly portfolio simulation on top of sim.simulate.

Each month-end formation date: exits since the last date have returned cash;
free slots (max_pos - open) are filled with a RANDOM draw from that month's
qualifying candidates not already held (the strategy has no stock-picking
signal, so selection is random; repeated over seeds). Idle cash earns BIL.
Marks are month-end closes (intramonth drawdowns are therefore understated).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .panel import MC
from .sim import Data, Rule, cost_per_side, simulate


def _cost(spread, px, size, scale=1.0):
    """Per-side cost for one ticket of `size` dollars (same model as sim.cost_per_side)."""
    sp = 0.03 if np.isnan(spread) else spread
    comm = min(max(size / px * 0.0035, 0.35), 0.01 * size) / size
    return scale * (max(sp / 2, 0.005) + comm + 0.005)


def run(d: Data, r: Rule, capital=13_000.0, max_pos=100, weighting="dollar",
        cost_scale=1.0, seed=0, start=None, end=None, reinvest=True, sims=None):
    """weighting: "dollar" = equity/max_pos per name; "share" = 100 shares per name;
    "scope" = equity / (names in scope that month), i.e. buy everything equally.
    Costs use each ticket's actual dollar size (IBKR minimum commission bites on
    small tickets)."""
    rng = np.random.default_rng(seed)
    gross, exit_k, _ = sims if sims is not None else simulate(d, r)
    spread = d.meta["spread_ar"].to_numpy()
    E = len(gross)
    cps = np.zeros(E)
    exit_g = d.gidx[np.arange(E), exit_k]
    gpath = np.where(d.gidx < 0, np.iinfo(np.int32).max, d.gidx)
    meta = d.meta
    dates = meta["date"].to_numpy()
    fdates = np.unique(dates)
    cal = pl.read_parquet(MC / "calendar.parquet")
    g_of = dict(zip(cal["date"].to_list(), cal["g"].to_list()))
    bil = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "BIL")
    bil_tr = dict(zip(bil["date"].to_list(), bil["tr"].to_list()))
    keys = meta["key"].to_numpy()
    price = meta["entry_open"].to_numpy()
    if start is not None:
        fdates = fdates[fdates >= np.datetime64(start)]
    if end is not None:
        fdates = fdates[fdates <= np.datetime64(end)]
    cash = capital
    open_pos: dict[int, float] = {}   # event -> dollars invested (after entry cost)
    curve, n_open, util = [], [], []
    prev_bil = None
    for fd in fdates:
        fdd = fd.astype("datetime64[D]").item()
        gm = g_of[fdd]
        b = bil_tr.get(fdd)
        if prev_bil is not None and b is not None:
            cash *= b / prev_bil
        prev_bil = b if b is not None else prev_bil
        # realize exits up to this date
        for e in [e for e in open_pos if exit_g[e] <= gm]:
            cash += open_pos.pop(e) * gross[e] * (1 - cps[e])
        # mark
        mv = 0.0
        for e, inv in open_pos.items():
            k = np.searchsorted(gpath[e], gm, side="right") - 1
            v = d.c[e, k] if k >= 0 else 1.0
            mv += inv * (1.0 if np.isnan(v) else v)
        equity = cash + mv
        curve.append((fdd, equity)); n_open.append(len(open_pos)); util.append(mv / equity if equity > 0 else 0)
        if not reinvest and fd != fdates[0]:
            continue
        slots = max_pos - len(open_pos)
        if slots <= 0:
            continue
        held = {keys[e] for e in open_pos}
        cand = np.nonzero(dates == fd)[0]
        cand = np.array([e for e in cand if keys[e] not in held])
        if len(cand) == 0:
            continue
        n_scope = int((dates == fd).sum())
        pick = rng.permutation(cand)[:slots]
        for e in pick:
            if weighting == "dollar":
                size = equity / max_pos
            elif weighting == "scope":
                size = equity / max(n_scope, 1)
            else:
                size = 100 * price[e]
            size = min(size, cash)
            if size < 1:
                break
            cps[e] = _cost(spread[e], price[e], size, cost_scale)
            cash -= size
            open_pos[e] = size / (1 + cps[e])  # entry cost paid out of the ticket
    eq = pl.DataFrame({"date": [c[0] for c in curve], "equity": [c[1] for c in curve],
                       "n_open": n_open, "invested_frac": util})
    return eq


def stats(eq: pl.DataFrame) -> dict:
    v = eq["equity"].to_numpy()
    rets = v[1:] / v[:-1] - 1
    yrs = (eq["date"][-1] - eq["date"][0]).days / 365.25
    cagr = (v[-1] / v[0]) ** (1 / yrs) - 1 if v[-1] > 0 else -1
    peak = np.maximum.accumulate(v)
    mdd = float((v / peak - 1).min())
    sd = rets.std(ddof=1) * np.sqrt(12)
    dn = rets[rets < 0].std(ddof=1) * np.sqrt(12) if (rets < 0).sum() > 1 else np.nan
    mu = rets.mean() * 12
    return {"CAGR %": round(100 * cagr, 1), "final x": round(v[-1] / v[0], 2),
            "MaxDD %": round(100 * mdd, 1), "vol %": round(100 * sd, 1),
            "Sharpe": round(mu / sd, 2) if sd > 0 else np.nan,
            "Sortino": round(mu / dn, 2) if dn and dn > 0 else np.nan,
            "Calmar": round(cagr / -mdd, 2) if mdd < 0 else np.nan,
            "avg invested %": round(100 * float(eq["invested_frac"].mean()), 0),
            "avg positions": round(float(eq["n_open"].mean()), 0)}
