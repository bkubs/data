"""0DTE iron condors on liquid single stocks (results/opt_0dte_stocks_plan.md)."""
from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import polars as pl

from .. import config as C
from . import common
from . import optlib as O

ENTRIES = {"10:00": 600, "14:00": 840}
TARGETS = {"Z1_10d": (0.10, 1.2816), "Z2_20d": (0.20, 0.8416)}
SLIPS = (0.03, 0.06, 0.10)
WING_PCT = 0.008
EXCLUDE = {"GOOG", "BRK.A", "TTAN"}
_U: dict = {}
_L = threading.Lock()
NEED: dict = {}


def upx(d):
    with _L:
        if d not in _U:
            f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
            x = pl.read_parquet(f, columns=["ticker", "minute_of_day", "close", "session"]).filter(
                pl.col("ticker").is_in(list(NEED.get(d, ()))), pl.col("session") == "rth") if f.exists() else pl.DataFrame()
            _U[d] = {(a, b): c for a, b, c in x.select("ticker", "minute_of_day", "close").iter_rows()} if x.height else {}
        return _U[d]


def u_at(u, d, m):
    dd = upx(d)
    for k in range(10):
        v = dd.get((u, m - k))
        if v:
            return v
    return None


def day(u, d, rf):
    out = []
    s0 = u_at(u, d, 600)
    if not s0:
        return out
    ch = O.chain(u, d, d, d, k_lo=s0 * 0.85, k_hi=s0 * 1.15)
    if not ch:
        return out
    calls = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "call"}
    puts = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "put"}
    close_s = u_at(u, d, 959)
    if not close_s or not calls or not puts:
        return out
    mb = {}

    def bars(t):
        if t not in mb:
            mb[t] = O.minute_bars(t, d, d)
        return mb[t]

    for en, m0 in ENTRIES.items():
        s = u_at(u, d, m0)
        if not s:
            continue
        T = (960 - m0) / (390 * 252)
        katm = min(set(calls) & set(puts), key=lambda k: abs(k - s), default=None)
        if katm is None:
            continue
        pa = O.px_at(bars(calls[katm]), d, m0, back=5)
        sig = O.iv(s, katm, T, rf, pa, "call") if pa else None
        if not sig:
            continue
        for zn, (tgt, z) in TARGETS.items():
            sel = {}
            for cp, book, sign in (("put", puts, -1), ("call", calls, 1)):
                est = s * math.exp(sign * z * sig * math.sqrt(T))
                best = None
                for k in sorted(book, key=lambda x: abs(x - est))[:5]:
                    p = O.px_at(bars(book[k]), d, m0, back=5)
                    dl = O.delta(s, k, T, rf, p, cp) if p and p >= 0.02 else None
                    if dl is not None and (best is None or abs(abs(dl) - tgt) < best[0]):
                        best = (abs(abs(dl) - tgt), k)
                sel[cp] = best[1] if best else None
            if not sel["put"] or not sel["call"] or sel["put"] >= sel["call"]:
                continue
            w = WING_PCT * s
            lp = [k for k in puts if k < sel["put"]]
            lc = [k for k in calls if k > sel["call"]]
            if not lp or not lc:
                continue
            wp = min(lp, key=lambda k: abs(k - (sel["put"] - w)))
            wc = min(lc, key=lambda k: abs(k - (sel["call"] + w)))
            legs = [(-1, puts[sel["put"]], sel["put"], "put"), (-1, calls[sel["call"]], sel["call"], "call"),
                    (1, puts[wp], wp, "put"), (1, calls[wc], wc, "call")]
            e = [O.px_at(bars(t), d, m0, back=5) for _, t, _, _ in legs]
            if not all(e):
                continue
            credit_mid = sum(-sd * p for (sd, *_), p in zip(legs, e))
            width = max(sel["put"] - wp, wc - sel["call"])
            if credit_mid <= 0 or credit_mid >= width:
                continue
            risk = width - credit_mid
            for slip in SLIPS:
                cash = sum(-sd * O.fill(p, sd, slip, tick=0.01) for (sd, *_), p in zip(legs, e)) - 0.0065 * 4
                pnl = cash - sum(-sd * (max(close_s - k, 0) if cp == "call" else max(k - close_s, 0)) for sd, _, k, cp in legs)
                out.append({"und": u, "date": d, "entry": en, "struct": zn, "slip": slip, "pnl": pnl, "ret": pnl / risk,
                            "credit": credit_mid, "risk": risk, "S": s})
    return out


def main():
    dly = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "close", "adv20", "near_earnings"])
    top = dly.filter(pl.col("date") == date(2024, 12, 12), pl.col("type") == "CS", pl.col("close") >= 20,
                     ~pl.col("ticker").is_in(list(EXCLUDE))).sort("adv20", descending=True)["ticker"].head(40).to_list()
    spl = pl.read_parquet(C.REF_DIR / "splits.parquet").filter(pl.col("execution_date").is_between(O.START, O.END))
    bad = set(zip(spl["ticker"], spl["execution_date"]))
    elig = dly.filter(pl.col("ticker").is_in(top), pl.col("date").is_between(O.START, O.END), ~pl.col("near_earnings").fill_null(False))
    jobs = [(u, d) for u, d in elig.select("ticker", "date").iter_rows() if (u, d) not in bad]
    for u, d in jobs:
        NEED.setdefault(d, set()).add(u)
    rf = O.rf_daily()
    print("stock-days", len(jobs), flush=True)
    with ThreadPoolExecutor(24) as ex:
        res = [r for rs in ex.map(lambda j: day(j[0], j[1], rf[j[1]]), jobs) for r in rs]
    r = pl.DataFrame(res).with_columns(half=pl.col("date").map_elements(O.half, return_dtype=pl.String))
    r.write_parquet(common.RESULTS_DIR / "opt_0dte_stocks_trades.parquet")
    rows = []
    for k, g in r.group_by("entry", "struct", "slip", maintain_order=True):
        dm = g.group_by("date").agg(pl.col("ret").mean())
        row = dict(zip(("entry", "struct", "slip"), k)) | {
            "trades": g.height, "stocks": g["und"].n_unique(), "days": dm.height,
            "mean_ret_on_risk_%": round(g["ret"].mean() * 100, 2), "win": round((g["ret"] > 0).mean(), 3),
            "t_daily": O.tstat(dm["ret"]), "avg_credit_$": round(g["credit"].mean() * 100, 0), "avg_risk_$": round(g["risk"].mean() * 100, 0),
            "mean_$_per_condor": round(g["pnl"].mean() * 100, 2)}
        for h in ("H1", "H2"):
            gh = g.filter(pl.col("half") == h)
            row[f"{h}_mean_%"] = round(gh["ret"].mean() * 100, 2) if gh.height else None
            row[f"{h}_t"] = O.tstat(gh.group_by("date").agg(pl.col("ret").mean())["ret"])
        per = g.group_by("und").agg(pl.col("ret").mean())
        row["share_stocks_positive"] = round((per["ret"] > 0).mean(), 2)
        rows.append(row)
    t = pl.DataFrame(rows).sort("entry", "struct", "slip")
    ps = r.filter(pl.col("entry") == "14:00", pl.col("struct") == "Z2_20d", pl.col("slip") == 0.06).group_by("und").agg(
        pl.len().alias("trades"), (pl.col("ret").mean() * 100).round(2).alias("mean_ret_%"), (pl.col("ret") > 0).mean().round(2).alias("win"),
        (pl.col("pnl").mean() * 100).round(1).alias("$_per_condor")).sort("mean_ret_%", descending=True)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(t)
    print(ps)
    (common.RESULTS_DIR / "opt_0dte_stocks.md").write_text("# 0DTE iron condors on single stocks\n\n" + common.to_markdown(t)
                                                           + "\n\n## Per stock, 14:00 Z2, 6% slip\n\n" + common.to_markdown(ps))


if __name__ == "__main__":
    main()
