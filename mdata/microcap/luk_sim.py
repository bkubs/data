"""Simulation and report for luk.py (rules in that module's docstring)."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import polars as pl

from .analysis import md
from .luk import LK, OUT
from .panel import MC

ACCT = 13_000.0
PERIODS = [("2017-2020", 2017, 2020), ("2021-2023", 2021, 2023), ("2024-2026", 2024, 2026)]


@dataclass(frozen=True)
class Rule:
    maxr: float = 0.5        # stop must be within maxr x ADR of the fill
    trail: str = "ema9"      # or "ema21"
    cut_day1: bool = True    # sell at the close of day 1 when below entry and no partial taken
    part_r: float = 3.0      # sell 1/3 at +part_r R
    slip: float = 0.001


# ------------------------------------------------------------------ data
def load():
    s = pl.read_parquet(LK / "setups.parquet").filter(pl.col("edate") >= pl.date(2017, 1, 3))
    m = pl.concat([pl.read_parquet(f) for f in sorted(LK.glob("min_*.parquet"))])
    ts = pl.from_epoch("t", time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York")
    m = m.with_columns(ts.dt.hour().cast(pl.Int32).mul(60).add(ts.dt.minute().cast(pl.Int32)).alias("mm")) \
        .filter(pl.col("mm").is_between(570, 959)).sort("sidx", "t")
    mins = {int(k): g.select("mm", "o", "h", "l", "c").to_numpy().astype(float)
            for (k,), g in m.group_by("sidx", maintain_order=True)}
    sids = set(s["sid"].to_list())
    d = pl.read_parquet(LK / "daily.parquet").filter(pl.col("sid").is_in(list(sids))).sort("sid", "date")
    d = d.with_columns([pl.col(c).mul(pl.col("cm")).alias("a" + c) for c in ("open", "high", "low")])
    daily = {}
    for (sid,), g in d.group_by("sid", maintain_order=True):
        daily[sid] = (g["date"].to_list(), g.select("aopen", "ahigh", "alow", "aclose", "ema9", "ema21", "cm", "close")
                      .to_numpy().astype(float))
    return s, mins, daily


# ------------------------------------------------------------------ one trade
def entry(row: dict, b: np.ndarray, kind: str, r: Rule):
    mm, o, h, l, c = b[:, 0], b[:, 1], b[:, 2], b[:, 3], b[:, 4]
    orb = mm < 575
    if not orb.any() or mm[0] > 572:
        return None
    trig = h[orb].max() + 0.01
    trig = max(trig, (row["ema9_u"] if kind == "PB" else row["hh10_u"]) + 0.01)
    cand = np.where((mm >= 575) & (mm <= 930) & (h >= trig))[0]
    if not len(cand):
        return None
    i = cand[0]
    fill = max(trig, o[i])
    stop = l[:i].min() - 0.01
    risk = fill - stop
    if risk > r.maxr * row["adr"] * fill:
        return {"skip": "stop too wide"}
    risk = max(risk, 0.005 * fill)
    return {"i": i, "fill": fill, "stop": fill - risk, "risk": risk, "emm": int(mm[i])}


def manage(e: dict, b: np.ndarray, dd, r: Rule):
    """Returns (exits: list of (date, fraction, price_adj)), closes: {date: close_adj}, all in adjusted units,
    plus the entry price in adjusted units."""
    dates, a = dd
    k0 = e["k0"]                       # row of the entry day in the daily arrays
    cm0 = a[k0, 6]
    fill, stop, tgt = e["fill"] * cm0, e["stop"] * cm0, (e["fill"] + r.part_r * e["risk"]) * cm0
    left, part = 1.0, False
    exits, closes = [], {}
    # day 1 on minute bars (converted to adjusted units)
    mm, o, h, l, c = (b[:, j] * (cm0 if j else 1) for j in range(5))
    i = e["i"]
    d0 = dates[k0]
    done = False
    if c[i] <= stop:
        exits.append((d0, 1.0, stop)); done = True
    else:
        for j in range(i + 1, len(b)):
            if o[j] <= stop:
                exits.append((d0, left, o[j])); done = True; break
            if l[j] <= stop:
                exits.append((d0, left, stop)); done = True; break
            if not part and (o[j] >= tgt or h[j] >= tgt):
                exits.append((d0, left / 3, max(tgt, o[j]))); left -= left / 3; part = True
                stop = max(stop, fill)
    close0 = a[k0, 3]
    if not done and r.cut_day1 and not part and close0 < fill:
        exits.append((d0, left, close0)); done = True
    closes[d0] = close0
    if done:
        return fill, exits, closes
    ti = 4 if r.trail == "ema9" else 5
    for k in range(k0 + 1, len(dates)):
        ao, ah, al, ac = a[k, 0], a[k, 1], a[k, 2], a[k, 3]
        d = dates[k]
        closes[d] = ac
        if ao <= stop:
            exits.append((d, left, ao)); return fill, exits, closes
        if al <= stop:
            exits.append((d, left, stop)); return fill, exits, closes
        if not part and ah >= tgt:
            exits.append((d, left / 3, max(tgt, ao))); left -= left / 3; part = True
            stop = max(stop, fill)
        if ac < a[k, ti] or k == len(dates) - 1:
            exits.append((d, left, ac)); return fill, exits, closes
    exits.append((d0, left, close0))   # series ends on the entry day
    return fill, exits, closes


def trades(s: pl.DataFrame, mins: dict, daily: dict, r: Rule) -> list[dict]:
    out = []
    for row in s.iter_rows(named=True):
        b = mins.get(row["sidx"])
        if b is None:
            continue
        dd = daily[row["sid"]]
        import bisect
        k0 = bisect.bisect_left(dd[0], row["edate"])
        if k0 >= len(dd[0]) or dd[0][k0] != row["edate"]:
            continue
        for kind in ("PB", "BO"):
            if not row[kind]:
                continue
            e = entry(row, b, kind, r)
            if e is None or "skip" in e:
                out.append({"kind": kind, "date": row["edate"], "skip": "no trigger" if e is None else e["skip"]})
                continue
            e["k0"] = k0
            fill, exits, closes = manage(e, b, dd, r)
            sold = sum(f for _, f, _ in exits)
            gross = sum(f * p for _, f, p in exits) / fill - 1
            net = sum(f * p * (1 - r.slip) for _, f, p in exits) / (fill * (1 + r.slip)) - 1
            out.append({"kind": kind, "date": row["edate"], "skip": None, "key": row["key"], "ticker": row["eticker"],
                        "emm": e["emm"], "fill_u": e["fill"], "risk_pct": e["risk"] / e["fill"], "gross": gross,
                        "net": net, "R": net / (e["risk"] / e["fill"]), "exit_date": exits[-1][0],
                        "hold": bisect.bisect_left(dd[0], exits[-1][0]) - k0 + 1, "sold": sold,
                        "fill_a": fill, "exits": exits, "closes": closes, "qbest": row["qbest"]})
    return out


# ------------------------------------------------------------------ stats
def trade_stats(t: pl.DataFrame) -> dict:
    if t.height == 0:
        return {"trades": 0}
    w, lo = t.filter(pl.col("net") > 0), t.filter(pl.col("net") <= 0)
    dm = t.group_by("date").agg(pl.col("R").mean())["R"].to_numpy()
    tt = dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm))) if len(dm) > 2 else np.nan
    return {"trades": t.height, "win %": round(100 * w.height / t.height, 1),
            "avg win %": round(100 * w["net"].mean(), 1) if w.height else None,
            "avg loss %": round(100 * lo["net"].mean(), 2) if lo.height else None,
            "stop % (median)": round(100 * t["risk_pct"].median(), 2),
            "net % / trade": round(100 * t["net"].mean(), 2), "R / trade": round(t["R"].mean(), 3),
            "t (days)": round(tt, 2), ">= +20 %": round(100 * (t["net"] >= 0.2).mean(), 1),
            "hold days (median)": int(t["hold"].median()), "cut day 1 %": round(100 * (t["hold"] == 1).mean(), 1)}


# ------------------------------------------------------------------ account
def bench():
    g = pl.scan_parquet(str(MC / "grouped" / "*.parquet")).filter(pl.col("ticker").is_in(["QQQ", "SPY"])) \
        .select("ticker", "date", "close").collect().sort("date")
    q = g.filter(pl.col("ticker") == "QQQ").with_columns(pl.col("close").ewm_mean(span=21, adjust=False).alias("e21"))
    risk_on = dict(zip(q["date"].to_list(), (q["close"] > q["e21"]).to_list()))
    b = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "BIL").sort("date")
    bil = dict(zip(b["date"].to_list(), (b["tr"] / b["tr"].shift(1) - 1).fill_null(0).to_list()))
    return g, risk_on, bil


def account(tr: list[dict], cal: list, risk_on: dict, bil: dict, risk=0.005, max_exp=1.0, cap=0.5,
            regime=False, slip=0.001) -> tuple[pl.DataFrame, int]:
    by_day = {}
    for t in tr:
        if t["skip"] is None:
            by_day.setdefault(t["date"], []).append(t)
    prev_day = {d: cal[i - 1] for i, d in enumerate(cal) if i}
    cash, pos = ACCT, {}          # pos: id -> [units, trade, left]
    eq_prev, mv_prev, curve, n = ACCT, 0.0, [], 0
    for d in cal:
        cap_left = max_exp * eq_prev - mv_prev
        ok = not regime or risk_on.get(prev_day.get(d), True)
        held = {p[1]["key"] for p in pos.values()}
        for t in sorted(by_day.get(d, []), key=lambda x: x["emm"]) if ok else []:
            if t["key"] in held:
                continue
            fa = t["fill_a"]
            units = min(risk * eq_prev / (t["risk_pct"] * fa), cap * eq_prev / fa, cap_left / fa)
            if units * fa < 500:
                continue
            sh = units * fa / t["fill_u"]
            cash -= units * fa * (1 + slip) + max(0.35, 0.0035 * sh)
            cap_left -= units * fa
            pos[id(t)] = [units, t, 1.0, sh, fa]
            held.add(t["key"])
            n += 1
        mv = 0.0
        for pid in list(pos):
            units, t, left, sh, last = pos[pid]
            for ed, f, p in t["exits"]:
                if ed == d:
                    cash += units * f * p * (1 - slip) - max(0.35, 0.0035 * sh * f)
                    left -= f
            if left <= 1e-9:
                del pos[pid]
                continue
            pos[pid][2] = left
            pos[pid][4] = last = t["closes"].get(d, last)
            mv += units * left * last
        r_b = bil.get(d, 0.0)
        cash *= 1 + (r_b if cash > 0 else r_b + 0.015 / 252)
        eq = cash + mv
        curve.append((d, eq))
        eq_prev, mv_prev = eq, mv
        if eq <= 0:
            break
    return pl.DataFrame(curve, schema=["date", "eq"], orient="row"), n


def perf(c: pl.DataFrame) -> dict:
    e = np.r_[ACCT, c["eq"].to_numpy()]
    yrs = (c["date"][-1] - c["date"][0]).days / 365.25
    r = np.diff(e) / e[:-1]
    return {"end $": int(e[-1]), "CAGR %": round(100 * ((max(e[-1], 1) / ACCT) ** (1 / yrs) - 1), 1),
            "MaxDD %": round(100 * (e / np.maximum.accumulate(e) - 1).min(), 1),
            "Sharpe": round(np.sqrt(252) * r.mean() / r.std(), 2) if r.std() > 0 else 0}


def yearly(c: pl.DataFrame) -> dict:
    y = c.with_columns(pl.col("date").dt.year().alias("y")).group_by("y").agg(pl.col("eq").last()).sort("y")
    e = np.r_[ACCT, y["eq"].to_numpy()]
    return {str(k): round(100 * (e[i + 1] / e[i] - 1), 1) for i, k in enumerate(y["y"].to_list())}


def main() -> None:
    s, mins, daily = load()
    cal = pl.read_parquet(MC / "calendar.parquet")["date"].to_list()
    cal = [d for d in cal if d >= s["edate"].min() and d <= s["edate"].max()]
    g, risk_on, bil = bench()
    base = Rule()
    variants = {"base": base, "stop up to 1.0 x ADR": replace(base, maxr=1.0), "trail 21 EMA": replace(base, trail="ema21"),
                "no same-day cut": replace(base, cut_day1=False), "partial at +2R": replace(base, part_r=2.0),
                "slippage 0.25%": replace(base, slip=0.0025)}
    T = {k: trades(s, mins, daily, r) for k, r in variants.items()}
    L = ["# Mechanical Martin Luk-style momentum swing trading, 2017-2026\n",
         "Rules: docstring of `mdata/microcap/luk.py` (fixed before results were seen). Daily data: all U.S. common "
         "stocks including delisted ones; entries and the entry day on one-minute bars.\n"]
    allt = pl.DataFrame([{k: v for k, v in t.items() if k not in ("exits", "closes")} for t in T["base"]])
    sk = allt.group_by("kind", "skip").len().sort("kind", "skip")
    L.append("Setup days and what happened on the entry day (base rules): " + "; ".join(
        f"{k} {('entered' if s_ is None else s_)} {n:,}" for k, s_, n in sk.iter_rows()) + ".\n")

    def df(tr):
        return pl.DataFrame([{k: v for k, v in t.items() if k not in ("exits", "closes")} for t in tr if t["skip"] is None]) \
            .with_columns(pl.col("date").dt.year().alias("y"))
    L.append("## Per trade (net of slippage, before commission)\n")
    L.append("For comparison, the reported 2024 numbers for Luk himself: 23% winners, average win +15%, average loss -3%.\n")
    out = []
    for name, tr in T.items():
        t = df(tr)
        for kind in ("PB", "BO", "all"):
            for pn, a, z in PERIODS + [("2017-2026", 2017, 2026)]:
                x = t.filter(pl.col("y").is_between(a, z) & ((pl.col("kind") == kind) if kind != "all" else pl.lit(True)))
                if name != "base" and (kind != "all" or pn != "2017-2026"):
                    continue
                out.append({"rules": name, "setup": kind, "period": pn, **trade_stats(x)})
    L.append(md(pl.DataFrame(out)))
    tb = df(T["base"])
    L.append("\nBy year (base, all setups):\n")
    L.append(md(pl.DataFrame([{"year": y, **trade_stats(tb.filter(pl.col("y") == y))} for y in range(2017, 2027)])))
    L.append("\nLargest winners (base): " + ", ".join(
        f"{r['ticker']} {r['date']} {100*r['net']:+.0f}%" for r in tb.sort("net", descending=True).head(10).iter_rows(named=True)) + "\n")
    top = tb.sort("net", descending=True)
    k = max(1, int(0.05 * tb.height))
    L.append(f"Mean net % per trade without the best 5% of trades ({k}): "
             f"{100 * top.tail(tb.height - k)['net'].mean():.2f}% (all trades: {100 * tb['net'].mean():.2f}%).\n")

    L.append("\n## $13k account (commission, margin interest, T-bill interest on cash)\n")
    confs = [("base: 0.5% risk, cash account", dict()),
             ("0.5% risk, 2x margin", dict(max_exp=2.0)),
             ("1% risk, cash", dict(risk=0.01)),
             ("1% risk, 2x margin", dict(risk=0.01, max_exp=2.0)),
             ("0.5% risk, cash, QQQ > 21 EMA filter", dict(regime=True)),
             ("0.5% risk, 2x margin, QQQ filter", dict(max_exp=2.0, regime=True))]
    out, curves = [], {}
    for name, kw in confs:
        c, n = account(T["base"], cal, risk_on, bil, **kw)
        curves[name] = c
        out.append({"account": name, "trades taken": n, **perf(c)})
    for name in ("slippage 0.25%", "trail 21 EMA", "stop up to 1.0 x ADR"):
        c, n = account(T[name], cal, risk_on, bil, slip=variants[name].slip)
        out.append({"account": f"0.5% risk, cash, rules: {name}", "trades taken": n, **perf(c)})
    for tk in ("SPY", "QQQ"):
        b = g.filter((pl.col("ticker") == tk) & pl.col("date").is_between(cal[0], cal[-1]))
        c = pl.DataFrame({"date": b["date"], "eq": ACCT * b["close"] / b["close"][0]})
        out.append({"account": f"{tk} buy and hold (price only)", "trades taken": 0, **perf(c)})
    L.append(md(pl.DataFrame(out)))
    L.append("\nCalendar-year returns %:\n")
    yr = [{"account": k, **yearly(curves[k])} for k in ("base: 0.5% risk, cash account", "0.5% risk, 2x margin",
                                                        "1% risk, 2x margin", "0.5% risk, 2x margin, QQQ filter")]
    for tk in ("SPY", "QQQ"):
        b = g.filter((pl.col("ticker") == tk) & pl.col("date").is_between(cal[0], cal[-1]))
        yr.append({"account": tk, **yearly(pl.DataFrame({"date": b["date"], "eq": ACCT * b["close"] / b["close"][0]}))})
    L.append(md(pl.DataFrame(yr)))
    OUT.write_text("\n".join(L) + "\n")
    tb.drop("exit_date").write_parquet(LK / "trades.parquet")
    print("\n".join(L))
