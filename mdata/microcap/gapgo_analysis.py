"""Analysis step of gapgo.py (rules in that module's docstring)."""
from __future__ import annotations

import numpy as np
import polars as pl

from .analysis import md
from .gapgo import GG, OUT, minutes, screen_all

ACCT, RISK = 13_000.0, 0.01
SLIPS = (0.001, 0.003, 0.006)
PERIODS = [("2017-2020", 2017, 2020), ("2021-2023", 2021, 2023), ("2024-2026", 2024, 2026)]


def bars_for(cids: set[int]) -> dict[int, np.ndarray]:
    out = {}
    for f in sorted(GG.glob("min_*.parquet")):
        m = minutes(int(f.stem[4:])).filter(pl.col("cid").is_in(list(cids)) & pl.col("mm").is_between(240, 959)) \
            .sort("cid", "t")
        for (cid,), g in m.group_by("cid", maintain_order=True):
            out[int(cid)] = g.select("mm", "o", "h", "l", "c", "v").to_numpy().astype(float)
    return out


def walk(b: np.ndarray, i: int, fill: float, stop: float, tgt: float, t_end: int, pess: bool):
    """From entry bar i: returns (exit price, reason, exit mm)."""
    mm, o, h, l, c = b[:, 0], b[:, 1], b[:, 2], b[:, 3], b[:, 4]
    # entry bar: order of high/low inside the bar is unknown
    if (pess and l[i] <= stop) or c[i] <= stop:
        return stop, "stop", mm[i]
    if c[i] >= tgt and not pess:
        return tgt, "target", mm[i]
    for j in range(i + 1, len(b)):
        if mm[j] >= t_end:
            return c[j - 1], "time", mm[j - 1]
        if o[j] <= stop:
            return o[j], "gap stop", mm[j]
        if l[j] <= stop:
            return stop, "stop", mm[j]
        if o[j] >= tgt:
            return o[j], "target", mm[j]
        if h[j] >= tgt:
            return tgt, "target", mm[j]
    return c[-1], "time", mm[-1]


def trades_for(cid: int, b: np.ndarray, pm_high: float, t_end: int, pess: bool) -> list[dict]:
    mm, o, h, l = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
    out = []
    reg = np.where((mm >= 570) & (mm < 660))[0]
    if len(reg) == 0 or mm[reg[0]] > 575:
        return out
    # E1 pre-market-high break
    trig = pm_high + 0.01
    hit = reg[h[reg] >= trig]
    if len(hit):
        i = hit[0]
        fill = max(trig, o[i])
        prior = l[max(0, i - 5):i]
        stop = prior.min() if len(prior) else l[i]
        out.append(("E1", i, fill, stop))
    # E2 5-minute opening range
    orb = np.where((mm >= 570) & (mm < 575))[0]
    if len(orb) >= 3:
        trig = h[orb].max() + 0.01
        after = reg[(mm[reg] >= 575) & (h[reg] >= trig)]
        if len(after):
            i = after[0]
            out.append(("E2", i, max(trig, o[i]), l[orb].min()))
    res = []
    for e, i, fill, stop in out:
        r = min(max(fill - stop, 0.02 * fill), 0.10 * fill)
        stop = fill - r
        px, why, xm = walk(b, i, fill, stop, fill + 2 * r, t_end, pess)
        res.append({"cid": cid, "entry": e, "emm": int(mm[i]), "xmm": int(xm), "fill": fill, "riskps": r,
                    "exit": px, "why": why})
    return res


def costs(t: pl.DataFrame, slip: float) -> pl.DataFrame:
    """R and % per trade for a $13k account risking 1% ($130)."""
    sh = pl.min_horizontal(ACCT * RISK / pl.col("riskps"), ACCT / pl.col("fill")).floor()
    comm = 2 * pl.max_horizontal(pl.lit(0.35), 0.0035 * sh)
    buy = pl.col("fill") * (1 + slip)
    sell = pl.col("exit") * (1 - slip)
    pnl = sh * (sell - buy) - comm
    return t.with_columns(sh.alias("sh"), (pnl / (ACCT * RISK)).alias("R"),
                          (pnl / (sh * buy)).alias("ret"), (pl.col("exit") / pl.col("fill") - 1).alias("gross"))


def summarize(t: pl.DataFrame, label: str) -> dict:
    if t.height == 0:
        return {"rule": label, "trades": 0}
    d = t.group_by("date").agg(pl.col("R").mean())["R"].to_numpy()
    tt = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 2 else np.nan
    return {"rule": label, "trades": t.height, "days": len(d), "win %": round(100 * (t["R"] > 0).mean(), 1),
            "target %": round(100 * (t["why"] == "target").mean(), 1),
            "gross % (mean)": round(100 * t["gross"].mean(), 2),
            "net R (mean)": round(t["R"].mean(), 3), "net R (median)": round(t["R"].median(), 3),
            "net % (mean)": round(100 * t["ret"].mean(), 2), "t (days)": round(tt, 2)}


def portfolio(t: pl.DataFrame, slip: float, yrs: float, max_day: int = 3) -> dict:
    """Compounding 1%-risk account, cash account: each day's tickets together <= equity at the open."""
    t = costs(t, slip).sort("date", "emm")
    eq, curve = ACCT, []
    for (d,), g in t.group_by("date", maintain_order=True):
        budget, day_pnl = eq, 0.0
        for row in g.head(max_day).iter_rows(named=True):
            sh = min(eq * RISK / row["riskps"], budget / row["fill"])
            if sh * row["fill"] < 100:
                break
            budget -= sh * row["fill"]
            comm = 2 * max(0.35, 0.0035 * sh)
            day_pnl += sh * (row["exit"] * (1 - slip) - row["fill"] * (1 + slip)) - comm
        eq += day_pnl
        curve.append((d, eq))
        if eq <= 0:
            break
    e = np.r_[ACCT, [x[1] for x in curve]]
    dd = (e / np.maximum.accumulate(e) - 1).min()
    return {"trades": t.height, "end $": round(eq), "CAGR %": round(100 * ((max(eq, 1) / ACCT) ** (1 / yrs) - 1), 1),
            "MaxDD %": round(100 * dd, 1)}


def yrs(a: int, z: int) -> float:
    end = min(z + 1.0, 2026 + 11 / 12)   # data end: Nov 2026
    return end - a


def main() -> None:
    s = screen_all()
    meta = pl.read_parquet(GG / "meta.parquet")
    s = s.join(meta, on="cid", how="left").with_columns(pl.col("date").dt.year().alias("y"))
    bars = bars_for(set(s["cid"].to_list()))
    pmh = dict(zip(s["cid"].to_list(), s["pm_high"].to_list()))
    rows = []
    for t_end, tag in ((660, "11:00"), (955, "15:55")):
        for pess in (False, True):
            for cid, b in bars.items():
                for r in trades_for(cid, b, pmh[cid], t_end, pess):
                    r.update(t_end=tag, pess=pess)
                    rows.append(r)
    tr = pl.DataFrame(rows).join(s.select("cid", "date", "y", "ticker", "gap", "shares", "news", "pm_vol",
                                         "avgvol20"), on="cid")
    # top gapper of the day among those passing the 20M rule
    s20 = s.filter(pl.col("shares") < 20e6)
    top = set(s20.sort("gap", descending=True).group_by("date").first()["cid"].to_list())
    tr = tr.with_columns(pl.col("cid").is_in(list(top)).alias("top"))
    tr.write_parquet(GG / "trades.parquet")

    U = {"float<20M": pl.col("shares") < 20e6, "float<50M": pl.col("shares") < 50e6,
         "any float": pl.lit(True), "float<20M + news": (pl.col("shares") < 20e6) & (pl.col("news") > 0),
         "float<20M, top gapper": (pl.col("shares") < 20e6) & pl.col("top")}
    base = (pl.col("t_end") == "11:00") & ~pl.col("pess")
    L = [f"# Mechanical small-cap gap-and-go day trading ({s['date'].min()} to {s['date'].max()})\n",
         "Rules: see the docstring of `mdata/microcap/gapgo.py` (fixed before results were seen). "
         "Minute bars include pre-market; screen uses only data before 9:30.\n",
         f"Screened stock-days (price $2-20, gap >= 20%, pre-market volume >= 200k and >= 0.5x ADV): "
         f"{s.height:,}; with float < 20M: {s20.height:,}; shares unknown: {s['shares'].is_null().sum():,}.\n"]

    # base rate: what the screened names do after the open
    reg = []
    for cid, b in bars.items():
        mm = b[:, 0]
        i0 = np.where(mm >= 570)[0]
        i11 = np.where((mm >= 570) & (mm < 660))[0]
        if len(i0) and len(i11):
            reg.append({"cid": cid, "o930": b[i0[0], 1], "c1100": b[i11[-1], 4], "cl": b[np.where(mm < 960)[0][-1], 4]})
    br = pl.DataFrame(reg).join(s, on="cid").filter(pl.col("shares") < 20e6)
    L.append("## Base rate (float < 20M): average move after the 9:30 open\n")
    L.append(md(br.group_by(pl.col("y").alias("year")).agg(
        pl.len().alias("days"), (100 * (pl.col("o930") / pl.col("pm_last") - 1)).mean().round(1).alias("open vs last pre-mkt %"),
        (100 * (pl.col("c1100") / pl.col("o930") - 1)).mean().round(2).alias("9:30->11:00 %"),
        (100 * (pl.col("c1100") / pl.col("o930") - 1)).median().round(2).alias("median"),
        (100 * (pl.col("cl") / pl.col("o930") - 1)).mean().round(2).alias("9:30->close %"),
        (100 * (pl.col("cl") > pl.col("o930")).mean()).round(1).alias("up at close %")).sort("year")))

    for slip in SLIPS:
        L.append(f"\n## Per trade, slippage {100*slip:.1f}% per side + commission (exit 11:00)\n")
        out = []
        for un, f in U.items():
            for e in ("E1", "E2"):
                for pn, a, z in PERIODS:
                    x = costs(tr.filter(base & f & (pl.col("entry") == e) & pl.col("y").is_between(a, z)), slip)
                    out.append({"universe": un, "entry": e, "period": pn, **summarize(x, "")})
        L.append(md(pl.DataFrame(out).drop("rule")))

    L.append("\n## Robustness (float < 20M, slippage 0.3%)\n")
    out = []
    for lab, f in (("base: exit 11:00", base), ("hold to 15:55", (pl.col("t_end") == "15:55") & ~pl.col("pess")),
                   ("pessimistic entry bar", (pl.col("t_end") == "11:00") & pl.col("pess"))):
        for e in ("E1", "E2"):
            x = costs(tr.filter(f & U["float<20M"] & (pl.col("entry") == e)), 0.003)
            out.append({"variant": lab, "entry": e, **summarize(x, "")})
    L.append(md(pl.DataFrame(out).drop("rule")))
    L.append("\nExit reasons (float < 20M, E1, base): " + ", ".join(
        f"{k} {v}" for k, v in tr.filter(base & U["float<20M"] & (pl.col("entry") == "E1"))["why"].value_counts()
        .sort("count", descending=True).iter_rows()) + "\n")

    L.append("\n## $13k account, 1% risk per trade, max 3 trades a day, cash account (exit 11:00)\n")
    out = []
    for un in ("float<20M", "float<20M, top gapper", "float<20M + news"):
        for e in ("E1", "E2"):
            for slip in SLIPS:
                for pn, a, z in [("2017-2026", 2017, 2026)] + PERIODS:
                    x = tr.filter(base & U[un] & (pl.col("entry") == e) & pl.col("y").is_between(a, z))
                    out.append({"universe": un, "entry": e, "slip %": 100 * slip, "period": pn, **portfolio(x, slip, yrs(a, z))})
    L.append(md(pl.DataFrame(out)))
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
