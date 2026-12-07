"""Pre-market SPIKES: what happens after a small cap jumps >= 10% within 5 minutes before the open,
and can the spike be traded mechanically before 9:30.  Appends to results/microcap_gapgo.md.

  python -m mdata.microcap.gapgo_spike fetch    # extra candidate days (4:00-11:00 minute bars)
  python -m mdata.microcap.gapgo_spike          # shares outstanding for spike days + analysis

Why an extra download: Massive daily bars give the regular-session high (pre-market excluded) but
volume including pre-market. The first candidate set (daily high >= 1.2x or open >= 1.1x the previous
close) therefore misses stocks that spiked pre-market and faded before 9:30. Added here: every
stock-day not already covered with previous close $0.50-25 and day volume >= 3x the 20-day average
and >= 300k shares.

Rules (fixed before results were seen):
  * Spike at the close of minute bar i, 4:00-9:28 (variant 7:00-9:28):
      close >= 1.10x the last close at or before 5 minutes earlier (the previous close if no trade yet),
      close >= 1.20x the previous close, close $2-20,
      volume over those 5 minutes >= 50k shares and since 4:00 >= 100k, shares outstanding < 20M.
    Only the day's first spike.
  * Entries (all pre-market, by 9:29):
      S1 chase: buy at the next bar's open; stop = low of the spike bar.
      S2 new high: buy-stop one cent above the highest high since the spike, within 15 minutes;
         stop = low of the bar before entry.
      S3 first pullback: after the first bar with a lower high than the bar before it (within 15
         minutes), buy-stop one cent above that bar's high; stop = lowest low since the spike's peak.
    Risk clipped to 1-10% of entry (variant: up to 50%). Target 2R. Exit by the 9:29 bar's close
    (variant: hold to 11:00). Intrabar rules as in gapgo.py.
  * Slippage 0.3 / 0.6 / 1.0% per side + commission.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import numpy as np
import polars as pl

from ..rest import MassiveREST
from .analysis import md
from .gapgo import GG, NY, OUT, minutes
from .gapgo_analysis import costs, portfolio, walk, yrs
from .panel import MC

PERIODS = [("2017-2020", 2017, 2020), ("2021-2023", 2021, 2023), ("2024-2026", 2024, 2026)]
XOFF = 1_000_000


def extra_candidates() -> pl.DataFrame:
    p = pl.scan_parquet(MC / "panel.parquet").select(
        "key", "ticker", "date", "open", "high", "volume", "prev_close", "share_mult", "data_break") \
        .filter(pl.col("date") >= pl.date(2016, 11, 1)).collect().sort("key", "date")
    p = p.with_columns(pl.col("volume").rolling_mean(20).shift(1).over("key").alias("avgvol20"))
    b = (pl.col("date") >= pl.date(2017, 1, 3)) & (pl.col("share_mult") == 1) \
        & ~pl.col("data_break").fill_null(False) & pl.col("prev_close").is_between(0.5, 25)
    old = ((pl.col("high") >= 1.2 * pl.col("prev_close")) | (pl.col("open") >= 1.1 * pl.col("prev_close"))) \
        & (pl.col("volume") >= 0.5 * pl.col("avgvol20"))
    new = b & ~old & (pl.col("volume") >= 3 * pl.col("avgvol20")) & (pl.col("volume") >= 300_000)
    c = p.filter(new).select("key", "ticker", "date", "prev_close", "avgvol20").with_row_index("cid")
    return c.with_columns((pl.col("cid") + XOFF).cast(pl.UInt32))


def fetch() -> None:
    c = extra_candidates()
    c.write_parquet(GG / "candidates_x.parquet")
    api = MassiveREST()
    for y in sorted(c["date"].dt.year().unique().to_list()):
        f = GG / f"minx_{y}.parquet"
        if f.exists():
            continue
        cy = c.filter(pl.col("date").dt.year() == y)

        def one(row):
            cid, t, d = row
            a = int(datetime(d.year, d.month, d.day, 4, 0, tzinfo=NY).timestamp() * 1000)
            z = int(datetime(d.year, d.month, d.day, 11, 0, tzinfo=NY).timestamp() * 1000)
            try:
                r = api.get(f"/v2/aggs/ticker/{t}/range/1/minute/{a}/{z}",
                            {"adjusted": "false", "sort": "asc", "limit": 50000}).get("results") or []
            except Exception:
                return None
            if not r:
                return None
            return pl.DataFrame({"cid": [cid] * len(r), "t": [x["t"] for x in r],
                                 "o": [float(x["o"]) for x in r], "h": [float(x["h"]) for x in r],
                                 "l": [float(x["l"]) for x in r], "c": [float(x["c"]) for x in r],
                                 "v": [float(x.get("v", 0)) for x in r]})
        rows = list(zip(cy["cid"].to_list(), cy["ticker"].to_list(), cy["date"].to_list()))
        with ThreadPoolExecutor(24) as ex:
            parts = [x for x in ex.map(one, rows) if x is not None]
        pl.concat(parts).with_columns(pl.col("cid").cast(pl.UInt32)).write_parquet(f)
        print(y, len(rows), "extra candidates,", len(parts), "with data", flush=True)


def all_minutes():
    for f in sorted(GG.glob("min_*.parquet")) + sorted(GG.glob("minx_*.parquet")):
        m = pl.read_parquet(f)
        ts = pl.from_epoch("t", time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York")
        yield m.with_columns(ts.dt.hour().cast(pl.Int32).mul(60).add(ts.dt.minute().cast(pl.Int32)).alias("mm")) \
            .filter(pl.col("mm").is_between(240, 659))


def detect(b: np.ndarray, pc: float, start: int):
    """Index of the first spike bar, or None."""
    mm, c, v = b[:, 0], b[:, 4], b[:, 5]
    cumv = np.cumsum(v)
    for i in range(len(b)):
        if mm[i] >= 569:
            return None
        if mm[i] < start or not (2 <= c[i] <= 20) or c[i] < 1.2 * pc or cumv[i] < 100_000:
            continue
        j = np.searchsorted(mm, mm[i] - 5, side="right") - 1   # last bar at or before 5 min earlier
        ref = c[j] if j >= 0 else pc
        v5 = cumv[i] - (cumv[j] if j >= 0 else 0)
        if c[i] >= 1.10 * ref and v5 >= 50_000:
            return i
    return None


def spike_days() -> tuple[pl.DataFrame, dict]:
    c = pl.concat([pl.read_parquet(GG / "candidates.parquet").with_columns(pl.col("cid").cast(pl.UInt32)),
                   pl.read_parquet(GG / "candidates_x.parquet")])
    info = {r["cid"]: r for r in c.iter_rows(named=True)}
    found, bars = [], {}
    for m in all_minutes():
        pre = m.filter(pl.col("mm") < 570).group_by("cid").agg(pl.col("c").max(), pl.col("v").sum())
        pre = pre.join(c.select("cid", "prev_close"), on="cid") \
            .filter((pl.col("c") >= 1.2 * pl.col("prev_close")) & (pl.col("v") >= 100_000))
        keep = set(pre["cid"].to_list())
        m = m.filter(pl.col("cid").is_in(list(keep))).sort("cid", "t")
        for (cid,), g in m.group_by("cid", maintain_order=True):
            b = g.select("mm", "o", "h", "l", "c", "v").to_numpy().astype(float)
            r = info[int(cid)]
            i = detect(b, r["prev_close"], 240)
            if i is not None:
                bars[int(cid)] = b
                found.append({"cid": int(cid), "ticker": r["ticker"], "date": r["date"], "prev_close": r["prev_close"],
                              "spike_mm": int(b[i, 0]), "spike_px": b[i, 4], "i": i,
                              "i7": detect(b, r["prev_close"], 420)})
    return pl.DataFrame(found).with_columns(pl.col("cid").cast(pl.UInt32)), bars


def add_shares(s: pl.DataFrame) -> pl.DataFrame:
    f = GG / "shares_spike.parquet"
    have = pl.concat([pl.read_parquet(GG / "shares_pm.parquet"),
                      pl.read_parquet(f) if f.exists() else pl.DataFrame(schema={"cid": pl.UInt32, "shares": pl.Float64})]) \
        .unique("cid")
    todo = s.join(have, on="cid", how="anti")
    if todo.height:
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
        old = pl.read_parquet(f) if f.exists() else new.clear()
        pl.concat([old, new]).write_parquet(f)
        have = pl.concat([have, new])
    return s.join(have, on="cid", how="left")


def trade(b, i, kind, t_end, maxr):
    mm, o, h, l = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
    n = len(b)
    if kind == "S1":
        k = i + 1
        if k >= n or mm[k] >= 570:
            return None
        fill, stop = o[k], l[i]
    elif kind == "S2":
        trig = h[i] + 0.01
        k = None
        for j in range(i + 1, n):
            if mm[j] >= 570 or mm[j] > mm[i] + 15:
                break
            if h[j] >= trig:
                k = j
                break
            trig = max(trig, h[j] + 0.01)
        if k is None:
            return None
        fill, stop = max(trig, o[k]), l[k - 1]
    else:
        k, pb = None, None
        for j in range(i + 1, n):
            if mm[j] >= 570 or mm[j] > mm[i] + 15:
                break
            if pb is None:
                if h[j] < h[j - 1]:
                    pb = j
                continue
            trig = h[pb] + 0.01
            if h[j] >= trig:
                k = j
                break
            if h[j] < h[pb]:
                pb = j   # still pulling back: move the trigger down to this bar
        if k is None:
            return None
        peak = i + int(np.argmax(h[i:k]))
        fill, stop = max(h[pb] + 0.01, o[k]), l[peak:k].min()
    r = min(max(fill - stop, 0.01 * fill), maxr * fill)
    if fill - r <= 0:
        return None
    px, why, xm = walk(b, k, fill, fill - r, fill + 2 * r, t_end, False)
    return {"emm": int(mm[k]), "xmm": int(xm), "fill": fill, "riskps": r, "exit": px, "why": why}


def main() -> None:
    s, bars = spike_days()
    s = add_shares(s).with_columns(pl.col("date").dt.year().alias("y"))
    s20 = s.filter(pl.col("shares") < 20e6)
    L = ["\n## Follow-up: pre-market spikes (>= 10% in 5 minutes, before 9:29)\n",
         "Rules: docstring of `mdata/microcap/gapgo_spike.py`. Includes the extra candidate days that "
         "spiked pre-market but did not stay up into the regular session.\n",
         f"First spikes found: {s.height:,} stock-days; with shares outstanding < 20M: {s20.height:,} "
         f"({s20.filter(pl.col('cid') >= XOFF).height:,} of them from the extra download).\n"]

    # what happens after the spike (from the spike bar's close)
    rows = []
    for r in s20.iter_rows(named=True):
        b = bars[r["cid"]]
        mm, c, o = b[:, 0], b[:, 4], b[:, 1]
        i, p0 = r["i"], r["spike_px"]
        d = {"y": r["y"], "mm": r["spike_mm"]}
        for lab, t in (("+5 min", r["spike_mm"] + 5), ("+15 min", r["spike_mm"] + 15), ("+30 min", r["spike_mm"] + 30)):
            j = np.searchsorted(mm, t, side="right") - 1
            d[lab] = c[j] / p0 - 1 if mm[j] < 570 or t >= 570 else np.nan
        j = np.searchsorted(mm, 569, side="right") - 1
        d["9:29"] = c[j] / p0 - 1
        k = np.searchsorted(mm, 570)
        d["9:30 open"] = o[k] / p0 - 1 if k < len(b) else np.nan
        k = np.searchsorted(mm, 659, side="right") - 1
        d["11:00"] = c[k] / p0 - 1 if mm[k] >= 570 else np.nan
        d["max to 9:29"] = b[i + 1:np.searchsorted(mm, 570), 2].max() / p0 - 1 if np.searchsorted(mm, 570) > i + 1 else np.nan
        rows.append(d)
    a = pl.DataFrame(rows)
    hz = ["+5 min", "+15 min", "+30 min", "9:29", "9:30 open", "11:00", "max to 9:29"]
    out = []
    for pn, lo, hi in PERIODS + [("all", 2017, 2026)]:
        x = a.filter(pl.col("y").is_between(lo, hi))
        out.append({"period": pn, "spikes": x.height,
                    **{f"{k} mean %": round(100 * x[k].drop_nans().mean(), 1) for k in hz},
                    **{f"{k} median %": round(100 * x[k].drop_nans().median(), 1) for k in ("+15 min", "9:29", "11:00")},
                    "up at 9:29 %": round(100 * (x["9:29"] > 0).mean(), 1)})
    L.append("### After the spike (change from the spike bar's close; float < 20M)\n")
    L.append(md(pl.DataFrame(out)))
    L.append("\n'max to 9:29' is the average best price reached before the open: the most anyone could have sold at.\n")

    trs = []
    for kind in ("S1", "S2", "S3"):
        for lab, t_end, maxr, start in (("base", 569, 0.10, "i"), ("from 7:00", 569, 0.10, "i7"),
                                       ("hold to 11:00", 660, 0.10, "i"), ("no 10% risk cap", 569, 0.5, "i")):
            for r in s20.iter_rows(named=True):
                i = r[start]
                if i is None:
                    continue
                t = trade(bars[r["cid"]], i, kind, t_end, maxr)
                if t:
                    trs.append({**t, "cid": r["cid"], "date": r["date"], "y": r["y"], "entry": kind, "variant": lab})
    tr = pl.DataFrame(trs)
    tr.write_parquet(GG / "trades_spike.parquet")
    for slip in (0.003, 0.006, 0.01):
        out = []
        for lab in ("base", "from 7:00", "hold to 11:00", "no 10% risk cap"):
            for e in ("S1", "S2", "S3"):
                for pn, lo, hi in PERIODS + [("all", 2017, 2026)]:
                    x = costs(tr.filter((pl.col("variant") == lab) & (pl.col("entry") == e) & pl.col("y").is_between(lo, hi)), slip)
                    if x.height == 0:
                        continue
                    out.append({"variant": lab, "entry": e, "period": pn, "trades": x.height,
                                "win %": round(100 * (x["R"] > 0).mean(), 1),
                                "risk % (median)": round(100 * (x["riskps"] / x["fill"]).median(), 2),
                                "gross % (mean)": round(100 * x["gross"].mean(), 2),
                                "gross R (mean)": round(((x["exit"] - x["fill"]) / x["riskps"]).mean(), 3),
                                "net R (mean)": round(x["R"].mean(), 3)})
        L.append(f"\n### Spike trades, slippage {100*slip:.1f}% per side + commission\n")
        L.append(md(pl.DataFrame(out)))
    out = []
    for e in ("S1", "S2", "S3"):
        for slip in (0.003, 0.006):
            x = tr.filter((pl.col("variant") == "base") & (pl.col("entry") == e))
            out.append({"entry": e, "slip %": 100 * slip, **portfolio(x, slip, yrs(2017, 2026))})
    L.append("\n$13k account, 1% risk, base rules, 2017-2026:\n")
    L.append(md(pl.DataFrame(out)))
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    fetch() if len(sys.argv) > 1 and sys.argv[1] == "fetch" else main()
