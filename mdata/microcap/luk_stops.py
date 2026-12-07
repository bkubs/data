"""Where should the stop go? Same entries as the Luk replica (every triggered entry, without the
"stop within 0.5 x ADR" filter so the entry set is identical for every stop rule); only the initial
stop changes. Appended to results/microcap_luk.md by `python -m mdata.microcap.luk_stops`.

Stop rules: low of the day at entry (LOD); fixed 1/2/3/5/8/10% below the fill; 0.25-3.0 x ADR below
the fill; the previous day's low; 1 cent under the previous day's 21-day EMA. Risk floored at 0.5%.
Exit styles:
  A  base: same-day cut if below entry, 1/3 at +3R then stop to break-even, close below 9 EMA.
  B  let it work: no same-day cut, no partials, close below 21 EMA (the stop is the only R-based part).
Selection: the best rule per exit style is picked on 2017-2021 (account CAGR, $13k cash, 0.5% risk)
and then reported for 2022-2026, which played no part in the choice.
Also: maximum adverse excursion (how far below the fill a trade went before its exit) for trades
with no stop and exit style B, split by final outcome.
"""
from __future__ import annotations

import bisect

import numpy as np
import polars as pl

from .analysis import md
from .luk import OUT
from .luk_exits import daily_with_ema50, manage
from .luk_sim import Rule, account, bench, entry, load, perf
from .panel import MC

SLIP = 0.001
STOPS = (["LOD"] + [f"{p}%" for p in (1, 2, 3, 5, 8, 10)] + [f"{m} ADR" for m in (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)]
         + ["prior-day low", "under 21 EMA"])
EXITS = {"A base": ((3, 1 / 3),), "B let it work": ()}
EXIT_CFG = {"A base": (4, True), "B let it work": (5, False)}


def entries(s, mins, daily):
    out = []
    r = Rule(maxr=99.0)
    for row in s.iter_rows(named=True):
        b = mins.get(row["sidx"])
        if b is None:
            continue
        dd = daily[row["sid"]]
        k0 = bisect.bisect_left(dd[0], row["edate"])
        if k0 == 0 or k0 >= len(dd[0]) or dd[0][k0] != row["edate"]:
            continue
        a = dd[1]
        for kind in ("PB", "BO"):
            if row[kind]:
                e = entry(row, b, kind, r)
                if e and "skip" not in e:
                    cm0 = a[k0, 6]
                    e.update(k0=k0, row=row, lod=e["stop"], pdl=a[k0 - 1, 2] / cm0, e21=a[k0 - 1, 5] / cm0)
                    out.append(e)
    return out


def stop_price(e, rule):
    f = e["fill"]
    if rule == "LOD":
        st = e["lod"]
    elif rule.endswith("%"):
        st = f * (1 - float(rule[:-1]) / 100)
    elif rule.endswith("ADR"):
        st = f * (1 - float(rule.split()[0]) * e["row"]["adr"])
    elif rule == "prior-day low":
        st = e["pdl"] - 0.01
    else:
        st = e["e21"] - 0.01
    return min(st, f * 0.995)


def run(E, mins, daily, rule, ex):
    trail, cut = EXIT_CFG[ex]
    tr = []
    for e in E:
        st = stop_price(e, rule)
        if st <= 0:
            continue
        e2 = {**e, "stop": st, "risk": e["fill"] - st}
        fill, exits, closes = manage(e2, mins[e["row"]["sidx"]], daily[e["row"]["sid"]], EXITS[ex], trail, cut)
        net = sum(f * px * (1 - SLIP) for _, f, px in exits) / (fill * (1 + SLIP)) - 1
        rp = e2["risk"] / e["fill"]
        tr.append({"skip": None, "date": e["row"]["edate"], "emm": e["emm"], "key": e["row"]["key"], "fill_a": fill,
                   "fill_u": e["fill"], "risk_pct": rp, "exits": exits, "closes": closes, "net": net, "R": net / rp})
    return tr


def mae(E, mins, daily):
    rows = []
    for e in E:
        dd = daily[e["row"]["sid"]]
        dates, a = dd
        e2 = {**e, "stop": 0.0001 * e["fill"], "risk": e["fill"] * 0.9999}
        fill, exits, _ = manage(e2, mins[e["row"]["sidx"]], dd, (), 5, False)
        net = sum(f * px for _, f, px in exits) / fill - 1
        b = mins[e["row"]["sidx"]]
        lo = b[e["i"] + 1:, 3].min() if len(b) > e["i"] + 1 else e["fill"]
        lo_a = lo * a[e["k0"], 6]
        k1 = bisect.bisect_left(dates, exits[-1][0])
        if k1 > e["k0"]:
            lo_a = min(lo_a, a[e["k0"] + 1:k1 + 1, 2].min())
        m = lo_a / fill - 1
        rows.append({"net": net, "mae": m, "mae_adr": m / e["row"]["adr"], "lod_dist": (e["fill"] - e["lod"]) / e["fill"]})
    return pl.DataFrame(rows)


def main() -> None:
    s, mins, daily = load()
    daily = daily_with_ema50(daily)
    E = entries(s, mins, daily)
    cal_all = [d for d in pl.read_parquet(MC / "calendar.parquet")["date"].to_list() if s["edate"].min() <= d <= s["edate"].max()]
    _, ro, bil = bench()
    rows = []
    for ex in EXITS:
        for rule in STOPS:
            tr = run(E, mins, daily, rule, ex)
            t = pl.DataFrame([{"y": x["date"].year, "net": x["net"], "R": x["R"], "rp": x["risk_pct"]} for x in tr])
            res = {"exit": ex, "stop": rule, "trades": t.height, "stop % (median)": round(100 * t["rp"].median(), 2),
                   "win %": round(100 * (t["net"] > 0).mean(), 1),
                   "avg win %": round(100 * t.filter(pl.col("net") > 0)["net"].mean(), 1),
                   "avg loss %": round(100 * t.filter(pl.col("net") <= 0)["net"].mean(), 2),
                   "R 2017-21": round(t.filter(pl.col("y") <= 2021)["R"].mean(), 3),
                   "R 2022-26": round(t.filter(pl.col("y") >= 2022)["R"].mean(), 3)}
            for lab, a, z in (("2017-21", 2017, 2021), ("2022-26", 2022, 2026)):
                cal = [d for d in cal_all if a <= d.year <= z]
                c, _ = account([x for x in tr if a <= x["date"].year <= z], cal, ro, bil)
                p = perf(c)
                res[f"CAGR {lab} %"] = p["CAGR %"]
                res[f"MaxDD {lab} %"] = p["MaxDD %"]
            rows.append(res)
            print(res, flush=True)
    g = pl.DataFrame(rows)
    picks = []
    for ex in EXITS:
        x = g.filter(pl.col("exit") == ex).sort("CAGR 2017-21 %", descending=True)
        best = x.row(0, named=True)
        picks.append(f"**{ex}:** best on 2017-21 = {best['stop']} ({best['CAGR 2017-21 %']:+.1f}%/yr); in 2022-26 it made "
                     f"{best['CAGR 2022-26 %']:+.1f}%/yr (rank {x['CAGR 2022-26 %'].rank(descending=True).to_list()[0]:.0f} "
                     f"of {x.height} stop rules in that period).")
    m = mae(E, mins, daily)
    out = []
    for lab, f in (("all trades", pl.lit(True)), ("ended >= +20%", pl.col("net") >= 0.2), ("ended +5% to +20%", pl.col("net").is_between(0.05, 0.2)),
                   ("ended -5% to +5%", pl.col("net").is_between(-0.05, 0.05)), ("ended < -5%", pl.col("net") < -0.05)):
        x = m.filter(f)
        out.append({"outcome (no stop, 21-EMA trail)": lab, "trades": x.height,
                    **{f"dipped below -{k}% first": round(100 * (x["mae"] <= -k / 100).mean(), 1) for k in (1, 2, 3, 5, 8)},
                    "below 1 ADR %": round(100 * (x["mae_adr"] <= -1).mean(), 1),
                    "below LOD %": round(100 * (x["mae"] <= -x["lod_dist"]).mean(), 1),
                    "median dip %": round(100 * x["mae"].median(), 2)})
    L = ["\n## Stop placement: which initial stop is best?\n",
         "Same 15k+ entries for every rule (no stop-width filter); only the initial stop changes. Account = $13k cash, "
         "0.5% risk per trade (wider stop = smaller position), 50% cap per position, commission, 0.1% slippage.\n",
         md(g), "", *picks,
         "\n### How far trades went against the entry before their exit (no stop, 21-EMA trail)\n",
         "A stop at a given distance would have cut off the share of trades shown, including future winners.\n",
         md(pl.DataFrame(out))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
