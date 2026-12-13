"""Wheel strategy backtest on Massive option daily bars (results/wheel_plan.md).

python -m mdata.studies.wheel
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np
import orjson
import polars as pl

from .. import config as C
from ..rest import MassiveREST
from . import common

START, END = date(2024, 12, 13), date(2026, 12, 4)
CACHE = C.DATA_DIR / "options" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
EXCLUDE = {"GOOG", "BRK.A", "TTAN", "PANW", "NFLX", "NOW", "CRWD"}
ETFS = ["SPY", "QQQ", "IWM"]
api = MassiveREST()
SPLITS = pl.read_parquet(C.REF_DIR / "splits.parquet").filter(pl.col("execution_date").is_between(START, END)) \
    .select("ticker", "execution_date", k=pl.col("split_to") / pl.col("split_from"))

VARIANTS = {
    "W1 (35d, 0.30 delta, hold)": dict(delta=0.30, take=None, slip=0.03, basis_floor=False),
    "W2 (+50% profit-take)": dict(delta=0.30, take=0.5, slip=0.03, basis_floor=False),
    "W3 (0.20 delta)": dict(delta=0.20, take=None, slip=0.03, basis_floor=False),
    "W4 (calls >= assignment price)": dict(delta=0.30, take=None, slip=0.03, basis_floor=True),
    "W1 slip 0%": dict(delta=0.30, take=None, slip=0.0, basis_floor=False),
    "W1 slip 6%": dict(delta=0.30, take=None, slip=0.06, basis_floor=False),
}


def cached(url: str, params: dict) -> dict:
    key = hashlib.sha1((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    f = CACHE / f"{key}.json"
    if f.exists():
        return orjson.loads(f.read_bytes())
    out = {"results": list(api.paginate(url, params))}
    f.write_bytes(orjson.dumps(out))
    return out


def chain(und, cp, d, lo, hi):
    r = cached("/v3/reference/options/contracts", {"underlying_ticker": und, "contract_type": cp, "as_of": str(d),
                                                    "expiration_date.gte": str(d + timedelta(25)),
                                                    "expiration_date.lte": str(d + timedelta(50)),
                                                    "strike_price.gte": round(lo, 2), "strike_price.lte": round(hi, 2), "limit": 1000})
    return r["results"]


def bars(tk, exp):
    r = cached(f"/v2/aggs/ticker/{tk}/range/1/day/{START}/{exp}", {"adjusted": "false", "limit": 50000})
    out = {}
    for b in r["results"]:
        dd = (np.datetime64(b["t"], "ms") - np.timedelta64(4, "h")).astype("datetime64[D]").astype(date)
        out[dd] = b["c"]
    return out


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S, K, T, r, s, cp):
    d1 = (math.log(S / K) + (r + s * s / 2) * T) / (s * math.sqrt(T))
    d2 = d1 - s * math.sqrt(T)
    if cp == "call":
        return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2), ncdf(d1)
    return K * math.exp(-r * T) * ncdf(-d2) - S * ncdf(-d1), ncdf(d1) - 1


def iv_delta(S, K, T, r, px, cp):
    lo, hi = 0.01, 5.0
    if px <= bs(S, K, T, r, lo, cp)[0] or px >= bs(S, K, T, r, hi, cp)[0]:
        return None
    for _ in range(60):
        m = (lo + hi) / 2
        if bs(S, K, T, r, m, cp)[0] > px:
            hi = m
        else:
            lo = m
    return bs(S, K, T, r, m, cp)[1]


def pick(und, cp, d, S, sig, r, delta, kmin=None):
    """Contract with |delta| closest to target among the 12 strikes nearest the analytic estimate."""
    T0 = 35 / 365
    z = 0.524 if delta == 0.30 else 0.842
    k_est = S * math.exp(-z * sig * math.sqrt(T0) + sig * sig * T0 / 2) if cp == "put" else \
        S * math.exp(z * sig * math.sqrt(T0) + sig * sig * T0 / 2)
    lo, hi = (S * 0.5, S * 1.02) if cp == "put" else (max(S * 0.98, kmin or 0), max(S, kmin or 0) * 1.6)
    cs = chain(und, cp, d, lo, hi)
    if not cs:
        return None
    exps = sorted({c["expiration_date"] for c in cs}, key=lambda e: (abs((date.fromisoformat(e) - d).days - 35), e))
    e = exps[0]
    cs = [c for c in cs if c["expiration_date"] == e and (kmin is None or c["strike_price"] >= kmin)]
    cs = sorted(cs, key=lambda c: abs(c["strike_price"] - k_est))[:12]
    best = None
    T = (date.fromisoformat(e) - d).days / 365
    for c in cs:
        b = bars(c["ticker"], e)
        px = b.get(d)
        if not px or px < 0.05:
            continue
        dl = iv_delta(S, c["strike_price"], T, r, px, cp)
        if dl is None:
            continue
        err = abs(abs(dl) - delta)
        if best is None or err < best[0]:
            best = (err, c, px, b)
    return best


def sleeve(und, px, cal, rf, v):
    S_ = px.filter(pl.col("ticker") == und).sort("date")
    S = dict(zip(S_["date"], S_["close"]))
    D = dict(zip(S_["date"], S_["div"].fill_null(0)))
    V = dict(zip(S_["date"], S_["vol"]))
    sp = SPLITS.filter(pl.col("ticker") == und)
    SPL = {a: b for a, b in zip(sp["execution_date"], sp["k"])}
    cash, sh, basis, opt, last_end = 100_000.0, 0.0, None, None, None
    eq, log = [], []
    for i, d in enumerate(cal):
        if d not in S:
            eq.append(eq[-1] if eq else cash)
            continue
        s = S[d]
        if d in SPL:  # forward/reverse split: scale shares, basis and any open contract (OCC-style adjustment)
            k = SPL[d]
            sh *= k
            basis = basis / k if basis else basis
            if opt:
                opt.update(K=opt["K"] / k, q=opt["q"] * k, mark=opt["mark"] / k, fill=opt["fill"] / k, bars={})
        cash *= 1 + rf.get(d, 0.0)
        if sh > 0 and D.get(d, 0) > 0:
            cash += sh * D[d]
        if opt:
            mark = opt["bars"].get(d, opt["mark"])
            opt["mark"] = mark
            exp_day = opt["settle"]
            if d >= exp_day:
                itm = s < opt["K"] if opt["cp"] == "put" else s > opt["K"]
                if itm and opt["cp"] == "put":
                    sh += 100 * opt["q"]
                    cash -= 100 * opt["q"] * opt["K"]
                    basis = opt["K"]
                elif itm:
                    sh -= 100 * opt["q"]
                    cash += 100 * opt["q"] * opt["K"]
                    sh = 0.0 if sh < 1e-6 else sh
                log.append({"und": und, "cp": opt["cp"], "open": opt["d0"], "close": d, "prem": opt["fill"], "K": opt["K"],
                            "S0": opt["S0"], "S1": s, "assigned": itm, "q": opt["q"]})
                opt, last_end = None, d
            elif v["take"] and d in opt["bars"] and d > opt["d0"] and mark <= v["take"] * opt["fill"]:
                cost = mark + max(v["slip"] * mark, 0.02 if v["slip"] else 0)
                cash -= 100 * opt["q"] * cost + 0.65 * opt["q"]
                log.append({"und": und, "cp": opt["cp"], "open": opt["d0"], "close": d, "prem": opt["fill"] - cost, "K": opt["K"],
                            "S0": opt["S0"], "S1": s, "assigned": False, "q": opt["q"]})
                opt, last_end = None, d
        if opt is None and (last_end is None or d > last_end) and d < END - timedelta(20):
            r = rf.get(d, 0.0) * 252
            sig = max((V.get(d) or 0.02) * math.sqrt(252), 0.1)
            if sh > 1e-9:
                kmin = basis if v["basis_floor"] and basis else None
                p = pick(und, "call", d, s, sig, r, v["delta"], kmin)
                q = sh / 100
            else:
                p = pick(und, "put", d, s, sig, r, v["delta"])
                q = cash / (100 * p[1]["strike_price"]) if p else 0
            if p:
                _, c, cpx, b = p
                fill = max(cpx - max(v["slip"] * cpx, 0.02 if v["slip"] else 0), 0.01)
                cash += 100 * q * fill - 0.65 * q
                e = date.fromisoformat(c["expiration_date"])
                settle = max(x for x in cal if x <= e) if e <= cal[-1] else e
                opt = {"cp": c["contract_type"], "K": c["strike_price"], "q": q, "fill": fill, "mark": cpx, "bars": b,
                       "d0": d, "S0": s, "settle": settle}
        mtm = cash + sh * s - (100 * opt["q"] * opt["mark"] if opt else 0)
        eq.append(mtm)
    return np.array(eq), log


def metrics(eq, rf_arr):
    r = np.diff(eq) / eq[:-1]
    ex = r - rf_arr[1:]
    yrs = (len(eq) - 1) / 252
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    return {"CAGR_%": round(((eq[-1] / eq[0]) ** (1 / yrs) - 1) * 100, 1), "vol_%": round(r.std() * math.sqrt(252) * 100, 1),
            "sharpe": round(ex.mean() / ex.std() * math.sqrt(252), 2), "maxDD_%": round(dd * 100, 1)}


def main() -> None:
    d = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "close", "adv20"])
    top = d.filter(pl.col("date") == date(2024, 12, 12), pl.col("type") == "CS", pl.col("close") >= 20,
                   ~pl.col("ticker").is_in(list(EXCLUDE))).sort("adv20", descending=True)["ticker"].head(40).to_list()
    unds = ETFS + top
    px = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "div", "ret_tr", "vol60"]) \
        .filter(pl.col("ticker").is_in(unds), pl.col("date").is_between(START, END)).rename({"vol60": "vol"})
    cal = sorted(px.filter(pl.col("ticker") == "SPY")["date"].to_list())
    y = pl.read_parquet(C.REF_DIR / "treasury_yields.parquet").select("date", "yield_3_month").sort("date")
    rfd = pl.DataFrame({"date": cal}).join_asof(y, on="date", strategy="backward")
    rf = {a: (b or 0) / 100 / 252 for a, b in rfd.iter_rows()}
    rf_arr = np.array([rf[x] for x in cal])
    # buy & hold
    bh = {}
    for u in unds:
        x = pl.DataFrame({"date": cal}).join(px.filter(pl.col("ticker") == u).select("date", "ret_tr"), on="date", how="left")
        r = x["ret_tr"].fill_null(0).to_numpy().copy()
        r[0] = 0
        bh[u] = 100_000 * np.cumprod(1 + r)
    rows, per, logs = [], [], []
    for name, v in VARIANTS.items():
        with ThreadPoolExecutor(16) as ex:
            res = dict(zip(unds, ex.map(lambda u: sleeve(u, px, cal, rf, v), unds)))
        print(name, "done", flush=True)
        tot = sum(res[u][0] for u in top)
        rows.append({"variant": name, "sleeves": "40 stocks", **metrics(tot, rf_arr)})
        etf_tot = sum(res[u][0] for u in ETFS)
        rows.append({"variant": name, "sleeves": "SPY+QQQ+IWM", **metrics(etf_tot, rf_arr)})
        if name.startswith("W1 (35d"):
            for u in unds:
                lg = res[u][1]
                per.append({"und": u, **{"wheel_" + k: vv for k, vv in metrics(res[u][0], rf_arr).items()},
                            **{"bh_" + k: vv for k, vv in metrics(bh[u], rf_arr).items()},
                            "legs": len(lg), "put_assign": sum(1 for l in lg if l["cp"] == "put" and l["assigned"]),
                            "called_away": sum(1 for l in lg if l["cp"] == "call" and l["assigned"])})
                logs += lg
    rows.append({"variant": "Buy & hold", "sleeves": "40 stocks", **metrics(sum(bh[u] for u in top), rf_arr)})
    rows.append({"variant": "Buy & hold", "sleeves": "SPY+QQQ+IWM", **metrics(sum(bh[u] for u in ETFS), rf_arr)})
    tab, pt = pl.DataFrame(rows), pl.DataFrame(per)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(tab)
    print(pt.sort("und"))
    lg = pl.DataFrame(logs)
    lg.write_parquet(common.RESULTS_DIR / "wheel_w1_legs.parquet")
    (common.RESULTS_DIR / "wheel_results.md").write_text(
        f"# Wheel backtest {START} .. {END}\n\n## Portfolio\n\n" + common.to_markdown(tab) + "\n\n## Per underlying (W1)\n\n"
        + common.to_markdown(pt.sort("und")))


if __name__ == "__main__":
    main()
