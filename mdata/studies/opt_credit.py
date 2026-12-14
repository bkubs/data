"""30-60 DTE credit structures with a weekly ladder, plus the VRP filter (results/opt_plan.md, studies 2 and 5).

python -m mdata.studies.opt_credit
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np
import polars as pl

from . import common
from . import optlib as O

UNDS = ["SPY", "QQQ", "IWM"]
STRUCT = ["S1_put_spread", "S2_strangle", "S3_iron_condor", "S4_short_put"]
MGMT = ["M0_expiry", "M1_50pct_21dte", "M2_M1_plus_stop"]
CAP, RISK_PER = 100_000.0, 12_500.0
Z = {0.20: 0.842, 0.16: 0.994}


def nearest(ks, x):
    return min(ks, key=lambda k: abs(k - x)) if ks else None


def build_trades(u: str, px: pl.DataFrame, cal: list, rf: dict) -> list[dict]:
    p = px.filter(pl.col("ticker") == u).sort("date")
    S = dict(zip(p["date"], p["close"]))
    lr = np.log(p["close"].to_numpy())
    rv = {d: float(np.std(np.diff(lr[max(0, i - 20):i + 1])) * math.sqrt(252)) for i, d in enumerate(p["date"]) if i >= 21}
    weeks, seen = [], set()
    for d in cal:
        wk = d.isocalendar()[:2]
        if wk not in seen and d <= O.END - timedelta(30):
            seen.add(wk)
            weeks.append(d)
    out = []
    for d in weeks:
        s, r = S[d], rf.get(d, 0.04)
        ch = O.chain(u, d, d + timedelta(30), d + timedelta(60), k_lo=s * 0.7, k_hi=s * 1.3)
        if not ch:
            continue
        exp = min({c["expiration_date"] for c in ch}, key=lambda e: (abs((date.fromisoformat(e) - d).days - 45), e))
        T = (date.fromisoformat(exp) - d).days / 365
        calls = {c["strike_price"]: c["ticker"] for c in ch if c["expiration_date"] == exp and c["contract_type"] == "call"}
        puts = {c["strike_price"]: c["ticker"] for c in ch if c["expiration_date"] == exp and c["contract_type"] == "put"}
        sig = max(rv.get(d, 0.15), 0.08)
        bars = {}

        def b(t):
            if t not in bars:
                bars[t] = O.daily_bars(t, exp)
            return bars[t]

        def pick(cp, target):
            book = puts if cp == "put" else calls
            z = Z[target]
            est = s * math.exp((-z if cp == "put" else z) * sig * 1.15 * math.sqrt(T))
            cands = sorted(book, key=lambda k: abs(k - est))[:8]
            best = None
            for k in cands:
                pr = b(book[k]).get(d)
                if not pr or pr < 0.05:
                    continue
                dl = O.delta(s, k, T, r, pr, cp)
                if dl is None:
                    continue
                if best is None or abs(abs(dl) - target) < best[0]:
                    best = (abs(abs(dl) - target), k)
            return best[1] if best else None

        katm = nearest(sorted(set(calls) & set(puts)), s)
        iv_atm = None
        if katm:
            ivs = [O.iv(s, katm, T, r, b(bk[katm]).get(d) or 0, cp) for cp, bk in (("call", calls), ("put", puts))]
            ivs = [x for x in ivs if x]
            iv_atm = sum(ivs) / len(ivs) if ivs else None
        kp20, kp16, kc16 = pick("put", 0.20), pick("put", 0.16), pick("call", 0.16)
        legsets = {}
        if kp20:
            w = nearest([k for k in puts if k < kp20], kp20 - 0.03 * s)
            if w:
                legsets["S1_put_spread"] = ([(-1, puts[kp20], kp20, "put"), (1, puts[w], w, "put")], kp20 - w)
            legsets["S4_short_put"] = ([(-1, puts[kp20], kp20, "put")], None)
        if kp16 and kc16:
            legsets["S2_strangle"] = ([(-1, puts[kp16], kp16, "put"), (-1, calls[kc16], kc16, "call")], None)
            wp = nearest([k for k in puts if k < kp16], kp16 - 0.03 * s)
            wc = nearest([k for k in calls if k > kc16], kc16 + 0.03 * s)
            if wp and wc:
                legsets["S3_iron_condor"] = ([(-1, puts[kp16], kp16, "put"), (-1, calls[kc16], kc16, "call"),
                                              (1, puts[wp], wp, "put"), (1, calls[wc], wc, "call")], max(kp16 - wp, wc - kc16))
        for st, (legs, width) in legsets.items():
            e = [b(t).get(d) for _, t, _, _ in legs]
            if not all(e):
                continue
            out.append({"und": u, "d0": d, "exp": exp, "S0": s, "struct": st, "legs": legs, "width": width,
                        "marks": [b(t) for _, t, _, _ in legs], "e": e, "ivrv": (iv_atm / rv[d]) if iv_atm and d in rv else None})
    return out


def run_trade(t: dict, S: dict, cal: list, mg: str, slip: float) -> tuple[list, dict]:
    """Daily P&L path per unit (1 share-equivalent per leg) and a summary."""
    legs, e = t["legs"], t["e"]
    credit_mid = sum(-sd * p for (sd, _, _, _), p in zip(legs, e))
    cash = sum(-sd * O.fill(p, sd, slip) for (sd, _, _, _), p in zip(legs, e)) - 0.0065 * len(legs)
    exp = date.fromisoformat(t["exp"])
    settle = max(x for x in cal if x <= exp)
    days = [x for x in cal if t["d0"] <= x <= settle]
    last = list(e)
    path, prev_val = [], 0.0  # value = cash - liability; entry costs show up on day 0
    exit_day, final = None, None
    for x in days:
        last = [m.get(x, l) for m, l in zip(t["marks"], last)]
        liab = sum(-sd * p for (sd, _, _, _), p in zip(legs, last))
        if x == settle:
            s = S[x]
            liab = sum(-sd * (max(s - k, 0) if cp == "call" else max(k - s, 0)) for sd, _, k, cp in legs)
            final, exit_day = cash - liab, x
        elif mg != "M0_expiry" and x > t["d0"] and all(x in m for m in t["marks"]):  # manage only on fresh prints
            dte = (exp - x).days
            stop = mg == "M2_M1_plus_stop" and liab - credit_mid >= 2 * credit_mid
            if liab <= 0.5 * credit_mid or dte <= 21 or stop:
                final = cash + sum(sd * O.fill(p, -sd, slip) for (sd, _, _, _), p in zip(legs, last)) - 0.0065 * len(legs)
                exit_day = x
        val = final if final is not None else cash - liab
        path.append((x, val - prev_val))
        prev_val = val
        if final is not None:
            break
    if t["struct"] in ("S1_put_spread", "S3_iron_condor"):
        risk = max(t["width"] - credit_mid, 0.05)
    elif t["struct"] == "S2_strangle":
        risk = 0.2 * t["S0"]
    else:
        risk = t["legs"][0][2]
    return path, {"und": t["und"], "d0": t["d0"], "struct": t["struct"], "mgmt": mg, "slip": slip, "pnl": final if final is not None else prev_val,
                  "risk": risk, "ret": (final if final is not None else prev_val) / risk, "ivrv": t["ivrv"], "exit": exit_day}


def main():
    px = O.underlying(UNDS + ["SPY"])
    cal = sorted(px.filter(pl.col("ticker") == "SPY", pl.col("date") >= O.START)["date"].to_list())
    rf = O.rf_daily()
    rfa = np.array([rf[d] / 252 for d in cal])
    with ThreadPoolExecutor(3) as ex:
        trades = dict(zip(UNDS, ex.map(lambda u: build_trades(u, px, cal, rf), UNDS)))
    print({u: len(v) for u, v in trades.items()}, flush=True)
    Smap = {u: dict(zip(*px.filter(pl.col("ticker") == u).select("date", "close").to_dict(as_series=False).values())) for u in UNDS}
    bh = {}
    for u in UNDS:
        r = pl.DataFrame({"date": cal}).join(px.filter(pl.col("ticker") == u).select("date", "ret_tr"), on="date", how="left")["ret_tr"] \
            .fill_null(0).to_numpy().copy()
        r[0] = 0
        bh[u] = CAP * np.cumprod(1 + r)
    idx = {d: i for i, d in enumerate(cal)}
    base = CAP * np.cumprod(1 + np.r_[0, rfa[1:]])
    half_mask = {"H1": np.array([d <= O.H1_END for d in cal]), "H2": np.array([d > O.H1_END for d in cal])}
    rows, per_trade = [], []
    combos = [(u, st, mg, 0.03, False) for u in UNDS for st in STRUCT for mg in MGMT] + \
             [(u, st, mg, 0.03, True) for u in UNDS for st in STRUCT for mg in MGMT] + \
             [("SPY", "S3_iron_condor", "M1_50pct_21dte", s, False) for s in (0.0, 0.06)]
    for u, st, mg, slip, filt in combos:
        pnl = np.zeros(len(cal))
        n = 0
        for t in trades[u]:
            if t["struct"] != st or (filt and not (t["ivrv"] and t["ivrv"] >= 1.1)):
                continue
            path, summ = run_trade(t, Smap[u], cal, mg, slip)
            k = RISK_PER / summ["risk"]
            pnl[idx[path[-1][0]]] += k * summ["pnl"]  # realized basis: last-trade marks are too stale for daily MTM
            n += 1
            if not filt:
                per_trade.append(summ)
        eq = base + np.cumsum(pnl)
        row = {"und": u, "struct": st, "mgmt": mg, "slip": slip, "vrp_filter": filt, "trades": n, **O.metrics(eq, rfa)}
        for h, m in half_mask.items():
            ii = np.flatnonzero(m)
            row[f"{h}_excess_%/yr"] = round(pnl[ii].sum() / CAP * 252 / len(ii) * 100, 1)
            dr = pnl[ii] / CAP
            row[f"{h}_sharpe"] = round(dr.mean() / dr.std() * math.sqrt(252), 2) if dr.std() > 0 else None
        rows.append(row)
    for u in UNDS:
        row = {"und": u, "struct": "BUY & HOLD", "mgmt": "", "slip": 0.0, "vrp_filter": False, "trades": 0, **O.metrics(bh[u], rfa)}
        for h, m in half_mask.items():
            ii = np.flatnonzero(m)
            dr = np.diff(bh[u][ii]) / bh[u][ii][:-1] - rfa[ii][1:]
            row[f"{h}_excess_%/yr"] = round(dr.mean() * 252 * 100, 1)
            row[f"{h}_sharpe"] = round(dr.mean() / dr.std() * math.sqrt(252), 2)
        rows.append(row)
    tab = pl.DataFrame(rows)
    pt = pl.DataFrame(per_trade)
    pt.write_parquet(common.RESULTS_DIR / "opt_credit_trades.parquet")
    ptm = pt.with_columns(mo=pl.col("d0").dt.truncate("1mo"), half=pl.col("d0").map_elements(O.half, return_dtype=pl.String))
    prow = []
    for k_, g in ptm.group_by("und", "struct", "mgmt", "slip", maintain_order=True):
        r_ = dict(zip(("und", "struct", "mgmt", "slip"), k_)) | {"n": g.height, "mean_ret_on_risk_%": round(g["ret"].mean() * 100, 2),
             "win": round((g["ret"] > 0).mean(), 3), "worst_%": round(g["ret"].min() * 100, 1),
             "t_monthly": O.tstat(g.group_by("mo").agg(pl.col("ret").mean())["ret"])}
        for h in ("H1", "H2"):
            gh = g.filter(pl.col("half") == h)
            r_[f"{h}_mean_%"] = round(gh["ret"].mean() * 100, 2)
            r_[f"{h}_t"] = O.tstat(gh.group_by("mo").agg(pl.col("ret").mean())["ret"])
        prow.append(r_)
    ptab = pl.DataFrame(prow).sort("und", "struct", "mgmt", "slip")
    vrp = pt.filter(pl.col("slip") == 0.03, pl.col("ivrv").is_not_null()).with_columns(hi=pl.col("ivrv") >= 1.1) \
        .group_by("und", "struct", "mgmt", "hi").agg(pl.len().alias("n"), (pl.col("ret").mean() * 100).round(2).alias("mean_ret_on_risk_%"),
                                                     (pl.col("ret") > 0).mean().round(3).alias("win")).sort("und", "struct", "mgmt", "hi")
    pl.Config.set_tbl_rows(120)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    print(tab)
    print(ptab)
    print(vrp.filter(pl.col("mgmt") == "M1_50pct_21dte"))
    (common.RESULTS_DIR / "opt_credit.md").write_text("# Credit structures (30-60 DTE weekly ladder) + VRP filter\n\nPortfolio on realized basis (P&L booked at exit).\n\n" + common.to_markdown(tab) + "\n\n## Per trade (return on risk capital)\n\n" + common.to_markdown(ptab)
                                                     + "\n\n## Per-trade by IV/RV cohort\n\n" + common.to_markdown(vrp))


if __name__ == "__main__":
    main()
