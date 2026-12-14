"""Protective puts and collars on SPY/QQQ vs buy & hold (results/opt_plan.md, study 4)."""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import polars as pl

from . import common
from . import optlib as O

UNDS = ["SPY", "QQQ"]
STRUCTS = {"P1 put 0.95": [("put", 0.95, 1)], "P2 put 0.90": [("put", 0.90, 1)],
           "C1 collar 0.95/1.05": [("put", 0.95, 1), ("call", 1.05, -1)], "C2 collar 0.95/25d call": [("put", 0.95, 1), ("call", "d25", -1)]}


def open_legs(u, d, s, r, spec, slip):
    ch = O.chain(u, d, d + timedelta(20), d + timedelta(45), k_lo=s * 0.8, k_hi=s * 1.25)
    if not ch:
        return None
    exp = min({c["expiration_date"] for c in ch}, key=lambda e: (abs((date.fromisoformat(e) - d).days - 30), e))
    T = (date.fromisoformat(exp) - d).days / 365
    legs = []
    for cp, k, side in spec:
        book = {c["strike_price"]: c["ticker"] for c in ch if c["expiration_date"] == exp and c["contract_type"] == cp}
        if k == "d25":
            best = None
            for kk in sorted(book, key=lambda x: abs(x - s * 1.04))[:10]:
                p = O.daily_bars(book[kk], exp).get(d)
                dl = O.delta(s, kk, T, r, p, cp) if p else None
                if dl is not None and (best is None or abs(dl - 0.25) < best[0]):
                    best = (abs(dl - 0.25), kk)
            if not best:
                return None
            kk = best[1]
        else:
            kk = min(book, key=lambda x: abs(x - s * k))
        bars = O.daily_bars(book[kk], exp)
        p = bars.get(d)
        if not p:
            return None
        legs.append({"cp": cp, "K": kk, "side": side, "bars": bars, "mark": p, "fill": O.fill(p, side, slip)})
    return exp, legs


def sim(u, px, cal, rf, spec, slip=0.03):
    p = px.filter(pl.col("ticker") == u)
    S, D = dict(zip(p["date"], p["close"])), dict(zip(p["date"], p["div"].fill_null(0)))
    eq, cash, N, legs, settle = [], 0.0, 0.0, None, None
    value = 100_000.0
    for d in cal:
        s = S[d]
        if legs is not None:
            cash *= 1 + rf[d] / 252
            cash += N * D.get(d, 0)
            for lg in legs:
                lg["mark"] = lg["bars"].get(d, lg["mark"])
            if d >= settle:
                for lg in legs:
                    intr = max(s - lg["K"], 0) if lg["cp"] == "call" else max(lg["K"] - s, 0)
                    cash += lg["side"] * intr * N
                legs = None
            value = cash + N * s + (sum(lg["side"] * lg["mark"] * N for lg in legs) if legs else 0)
        if legs is None and d <= O.END - timedelta(20):
            o = open_legs(u, d, s, rf[d], spec, slip)
            if o:
                exp, legs = o
                settle = max(x for x in cal if x <= date.fromisoformat(exp))
                N = value / s
                cash = value - N * s - sum(lg["side"] * lg["fill"] * N for lg in legs) - 0.0065 * N * len(legs)
                value = cash + N * s + sum(lg["side"] * lg["mark"] * N for lg in legs)
        eq.append(value)
    return np.array(eq)


def main():
    px = O.underlying(UNDS)
    cal = sorted(px.filter(pl.col("ticker") == "SPY", pl.col("date") >= O.START)["date"].to_list())
    rf = O.rf_daily()
    rfa = np.array([rf[d] / 252 for d in cal])
    i0, i1 = cal.index(date(2025, 2, 19)), cal.index(date(2025, 4, 8))
    rows = []
    for u in UNDS:
        r = pl.DataFrame({"date": cal}).join(px.filter(pl.col("ticker") == u).select("date", "ret_tr"), on="date", how="left")["ret_tr"] \
            .fill_null(0).to_numpy().copy()
        r[0] = 0
        curves = {"Buy & hold": 100_000 * np.cumprod(1 + r)}
        for name, spec in STRUCTS.items():
            curves[name] = sim(u, px, cal, rf, spec)
        bhc = O.metrics(curves["Buy & hold"], rfa)["CAGR_%"]
        for name, eq in curves.items():
            m = O.metrics(eq, rfa)
            rows.append({"und": u, "strategy": name, **m, "cost_vs_BH_%/yr": round(bhc - m["CAGR_%"], 1),
                         "Feb19-Apr8_2025_%": round((eq[i1] / eq[i0] - 1) * 100, 1),
                         "H1_ret_%": round((eq[cal.index(max(x for x in cal if x <= O.H1_END))] / eq[0] - 1) * 100, 1),
                         "H2_ret_%": round((eq[-1] / eq[cal.index(max(x for x in cal if x <= O.H1_END))] - 1) * 100, 1)})
    t = pl.DataFrame(rows)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print(t)
    (common.RESULTS_DIR / "opt_hedge.md").write_text("# Protective puts and collars\n\n" + common.to_markdown(t))


if __name__ == "__main__":
    main()
