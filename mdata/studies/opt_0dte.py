"""Same-day-expiry iron condors on SPY/QQQ with minute option bars (results/opt_plan.md, study 3)."""
from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import polars as pl

from .. import config as C
from . import common
from . import optlib as O

UNDS = ["SPY", "QQQ"]
ENTRIES = {"10:00": 600, "14:00": 840}
TARGETS = {"Z1_10d": 0.10, "Z2_20d": 0.20}
WING = 5.0
_U: dict = {}
_L = threading.Lock()


def upx(d):
    with _L:
        if d not in _U:
            f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
            x = pl.read_parquet(f, columns=["ticker", "minute_of_day", "close", "session"]).filter(
                pl.col("ticker").is_in(UNDS), pl.col("session") == "rth") if f.exists() else pl.DataFrame()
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
    ch = O.chain(u, d, d, d)
    if not ch:
        return out
    calls = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "call"}
    puts = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "put"}
    mb = {}

    def bars(t):
        if t not in mb:
            mb[t] = O.minute_bars(t, d, d)
        return mb[t]

    close_s = u_at(u, d, 959)
    if not close_s:
        return out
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
        for zn, tgt in TARGETS.items():
            z = 1.2816 if tgt == 0.10 else 0.8416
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
            if not sel["put"] or not sel["call"]:
                continue
            wp = min(puts, key=lambda k: abs(k - (sel["put"] - WING)))
            wc = min(calls, key=lambda k: abs(k - (sel["call"] + WING)))
            if wp >= sel["put"] or wc <= sel["call"]:
                continue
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
            for slip in (0.0, 0.03, 0.06):
                cash = sum(-sd * O.fill(p, sd, slip, tick=0.01) for (sd, *_), p in zip(legs, e)) - 0.0065 * 4
                settle = cash - sum(-sd * (max(close_s - k, 0) if cp == "call" else max(k - close_s, 0)) for sd, _, k, cp in legs)
                res = {"H": settle}
                last = list(e)
                done = {"S": None, "T": None}
                for m in range(m0 + 1, 959):
                    last = [bars(t).get((d, m), l) for (_, t, _, _), l in zip(legs, last)]
                    liab = sum(-sd * p for (sd, *_), p in zip(legs, last))
                    exitv = cash + sum(sd * O.fill(p, -sd, slip, tick=0.01) for (sd, *_), p in zip(legs, last)) - 0.0065 * 4
                    if done["S"] is None and liab >= 2 * credit_mid:
                        done["S"] = exitv
                    if done["T"] is None and liab <= 0.5 * credit_mid:
                        done["T"] = exitv
                    if done["S"] is not None and done["T"] is not None:
                        break
                res["S"] = done["S"] if done["S"] is not None else settle
                res["T"] = done["T"] if done["T"] is not None else settle
                for xk, v in res.items():
                    out.append({"und": u, "date": d, "entry": en, "struct": zn, "exit": xk, "slip": slip, "pnl": v,
                                "ret": v / risk, "credit": credit_mid, "risk": risk})
    return out


def main():
    px = O.underlying(["SPY"])
    cal = sorted(px.filter(pl.col("ticker") == "SPY", pl.col("date") >= O.START)["date"].to_list())
    rf = O.rf_daily()
    jobs = [(u, d) for u in UNDS for d in cal]
    with ThreadPoolExecutor(24) as ex:
        res = [r for rs in ex.map(lambda j: day(j[0], j[1], rf[j[1]]), jobs) for r in rs]
    r = pl.DataFrame(res).with_columns(half=pl.col("date").map_elements(O.half, return_dtype=pl.String))
    r.write_parquet(common.RESULTS_DIR / "opt_0dte_trades.parquet")
    rows = []
    for k, g in r.group_by("und", "entry", "struct", "exit", "slip", maintain_order=True):
        row = dict(zip(("und", "entry", "struct", "exit", "slip"), k)) | {
            "days": g.height, "mean_ret_on_risk_%": round(g["ret"].mean() * 100, 2), "win": round((g["ret"] > 0).mean(), 3),
            "worst_%": round(g["ret"].min() * 100, 1), "avg_credit_$": round(g["credit"].mean(), 3), "t": O.tstat(g["ret"])}
        for h in ("H1", "H2"):
            gh = g.filter(pl.col("half") == h)
            row[f"{h}_mean_%"] = round(gh["ret"].mean() * 100, 2) if gh.height else None
            row[f"{h}_t"] = O.tstat(gh["ret"])
        rows.append(row)
    t = pl.DataFrame(rows).sort("und", "entry", "struct", "exit", "slip")
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(t)
    (common.RESULTS_DIR / "opt_0dte.md").write_text("# 0DTE iron condors\n\n" + common.to_markdown(t))


if __name__ == "__main__":
    main()
