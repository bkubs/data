"""Mechanical version of a small-cap "gap and go" momentum day-trading style
(low float, big pre-market gap on heavy volume, buy the breakout, tight stop, 2:1 target).
  ->  results/microcap_gapgo.md

  python -m mdata.microcap.gapgo fetch     # minute bars for candidate days (cached)
  python -m mdata.microcap.gapgo meta      # shares outstanding + overnight news for screened days
  python -m mdata.microcap.gapgo           # analysis

Protocol (written before any result of this script was seen):
  * Candidate days 2017-2026 from daily bars, used ONLY to decide which minute bars to download
    (a superset of every stock the real-time rules below could select): previous close $0.50-25,
    no split that day, day high >= 1.2x or open >= 1.1x the previous close, day volume >= 0.5x
    the 20-day average.
  * Screen at 9:30 ET, using only pre-market minute bars (4:00-9:29):
      last pre-market price $2-20 and >= 1.20x the previous close;
      pre-market volume >= 200k shares and >= 0.5x the 20-day average daily volume;
      shares outstanding (Massive point-in-time) < 20M  [variants: < 50M, no limit];
      [variant: a news item published between the previous 16:00 and 9:30].
      [variant: only the day's largest gapper that passes the screen]
  * Entries, 9:30-11:00:
      E1 break of the pre-market high (buy-stop one cent above it)
      E2 break of the 9:30-9:35 high (5-minute opening range), from 9:35
    Fill: max(trigger, the bar's open) + slippage. A bar that opens above the trigger fills at its open.
  * Stop: E1 = lowest low of the 5 minutes before entry; E2 = the opening-range low; risk clipped to
    2-10% of entry. Target = entry + 2 x risk. Time exit at the 11:00 bar's close (variant: 15:55).
    Same-bar stop and target -> stop. Bar opening below the stop (halt or gap) -> filled at its open.
  * Costs per side: commission $0.0035/share (min $0.35) on a ticket sized to risk 1% of $13k,
    plus slippage scenarios 0.1% / 0.3% / 0.6% per side (spreads on these names are often 0.2-1%).
  * Report per trade in R (multiples of the risk) and %, by period: 2017-2020, 2021-2023, 2024-2026.
    Portfolio: $13k, 1% of equity risked per trade, position capped at 100% of equity (cash
    account, no margin), one trade at a time per stock, at most 3 trades a day.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl

from ..rest import MassiveREST
from .analysis import md
from .panel import MC

GG = MC / "gapgo"
OUT = Path(__file__).resolve().parents[2] / "results" / "microcap_gapgo.md"
NY = ZoneInfo("America/New_York")


def candidates() -> pl.DataFrame:
    p = pl.scan_parquet(MC / "panel.parquet").select(
        "key", "ticker", "date", "open", "high", "close", "volume", "prev_close", "share_mult", "data_break") \
        .filter(pl.col("date") >= pl.date(2016, 11, 1)).collect().sort("key", "date")
    p = p.with_columns(pl.col("volume").rolling_mean(20).shift(1).over("key").alias("avgvol20"))
    c = p.filter((pl.col("date") >= pl.date(2017, 1, 3)) & (pl.col("share_mult") == 1)
                 & ~pl.col("data_break").fill_null(False) & pl.col("prev_close").is_between(0.5, 25)
                 & ((pl.col("high") >= 1.2 * pl.col("prev_close")) | (pl.col("open") >= 1.1 * pl.col("prev_close")))
                 & (pl.col("volume") >= 0.5 * pl.col("avgvol20")))
    return c.select("key", "ticker", "date", "prev_close", "avgvol20").with_row_index("cid")


def fetch() -> None:
    GG.mkdir(parents=True, exist_ok=True)
    c = candidates()
    c.write_parquet(GG / "candidates.parquet")
    api = MassiveREST()
    years = sorted(c["date"].dt.year().unique().to_list())
    for y in years:
        f = GG / f"min_{y}.parquet"
        if f.exists():
            continue
        cy = c.filter(pl.col("date").dt.year() == y)

        def one(row):
            cid, t, d = row
            try:
                r = api.get(f"/v2/aggs/ticker/{t}/range/1/minute/{d}/{d}",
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
        with ThreadPoolExecutor(16) as ex:
            parts = [x for x in ex.map(one, rows) if x is not None]
        df = pl.concat(parts).with_columns(pl.col("cid").cast(pl.UInt32))
        df.write_parquet(f)
        print(y, len(rows), "candidates,", len(parts), "with minute data,", df.height, "bars", flush=True)


# ------------------------------------------------------------------ screen at 9:30
def minutes(year: int) -> pl.DataFrame:
    m = pl.read_parquet(GG / f"min_{year}.parquet")
    ts = pl.from_epoch("t", time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York")
    return m.with_columns(ts.dt.hour().cast(pl.Int32).mul(60).add(ts.dt.minute().cast(pl.Int32)).alias("mm"))


def screen_all() -> pl.DataFrame:
    c = pl.read_parquet(GG / "candidates.parquet")
    out = []
    for f in sorted(GG.glob("min_*.parquet")):
        m = minutes(int(f.stem[4:]))
        pm = m.filter(pl.col("mm").is_between(240, 569)).sort("cid", "t").group_by("cid").agg(
            pl.col("c").last().alias("pm_last"), pl.col("h").max().alias("pm_high"), pl.col("v").sum().alias("pm_vol"))
        out.append(pm)
    pm = pl.concat(out).join(c, on="cid")
    return pm.with_columns((pl.col("pm_last") / pl.col("prev_close") - 1).alias("gap")).filter(
        pl.col("pm_last").is_between(2, 20) & (pl.col("gap") >= 0.20)
        & (pl.col("pm_vol") >= 200_000) & (pl.col("pm_vol") >= 0.5 * pl.col("avgvol20")))


def meta() -> None:
    s = screen_all()
    api = MassiveREST()

    def one(row):
        cid, t, d = row
        sh = None
        try:
            r = api.get(f"/v3/reference/tickers/{t}", {"date": str(d)}).get("results") or {}
            sh = r.get("share_class_shares_outstanding") or r.get("weighted_shares_outstanding")
        except Exception:
            pass
        prev = d - timedelta(days=4)
        lo = datetime(prev.year, prev.month, prev.day, 16, 0, tzinfo=NY)
        hi = datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY)
        news = None
        try:
            items = api.get("/v2/reference/news", {"ticker": t, "published_utc.gte": lo.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                   "published_utc.lte": hi.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                   "limit": 50}).get("results") or []
            # the most recent previous session's 16:00 is not known here exactly; keep items after the
            # last weekday before d at 16:00
            pd_ = d - timedelta(days=1)
            while pd_.weekday() >= 5:
                pd_ -= timedelta(days=1)
            lo2 = datetime(pd_.year, pd_.month, pd_.day, 16, 0, tzinfo=NY)
            news = sum(1 for x in items if datetime.fromisoformat(x["published_utc"].replace("Z", "+00:00")) >= lo2)
        except Exception:
            pass
        return {"cid": cid, "shares": sh, "news": news}

    rows = list(zip(s["cid"].to_list(), s["ticker"].to_list(), s["date"].to_list()))
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(one, rows))
    pl.DataFrame(res, schema={"cid": pl.UInt32, "shares": pl.Float64, "news": pl.Int64}).write_parquet(GG / "meta.parquet")
    print("screened days", len(rows))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "analyze"
    if cmd == "fetch":
        fetch()
    elif cmd == "meta":
        meta()
    else:
        from .gapgo_analysis import main
        main()
