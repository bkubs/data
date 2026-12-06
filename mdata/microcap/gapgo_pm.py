"""Pre-market variant of gapgo.py: enter between 7:00 and 9:29 ET, stop at the low of the prior
one-minute bar.  Appends to results/microcap_gapgo.md.

  python -m mdata.microcap.gapgo_pm shares   # shares outstanding for days not in meta.parquet
  python -m mdata.microcap.gapgo_pm          # analysis

Rules (fixed before results were seen):
  * Real-time screen, evaluated on the bar BEFORE entry (nothing later is used):
    last price $2-20 and >= 1.20x the previous close; volume since 4:00 >= 200k shares and
    >= 0.5x the 20-day average daily volume; shares outstanding < 20M.
  * Entries 7:00-9:29:
      P1 new high of the day: buy-stop one cent above the highest high so far
      P2 micro pullback: the prior bar made a lower high than the bar before it; buy-stop one cent
         above the prior bar's high
    Fill max(trigger, bar open) + slippage.
  * Stop = low of the prior one-minute bar (risk at least 1% and at most 10% of entry; variant: cap 50%);
    target 2R (variant 1R). Exit by 9:29 (premarket only) or variant hold to 11:00.
    Same intrabar rules as gapgo.py; a bar opening below the stop fills at its open.
  * First trade per stock-day, or up to 3 sequential trades per stock-day (re-entry after an exit).
  * Slippage 0.3 / 0.6 / 1.0% per side (pre-market spreads are wider), plus commission.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import polars as pl

from ..rest import MassiveREST
from .analysis import md
from .gapgo import GG, OUT, minutes
from .gapgo_analysis import ACCT, RISK, costs, portfolio, walk, yrs

PERIODS = [("2017-2020", 2017, 2020), ("2021-2023", 2021, 2023), ("2024-2026", 2024, 2026)]


def prefilter() -> pl.DataFrame:
    """Days where the screen can be met at some pre-market minute (superset; used only to limit work)."""
    c = pl.read_parquet(GG / "candidates.parquet")
    out = []
    for f in sorted(GG.glob("min_*.parquet")):
        m = minutes(int(f.stem[4:])).filter(pl.col("mm").is_between(240, 569))
        out.append(m.group_by("cid").agg(pl.col("c").max().alias("pm_max"), pl.col("c").min().alias("pm_min"),
                                         pl.col("v").sum().alias("pm_vol")))
    pm = pl.concat(out).join(c, on="cid")
    return pm.filter((pl.col("pm_max") >= 1.2 * pl.col("prev_close")) & (pl.col("pm_vol") >= 200_000)
                     & (pl.col("pm_vol") >= 0.5 * pl.col("avgvol20")) & (pl.col("pm_min") <= 20)
                     & (pl.col("pm_max") >= 2))


def shares() -> None:
    p = prefilter()
    have = pl.read_parquet(GG / "meta.parquet").select("cid", "shares")
    todo = p.join(have, on="cid", how="anti")
    api = MassiveREST()

    def one(row):
        cid, t, d = row
        try:
            r = api.get(f"/v3/reference/tickers/{t}", {"date": str(d)}).get("results") or {}
            return {"cid": cid, "shares": r.get("share_class_shares_outstanding") or r.get("weighted_shares_outstanding")}
        except Exception:
            return {"cid": cid, "shares": None}
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(one, zip(todo["cid"].to_list(), todo["ticker"].to_list(), todo["date"].to_list())))
    new = pl.DataFrame(res, schema={"cid": pl.UInt32, "shares": pl.Float64})
    pl.concat([have.with_columns(pl.col("cid").cast(pl.UInt32)), new]).write_parquet(GG / "shares_pm.parquet")
    print("prefiltered", p.height, "fetched", todo.height)


def trades_day(b, pc, adv, kind, tgt_r, t_end, max_n, pess, maxr=0.10):
    mm, o, h, l, c, v = (b[:, k] for k in range(6))
    cumv = np.cumsum(v)
    runhi = np.maximum.accumulate(h)
    res, i = [], 1
    while i < len(b) and len(res) < max_n:
        if mm[i] >= 570:
            break
        p = i - 1
        ok = (mm[i] >= 420 and 2 <= c[p] <= 20 and c[p] >= 1.2 * pc and cumv[p] >= 200_000 and cumv[p] >= 0.5 * adv)
        if ok:
            if kind == "P1":
                trig = runhi[p] + 0.01
            else:
                trig = h[p] + 0.01 if (p >= 1 and h[p] < h[p - 1]) else np.inf
            if h[i] >= trig:
                fill = max(trig, o[i])
                r = min(max(fill - l[p], 0.01 * fill), maxr * fill)
                px, why, xm = walk(b, i, fill, fill - r, fill + tgt_r * r, t_end, pess)
                res.append({"emm": int(mm[i]), "xmm": int(xm), "fill": fill, "riskps": r, "exit": px, "why": why})
                j = np.searchsorted(mm, xm, side="right")
                i = max(j, i + 1)
                continue
        i += 1
    return res


def main() -> None:
    p = prefilter().join(pl.read_parquet(GG / "shares_pm.parquet"), on="cid", how="left") \
        .filter(pl.col("shares") < 20e6).with_columns(pl.col("date").dt.year().alias("y"))
    info = {r["cid"]: r for r in p.iter_rows(named=True)}
    bars = {}
    for f in sorted(GG.glob("min_*.parquet")):
        m = minutes(int(f.stem[4:])).filter(pl.col("cid").is_in(list(info)) & pl.col("mm").is_between(240, 959)).sort("cid", "t")
        for (cid,), g in m.group_by("cid", maintain_order=True):
            bars[int(cid)] = g.select("mm", "o", "h", "l", "c", "v").to_numpy().astype(float)
    rows = []
    cfgs = [(k, 2, 570, 1, False, "base") for k in ("P1", "P2")] + \
           [(k, 2, 570, 3, False, "up to 3 trades") for k in ("P1", "P2")] + \
           [(k, 1, 570, 1, False, "1R target") for k in ("P1", "P2")] + \
           [(k, 2, 660, 1, False, "hold to 11:00") for k in ("P1", "P2")] + \
           [(k, 2, 570, 1, True, "pessimistic entry bar") for k in ("P1", "P2")] + \
           [(k, 2, 570, 1, False, "no 10% risk cap") for k in ("P1", "P2")]
    for kind, tgt, t_end, n, pess, lab in cfgs:
        for cid, b in bars.items():
            r = info[cid]
            for t in trades_day(b, r["prev_close"], r["avgvol20"], kind, tgt, t_end, n, pess,
                                0.5 if lab == "no 10% risk cap" else 0.10):
                rows.append({**t, "cid": cid, "date": r["date"], "y": r["y"], "entry": kind, "variant": lab})
    tr = pl.DataFrame(rows)
    tr.write_parquet(GG / "trades_pm.parquet")

    L = ["\n## Follow-up: pre-market entries, stop at the prior one-minute bar's low\n",
         "Rules: docstring of `mdata/microcap/gapgo_pm.py`. Real-time screen on every minute 7:00-9:29 "
         f"(stock-days that meet it at some minute, float < 20M: {p.height:,}).\n"]
    for slip in (0.003, 0.006, 0.01):
        out = []
        for lab in ("base", "up to 3 trades", "1R target", "hold to 11:00", "pessimistic entry bar", "no 10% risk cap"):
            for e in ("P1", "P2"):
                for pn, a, z in PERIODS + [("all", 2017, 2026)]:
                    x = costs(tr.filter((pl.col("variant") == lab) & (pl.col("entry") == e) & pl.col("y").is_between(a, z)), slip)
                    if x.height == 0:
                        continue
                    out.append({"variant": lab, "entry": e, "period": pn, "trades": x.height,
                                "win %": round(100 * (x["R"] > 0).mean(), 1),
                                "risk % (median)": round(100 * (x["riskps"] / x["fill"]).median(), 2),
                                "gross % (mean)": round(100 * x["gross"].mean(), 2),
                                "gross R (mean)": round(((x["exit"] - x["fill"]) / x["riskps"]).mean(), 3),
                                "net R (mean)": round(x["R"].mean(), 3)})
        L.append(f"\n### Slippage {100*slip:.1f}% per side + commission\n")
        L.append(md(pl.DataFrame(out)))
    base = tr.filter((pl.col("variant") == "base") & (pl.col("entry") == "P1"))
    L.append("\nExit reasons (P1 base): " + ", ".join(f"{k} {v}" for k, v in base["why"].value_counts().sort("count", descending=True).iter_rows()))
    out = []
    for e in ("P1", "P2"):
        for slip in (0.003, 0.006):
            x = tr.filter((pl.col("variant") == "base") & (pl.col("entry") == e))
            out.append({"entry": e, "slip %": 100 * slip, **portfolio(x, slip, yrs(2017, 2026))})
    L.append("\n\n$13k account, 1% risk, base rules, 2017-2026:\n")
    L.append(md(pl.DataFrame(out)))
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    shares() if len(sys.argv) > 1 and sys.argv[1] == "shares" else main()
