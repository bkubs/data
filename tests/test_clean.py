"""Synthetic checks for the cleaning rules: python -m pytest tests -q"""
from datetime import date, datetime, timezone

import polars as pl

from mdata.clean import RAW_SCHEMA, clean_minute, make_5m

D = date(2025, 3, 4)  # EST day: 09:30 ET = 14:30 UTC


def ns(h, m):
    return int(datetime(2025, 3, 4, h, m, tzinfo=timezone.utc).timestamp() * 1e9)


def bar(t, h, m, o, hi, lo, c, v=1000):
    return {"ticker": t, "volume": v, "open": o, "close": c, "high": hi, "low": lo,
            "window_start": ns(h, m), "transactions": 10}


def frame(rows):
    return pl.DataFrame(rows, schema=RAW_SCHEMA)


def test_spike_vs_breakout_and_sessions():
    rows = []
    # WICK: flat at $50 with one bar whose high prints $70 then closes back at $50.
    for i in range(20):
        hi = 70.0 if i == 10 else 50.1
        rows.append(bar("WICK", 14, 30 + i, 50, hi, 49.9, 50))
    # RUN: steps from $50 to $70 and stays there -> genuine move, not a spike.
    for i in range(20):
        p = 50.0 if i < 10 else 70.0
        rows.append(bar("RUN", 14, 30 + i, p, p + 0.1, p - 0.1, p))
    rows.append(bar("RUN", 9, 0, 49, 49, 49, 49))       # 04:00 ET -> pre
    rows.append(bar("RUN", 21, 30, 70, 70, 70, 70))     # 16:30 ET -> post
    rows.append(bar("RUN", 2, 0, 48, 48, 48, 48))       # 21:00 ET prior evening -> overnight
    rows.append(bar("ZVZZT", 14, 31, 10, 10, 10, 10))   # test symbol -> dropped
    rows.append(bar("BAD", 14, 31, 10, 9, 11, 10))      # high < low -> fixed
    rows.append(bar("BAD", 14, 31, 10, 9, 11, 10))      # duplicate -> dropped
    out, st = clean_minute(frame(rows), D)

    assert out.filter(pl.col("ticker") == "WICK")["spike"].sum() == 1
    assert out.filter(pl.col("ticker") == "RUN")["spike"].sum() == 0
    s = dict(out.filter(pl.col("ticker") == "RUN").group_by("session").len().iter_rows())
    assert s == {"rth": 20, "pre": 1, "post": 1, "overnight": 1}
    assert "ZVZZT" not in out["ticker"].to_list()
    b = out.filter(pl.col("ticker") == "BAD")
    assert b.height == 1 and b["ohlc_fixed"][0] and b["high"][0] == 11 and b["low"][0] == 9
    assert st["rows_dup"] == 1

    # 5m bars drop the spike wick from the high.
    b5 = make_5m(out).filter(pl.col("ticker") == "WICK")
    assert b5["high"].max() < 51
    assert b5["minute_of_day"].to_list()[:2] == [570, 575]
