"""Can better exits close the average-winner gap (replica +7% vs Luk's reported +15%)?
Same entries as the base Luk replica; only the exits change. Exploratory: every exit scheme here is
evaluated on data already seen, so the best row is an optimistic upper bound.
Appended to results/microcap_luk.md by `python -m mdata.microcap.luk_exits`.

Part 1 - potential: how far each entry ran (highest high) before its ORIGINAL stop was hit,
  within 60 sessions. No exit rule can capture more than this.
Part 2 - exit grid: partial sales (none; 1/3 or 1/2 at +2R or +3R; 1/3 at +2R and 1/3 at +4R;
  1/4 at +3R, +6R, +10R) x trailing exit on a close below the 9-, 21- or 50-day EMA. Stop moves
  to break-even after the first partial. Same-day cut kept (one row without it).
"""
from __future__ import annotations

import bisect
import itertools

import numpy as np
import polars as pl

from .analysis import md
from .luk import LK, OUT
from .luk_sim import ACCT, PERIODS, Rule, account, bench, entry, load, perf
from .panel import MC

SLIP = 0.001


def daily_with_ema50(daily: dict) -> dict:
    out = {}
    for sid, (dates, a) in daily.items():
        c = a[:, 3]
        e = np.empty_like(c)
        k = 2 / 51
        e[0] = c[0]
        for i in range(1, len(c)):
            e[i] = c[i] * k + e[i - 1] * (1 - k)
        out[sid] = (dates, np.column_stack([a, e]))    # column 8 = ema50
    return out


def manage(e, b, dd, partials, trail_col, cut_day1=True):
    dates, a = dd
    k0 = e["k0"]
    cm0 = a[k0, 6]
    fill, stop = e["fill"] * cm0, e["stop"] * cm0
    targets = [(fill + lv * e["risk"] * cm0, fr) for lv, fr in partials]
    left, nxt = 1.0, 0
    exits, closes = [], {}
    mm, o, h, l, c = (b[:, j] * (cm0 if j else 1) for j in range(5))
    i, d0 = e["i"], dates[k0]

    def take(d, px_open, px_high):
        nonlocal left, nxt, stop
        while nxt < len(targets) and px_high >= targets[nxt][0]:
            t, fr = targets[nxt]
            fr = min(fr, left)
            exits.append((d, fr, max(t, px_open)))
            left -= fr
            nxt += 1
            stop = max(stop, fill)

    if c[i] <= stop:
        return fill, [(d0, 1.0, stop)], {d0: a[k0, 3]}
    for j in range(i + 1, len(b)):
        if o[j] <= stop:
            exits.append((d0, left, o[j])); return fill, exits, {d0: a[k0, 3]}
        if l[j] <= stop:
            exits.append((d0, left, stop)); return fill, exits, {d0: a[k0, 3]}
        take(d0, o[j], h[j])
        if left <= 1e-9:
            return fill, exits, {d0: a[k0, 3]}
    close0 = a[k0, 3]
    closes[d0] = close0
    if cut_day1 and nxt == 0 and close0 < fill:
        exits.append((d0, left, close0)); return fill, exits, closes
    for k in range(k0 + 1, len(dates)):
        ao, ah, al, ac = a[k, 0], a[k, 1], a[k, 2], a[k, 3]
        d = dates[k]
        closes[d] = ac
        if ao <= stop:
            exits.append((d, left, ao)); return fill, exits, closes
        if al <= stop:
            exits.append((d, left, stop)); return fill, exits, closes
        take(d, ao, ah)
        if left <= 1e-9:
            return fill, exits, closes
        if ac < a[k, trail_col] or k == len(dates) - 1:
            exits.append((d, left, ac)); return fill, exits, closes
    exits.append((d0, left, close0))
    return fill, exits, closes


def entries(s, mins, daily):
    out = []
    for row in s.iter_rows(named=True):
        b = mins.get(row["sidx"])
        if b is None:
            continue
        dd = daily[row["sid"]]
        k0 = bisect.bisect_left(dd[0], row["edate"])
        if k0 >= len(dd[0]) or dd[0][k0] != row["edate"]:
            continue
        for kind in ("PB", "BO"):
            if row[kind]:
                e = entry(row, b, kind, Rule())
                if e and "skip" not in e:
                    e.update(k0=k0, row=row, kind=kind)
                    out.append(e)
    return out


def mfe(e, b, dd, horizon=60):
    """Highest price reached (as a multiple of the fill and in R) before the original stop, within horizon sessions."""
    dates, a = dd
    k0 = e["k0"]
    cm0 = a[k0, 6]
    fill, stop = e["fill"], e["stop"]
    hi = fill
    i = e["i"]
    for j in range(i + 1, len(b)):
        if b[j, 3] <= stop:
            return hi / fill - 1, (hi - fill) / e["risk"]
        hi = max(hi, b[j, 2])
    fa, sa, ha = fill * cm0, stop * cm0, hi * cm0
    for k in range(k0 + 1, min(len(dates), k0 + horizon)):
        if a[k, 0] <= sa or a[k, 2] <= sa:
            break
        ha = max(ha, a[k, 1])
    return ha / fa - 1, (ha - fa) / (e["risk"] * cm0)


def main() -> None:
    s, mins, daily = load()
    daily = daily_with_ema50(daily)
    E = entries(s, mins, daily)
    cal = [d for d in pl.read_parquet(MC / "calendar.parquet")["date"].to_list() if s["edate"].min() <= d <= s["edate"].max()]
    _, ro, bil = bench()

    # ---- part 1: potential
    m = pl.DataFrame([dict(zip(("pct", "R"), mfe(e, mins[e["row"]["sidx"]], daily[e["row"]["sid"]]))) |
                      {"y": e["row"]["edate"].year} for e in E])
    pot = []
    for pn, a, z in PERIODS + [("2017-2026", 2017, 2026)]:
        x = m.filter(pl.col("y").is_between(a, z))
        pot.append({"period": pn, "entries": x.height,
                    **{f"reach {k}R %": round(100 * (x["R"] >= k).mean(), 1) for k in (1, 2, 3, 5, 10)},
                    "reach +15% %": round(100 * (x["pct"] >= 0.15).mean(), 1),
                    "reach +30% %": round(100 * (x["pct"] >= 0.30).mean(), 1),
                    "median best gain %": round(100 * x["pct"].median(), 1)})

    # ---- part 2: exit grid
    P = {"none": (), "1/3 @2R": ((2, 1 / 3),), "1/2 @2R": ((2, 0.5),), "1/3 @3R": ((3, 1 / 3),), "1/2 @3R": ((3, 0.5),),
         "1/3 @2R + 1/3 @4R": ((2, 1 / 3), (4, 1 / 3)), "1/4 @3R, 6R, 10R": ((3, 0.25), (6, 0.25), (10, 0.25))}
    TR = {"9 EMA": 4, "21 EMA": 5, "50 EMA": 8}
    combos = [(p, t, True) for p, t in itertools.product(P, TR)] + [("1/3 @3R", "21 EMA", False), ("none", "50 EMA", False)]
    rows = []
    for pname, tname, cut in combos:
        tr = []
        for e in E:
            dd = daily[e["row"]["sid"]]
            fill, exits, closes = manage(e, mins[e["row"]["sidx"]], dd, P[pname], TR[tname], cut)
            net = sum(f * px * (1 - SLIP) for _, f, px in exits) / (fill * (1 + SLIP)) - 1
            rp = e["risk"] / e["fill"]
            tr.append({"skip": None, "date": e["row"]["edate"], "emm": e["emm"], "key": e["row"]["key"],
                       "fill_a": fill, "fill_u": e["fill"], "risk_pct": rp, "exits": exits, "closes": closes,
                       "net": net, "R": net / rp})
        t = pl.DataFrame([{"y": x["date"].year, "net": x["net"], "R": x["R"]} for x in tr])
        w, lo = t.filter(pl.col("net") > 0), t.filter(pl.col("net") <= 0)
        c, _ = account(tr, cal, ro, bil)
        rows.append({"partials": pname, "trail": tname, "same-day cut": "yes" if cut else "no",
                     "win %": round(100 * w.height / t.height, 1), "avg win %": round(100 * w["net"].mean(), 1),
                     "avg loss %": round(100 * lo["net"].mean(), 2), "R / trade": round(t["R"].mean(), 3),
                     **{pn: round(t.filter(pl.col("y").is_between(a, z))["R"].mean(), 3) for pn, a, z in PERIODS},
                     **{f"account {k}": v for k, v in perf(c).items() if k in ("CAGR %", "MaxDD %")}})
        print(rows[-1], flush=True)
    g = pl.DataFrame(rows).sort("R / trade", descending=True)
    L = ["\n## Exits: can the average winner be doubled?\n",
         "Same entries as the base rules (12,762); only the exits change. Exploratory: the best row is chosen "
         "after seeing the data. Net of 0.1% slippage per side; account = $13k cash, 0.5% risk, with commission.\n",
         "### How far the entries ran before their original stop (within 60 sessions)\n",
         md(pl.DataFrame(pot)),
         "\n### Exit grid (sorted by R per trade; period columns are R per trade)\n",
         md(g)]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
