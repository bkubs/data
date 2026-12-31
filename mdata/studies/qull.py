"""Qullamaggie-style system, full replication (results/qull_plan.md).

python -m mdata.studies.qull                 daily (explore+validate) and intraday (explore+validate)
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.qull --test
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numba
import numpy as np
import polars as pl

from .. import config as C
from . import common

PD = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
      "test": (date(2024, 1, 1), date(2026, 11, 30))}
PI = {"explore": (date(2024, 12, 2), date(2026, 2, 27)), "validate": (date(2026, 3, 2), date(2026, 8, 31)),
      "test": (date(2026, 9, 1), date(2026, 12, 11))}
TRAILS = {"M10": "s10", "M20": "s20"}


def per(col, P):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


# ------------------------------------------------------------------ data
def load() -> pl.DataFrame:
    cols = ["date", "ticker", "day_idx", "open", "high", "low", "close", "volume", "split_factor", "close_adj", "ret_tr", "adv20", "type"]
    raw = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=cols).with_columns(pl.col("day_idx").cast(pl.Int64))
    q = raw.filter(pl.col("ticker") == "QQQ").sort("date").with_columns(
        mkt=(pl.col("close_adj") > pl.col("close_adj").rolling_mean(10)) & (pl.col("close_adj").rolling_mean(10) > pl.col("close_adj").rolling_mean(20)))
    q = q.with_columns(mkt_prev=pl.col("mkt").shift(1)).select("date", "mkt_prev")
    d = raw.filter(pl.col("type") == "CS").sort("ticker", "date")
    g, sf = "ticker", pl.col("split_factor")
    d = d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"),
                       prev_close=pl.col("close").shift(1).over(g), adv_prev=pl.col("adv20").shift(1).over(g),
                       n=pl.int_range(pl.len()).over(g))
    cons = lambda k: pl.col("day_idx") - pl.col("day_idx").shift(k).over(g) == k  # noqa: E731
    d = d.with_columns(s10=pl.col("c").rolling_mean(10).over(g), s20=pl.col("c").rolling_mean(20).over(g),
                       adr=(pl.col("h") / pl.col("l") - 1).rolling_mean(20).over(g),
                       **{f"r{k}": pl.when(cons(k)).then(pl.col("c") / pl.col("c").shift(k).over(g) - 1) for k in (5, 21, 63, 126)},
                       hh10=pl.col("h").rolling_max(10).over(g), ll10=pl.col("l").rolling_min(10).over(g),
                       ll5=pl.col("l").rolling_min(5).over(g), up=(pl.col("c") > pl.col("c").shift(1).over(g)).cast(pl.Int8))
    d = d.with_columns(ll5_prev=pl.col("ll5").shift(5).over(g), up5=pl.col("up").rolling_sum(5).over(g),
                       elig=(pl.col("prev_close") >= 5) & (pl.col("adv_prev") >= 1e7) & (pl.col("n") >= 130))
    for k in (21, 63, 126):
        d = d.with_columns(pl.when(pl.col("elig") & pl.col(f"r{k}").is_not_null())
                           .then(pl.col(f"r{k}").rank().over("date", pl.col("elig") & pl.col(f"r{k}").is_not_null())
                                 / pl.col(f"r{k}").count().over("date", pl.col("elig") & pl.col(f"r{k}").is_not_null())).alias(f"p{k}"))
    d = d.with_columns(mom=pl.max_horizontal("p21", "p63", "p126"))
    leader = pl.col("elig") & (pl.col("mom") >= 0.98)
    trend = (pl.col("c") >= pl.col("s20")) & (pl.col("s10") >= pl.col("s20")) & (pl.col("adr") >= 0.04)
    base = (pl.col("hh10") - pl.col("ll10") <= 3 * pl.col("adr") * pl.col("c")) & (pl.col("ll5") >= pl.col("ll5_prev"))
    ps = pl.col("elig") & ((pl.col("r5") >= 1.0) | ((pl.col("r5") >= 0.5) & (pl.col("adv_prev") >= 5e8))) & (pl.col("up5") >= 3)
    d = d.with_columns(leader_trend=(leader & trend).fill_null(False), bo=(leader & trend & base).fill_null(False), ps=ps.fill_null(False),
                       nxt_ok=(pl.col("day_idx").shift(-1).over(g) == pl.col("day_idx") + 1).fill_null(False))
    d = d.join(q, on="date", how="left").with_columns(pl.col("mkt_prev").fill_null(False))
    u = d.filter(pl.col("elig")).with_columns(r=pl.col("ret_tr").clip(-0.5, 1)).group_by("date").agg(pl.col("r").mean()).sort("date") \
        .with_columns(U=(1 + pl.col("r").fill_null(0)).log().cum_sum())
    return d.join(u.select("date", "U"), on="date", how="left").sort("ticker", "date").with_row_index("row")


# ------------------------------------------------------------------ exits
@numba.njit(cache=True)
def follow_long(i0, e, stop, trail, o, h, l, c, di, tend):
    frac, val, partial = 1.0, 0.0, False
    j = i0
    while j < tend:
        j += 1
        if di[j] - di[j - 1] > 5:
            return val + frac * c[j - 1], j - 1
        if o[j] <= stop:
            return val + frac * o[j], j
        if l[j] <= stop:
            return val + frac * stop, j
        if not partial and di[j] - di[i0] >= 3:
            val += frac / 3 * c[j]
            frac *= 2.0 / 3.0
            partial = True
            if c[j] < trail[j]:
                return val + frac * c[j], j
            stop = max(stop, e)
            continue
        if partial and c[j] < trail[j]:
            return val + frac * c[j], j
        if di[j] - di[i0] >= 120:
            return val + frac * c[j], j
    return val + frac * c[tend], tend


@numba.njit(cache=True)
def follow_short(i0, e, stop, o, h, l, c, s10, s20, di, tend):
    """Returns average cover price per unit and exit row."""
    frac, val, half = 1.0, 0.0, False
    j = i0
    while j < tend:
        j += 1
        if di[j] - di[j - 1] > 5:
            return val + frac * c[j - 1], j - 1
        if o[j] >= stop:
            return val + frac * o[j], j
        if h[j] >= stop:
            return val + frac * stop, j
        if not half and c[j] <= s10[j]:
            val += 0.5 * c[j]
            frac = 0.5
            half = True
            stop = min(stop, e)
        if half and c[j] <= s20[j]:
            return val + frac * c[j], j
        if di[j] - di[i0] >= 20:
            return val + frac * c[j], j
    return val + frac * c[tend], tend


class Arr:
    def __init__(self, d):
        for k in ("o", "h", "l", "c", "s10", "s20"):
            setattr(self, k, d[k].fill_null(np.nan).to_numpy().astype(np.float64))
        self.di = d["day_idx"].to_numpy()
        self.U = d["U"].fill_null(strategy="forward").fill_null(0).to_numpy()
        self.dates = d["date"].to_numpy()
        te = d.group_by("ticker").agg(pl.col("row").max().alias("te"))
        self.tend = dict(zip(te["ticker"], te["te"]))


def simulate(A: Arr, t: pl.DataFrame) -> pl.DataFrame:
    """t: ticker, setup, side(+1/-1), i0, entry, stop, stopped0 (bool), exit0, close_entry (bool), mom, cost, mkt."""
    rows = []
    last_exit = {}  # one open trade per ticker per setup/version/bound/exit (fix: no re-entry while a trade is open)
    t = t.sort("ticker", "setup", "i0")
    for r in t.iter_rows(named=True):
        i0, e, s, side = r["i0"], r["entry"], r["stop"], r["side"]
        te = A.tend[r["ticker"]]
        trails = TRAILS if side == 1 else {"COVER": None}
        for xn, col in trails.items():
            key = (r["ticker"], r["setup"], r["version"], r["bound"], xn)
            if key in last_exit and i0 <= last_exit[key]:
                continue
            if r["stopped0"]:
                px, xr = r["exit0"], i0
            elif side == 1:
                px, xr = follow_long(i0, e, s, getattr(A, col), A.o, A.h, A.l, A.c, A.di, te)
            else:
                px, xr = follow_short(i0, e, s, A.o, A.h, A.l, A.c, A.s10, A.s20, A.di, te)
            gross = side * (px / e - 1)
            ret = gross - 2 * r["cost"]
            risk = abs(1 - s / e)
            base = A.U[i0] if r["close_entry"] else (A.U[i0 - 1] if i0 > 0 else A.U[i0])
            uret = math.exp(A.U[xr] - base) - 1
            last_exit[key] = xr
            rows.append({**{k: r[k] for k in ("ticker", "setup", "version", "bound", "mom", "mkt")}, "exit": xn, "date": A.dates[i0],
                         "entry_min": r.get("entry_min"), "close1": r.get("close1"),
                         "exit_date": A.dates[xr], "ret": ret, "excess": ret - side * uret, "R": gross / max(risk, 1e-4), "risk": risk,
                         "hold": int(A.di[xr] - A.di[i0])})
    return pl.DataFrame(rows)


def cost_of(close_raw, adv):
    return np.where((close_raw >= 10) & (adv >= 2e7), 0.001, 0.0025)


# ------------------------------------------------------------------ A. daily entries
def daily_trades(d: pl.DataFrame, lo, hi, seed=5) -> pl.DataFrame:
    nx = d.select("ticker", pl.col("row").alias("i0"), pl.col("row").alias("_r"), pl.col("o").alias("o1"), pl.col("h").alias("h1"),
                  pl.col("l").alias("l1"), pl.col("c").alias("c1"), pl.col("close").alias("close1"), pl.col("mkt_prev").alias("mkt1"),
                  pl.col("date").alias("d1"))
    s = d.filter(pl.col("nxt_ok")).with_columns(i0=pl.col("row") + 1).join(nx.drop("_r"), on=["ticker", "i0"]).filter(pl.col("d1").is_between(lo, hi))
    out = []
    # BO
    b = s.filter(pl.col("bo")).with_columns(trig=pl.col("hh10") * 1.001).filter(pl.col("h1") >= pl.col("trig")).with_columns(
        entry=pl.max_horizontal("o1", "trig")).with_columns(stop=pl.max_horizontal(pl.col("l"), pl.col("entry") * (1 - pl.col("adr"))))
    b = b.filter(pl.col("stop") < pl.col("entry"))
    for bound in ("conservative", "optimistic"):
        st = (pl.col("l1") <= pl.col("stop")) if bound == "conservative" else pl.lit(False)
        out.append(b.with_columns(setup=pl.lit("BO"), side=pl.lit(1), stopped0=st, exit0=pl.col("stop"), close_entry=pl.lit(False),
                                  bound=pl.lit(bound)))
    # RANDOM (leader trend, no base, no trigger), entry at the open
    lt = s.filter(pl.col("leader_trend"))
    rng = np.random.default_rng(seed)
    lt = lt[np.sort(rng.choice(lt.height, min(lt.height, 15000), replace=False))].with_columns(entry=pl.col("o1")).with_columns(
        stop=pl.max_horizontal(pl.col("l"), pl.col("entry") * (1 - pl.col("adr")))).filter(pl.col("stop") < pl.col("entry"))
    out.append(lt.with_columns(setup=pl.lit("RANDOM"), side=pl.lit(1), stopped0=pl.col("l1") <= pl.col("stop"),
                               exit0=pl.min_horizontal("o1", "stop"), close_entry=pl.lit(False), bound=pl.lit("exact")))
    # PS: armed for 3 days after the condition; first day the low breaks the prior day's low
    psd = d.filter(pl.col("ps")).select("ticker", pl.col("row").alias("crow"))
    arm = pl.concat([psd.with_columns(i0=pl.col("crow") + k, k=pl.lit(k)) for k in (1, 2, 3)])
    pv = d.select("ticker", pl.col("row").alias("i0"), pl.col("date").alias("d1"), pl.col("o").alias("o1"), pl.col("h").alias("h1"),
                  pl.col("l").alias("l1"), pl.col("close").alias("close1"), pl.col("adv_prev").alias("adv1"), pl.col("mom").alias("mom1"),
                  pl.col("mkt_prev").alias("mkt1"), pl.col("day_idx").alias("di1"))
    pp = d.select("ticker", (pl.col("row") + 1).alias("i0"), pl.col("l").alias("pl_"), pl.col("h").alias("ph_"), pl.col("day_idx").alias("dip"))
    a = arm.join(pv, on=["ticker", "i0"]).join(pp, on=["ticker", "i0"]).filter(pl.col("di1") == pl.col("dip") + 1, pl.col("d1").is_between(lo, hi))
    a = a.with_columns(trig=pl.col("pl_") * 0.999).filter(pl.col("l1") <= pl.col("trig")).sort("ticker", "crow", "k").unique(["ticker", "crow"], keep="first") \
        .unique(["ticker", "i0"], keep="first").with_columns(entry=pl.min_horizontal("o1", "trig"), stop=pl.col("ph_")).filter(pl.col("stop") > pl.col("entry"))
    for bound in ("conservative", "optimistic"):
        st = (pl.col("h1") >= pl.col("stop")) if bound == "conservative" else pl.lit(False)
        out.append(a.rename({"mom1": "mom", "adv1": "adv_prev"}).with_columns(setup=pl.lit("PS"), side=pl.lit(-1), stopped0=st, exit0=pl.col("stop"),
                                                                             close_entry=pl.lit(False), bound=pl.lit(bound)))
    # EP: earnings day 0/+1, open >= 10% above the prior close, close >= open; entry at the close
    cal = d.select("date").unique().sort("date").with_row_index("k")
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", pl.col("filing_date").alias("date")).unique().sort("date") \
        .join_asof(cal, on="date", strategy="forward").drop_nulls("k")
    cand = pl.concat([e.select("ticker", (pl.col("k") + j).alias("k"), pl.lit(j).alias("j")) for j in (0, 1)]).join(cal, on="k").select("ticker", "date", "j")
    ep = d.join(cand, on=["ticker", "date"]).with_columns(prev_c=pl.col("c") / (1 + pl.col("ret_tr")))
    ep = ep.filter(pl.col("elig"), pl.col("o") >= 1.10 * pl.col("prev_c"), pl.col("date").is_between(lo, hi)).sort("ticker", "date", "j") \
        .unique(["ticker", "date"], keep="first").sort("ticker", "date")
    ep = ep.with_columns(gp=(pl.col("day_idx") - pl.col("day_idx").shift(1).over("ticker")).fill_null(99)).filter(pl.col("gp") > 1, pl.col("c") >= pl.col("o"))
    ep = ep.with_columns(i0=pl.col("row"), entry=pl.col("c"), stop=pl.col("l"), close1=pl.col("close"), mkt1=pl.col("mkt_prev")).filter(pl.col("stop") < pl.col("entry"))
    out.append(ep.with_columns(setup=pl.lit("EP"), side=pl.lit(1), stopped0=pl.lit(False), exit0=pl.col("stop"), close_entry=pl.lit(True),
                               bound=pl.lit("exact")))
    keep = ["ticker", "setup", "side", "i0", "entry", "stop", "stopped0", "exit0", "close_entry", "bound", "mom", "close1", "adv_prev", "mkt1"]
    t = pl.concat([x.select(keep) for x in out], how="vertical_relaxed").rename({"mkt1": "mkt"}).with_columns(entry_min=pl.lit(None, pl.Int64))
    return t.with_columns(cost=pl.Series(cost_of(t["close1"].to_numpy(), t["adv_prev"].fill_null(0).to_numpy())), version=pl.lit("daily"))


# ------------------------------------------------------------------ B. intraday entries
def intraday_day(args):
    day, cands = args
    f = C.CLEAN_DIR / "bars_1m" / f"{day}.parquet"
    if not f.exists():
        return []
    tks = list({c["ticker"] for c in cands})
    b = pl.read_parquet(f, columns=["ticker", "minute_of_day", "session", "open", "high", "low", "close"]).filter(
        pl.col("ticker").is_in(tks), pl.col("session") == "rth").sort("ticker", "minute_of_day")
    by = {k[0]: v for k, v in b.partition_by("ticker", as_dict=True).items()}
    out = []
    for cd in cands:
        x = by.get(cd["ticker"])
        if x is None or x.height < 20:
            continue
        m, op, hi, lo, cl = (x[col].to_numpy() for col in ("minute_of_day", "open", "high", "low", "close"))
        if m[0] > 571:
            continue
        orm = m <= 574
        win = (m >= 575) & (m <= 719)
        kind = cd["setup"]
        if kind == "EP" and op[0] < 1.10 * cd["prev_raw"]:
            continue
        if kind == "RANDOM":
            ks = np.flatnonzero(m <= 599)
            if len(ks) == 0:
                continue
            k = ks[-1]
            entry, stop = cl[k], lo[: k + 1].min()
        elif kind in ("BO", "EP"):
            trig = (max(hi[orm].max(), cd["pivot_raw"]) if kind == "BO" else hi[orm].max()) * 1.001
            ks = np.flatnonzero(win & (hi >= trig))
            if len(ks) == 0:
                continue
            k = ks[0]
            entry, stop = max(op[k], trig), lo[: k + 1].min()
        else:  # PS short
            trig = lo[orm].min() * 0.999
            ks = np.flatnonzero(win & (lo <= trig))
            if len(ks) == 0:
                continue
            k = ks[0]
            entry, stop = min(op[k], trig), hi[: k + 1].max()
        side = -1 if kind == "PS" else 1
        risk = side * (entry - stop) / entry
        if risk <= 0 or (kind in ("BO", "RANDOM") and risk > cd["adr"]):
            continue
        after = np.arange(len(m)) > k
        hit = np.flatnonzero(after & ((lo <= stop) if side == 1 else (hi >= stop)))
        stopped = len(hit) > 0
        exit0 = (min(op[hit[0]], stop) if side == 1 else max(op[hit[0]], stop)) if stopped else np.nan
        out.append({**cd, "entry_raw": entry, "stop_raw": stop, "stopped0": stopped, "exit0_raw": exit0, "side": side, "entry_min": int(m[k])})
    return out


def intraday_trades(d: pl.DataFrame, lo, hi, seed=5, setups=None) -> pl.DataFrame:
    nx = d.select("ticker", pl.col("row").alias("i0"), pl.col("date").alias("d1"), pl.col("split_factor").alias("sf1"),
                  pl.col("close").alias("close1"), pl.col("mkt_prev").alias("mkt1"), pl.col("adv_prev").alias("adv1"),
                  pl.col("day_idx").alias("di1"), pl.col("prev_close").alias("prev_raw"))
    s = d.filter(pl.col("nxt_ok")).with_columns(i0=pl.col("row") + 1).join(nx, on=["ticker", "i0"]).filter(pl.col("d1").is_between(lo, hi))
    bo = s.filter(pl.col("bo")).select("ticker", "i0", "d1", "sf1", "close1", "mkt1", "adv1", "prev_raw", "mom", "adr",
                                       (pl.col("hh10") / pl.col("sf1")).alias("pivot_raw"), pl.lit("BO").alias("setup"))
    lt = s.filter(pl.col("leader_trend"))
    rng = np.random.default_rng(seed)
    lt = lt[np.sort(rng.choice(lt.height, min(lt.height, 6000), replace=False))].select(
        "ticker", "i0", "d1", "sf1", "close1", "mkt1", "adv1", "prev_raw", "mom", "adr", pl.lit(0.0).alias("pivot_raw"), pl.lit("RANDOM").alias("setup"))
    psd = d.filter(pl.col("ps")).select("ticker", pl.col("row").alias("crow"), "mom", "adr")
    arm = pl.concat([psd.with_columns(i0=pl.col("crow") + k) for k in (1, 2, 3)]).join(nx, on=["ticker", "i0"]).filter(pl.col("d1").is_between(lo, hi))
    ps = arm.unique(["ticker", "i0"]).select("ticker", "i0", "d1", "sf1", "close1", "mkt1", "adv1", "prev_raw", "mom", "adr",
                                               pl.lit(0.0).alias("pivot_raw"), pl.lit("PS").alias("setup"))
    cal = d.select("date").unique().sort("date").with_row_index("k")
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", pl.col("filing_date").alias("date")).unique().sort("date") \
        .join_asof(cal, on="date", strategy="forward").drop_nulls("k")
    cand = pl.concat([e.select("ticker", (pl.col("k") + j).alias("k")) for j in (0, 1)]).join(cal, on="k").select("ticker", pl.col("date").alias("d1"))
    ep = nx.join(cand, on=["ticker", "d1"]).filter(pl.col("d1").is_between(lo, hi)).join(
        d.select("ticker", pl.col("row").alias("i0"), "mom", "adr", "elig"), on=["ticker", "i0"]).filter(pl.col("elig")).select(
        "ticker", "i0", "d1", "sf1", "close1", "mkt1", "adv1", "prev_raw", "mom", "adr", pl.lit(0.0).alias("pivot_raw"), pl.lit("EP").alias("setup"))
    cands = pl.concat([bo, lt, ps, ep], how="vertical_relaxed").unique(["ticker", "i0", "setup"])
    if setups:
        cands = cands.filter(pl.col("setup").is_in(list(setups)))
    jobs = [(k[0], g.to_dicts()) for k, g in cands.group_by("d1")]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        res = [r for rs in ex.map(intraday_day, jobs, chunksize=4) for r in rs]
    t = pl.DataFrame(res, infer_schema_length=None)
    # one EP per ticker per filing (day 0 before day +1)
    t = t.sort("ticker", "i0").with_columns(gp=(pl.col("i0") - pl.col("i0").shift(1).over("ticker", "setup")).fill_null(99)).filter(
        (pl.col("setup") != "EP") | (pl.col("gp") > 1))
    t = t.with_columns(entry=pl.col("entry_raw") * pl.col("sf1"), stop=pl.col("stop_raw") * pl.col("sf1"), exit0=pl.col("exit0_raw") * pl.col("sf1"),
                       close_entry=pl.lit(False), bound=pl.lit("exact"), version=pl.lit("intraday")).rename({"mkt1": "mkt", "adv1": "adv_prev"})
    return t.with_columns(cost=pl.Series(cost_of(t["close1"].to_numpy(), t["adv_prev"].fill_null(0).to_numpy())))


# ------------------------------------------------------------------ summaries
def summarize(tr: pl.DataFrame, P) -> pl.DataFrame:
    tr = tr.with_columns(period=per(pl.col("date").cast(pl.Date), P), mo=pl.col("date").cast(pl.Date).dt.truncate("1mo"))
    rows = []
    for sw in ("all", "switch on"):
        x = tr if sw == "all" else tr.filter(pl.col("mkt"))
        for k, g in x.group_by("version", "setup", "bound", "exit", "period", maintain_order=True):
            if k[4] is None:
                continue
            m = g.group_by("mo").agg(pl.col("excess").mean())
            w, ls = g.filter(pl.col("ret") > 0), g.filter(pl.col("ret") <= 0)
            tot = g["ret"].sum()
            top = g["ret"].sort(descending=True).head(max(1, g.height // 100)).sum()
            rows.append(dict(zip(("version", "setup", "bound", "exit", "period"), k)) | {
                "market": sw, "trades": g.height, "net_%": round(g["ret"].mean() * 100, 2), "excess_%": round(g["excess"].mean() * 100, 2),
                "t": tstat(m["excess"]), "win": round(w.height / g.height, 3), "avg_win_%": round(w["ret"].mean() * 100, 1) if w.height else None,
                "avg_loss_%": round(ls["ret"].mean() * 100, 1) if ls.height else None,
                "profit_factor": round(w["ret"].sum() / -ls["ret"].sum(), 2) if ls.height and ls["ret"].sum() < 0 else None,
                "avg_R": round(g["R"].mean(), 2), "pct_5R": round((g["R"] >= 5).mean() * 100, 1), "pct_10R": round((g["R"] >= 10).mean() * 100, 1),
                "top1pct_share_of_pnl": round(top / tot, 2) if tot > 0 else None, "median_hold": int(g["hold"].median())})
    return pl.DataFrame(rows).sort("version", "setup", "bound", "exit", "market", "period")


def portfolio(tr: pl.DataFrame, d: pl.DataFrame, P, risk_frac: float) -> list[dict]:
    """Realized-P&L account: risk_frac of equity per trade, <=25% per position, <=10 open, signals in momentum order."""
    px = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "ret_tr"]).filter(pl.col("ticker").is_in(["QQQ", "SPY"]))
    out = []
    for p, (lo, hi) in P.items():
        x = tr.filter(pl.col("date").cast(pl.Date).is_between(lo, hi)).sort(["date", "mom"], descending=[False, True])
        if x.height == 0:
            continue
        eq, open_pos, curve = 100_000.0, [], []
        for r in x.iter_rows(named=True):
            dte = r["date"]
            still = []
            for (xd, v, ret) in open_pos:
                if xd <= dte:
                    eq += v * ret
                else:
                    still.append((xd, v, ret))
            open_pos = still
            if len(open_pos) >= 10:
                continue
            v = min(risk_frac * eq / max(r["risk"], 1e-3), 0.25 * eq)
            open_pos.append((r["exit_date"], v, r["ret"]))
            curve.append((dte, eq))
        for (xd, v, ret) in sorted(open_pos):
            eq += v * ret
            curve.append((xd, eq))
        cv = pl.DataFrame(curve, schema=["date", "eq"], orient="row").sort("date")
        e = cv["eq"].to_numpy()
        yrs = (hi - lo).days / 365.25
        bm = {}
        for tk in ("QQQ", "SPY"):
            r = px.filter(pl.col("ticker") == tk, pl.col("date").is_between(lo, hi)).sort("date")["ret_tr"].fill_null(0).to_numpy()
            ce = np.cumprod(1 + r)
            bm[tk] = (round((ce[-1] ** (1 / yrs) - 1) * 100, 1), round((ce / np.maximum.accumulate(ce) - 1).min() * 100, 1))
        out.append({"period": p, "risk_per_trade_%": risk_frac * 100, "trades_taken": len(curve), "CAGR_%": round(((e[-1] / 1e5) ** (1 / yrs) - 1) * 100, 1),
                    "maxDD_realized_%": round((e / np.maximum.accumulate(np.r_[1e5, e])[1:] - 1).min() * 100, 1),
                    "QQQ_CAGR_%": bm["QQQ"][0], "QQQ_maxDD_%": bm["QQQ"][1], "SPY_CAGR_%": bm["SPY"][0]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        common.confirm_holdout()
    d = load()
    A = Arr(d)
    lo_d, hi_d = (PD["test"] if a.test else (PD["explore"][0], PD["validate"][1]))
    lo_i, hi_i = (PI["test"] if a.test else (PI["explore"][0], PI["validate"][1]))
    Pd = {"test": PD["test"]} if a.test else {k: PD[k] for k in ("explore", "validate")}
    Pi = {"test": PI["test"]} if a.test else {k: PI[k] for k in ("explore", "validate")}
    td = simulate(A, daily_trades(d, lo_d, hi_d))
    ti = simulate(A, intraday_trades(d, lo_i, hi_i))
    tag = "test" if a.test else "ev"
    td.write_parquet(common.RESULTS_DIR / f"qull_trades_daily_{tag}.parquet")
    ti.write_parquet(common.RESULTS_DIR / f"qull_trades_intraday_{tag}.parquet")
    sd, si = summarize(td, Pd), summarize(ti, Pi)
    port = []
    for setup, bound in (("BO", "conservative"), ("BO", "optimistic"), ("EP", "exact")):
        for sw in (True, False):
            x = td.filter(pl.col("setup") == setup, pl.col("bound") == bound, pl.col("exit") == "M10")
            x = x.filter(pl.col("mkt")) if sw else x
            for rf in (0.005, 0.01):
                port += [{"setup": setup, "bound": bound, "switch": sw, **r} for r in portfolio(x, d, Pd, rf)]
    pt = pl.DataFrame(port)
    pl.Config.set_tbl_rows(200)
    pl.Config.set_tbl_cols(25)
    pl.Config.set_tbl_width_chars(300)
    print(sd)
    print(si)
    print(pt)
    (common.RESULTS_DIR / f"qull_{'test' if a.test else 'results'}.md").write_text(
        "# Qullamaggie-style replication\n\n## A. Daily\n\n" + common.to_markdown(sd) + "\n\n## B. Intraday\n\n" + common.to_markdown(si)
        + "\n\n## Portfolio (daily, M10)\n\n" + common.to_markdown(pt))


if __name__ == "__main__":
    main()
