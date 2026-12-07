"""Mechanical replica of a Martin Luk-style momentum swing strategy (2024 US Investing Championship
6th, 2025 1st at +969.8%): leading high-momentum stocks, breakouts and first pullbacks to rising
EMAs, intraday entries with stops at the low of the day, 0.5% of equity risked per trade, low win
rate / large winners, partial sales into strength, rest trailed on the 9-day EMA.
  ->  results/microcap_luk.md

  python -m mdata.microcap.luk setups   # daily indicators + setup days
  python -m mdata.microcap.luk fetch    # minute bars (9:30-16:00) for every setup day
  python -m mdata.microcap.luk          # simulation + report

What is known about his method comes from second-hand summaries of interviews (no rulebook):
pullbacks of 3-7 days into the rising 9/21 EMA (and anchored VWAP), bought when the stock reclaims
intraday; breakouts in 2024; stops just under the reclaim / low of day, kept under about half the
stock's average daily range (ADR); 0.5% risk per trade, up to ~280% exposure on margin; trims into
strength and trails the rest on the 9 EMA (21/50 EMA in strong trends); cuts a trade the same day
when there is no follow-through; 2024: 104 winners / 319 losers (23%), average win +15%, average
loss -3%.

Rules (fixed before any result was seen). Indicators use split-adjusted closes and only data
through day t-1; entries happen on day t.
  Universe: US common stock, close >= $3, 20-day average dollar volume >= $20M,
    ADR20 = mean(high/low - 1, 20 days) >= 4%, EMA21 > EMA50 and close > EMA50,
    and a momentum leader: top 3% of that liquid universe by 21-, 63- or 126-day return.
  PB  first pullback: the highest high of the last 20 sessions was 3-7 sessions before t-1;
      the low of t-1 is within 2% of the 9-day EMA or below it; close(t-1) >= 0.98 x EMA21;
      EMA21 rising (above its value 5 sessions earlier); pullback depth from that high <= 3 x ADR.
  BO  breakout: the 10-session range (highest high / lowest low - 1) <= 2 x ADR, close(t-1) in the
      top 30% of that range and above EMA21, range high within 5% of the 63-day high.
  Entry on day t, 9:35-15:30, one-minute bars: buy-stop one cent above the 5-minute opening-range
    high, and for PB also above EMA9(t-1) (the reclaim), for BO above the 10-session range high.
    Fill = max(trigger, bar open). Stop = low of the day so far (before the entry bar), less 1 cent.
    Skipped if the stop is more than 0.5 x ADR below the fill (variant 1.0 x ADR); risk floored at
    0.5% of the fill.
  Management: hard stop. Sell 1/3 at +3R (then stop to break-even). Entry day: if no partial yet
    and the close is below the entry, sell everything at the close (no follow-through).
    From day 2: sell the rest at the close when the close is below the 9-day EMA (variant: 21 EMA).
    Daily bars after day 1: open at/below the stop -> sold at the open; low at/below the stop ->
    at the stop; stop and +3R both touched the same day -> stop first.
  Costs: slippage 0.1% per side (variant 0.25%), commission $0.0035/share (min $0.35).
  Account: $13,000 from 2017-01, 0.5% of equity risked per trade (variant 1%), one position per
    stock, position <= 50% of equity, gross exposure <= 100% (cash) or 200% (Reg T margin; borrowed
    money charged at the T-bill rate + 1.5%), idle cash earns T-bills. New entries only use the
    exposure left by the previous close's positions. Variant: no new entries while QQQ closed below
    its 21-day EMA.
  Periods: 2017-2020, 2021-2023, 2024-2026 (his record years are in the last one).
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import polars as pl

from ..rest import MassiveREST
from .gapgo import NY
from .panel import MC
from .split_audit import extra_breaks

LK = MC / "luk"
OUT = Path(__file__).resolve().parents[2] / "results" / "microcap_luk.md"


def indicators() -> pl.DataFrame:
    p = pl.scan_parquet(MC / "panel.parquet").select(
        "key", "ticker", "date", "open", "high", "low", "close", "volume", "share_mult", "data_break") \
        .filter(pl.col("date") >= pl.date(2015, 6, 1)).collect()
    xb = extra_breaks().select("key", "date", pl.lit(True).alias("xb"))
    p = p.join(xb, on=["key", "date"], how="left").sort("key", "date")
    p = p.with_columns((pl.col("data_break").fill_null(False) | pl.col("xb").fill_null(False))
                       .cast(pl.Int32).cum_sum().over("key").alias("seg"))
    p = p.with_columns((pl.col("key") + "#" + pl.col("seg").cast(pl.Utf8)).alias("sid"))
    # split adjustment: multiply by the product of share_mult up to the day (continuous series)
    p = p.with_columns(pl.col("share_mult").fill_null(1.0).cum_prod().over("sid").alias("cm"))
    adj = [pl.col(c).mul(pl.col("cm")).alias("a" + c) for c in ("open", "high", "low", "close")]
    p = p.with_columns(adj)
    o = pl.col("sid")
    p = p.with_columns(
        pl.col("aclose").ewm_mean(span=9, adjust=False).over(o).alias("ema9"),
        pl.col("aclose").ewm_mean(span=21, adjust=False).over(o).alias("ema21"),
        pl.col("aclose").ewm_mean(span=50, adjust=False).over(o).alias("ema50"),
        (pl.col("ahigh") / pl.col("alow") - 1).rolling_mean(20).over(o).alias("adr"),
        (pl.col("close") * pl.col("volume")).rolling_mean(20).over(o).alias("dvol"),
        (pl.col("aclose") / pl.col("aclose").shift(21) - 1).over(o).alias("r21"),
        (pl.col("aclose") / pl.col("aclose").shift(63) - 1).over(o).alias("r63"),
        (pl.col("aclose") / pl.col("aclose").shift(126) - 1).over(o).alias("r126"),
        pl.col("ahigh").rolling_max(10).over(o).alias("hh10"),
        pl.col("alow").rolling_min(10).over(o).alias("ll10"),
        pl.col("ahigh").rolling_max(63).over(o).alias("hh63"),
        pl.col("ahigh").rolling_max(20).over(o).alias("hh20"),
        pl.int_range(pl.len()).over(o).alias("n"),
    )
    # sessions since the 20-day highest high
    p = p.with_columns(pl.when(pl.col("ahigh") >= pl.col("hh20")).then(pl.col("n")).otherwise(None)
                       .forward_fill().over(o).alias("n_hh"))
    p = p.with_columns((pl.col("n") - pl.col("n_hh")).alias("hh_age"),
                       pl.col("ema21").shift(5).over(o).alias("ema21_5"))
    return p


def setups() -> None:
    LK.mkdir(parents=True, exist_ok=True)
    p = indicators()
    p.select("sid", "key", "ticker", "date", "open", "high", "low", "close", "cm", "aclose", "ema9", "ema21",
             "share_mult").write_parquet(LK / "daily.parquet")
    liq = (pl.col("close") >= 3) & (pl.col("dvol") >= 20e6) & (pl.col("n") >= 130)
    p = p.with_columns([pl.when(liq).then(pl.col(r)).otherwise(None).rank(descending=True).over("date")
                       .truediv(pl.when(liq).then(1).otherwise(None).sum().over("date")).alias("q" + r)
                        for r in ("r21", "r63", "r126")])
    lead = liq & (pl.col("adr") >= 0.04) & (pl.col("ema21") > pl.col("ema50")) & (pl.col("aclose") > pl.col("ema50")) \
        & ((pl.col("qr21") <= 0.03) | (pl.col("qr63") <= 0.03) | (pl.col("qr126") <= 0.03))
    pb = pl.col("hh_age").is_between(3, 7) & (pl.col("alow") <= 1.02 * pl.col("ema9")) \
        & (pl.col("aclose") >= 0.98 * pl.col("ema21")) & (pl.col("ema21") > pl.col("ema21_5")) \
        & ((pl.col("hh20") - pl.col("aclose")) / pl.col("hh20") <= 3 * pl.col("adr"))
    bo = (pl.col("hh10") / pl.col("ll10") - 1 <= 2 * pl.col("adr")) \
        & ((pl.col("aclose") - pl.col("ll10")) >= 0.7 * (pl.col("hh10") - pl.col("ll10"))) \
        & (pl.col("aclose") > pl.col("ema21")) & (pl.col("hh10") >= 0.95 * pl.col("hh63"))
    s = p.filter(lead & (pb | bo)).with_columns(pb.alias("PB"), bo.alias("BO"))
    # the entry day is the next session of the same series; levels converted to that day's unadjusted prices
    nxt = p.select("sid", "n", pl.col("date").alias("edate"), pl.col("ticker").alias("eticker"),
                   pl.col("cm").alias("ecm"), pl.col("open").alias("eopen"))
    s = s.with_columns((pl.col("n") + 1).alias("n1")).join(nxt, left_on=["sid", "n1"], right_on=["sid", "n"])
    s = s.select("sid", "key", "edate", "eticker", "PB", "BO", "adr",
                 (pl.col("ema9") / pl.col("ecm")).alias("ema9_u"), (pl.col("hh10") / pl.col("ecm")).alias("hh10_u"),
                 "qr21", "qr63", "qr126", pl.min_horizontal("qr21", "qr63", "qr126").alias("qbest"))
    s = s.with_row_index("sidx")
    s.write_parquet(LK / "setups.parquet")
    print(s.height, "setup days;", s["PB"].sum(), "PB,", s["BO"].sum(), "BO")
    print(s.group_by(pl.col("edate").dt.year().alias("y")).agg(pl.len(), pl.col("PB").sum(), pl.col("BO").sum()).sort("y"))


def fetch() -> None:
    s = pl.read_parquet(LK / "setups.parquet").filter(pl.col("edate") >= pl.date(2017, 1, 3))
    api = MassiveREST()
    for y in sorted(s["edate"].dt.year().unique().to_list()):
        f = LK / f"min_{y}.parquet"
        if f.exists():
            continue
        sy = s.filter(pl.col("edate").dt.year() == y)

        def one(row):
            i, t, d = row
            a = int(datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).timestamp() * 1000)
            z = int(datetime(d.year, d.month, d.day, 15, 59, tzinfo=NY).timestamp() * 1000)
            try:
                r = api.get(f"/v2/aggs/ticker/{t}/range/1/minute/{a}/{z}",
                            {"adjusted": "false", "sort": "asc", "limit": 50000}).get("results") or []
            except Exception:
                return None
            if not r:
                return None
            return pl.DataFrame({"sidx": [i] * len(r), "t": [x["t"] for x in r],
                                 "o": [float(x["o"]) for x in r], "h": [float(x["h"]) for x in r],
                                 "l": [float(x["l"]) for x in r], "c": [float(x["c"]) for x in r]})
        rows = list(zip(sy["sidx"].to_list(), sy["eticker"].to_list(), sy["edate"].to_list()))
        with ThreadPoolExecutor(24) as ex:
            parts = [x for x in ex.map(one, rows) if x is not None]
        pl.concat(parts).with_columns(pl.col("sidx").cast(pl.UInt32)).write_parquet(f)
        print(y, len(rows), "setup days,", len(parts), "with minute data", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "setups":
        setups()
    elif cmd == "fetch":
        fetch()
    else:
        from .luk_sim import main
        main()
