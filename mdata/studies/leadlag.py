"""Lead-lag between stock pairs at 1 and 5 minutes (results/leadlag_plan.md).

python -m mdata.studies.leadlag                explore selection + validate test
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.leadlag --holdout
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .runners import nbbo

ETFS = ["SPY", "QQQ", "IWM", "DIA", "SMH", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU", "XLRE", "XLC"]
PER = {"explore": (date(2024, 12, 2), date(2026, 2, 27)), "validate": (date(2026, 3, 2), date(2026, 8, 31)),
       "holdout": (date(2026, 9, 1), date(2026, 12, 11))}
M0, M1 = 575, 959  # minute_of_day of first and last close used (09:35 .. 15:59)
NM = M1 - M0 + 1


def universe() -> list[str]:
    d = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "adv20"]).filter(
        pl.col("date") == date(2024, 11, 29), pl.col("type") == "CS", ~pl.col("ticker").is_in(["GOOG", "BRK.A"])).sort("adv20", descending=True)
    cands = d["ticker"].head(160).to_list()
    days = sorted(p for p in (C.CLEAN_DIR / "bars_1m").glob("2024-11-*.parquet"))[:20]
    cov = {}
    for f in days:
        x = pl.read_parquet(f, columns=["ticker", "session"]).filter(pl.col("session") == "rth", pl.col("ticker").is_in(cands)).group_by("ticker").len()
        for t, n in x.iter_rows():
            cov[t] = cov.get(t, 0) + n
    keep = [t for t in cands if cov.get(t, 0) >= 0.95 * 390 * len(days)]
    return keep[:100]


def load_day(args):
    d, tickers = args
    f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
    if not f.exists():
        return None
    b = pl.read_parquet(f, columns=["ticker", "minute_of_day", "session", "open", "close"]).filter(
        pl.col("session") == "rth", pl.col("ticker").is_in(tickers), pl.col("minute_of_day").is_between(M0 - 1, M1))
    if b.filter(pl.col("ticker") == "SPY").height < 300:
        return None  # early close or missing
    idx = {t: i for i, t in enumerate(tickers)}
    cl = np.full((NM + 1, len(tickers)), np.nan, np.float64)
    op = np.full((NM + 1, len(tickers)), np.nan, np.float64)
    for t, m, o, c in b.select("ticker", "minute_of_day", "open", "close").iter_rows():
        cl[m - (M0 - 1), idx[t]] = c
        op[m - (M0 - 1), idx[t]] = o
    # forward-fill closes (missing minute = zero return); opens missing -> use the previous close
    for j in range(len(tickers)):
        col = cl[:, j]
        mask = np.isnan(col)
        if mask.all():
            continue
        good = np.where(~mask, np.arange(len(col)), 0)
        np.maximum.accumulate(good, out=good)
        cl[:, j] = col[good]
        if np.isnan(cl[0, j]):
            first = np.flatnonzero(~mask)[0]
            cl[:first, j] = col[first]
    op = np.where(np.isnan(op), np.vstack([cl[:1], cl[:-1]]), op)
    return d, cl.astype(np.float32), op.astype(np.float32)


def bars(cl, op, k):
    """k-minute bars: close-to-close returns r[t], and the next bar's open-to-close return (entry at first trade of bar t+1)."""
    idx = np.arange(0, NM + 1, k)  # boundaries in minute units (index 0 = 09:34 close)
    c = cl[idx]
    r = np.log(c[1:] / c[:-1])
    # bar b spans minutes idx[b]+1 .. idx[b+1]; its first open is op[idx[b]+1], its close is cl[idx[b+1]]
    o_first = op[idx[:-1] + 1]
    oc = np.log(c[1:] / o_first)
    return r, oc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    if a.holdout:
        common.confirm_holdout()
    stocks = universe()
    tickers = ETFS + [t for t in stocks if t not in ETFS]
    N = len(tickers)
    print("instruments", N, flush=True)
    days = [date.fromisoformat(p.stem) for p in sorted((C.CLEAN_DIR / "bars_1m").glob("*.parquet"))]
    days = [d for d in days if PER["explore"][0] <= d <= PER["holdout"][1]]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        data = [x for x in ex.map(load_day, [(d, tickers) for d in days], chunksize=4) if x is not None]
    period = lambda d: next(k for k, (lo, hi) in PER.items() if lo <= d <= hi)  # noqa: E731
    spy = tickers.index("SPY")
    out_md, pair_rows, trade_rows = ["# Lead-lag pairs at 1 and 5 minutes\n"], [], []
    for k in (1, 5):
        R = {p: [] for p in PER}
        OC = {p: [] for p in PER}
        for d, cl, op in data:
            r, oc = bars(cl, op, k)
            R[period(d)].append((d, r))
            OC[period(d)].append((d, oc))
        ex = np.vstack([r for _, r in R["explore"]])
        sd = np.nanstd(ex, 0)
        beta = np.array([np.nanmean(ex[:, j] * ex[:, spy]) / np.nanvar(ex[:, spy]) for j in range(N)])

        def lagcorr(rr, resid):
            sx = np.zeros((N, N))
            s1 = np.zeros(N)
            s2 = np.zeros(N)
            s11 = np.zeros(N)
            s22 = np.zeros(N)
            n = 0
            for _, r in rr:
                x = r - np.outer(r[:, spy], beta) if resid else r
                a_, b_ = x[:-1], x[1:]
                sx += a_.T @ b_
                s1 += a_.sum(0)
                s2 += b_.sum(0)
                s11 += (a_ ** 2).sum(0)
                s22 += (b_ ** 2).sum(0)
                n += len(a_)
            cov = sx / n - np.outer(s1 / n, s2 / n)
            return cov / np.outer(np.sqrt(s11 / n - (s1 / n) ** 2), np.sqrt(s22 / n - (s2 / n) ** 2))

        Cr, Ce = lagcorr(R["explore"], False), lagcorr(R["explore"], True)
        Vr, Ve = lagcorr(R["validate"], False), lagcorr(R["validate"], True)
        np.fill_diagonal(Cr, np.nan)
        np.fill_diagonal(Ce, np.nan)
        spy_lead = np.nanmean(Cr[spy, len(ETFS):])
        sel = []
        for name, M in (("raw", Cr), ("residual", Ce)):
            flat = np.argsort(np.nan_to_num(M, nan=-9).ravel())[::-1][:20]
            for f in flat:
                i, j = divmod(int(f), N)
                sel.append((name, i, j))
                pair_rows.append({"bar_min": k, "selected_by": name, "leader": tickers[i], "follower": tickers[j],
                                  "lagcorr_explore": round(float(M[i, j]), 4), "lagcorr_validate": round(float((Vr if name == "raw" else Ve)[i, j]), 4),
                                  "reverse_explore": round(float((Cr if name == "raw" else Ce)[j, i]), 4)})
        out_md.append(f"\n## {k}-minute bars\n\nAverage lag-1 correlation SPY(t) -> stock(t+1), explore: {spy_lead:.4f}\n")
        # trading test on the selected pairs
        for per_name in ("holdout",) if a.holdout else ("explore", "validate"):
            for (d, r), (_, oc) in zip(R[per_name], OC[per_name]):
                for name, i, j in sel:
                    z = r[:-1, i] / sd[i]
                    hit = np.flatnonzero(np.abs(z) >= 2)
                    if len(hit) == 0:
                        continue
                    sgn = np.sign(z[hit])
                    g = sgn * oc[hit + 1, j]
                    h = sgn * (oc[hit + 1, j] - beta[j] * oc[hit + 1, spy])
                    for v, hv in zip(g, h):
                        trade_rows.append((k, per_name, name, tickers[i], tickers[j], d, float(v), float(hv)))
    pairs = pl.DataFrame(pair_rows)
    tr = pl.DataFrame(trade_rows, schema=["bar_min", "period", "selected_by", "leader", "follower", "date", "gross", "hedged"], orient="row")
    # spreads: median relative NBBO spread at 30 random validate minutes per follower (+ SPY for the hedge)
    fol = sorted(set(tr["follower"].to_list()) | {"SPY"})
    vdays = [d for d, _, _ in data if PER["validate"][0] <= d <= PER["validate"][1]]
    rng = np.random.default_rng(3)
    jobs = [(t, vdays[int(rng.integers(len(vdays)))], int(rng.integers(600, 950))) for t in fol for _ in range(30)]

    def q(job):
        t, d, m = job
        x = nbbo(t, d, m, 30)
        return t, ((x[1] - x[0]) / ((x[1] + x[0]) / 2)) if x else None
    with ThreadPoolExecutor(16) as ex2:
        qs = list(ex2.map(q, jobs))
    spread = pl.DataFrame([{"follower": t, "s": s} for t, s in qs if s is not None]).group_by("follower").agg(pl.col("s").median().alias("spread"))
    spy_spread = spread.filter(pl.col("follower") == "SPY")["spread"][0]
    tr = tr.join(spread, on="follower", how="left").with_columns(
        net=pl.col("gross") - pl.col("spread") - 1e-5, net_h=pl.col("hedged") - pl.col("spread") - spy_spread - 2e-5)
    rows = []
    for key, g in tr.group_by("bar_min", "period", "selected_by", maintain_order=True):
        dm = g.group_by("date").agg(pl.col("gross").mean(), pl.col("net").mean(), pl.col("net_h").mean())
        t_ = lambda s: round(s.mean() / s.std() * math.sqrt(s.len()), 2) if s.len() > 2 else None  # noqa: E731
        rows.append(dict(zip(("bar_min", "period", "selected_by"), key)) | {
            "trades": g.height, "pairs": g.select("leader", "follower").unique().height,
            "gross_bp": round(g["gross"].mean() * 1e4, 2), "t_gross": t_(dm["gross"]),
            "median_spread_bp": round(g["spread"].median() * 1e4, 2), "net_bp": round(g["net"].mean() * 1e4, 2), "t_net": t_(dm["net"]),
            "net_hedged_bp": round(g["net_h"].mean() * 1e4, 2), "t_net_h": t_(dm["net_h"]), "win": round((g["net"] > 0).mean(), 3)})
    summ = pl.DataFrame(rows).sort("bar_min", "selected_by", "period")
    per_pair = tr.filter(pl.col("period") == ("holdout" if a.holdout else "validate")).group_by("bar_min", "selected_by", "leader", "follower").agg(
        pl.len().alias("trades"), (pl.col("gross").mean() * 1e4).round(2).alias("gross_bp"), (pl.col("net").mean() * 1e4).round(2).alias("net_bp"),
        (pl.col("spread").first() * 1e4).round(2).alias("spread_bp")).sort("bar_min", "net_bp", descending=[False, True])
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(pairs)
    print(summ)
    print(per_pair.head(20))
    out_md += ["\n## Selected pairs (explore) and their validate correlation\n", common.to_markdown(pairs),
               "\n## Trading test\n", common.to_markdown(summ), "\n## Per pair (validate)\n", common.to_markdown(per_pair)]
    (common.RESULTS_DIR / f"leadlag_{'holdout' if a.holdout else 'results'}.md").write_text("\n".join(out_md))


if __name__ == "__main__":
    main()
