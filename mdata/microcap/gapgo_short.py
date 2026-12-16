"""Shorting pre-market spikes with every position covered by the 9:29 bar (never held into the open).
Appends to results/microcap_gapgo.md.   python -m mdata.microcap.gapgo_short

Rules (fixed before results were seen):
  * Universe: the pre-market spike days of gapgo_spike.py (first spike >= 10% in 5 minutes, price
    >= 1.2x the previous close, $2-20, >= 100k shares since 4:00 and >= 50k in the 5 minutes),
    shares outstanding < 20M (variants: any float; spike price >= 1.5x the previous close).
  * Entry (sell short) after the spike bar, within 30 minutes of it and before 9:29:
      E1  at the open of the bar after the spike (fade immediately)
      E2  sell-stop one cent under the low of the first bar after the spike with a lower high
          than the bar before it; cancelled if a new high of the day prints first
      E3  sell-stop X below the high of the day so far (X = 5%, 10% or 20%)
  * Stop (buy-stop) above the entry: fixed 5/10/15/25%, or 1% above the high of the day before entry
    (at least 1% above the fill). A bar that opens at/above the stop covers at its open.
    On the entry bar the stop counts as hit if the bar's high reached it (pessimistic; variant: only
    if the bar closes at/above it). Stop and target in one bar -> stop.
  * Target: none (cover at the close of the last pre-market bar, 9:29), or 1R / 2R below the entry.
  * Costs per side: slippage 0.3 / 0.6 / 1.0% (stop covers pay double), locate / hard-to-borrow fee
    0 / 0.5 / 1.0% of the position, paired as best / base / worst. No overnight positions, so no
    borrow accrual. Commission $0.0035/share (min $0.35) per side.
  * Selection: the rule with the best mean net R on 2017-2021 (base costs, >= 300 trades) is then
    reported on 2022-2026, which played no part in the choice.
  * Account: $13k margin account, 1% of equity risked per trade, position <= 50% of equity, at most
    3 trades a day.
"""
from __future__ import annotations

import itertools

import numpy as np
import polars as pl

from .analysis import md
from .gapgo import GG, OUT
from .gapgo_spike import add_shares, spike_days

SCEN = {"best": (0.003, 0.0), "base": (0.006, 0.005), "worst": (0.010, 0.010)}


def find_entry(b, i, kind, x=0.0):
    mm, o, h, l = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
    end = int(np.searchsorted(mm, 570))
    last = end - 1
    if last <= i:
        return None
    win = min(last, int(np.searchsorted(mm, mm[i] + 30, side="right")) - 1)
    hh = h[:i + 1].max()
    if kind == "E1":
        k = i + 1
        return (k, o[k], last) if k <= last else None
    if kind == "E2":
        pb, hh_pb = None, None
        for j in range(i + 1, win + 1):
            if pb is None:
                if h[j] < h[j - 1]:
                    pb, hh_pb = j, hh
                hh = max(hh, h[j])
                continue
            trig = l[pb] - 0.01
            if l[j] <= trig:
                return j, min(trig, o[j]), last
            if h[j] > hh_pb:
                pb = None
                hh = max(hh, h[j])
            elif h[j] < h[pb]:
                pb = j
        return None
    for j in range(i + 1, win + 1):          # E3
        trig = hh * (1 - x)
        if l[j] <= trig:
            return j, min(trig, o[j]), last
        hh = max(hh, h[j])
    return None


def cover(b, k, fill, last, stop_kind, par, tgt_r, pess=True):
    mm, o, h, l, c = b[:, 0], b[:, 1], b[:, 2], b[:, 3], b[:, 4]
    if stop_kind == "pct":
        stop = fill * (1 + par)
    else:
        stop = h[:k].max() * 1.01
    stop = max(stop, fill * 1.01)
    risk = stop - fill
    tgt = fill - tgt_r * risk if tgt_r else None
    hit = h[k] >= stop if pess else c[k] >= stop
    if hit:
        return stop, "stop", risk, h[k:last + 1].max() / fill - 1
    mx = h[k]
    for j in range(k + 1, last + 1):
        if o[j] >= stop:
            return o[j], "stop", risk, max(mx, h[j]) / fill - 1
        if h[j] >= stop:
            return stop, "stop", risk, max(mx, h[j]) / fill - 1
        mx = max(mx, h[j])
        if tgt is not None and l[j] <= tgt:
            return min(tgt, o[j]), "target", risk, mx / fill - 1
    return c[last], "time", risk, mx / fill - 1


def net_r(t: pl.DataFrame, scen: str) -> pl.DataFrame:
    s, loc = SCEN[scen]
    sx = pl.when(pl.col("why") == "stop").then(2 * s).otherwise(s)
    sh = pl.min_horizontal(13000 * 0.01 / pl.col("risk"), 13000 * 0.5 / pl.col("fill")).floor().clip(lower_bound=1)
    comm = 2 * pl.max_horizontal(pl.lit(0.35), 0.0035 * sh) / (sh * pl.col("fill"))
    ret = (pl.col("fill") * (1 - s) - pl.col("exit") * (1 + sx)) / pl.col("fill") - loc - comm
    return t.with_columns(ret.alias("net"), (ret / (pl.col("risk") / pl.col("fill"))).alias("R"),
                          ((pl.col("fill") - pl.col("exit")) / pl.col("fill")).alias("gross"))


def account(t: pl.DataFrame, years: float) -> dict:
    eq, peak, dd, ruined = 13000.0, 13000.0, 0.0, False
    for _, g in t.sort("date", "emm").group_by("date", maintain_order=True):
        pnl = 0.0
        for r in g.head(3).iter_rows(named=True):
            pos = min(eq * 0.01 / (r["risk"] / r["fill"]), eq * 0.5)
            pnl += pos * r["net"]
        eq += pnl
        peak = max(peak, eq)
        dd = min(dd, eq / peak - 1)
        if eq <= 0:
            ruined = True
            break
    return {"end $": int(max(eq, 0)), "CAGR %": round(100 * ((max(eq, 1) / 13000) ** (1 / years) - 1), 1),
            "MaxDD %": round(100 * dd, 1), "ruined": ruined}


def main() -> None:
    s, bars = spike_days()
    s = add_shares(s).with_columns(pl.col("date").dt.year().alias("y"),
                                    (pl.col("spike_px") / pl.col("prev_close")).alias("gapx"))
    universes = {"float < 20M": pl.col("shares") < 20e6, "any float": pl.lit(True),
                 "float < 20M, spike price >= 1.5x prev close": (pl.col("shares") < 20e6) & (pl.col("gapx") >= 1.5)}
    entries = [("E1", 0.0), ("E2", 0.0), ("E3", 0.05), ("E3", 0.10), ("E3", 0.20)]
    stops = [("pct", 0.05), ("pct", 0.10), ("pct", 0.15), ("pct", 0.25), ("hod", 0.0)]
    tgts = [0, 1, 2]
    rows = []
    for uname, f in universes.items():
        u = s.filter(f)
        for ek, x in entries:
            ent = []
            for r in u.iter_rows(named=True):
                e = find_entry(bars[r["cid"]], r["i"], ek, x)
                if e:
                    ent.append((r, *e))
            for (sk, par), tg in itertools.product(stops, tgts):
                for r, k, fill, last in ent:
                    ex, why, risk, mx = cover(bars[r["cid"]], k, fill, last, sk, par, tg)
                    rows.append((uname, f"{ek}{'' if not x else f' {x:.0%}'}", f"{sk} {par:.0%}" if sk == "pct" else "HOD+1%",
                                 tg, r["date"], r["y"], int(bars[r["cid"]][k, 0]), fill, ex, why, risk, mx))
        print(uname, "done", flush=True)
    T = pl.DataFrame(rows, schema=["universe", "entry", "stop", "tgt", "date", "y", "emm", "fill", "exit", "why", "risk", "mfe"],
                     orient="row")
    T.write_parquet(GG / "trades_short.parquet")

    def stat(x):
        return {"trades": x.height, "win %": round(100 * (x["net"] > 0).mean(), 1),
                "gross %": round(100 * x["gross"].mean(), 2), "net R": round(x["R"].mean(), 3),
                "net % (mean)": round(100 * x["net"].mean(), 2), "stopped %": round(100 * (x["why"] == "stop").mean(), 1)}

    keys = ["universe", "entry", "stop", "tgt"]
    L = ["\n## Follow-up: shorting pre-market spikes, everything covered by 9:29\n",
         "Rules: docstring of `mdata/microcap/gapgo_short.py`. Shorting is only possible when shares can be located; "
         "low-float spikers are often hard to borrow, so the 'worst' cost scenario (1.0% slippage, 1.0% locate fee) is the "
         "realistic one for many of them.\n"]
    # squeeze tail, no target no stop truncation: use the widest stop (pct 25) rows to see how far prices rose
    base = T.filter((pl.col("universe") == "float < 20M") & (pl.col("stop") == "pct 25%") & (pl.col("tgt") == 0))
    tail = []
    for ek in ("E1", "E2", "E3 5%", "E3 10%", "E3 20%"):
        x = base.filter(pl.col("entry") == ek)
        tail.append({"entry": ek, "trades": x.height, **{f"rose >= {int(100*k)}% after entry": round(100 * (x["mfe"] >= k).mean(), 1) for k in (.05, .10, .25)},
                     "mean move to 9:29 % (short gain)": round(100 * ((x["fill"] - x["exit"]) / x["fill"]).mean(), 2)})
    L += ["### Squeeze risk: how often the stock rose against the short before 9:29 (float < 20M, trades capped at a 25% stop)\n", md(pl.DataFrame(tail))]

    res = []
    for scen in ("best", "base", "worst"):
        n = net_r(T, scen)
        g = []
        for key, x in n.group_by(keys):
            a, b = x.filter(pl.col("y") <= 2021), x.filter(pl.col("y") >= 2022)
            g.append({**dict(zip(keys, key)), "scenario": scen, "trades": x.height,
                      "R 2017-21": round(a["R"].mean(), 3), "R 2022-26": round(b["R"].mean(), 3),
                      "net % 2017-21": round(100 * a["net"].mean(), 2), "net % 2022-26": round(100 * b["net"].mean(), 2)})
        res.append(pl.DataFrame(g))
    G = pl.concat(res)
    for scen in ("best", "base", "worst"):
        g = G.filter((pl.col("scenario") == scen) & (pl.col("universe") == "float < 20M"))
        L.append(f"\n### Net R per trade by rule, float < 20M, {scen} costs (entry x stop x target; R = multiples of the amount risked)\n")
        L.append(md(g.sort("entry", "stop", "tgt").drop("scenario", "universe")))
    out = [{"universe": u, "costs": sc, "positive in 2017-21": int((G.filter((pl.col('universe') == u) & (pl.col('scenario') == sc))['R 2017-21'] > 0).sum()),
            "positive in 2022-26": int((G.filter((pl.col('universe') == u) & (pl.col('scenario') == sc))['R 2022-26'] > 0).sum()),
            "positive in both": int(((G.filter((pl.col('universe') == u) & (pl.col('scenario') == sc))['R 2017-21'] > 0) &
                                      (G.filter((pl.col('universe') == u) & (pl.col('scenario') == sc))['R 2022-26'] > 0)).sum()),
            "rules": G.filter((pl.col('universe') == u) & (pl.col('scenario') == sc)).height}
           for u in universes for sc in SCEN]
    L += ["\n### How many of the rules make money (net R per trade > 0)\n", md(pl.DataFrame(out))]

    picks = []
    for u in universes:
        for scen in ("best", "base", "worst"):
            g = G.filter((pl.col("universe") == u) & (pl.col("scenario") == scen))
            # >= 300 trades in 2017-21 is checked on the per-period counts below
            cand = g.sort("R 2017-21", descending=True)
            for r in cand.iter_rows(named=True):
                x = net_r(T.filter((pl.col("universe") == u) & (pl.col("entry") == r["entry"]) & (pl.col("stop") == r["stop"]) & (pl.col("tgt") == r["tgt"])), scen)
                if x.filter(pl.col("y") <= 2021).height >= 300:
                    break
            a, b = x.filter(pl.col("y") <= 2021), x.filter(pl.col("y") >= 2022)
            picks.append({"universe": u, "costs": scen, "picked on 2017-21": f"{r['entry']}, stop {r['stop']}, target {r['tgt'] or 'none'}",
                          "R 2017-21": round(a["R"].mean(), 3), "R 2022-26": round(b["R"].mean(), 3),
                          "trades 2022-26": b.height, "win % 2022-26": round(100 * (b["net"] > 0).mean(), 1),
                          "net % / trade 2022-26": round(100 * b["net"].mean(), 2),
                          "worst trade % 2022-26": round(100 * b["net"].min(), 1),
                          **{f"acct {k} 2022-26": v for k, v in account(b, 5.0).items() if k in ("CAGR %", "MaxDD %")}})
    L += ["\n### Best rule picked on 2017-2021, then run on 2022-2026\n", md(pl.DataFrame(picks))]
    # by period, for the pick under base costs in the main universe
    pk = next(p for p in picks if p["universe"] == "float < 20M" and p["costs"] == "base")["picked on 2017-21"]
    ek, sk, tk = [t.strip() for t in pk.replace("stop ", "").replace("target ", "").split(",")]
    x = net_r(T.filter((pl.col("universe") == "float < 20M") & (pl.col("entry") == ek) & (pl.col("stop") == sk) &
                       (pl.col("tgt") == (0 if tk == "none" else int(tk)))), "base")
    L += [f"\nThe base-cost pick ({pk}) by year:\n",
          md(pl.DataFrame([{"year": y, **stat(x.filter(pl.col("y") == y))} for y in range(2017, 2027)]))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
