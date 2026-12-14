"""Shared helpers for option studies (results/opt_plan.md): cached Massive calls, chains, bars, Black-Scholes, fills."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import orjson
import polars as pl

from .. import config as C
from ..rest import MassiveREST

START, END = date(2024, 12, 13), date(2026, 12, 4)
H1_END = date(2025, 11, 30)
CACHE = C.DATA_DIR / "options" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
NY = ZoneInfo("America/New_York")
api = MassiveREST()


def cached(url: str, params: dict) -> list:
    key = hashlib.sha1((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    f = CACHE / f"{key}.json"
    if f.exists():
        return orjson.loads(f.read_bytes())["results"]
    out = list(api.paginate(url, params))
    f.write_bytes(orjson.dumps({"results": out}))
    return out


def chain(und, as_of, exp_lo, exp_hi, cp=None, k_lo=None, k_hi=None) -> list[dict]:
    p = {"underlying_ticker": und, "as_of": str(as_of), "expiration_date.gte": str(exp_lo), "expiration_date.lte": str(exp_hi),
         "limit": 1000}
    if cp:
        p["contract_type"] = cp
    if k_lo is not None:
        p["strike_price.gte"] = round(k_lo, 2)
    if k_hi is not None:
        p["strike_price.lte"] = round(k_hi, 2)
    return cached("/v3/reference/options/contracts", p)


def daily_bars(tk: str, exp: str) -> dict:
    r = cached(f"/v2/aggs/ticker/{tk}/range/1/day/{START}/{exp}", {"adjusted": "false", "limit": 50000})
    return {datetime.fromtimestamp(b["t"] / 1000, NY).date(): b["c"] for b in r}


def minute_bars(tk: str, d0: date, d1: date) -> dict:
    """{(date, minute_of_day): close}"""
    r = cached(f"/v2/aggs/ticker/{tk}/range/1/minute/{d0}/{d1}", {"adjusted": "false", "limit": 50000})
    out = {}
    for b in r:
        t = datetime.fromtimestamp(b["t"] / 1000, NY)
        out[(t.date(), t.hour * 60 + t.minute)] = b["c"]
    return out


def px_at(mb: dict, d: date, m: int, back: int = 20, fwd: int = 0):
    for k in range(0, back + 1):
        v = mb.get((d, m - k))
        if v:
            return v
    for k in range(1, fwd + 1):
        v = mb.get((d, m + k))
        if v:
            return v
    return None


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S, K, T, r, s, cp):
    if T <= 0 or s <= 0:
        return (max(S - K, 0) if cp == "call" else max(K - S, 0)), (1.0 if (cp == "call" and S > K) else 0.0)
    sq = s * math.sqrt(T)
    d1 = (math.log(S / K) + (r + s * s / 2) * T) / sq
    d2 = d1 - sq
    if cp == "call":
        return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2), ncdf(d1)
    return K * math.exp(-r * T) * ncdf(-d2) - S * ncdf(-d1), ncdf(d1) - 1


def iv(S, K, T, r, px, cp):
    lo, hi = 0.005, 8.0
    if T <= 0 or px <= bs(S, K, T, r, lo, cp)[0] + 1e-9 or px >= bs(S, K, T, r, hi, cp)[0]:
        return None
    for _ in range(60):
        m = (lo + hi) / 2
        if bs(S, K, T, r, m, cp)[0] > px:
            hi = m
        else:
            lo = m
    return m


def delta(S, K, T, r, px, cp):
    s = iv(S, K, T, r, px, cp)
    return None if s is None else bs(S, K, T, r, s, cp)[1]


def fill(px, side, slip, tick=0.02):
    """side=+1 buy, -1 sell. Half-spread proxy = max(slip*px, tick) (0 when slip == 0)."""
    h = 0.0 if slip == 0 else max(slip * px, tick)
    return max(px + side * h, 0.0)


def rf_daily() -> dict:
    y = pl.read_parquet(C.REF_DIR / "treasury_yields.parquet").select("date", "yield_3_month").sort("date")
    cal = pl.DataFrame({"date": pl.date_range(START - timedelta(10), END, eager=True)})
    j = cal.join_asof(y, on="date", strategy="backward")
    return {a: (b or 0) / 100 for a, b in j.iter_rows()}


def underlying(tickers) -> pl.DataFrame:
    return pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "open", "close", "div", "ret_tr", "vol60"]) \
        .filter(pl.col("ticker").is_in(list(tickers)), pl.col("date").is_between(START - timedelta(60), END))


def metrics(eq: np.ndarray, rfa: np.ndarray) -> dict:
    r = np.diff(eq) / eq[:-1]
    ex = r - rfa[1:]
    yrs = (len(eq) - 1) / 252
    return {"CAGR_%": round(((eq[-1] / eq[0]) ** (1 / yrs) - 1) * 100, 1), "vol_%": round(r.std() * math.sqrt(252) * 100, 1),
            "sharpe": round(ex.mean() / ex.std() * math.sqrt(252), 2) if ex.std() > 0 else None,
            "maxDD_%": round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1)}


def tstat(x: pl.Series) -> float | None:
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def half(d: date) -> str:
    return "H1" if d <= H1_END else "H2"
