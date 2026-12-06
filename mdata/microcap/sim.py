"""Exit-rule simulation on precomputed value paths (see events.py).

Fill conventions (deliberately conservative):
  * entry at the next session's open, paying half the estimated spread plus
    commission plus slippage (cost model below);
  * profit target: if the session OPENS at/above the target, fill at the open
    (gap fill); otherwise fill at the target only if the HIGH exceeds it by
    `buf` (queue priority / one-print highs are not fills);
  * stop: open at/below stop -> fill at open; else low at/below stop -> stop;
    if a stop and a target are both touched intraday, the stop is assumed first;
  * time exit at the close of the last allowed session;
  * delisted: last close x (1 - delist_haircut); data break: frozen at prior
    close; censored at data end: marked to market (flagged).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import polars as pl

from .events import K
from .panel import MC


@dataclass
class Data:
    meta: pl.DataFrame
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    gidx: np.ndarray

    def subset(self, mask: np.ndarray) -> "Data":
        return Data(self.meta.filter(pl.Series(mask)), self.o[mask], self.h[mask],
                    self.l[mask], self.c[mask], self.gidx[mask])


def load(tag: str = "") -> Data:
    meta = pl.read_parquet(MC / f"events{tag}.parquet")
    z = np.load(MC / f"paths{tag}.npz")
    ok = meta["ok"].to_numpy()
    d = Data(meta, z["o"], z["h"], z["l"], z["c"], z["gidx"])
    return d.subset(ok)


@dataclass
class Rule:
    target: float | None = None          # e.g. 1.0 = +100%
    stop: float | None = None            # e.g. 0.5 = -50%
    hold: int = K                        # max sessions held (K = "indefinite", 3y cap)
    trail: float | None = None           # trailing stop from peak close, e.g. 0.3
    trail_arm: float = 0.0               # trailing stop arms once close >= 1+trail_arm
    tiers: list[tuple[float, float]] = field(default_factory=list)  # (gain, fraction)
    buf: float = 0.02
    delist_haircut: float = 0.3

    def label(self) -> str:
        parts = []
        if self.tiers:
            parts.append("tiers " + "/".join(f"+{int(g*100)}%:{int(f*100)}" for g, f in self.tiers))
        if self.target is not None:
            parts.append(f"tgt +{int(self.target*100)}%")
        if self.stop is not None:
            parts.append(f"stop -{int(self.stop*100)}%")
        if self.trail is not None:
            parts.append(f"trail {int(self.trail*100)}% after +{int(self.trail_arm*100)}%")
        parts.append(f"hold {self.hold if self.hold < K else 'indef(3y)'}")
        return ", ".join(parts)


def simulate(d: Data, r: Rule):
    """Returns gross exit multiple (per $1 at entry open), exit session k, reason
    code (0 time/mtm, 1 target, 2 stop, 3 trail, 4 delist, 5 break, 6 censored)
    and, for tiered rules, the realized cash multiple."""
    E = len(d.meta)
    H = min(r.hold, K)
    end_k = d.meta["end_k"].to_numpy()
    end_type = d.meta["end_type"].to_numpy()
    alive = np.ones(E, bool)
    remaining = np.ones(E)          # fraction of original shares still held
    cash = np.zeros(E)
    exit_k = np.full(E, -1)
    reason = np.zeros(E, np.int8)
    peak = np.ones(E)
    tiers = sorted(r.tiers)
    tier_done = np.zeros((E, len(tiers)), bool)
    tgt = None if r.target is None else 1 + r.target
    stp = None if r.stop is None else 1 - r.stop
    for k in range(H):
        o, h, l, c = d.o[:, k], d.h[:, k], d.l[:, k], d.c[:, k]
        live = alive & ~np.isnan(c)
        # stops first (conservative)
        if stp is not None:
            hit = live & (l <= stp)
            px = np.where(o <= stp, o, stp) if k > 0 else np.full(E, stp)
            cash[hit] += remaining[hit] * px[hit]
            remaining[hit] = 0; alive[hit] = False; exit_k[hit] = k; reason[hit] = 2
            live &= ~hit
        if r.trail is not None:
            lvl = peak * (1 - r.trail)
            armed = peak >= 1 + r.trail_arm
            hit = live & armed & (l <= lvl)
            px = np.where(o <= lvl, o, lvl)
            cash[hit] += remaining[hit] * px[hit]
            remaining[hit] = 0; alive[hit] = False; exit_k[hit] = k; reason[hit] = 3
            live &= ~hit
        for i, (gain, frac) in enumerate(tiers):
            lvl = 1 + gain
            hit = live & ~tier_done[:, i] & ((o >= lvl) | (h >= lvl * (1 + r.buf)))
            px = np.where(o >= lvl, o, lvl)
            sell = np.minimum(frac, remaining)
            cash[hit] += sell[hit] * px[hit]
            remaining[hit] -= sell[hit]
            tier_done[hit, i] = True
            done = hit & (remaining <= 1e-9)
            alive[done] = False; exit_k[done] = k; reason[done] = 1
            live &= ~done
        if tgt is not None:
            hit = live & ((o >= tgt) | (h >= tgt * (1 + r.buf)))
            px = np.where(o >= tgt, o, tgt)
            cash[hit] += remaining[hit] * px[hit]
            remaining[hit] = 0; alive[hit] = False; exit_k[hit] = k; reason[hit] = 1
            live &= ~hit
        peak = np.where(live, np.fmax(peak, c), peak)
        # path ends here?
        ends = live & (end_k == k) & (k < H - 1)
        if ends.any():
            hair = np.where(end_type == 1, 1 - r.delist_haircut, 1.0)
            cash[ends] += remaining[ends] * c[ends] * hair[ends]
            remaining[ends] = 0; alive[ends] = False; exit_k[ends] = k
            reason[ends] = np.select([end_type[ends] == 1, end_type[ends] == 2,
                                      end_type[ends] == 3], [4, 5, 6], 0)
    # time exit at close of session H-1 (or last valid close)
    left = alive
    if left.any():
        kk = np.minimum(end_k, H - 1)
        lastc = d.c[np.arange(E), kk.clip(min=0)]
        hair = np.where((end_type == 1) & (end_k <= H - 1), 1 - r.delist_haircut, 1.0)
        cash[left] += remaining[left] * lastc[left] * hair[left]
        exit_k[left] = kk[left]
        reason[left] = np.where((end_type[left] == 3) & (end_k[left] < H - 1), 6,
                                np.where((end_type[left] == 1) & (end_k[left] <= H - 1), 4, 0))
    return cash, exit_k, reason


def cost_per_side(d: Data, scale: float = 1.0, position_usd=130.0) -> np.ndarray:
    """Half the Abdi-Ranaldo spread (floored at 0.5%) + IBKR tiered commission
    ($0.0035/sh, min $0.35, max 1% of value) + 0.5% slippage."""
    px = d.meta["entry_open"].to_numpy()
    spread = np.nan_to_num(d.meta["spread_ar"].to_numpy(), nan=0.03)
    shares = position_usd / px
    comm = np.clip(shares * 0.0035, 0.35, 0.01 * position_usd) / position_usd
    return scale * (np.maximum(spread / 2, 0.005) + comm + 0.005)


def net_returns(d: Data, gross: np.ndarray, scale: float = 1.0, position_usd=130.0) -> np.ndarray:
    cps = cost_per_side(d, scale, position_usd)
    return gross * (1 - cps) / (1 + cps) - 1
