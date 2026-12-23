"""Cash-secured put scanner: decent stocks, decent premium, 25-45 DTE.

Pipeline (cheapest filters first, so the expensive option calls run on a
short list):

  1. Universe   one grouped-daily call -> U.S. common stocks above MIN_PRICE
                with real dollar volume.
  2. Quality    per-ticker daily history (1 call each) -> 20-day ADV, 200-day
                SMA, 30-day realized vol, drawdown from 52-week high; then
                market cap from ticker details (1 call each) for survivors.
  3. Options    per-underlying snapshot, filtered server-side to puts in the
                DTE window with strikes 70-100% of spot.
  4. Metrics    premium, return on collateral (period + annualized), cushion,
                breakeven, IV vs realized vol, earnings inside the trade.
  5. Output     every passing contract, plus the best contract per stock.

Historical mode (--as-of before the latest session) prices contracts
point-in-time from their daily bar and backs out IV/delta with
Black-Scholes, as the original script did.

Research tool, not advice. Last-trade premiums can be stale; check the live
bid/ask in your broker before placing an order.

Usage:
    python scripts/put_scan.py                       # latest session
    python scripts/put_scan.py --as-of 2026-11-20    # point-in-time
    python scripts/put_scan.py --tickers AAPL,MSFT,JPM --exclude-earnings
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mdata import config  # noqa: E402  (loads .env; MASSIVE_API_KEY)

API = "https://api.massive.com"
NY = ZoneInfo("America/New_York")


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------

@dataclass
class Settings:
    as_of: str | None = None           # None = latest completed session / live
    min_dte: int = 25        # 25 reaches the monthly expiry when the 30-45 window holds only weeklies
    max_dte: int = 45

    # Underlying quality ("would I be OK owning 100 shares?")
    min_price: float = 50.0
    min_adv_usd: float = 50e6          # 20-day average dollar volume
    min_market_cap: float = 10e9
    max_collateral: float = 30_000.0   # strike * 100 (was "strike <= 300")

    # Contract filters
    delta_min: float = -0.30           # delta band: not too close to the money
    delta_max: float = -0.15           # ...and not so far out the premium is crumbs
    min_open_interest: int = 100
    min_volume: int = 1                # traded in the session -> price is current
    max_spread_pct: float = 0.10       # only applied when bid/ask exist
    min_annual_return: float = 0.10    # premium / (strike - premium), annualized
    max_annual_return: float = 1.00    # above this the market sees something you don't
    exclude_earnings: bool = False     # drop covers_earnings in Y / likely / maybe
    earnings_sources: tuple[str, ...] = ("nasdaq", "sec")
    earnings_buffer_days: int = 7      # estimate this close after expiry -> "maybe"

    # Blended score: weight on return rank vs. delta-safety rank (0.5 = 50/50).
    score_weight: float = 0.5
    sort_by: str = "score"

    tickers: list[str] | None = None   # restrict to a watchlist
    risk_free_rate: float = 0.04
    workers: int = 8
    out_dir: str = "results/put_scan"


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class HTTPStatusError(RuntimeError):
    def __init__(self, status: int, url: str, body: str):
        super().__init__(f"HTTP {status} for {url}: {body[:300]}")
        self.status = status


def build_session() -> requests.Session:
    retry = Retry(
        total=6, backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True, raise_on_status=False,
    )
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=retry, pool_connections=32, pool_maxsize=32))
    s.headers["Accept"] = "application/json"
    key = config.api_key()  # never hard-code the key in the script
    if key:
        s.headers["Authorization"] = f"Bearer {key}"
    return s


def get_json(s: requests.Session, url: str, params: dict | None = None) -> dict:
    if url.startswith("/"):
        url = API + url
    r = s.get(url, params=params, timeout=(10, 60))
    if r.status_code != 200:
        raise HTTPStatusError(r.status_code, r.url, r.text)
    return r.json()


def get_json_or_none(s: requests.Session, url: str, params: dict | None = None) -> dict | None:
    """None on 403/404 (no data, or not on this plan)."""
    try:
        return get_json(s, url, params)
    except HTTPStatusError as exc:
        if exc.status in (403, 404):
            return None
        raise


def paginate(s: requests.Session, url: str, params: dict | None = None) -> Iterable[dict]:
    data = get_json(s, url, params)
    while True:
        yield from data.get("results") or []
        nxt = data.get("next_url")
        if not nxt:
            return
        data = get_json(s, nxt)


def parallel_map(fn: Callable, items: list, workers: int, label: str) -> list:
    out = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, result in enumerate(pool.map(fn, items), start=1):
            out.append(result)
            if i % 100 == 0 or i == len(items):
                print(f"  {label}: {i:,}/{len(items):,}")
    return out


# --------------------------------------------------------------------------
# Step 1: universe
# --------------------------------------------------------------------------

def grouped_daily(s: requests.Session, start: date, lookback: int = 7) -> tuple[date, pd.DataFrame]:
    """Most recent day on/before `start` with grouped daily bars."""
    for back in range(lookback + 1):
        day = start - timedelta(days=back)
        if day.weekday() >= 5:
            continue
        data = get_json_or_none(
            s, f"/v2/aggs/grouped/locale/us/market/stocks/{day}", {"adjusted": "true"})
        rows = (data or {}).get("results") or []
        if rows:
            df = pd.DataFrame(rows).rename(columns={"T": "ticker", "c": "close", "v": "volume", "vw": "vwap"})
            return day, df[["ticker", "close", "volume", "vwap"]]
    raise RuntimeError(f"No grouped daily bars within {lookback} days before {start}")


def common_stock_tickers(s: requests.Session) -> set[str]:
    params = {"market": "stocks", "type": "CS", "active": "true", "limit": 1000}
    return {r["ticker"] for r in paginate(s, "/v3/reference/tickers", params) if r.get("ticker")}


# --------------------------------------------------------------------------
# Step 2: quality
# --------------------------------------------------------------------------

def stock_stats(s: requests.Session, ticker: str, day: date) -> dict[str, Any]:
    """20d ADV, 200d SMA, 30d realized vol, 52w drawdown, all as of `day`."""
    start = day - timedelta(days=400)
    data = get_json_or_none(
        s, f"/v2/aggs/ticker/{ticker}/range/1/day/{start}/{day}",
        {"adjusted": "true", "sort": "asc", "limit": 5000})
    bars = (data or {}).get("results") or []
    if len(bars) < 200:
        return {"ticker": ticker}
    close = np.array([b["c"] for b in bars], dtype=float)
    dollar_vol = np.array([b["v"] * b.get("vw", b["c"]) for b in bars], dtype=float)
    log_ret = np.diff(np.log(close))
    return {
        "ticker": ticker,
        "adv20_usd": dollar_vol[-20:].mean(),
        "sma200": close[-200:].mean(),
        "hv30": log_ret[-30:].std(ddof=1) * math.sqrt(252),
        "high_52w": close[-252:].max(),
    }


def market_cap(s: requests.Session, ticker: str) -> tuple[str, float | None, str | None, str | None]:
    data = get_json_or_none(s, f"/v3/reference/tickers/{ticker}")
    res = (data or {}).get("results") or {}
    return ticker, res.get("market_cap"), res.get("sic_description"), res.get("cik")


# --------------------------------------------------------------------------
# Step 3a: option data, live snapshot
# --------------------------------------------------------------------------

def snapshot_puts(s: requests.Session, ticker: str, spot: float, cfg: Settings,
                  exp_lo: str, exp_hi: str) -> list[dict]:
    params = {
        "contract_type": "put",
        "expiration_date.gte": exp_lo,
        "expiration_date.lte": exp_hi,
        # server-side moneyness filter: far fewer pages than pulling the chain
        "strike_price.gte": round(spot * 0.70, 2),
        "strike_price.lte": round(min(spot, cfg.max_collateral / 100), 2),
        "limit": 250,
    }
    rows = []
    try:
        results = list(paginate(s, f"/v3/snapshot/options/{ticker}", params))
    except HTTPStatusError as exc:
        if exc.status in (403, 404):
            return rows
        raise
    for r in results:
        d = r.get("details") or {}
        day = r.get("day") or {}
        q = r.get("last_quote") or {}  # only present on plans with option quotes
        ua = r.get("underlying_asset") or {}
        rows.append({
            "underlying_ticker": ticker,
            "ticker": d.get("ticker"),
            "expiration_date": d.get("expiration_date"),
            "strike_price": d.get("strike_price"),
            "underlying_price": ua.get("price") or spot,
            # Before the open the "day" block resets to the new session and
            # holds only previous_close, so fall back to that.
            "last": day.get("close") if day.get("close") is not None else day.get("previous_close"),
            "from_prev_close": day.get("close") is None and day.get("previous_close") is not None,
            "volume": day.get("volume"),
            "last_trade_ns": day.get("last_updated"),
            "bid": q.get("bid"),
            "ask": q.get("ask"),
            "open_interest": r.get("open_interest"),
            "delta": (r.get("greeks") or {}).get("delta"),
            "implied_volatility": r.get("implied_volatility"),
        })
    return rows


# --------------------------------------------------------------------------
# Step 3b: option data, point-in-time (historical as-of)
# --------------------------------------------------------------------------

def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_put(s: float, k: float, t: float, r: float, sig: float) -> tuple[float, float]:
    """(price, delta) of a European put."""
    d1 = (math.log(s / k) + (r + 0.5 * sig * sig) * t) / (sig * math.sqrt(t))
    d2 = d1 - sig * math.sqrt(t)
    return k * math.exp(-r * t) * _ncdf(-d2) - s * _ncdf(-d1), _ncdf(d1) - 1.0


def implied_vol_put(price: float, s: float, k: float, t: float, r: float) -> float | None:
    if min(price, s, k, t) <= 0 or price < max(k * math.exp(-r * t) - s, 0) - 1e-6:
        return None
    lo, hi = 0.01, 5.0
    if bs_put(s, k, t, r, hi)[0] < price:
        return None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if bs_put(s, k, t, r, mid)[0] > price else (mid, hi)
    return 0.5 * (lo + hi)


def historical_puts(s: requests.Session, ticker: str, spot: float, cfg: Settings,
                    exp_lo: str, exp_hi: str, day: date) -> list[dict]:
    params = {
        "underlying_ticker": ticker, "contract_type": "put", "as_of": str(day),
        "expiration_date.gte": exp_lo, "expiration_date.lte": exp_hi,
        "strike_price.gte": round(spot * 0.70, 2),
        "strike_price.lte": round(min(spot, cfg.max_collateral / 100), 2),
        "limit": 1000,
    }
    # Contracts listed on `day` that have since expired, plus those still listed.
    contracts: dict[str, dict] = {}
    for expired in ("true", "false"):
        for c in paginate(s, "/v3/reference/options/contracts", {**params, "expired": expired}):
            contracts.setdefault(c["ticker"], c)

    rows = []
    for c in contracts.values():
        bar = get_json_or_none(s, f"/v2/aggs/ticker/{c['ticker']}/range/1/day/{day}/{day}")
        bars = (bar or {}).get("results") or []
        if not bars:
            continue
        price, k = bars[0]["c"], float(c["strike_price"])
        t = (date.fromisoformat(c["expiration_date"]) - day).days / 365.0
        iv = implied_vol_put(price, spot, k, t, cfg.risk_free_rate)
        delta = bs_put(spot, k, t, cfg.risk_free_rate, iv)[1] if iv else None
        rows.append({
            "underlying_ticker": ticker, "ticker": c["ticker"],
            "expiration_date": c["expiration_date"], "strike_price": k,
            "underlying_price": spot, "last": price, "from_prev_close": False,
            "volume": bars[0].get("v"),
            "last_trade_ns": bars[0].get("t", 0) * 1_000_000,
            "bid": None, "ask": None, "open_interest": None,  # not available point-in-time
            "delta": delta, "implied_volatility": iv,
        })
    return rows


# --------------------------------------------------------------------------
# Earnings (Nasdaq calendar, keyless)
# --------------------------------------------------------------------------

def next_earnings_nasdaq(tickers: set[str], start: date, end: date) -> dict[str, str]:
    """First earnings date in [start, end] per ticker. Only weekdays up to the
    last expiration are scanned: later dates can't fall inside the trade."""
    url = "https://api.nasdaq.com/api/calendar/earnings"
    # Nasdaq's API stalls or refuses requests without a full browser User-Agent.
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    found: dict[str, str] = {}
    day, failures = start, 0
    while day <= end and len(found) < len(tickers):
        if day.weekday() < 5:
            try:
                r = requests.get(url, headers=headers, params={"date": str(day)}, timeout=(5, 20))
                r.raise_for_status()
                for row in ((r.json().get("data") or {}).get("rows")) or []:
                    sym = (row.get("symbol") or "").replace("/", ".")
                    if sym in tickers and sym not in found:
                        found[sym] = str(day)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                if failures == 3:
                    print(f"  WARNING: Nasdaq earnings calendar unreachable ({exc}); "
                          "earnings flag will be 'unknown'.")
                    return {}
            time.sleep(0.25)
        day += timedelta(days=1)
    return found


# SEC EDGAR: every U.S. earnings release is filed as an 8-K with Item 2.02
# ("Results of Operations"). Companies report on nearly the same week each
# year, so last year's date + 52 weeks estimates the next one.
# SEC asks for a User-Agent naming you and an email: set SEC_USER_AGENT.
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "put-scan research script")


def earnings_history_sec(cik: str | None) -> list[date]:
    """Dates of past earnings releases (8-K Item 2.02), oldest first."""
    if not cik:
        return []
    url = f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"
    for attempt in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": SEC_USER_AGENT}, timeout=(5, 30))
            if r.status_code == 404:
                return []
            r.raise_for_status()
            recent = r.json()["filings"]["recent"]
            break
        except Exception:  # noqa: BLE001
            if attempt == 2:
                return []
            time.sleep(2 ** attempt)
    time.sleep(0.15)  # SEC fair-access limit is 10 requests/second
    out: list[date] = []
    for form, filed, items in zip(recent["form"], recent["filingDate"], recent["items"]):
        if form in ("8-K", "8-K/A") and "2.02" in (items or ""):
            d = date.fromisoformat(filed)
            if not out or min(abs((d - x).days) for x in out) > 20:  # one per quarter
                out.append(d)
    return sorted(out)


def estimate_next_earnings(history: list[date], today: date) -> date | None:
    if not history:
        return None
    last = history[-1]
    # Year-ago releases for quarters not yet reported, shifted 52 weeks.
    candidates = [d + timedelta(weeks=52) for d in history
                  if d + timedelta(weeks=52) > last + timedelta(days=45)]
    nxt = min(candidates) if candidates else last + timedelta(days=91)
    if nxt > last + timedelta(days=120):  # a quarter is missing from the history
        nxt = last + timedelta(days=91)
    return max(nxt, today)  # overdue -> treat as imminent


def earnings_dates(names: list[str], ciks: dict[str, str | None], start: date, end: date,
                   cfg: Settings) -> pd.DataFrame:
    """One row per ticker: confirmed Nasdaq date, SEC estimate, and which one
    the flag uses. Nasdaq wins when it has a date; SEC fills the gaps and
    catches dates Nasdaq hasn't listed yet."""
    rows = {t: {"underlying_ticker": t} for t in names}
    if "nasdaq" in cfg.earnings_sources:
        for t, d in next_earnings_nasdaq(set(names), start, end).items():
            rows[t]["earnings_nasdaq"] = d
    if "sec" in cfg.earnings_sources:
        hist = parallel_map(lambda t: earnings_history_sec(ciks.get(t)), names, 4, "SEC filings")
        for t, h in zip(names, hist):
            est = estimate_next_earnings(h, start)
            rows[t]["earnings_sec_estimate"] = str(est) if est else None
            rows[t]["last_earnings"] = str(h[-1]) if h else None
    return pd.DataFrame(list(rows.values()))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def scan(cfg: Settings) -> pd.DataFrame:
    s = build_session()
    today = datetime.now(NY).date()
    latest_day, _ = grouped_daily(s, today)
    as_of = date.fromisoformat(cfg.as_of) if cfg.as_of else today
    day, bars = grouped_daily(s, as_of)
    live = day == latest_day  # the snapshot is only valid for the latest session
    print(f"Pricing date {day}; option data: {'live snapshot' if live else 'point-in-time'}")

    # DTE is counted from the date you'd actually trade (next weekday if weekend).
    trade_date = today if live else day
    while trade_date.weekday() >= 5:
        trade_date += timedelta(days=1)
    exp_lo = str(trade_date + timedelta(days=cfg.min_dte))
    exp_hi = str(trade_date + timedelta(days=cfg.max_dte))

    # 1. Universe ------------------------------------------------------------
    cs = common_stock_tickers(s)
    u = bars[bars["ticker"].isin(cs) & (bars["close"] >= cfg.min_price)].copy()
    u = u[u["volume"] * u["vwap"].fillna(u["close"]) >= cfg.min_adv_usd / 3]  # loose 1-day cut
    if cfg.tickers:
        u = u[u["ticker"].isin(cfg.tickers)]
    print(f"Universe: {len(cs):,} common stocks -> {len(u):,} above ${cfg.min_price:.0f} with volume")

    # 2. Quality -------------------------------------------------------------
    stats = pd.DataFrame(parallel_map(
        lambda t: stock_stats(s, t, day), u["ticker"].tolist(), cfg.workers, "price history"))
    u = u.merge(stats, on="ticker", how="left").dropna(subset=["sma200"])
    u["pct_vs_sma200"] = u["close"] / u["sma200"] - 1
    u["drawdown_52w"] = 1 - u["close"] / u["high_52w"]
    # Trend and 52-week position are flagged in the output, not filtered.
    u["above_sma200"] = np.where(u["close"] > u["sma200"], "Y", "N")
    u = u[u["adv20_usd"] >= cfg.min_adv_usd].copy()
    print(f"After liquidity: {len(u):,}")

    caps = parallel_map(lambda t: market_cap(s, t), u["ticker"].tolist(), cfg.workers, "market caps")
    caps_df = pd.DataFrame(caps, columns=["ticker", "market_cap", "industry", "cik"])
    u = u.merge(caps_df, on="ticker", how="left")
    u = u[u["market_cap"].fillna(0) >= cfg.min_market_cap].copy()
    print(f"After market cap >= ${cfg.min_market_cap / 1e9:.0f}B: {len(u):,} underlyings")
    if u.empty:
        return pd.DataFrame()

    # 3. Options -------------------------------------------------------------
    spot = dict(zip(u["ticker"], u["close"]))
    if live:
        fetch = lambda t: snapshot_puts(s, t, spot[t], cfg, exp_lo, exp_hi)  # noqa: E731
    else:
        fetch = lambda t: historical_puts(s, t, spot[t], cfg, exp_lo, exp_hi, day)  # noqa: E731
    chains = parallel_map(fetch, list(spot), cfg.workers, "option chains")
    df = pd.DataFrame([row for chain in chains for row in chain])
    if df.empty:
        print("No option contracts returned.")
        return df
    print(f"Put contracts in window: {len(df):,}")

    # 4. Metrics -------------------------------------------------------------
    num = ["strike_price", "underlying_price", "last", "volume", "bid", "ask",
           "open_interest", "delta", "implied_volatility"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    df["expiration_date"] = pd.to_datetime(df["expiration_date"])
    df["dte"] = (df["expiration_date"] - pd.Timestamp(trade_date)).dt.days

    has_quote = (df["bid"] > 0) & (df["ask"] >= df["bid"])
    df["mid"] = np.where(has_quote, (df["bid"] + df["ask"]) / 2, np.nan)
    df["spread_pct"] = np.where(has_quote, (df["ask"] - df["bid"]) / df["mid"], np.nan)
    # Conservative premium: the bid when quoted, else the last trade.
    df["premium"] = np.where(has_quote, df["bid"], df["last"])
    prev = df["from_prev_close"].fillna(False).astype(bool)
    df["premium_source"] = np.select([has_quote, prev], ["bid", "prev_close"], "last_trade")
    df["last_trade_et"] = pd.to_datetime(df["last_trade_ns"], unit="ns", utc=True).dt.tz_convert(NY)
    # A last trade from an earlier session is stale: the stock has moved since.
    # Pre-open, previous_close is the last session's close: accepted, flagged
    # in premium_source (a contract that didn't trade then may carry an older price).
    df["fresh_price"] = has_quote | prev | (df["last_trade_et"].dt.date == day)
    # Adjusted contracts (after spinoffs, special dividends, mergers) get a new
    # root such as HON2 and deliver something other than 100 shares; their
    # prices are meaningless against today's stock price.
    root = df["ticker"].str[2:-15]
    df["standard"] = root == df["underlying_ticker"].str.replace(".", "", regex=False)

    df["collateral"] = df["strike_price"] * 100
    df["breakeven"] = df["strike_price"] - df["premium"]
    df["cushion_pct"] = 1 - df["strike_price"] / df["underlying_price"]       # how far OTM
    df["breakeven_cushion_pct"] = 1 - df["breakeven"] / df["underlying_price"]
    df["period_return"] = df["premium"] / df["breakeven"]                      # on cash at risk
    df["annual_return"] = df["period_return"] * 365 / df["dte"]
    df["prob_otm_approx"] = 1 + df["delta"]
    df = df.merge(u[["ticker", "market_cap", "industry", "adv20_usd", "sma200", "pct_vs_sma200",
                     "above_sma200", "high_52w", "drawdown_52w", "hv30"]].rename(columns={"ticker": "underlying_ticker"}),
                  on="underlying_ticker", how="left")
    df["iv_hv_ratio"] = df["implied_volatility"] / df["hv30"]  # >1: options rich vs realized

    # 5. Filters -------------------------------------------------------------
    n0 = len(df)
    # Open interest isn't available point-in-time, so only filter it live.
    oi_ok = df["open_interest"] >= cfg.min_open_interest if live else True
    df = df[
        df["standard"]
        & df["fresh_price"]
        & df["delta"].between(cfg.delta_min, cfg.delta_max)
        & (df["premium"] > 0)
        & ((df["volume"].fillna(0) >= cfg.min_volume) | prev)  # no volume yet pre-open
        & oi_ok
        & (df["spread_pct"].isna() | (df["spread_pct"] <= cfg.max_spread_pct))
        & df["annual_return"].between(cfg.min_annual_return, cfg.max_annual_return)
        & (df["collateral"] <= cfg.max_collateral)
    ].copy()
    print(f"Contract filters: {n0:,} -> {len(df):,}")

    # Pre-open, previous_close can be days old for a contract that didn't trade
    # in the last session. Confirm each one against that session's daily bar.
    prev_rows = df.index[df["premium_source"] == "prev_close"]
    if len(prev_rows):
        def session_volume(tk: str) -> float:
            bar = get_json_or_none(s, f"/v2/aggs/ticker/{tk}/range/1/day/{day}/{day}")
            res = (bar or {}).get("results") or []
            return res[0].get("v", 0) if res else 0

        vols = parallel_map(session_volume, df.loc[prev_rows, "ticker"].tolist(),
                            cfg.workers, "pre-open price check")
        df.loc[prev_rows, "volume"] = vols
        stale = prev_rows[[v < cfg.min_volume for v in vols]]
        df = df.drop(stale)
        print(f"Pre-open check: dropped {len(stale):,} contracts with no trade on {day}")
    if df.empty:
        return df

    # Earnings inside the trade window: the main event risk for short puts.
    names = sorted(set(df["underlying_ticker"]))
    ciks = dict(zip(u["ticker"], u["cik"]))
    ed = earnings_dates(names, ciks, trade_date, df["expiration_date"].max().date(), cfg)
    for c in ["earnings_nasdaq", "earnings_sec_estimate", "last_earnings"]:
        ed[c] = pd.to_datetime(ed[c]) if c in ed else pd.NaT
    df = df.merge(ed, on="underlying_ticker", how="left")
    confirmed = df["earnings_nasdaq"]
    estimate = df["earnings_sec_estimate"]
    exp = df["expiration_date"]
    buffer = pd.Timedelta(days=cfg.earnings_buffer_days)
    df["next_earnings"] = confirmed.fillna(estimate)
    df["earnings_source"] = np.select(
        [confirmed.notna(), estimate.notna()], ["nasdaq", "sec_estimate"], "none")
    df["covers_earnings"] = np.select(
        [confirmed <= exp,                       # dated release before expiry
         estimate <= exp,                        # estimated release before expiry
         estimate <= exp + buffer,               # estimate just after expiry: could slip earlier
         confirmed.notna() | estimate.notna()],
        ["Y", "likely", "maybe", "N"], "unknown")
    n = df.drop_duplicates("underlying_ticker")["covers_earnings"].value_counts().to_dict()
    print(f"Earnings flag by stock: {n}")
    if cfg.exclude_earnings:
        df = df[~df["covers_earnings"].isin(["Y", "likely", "maybe"])]
        print(f"After excluding earnings: {len(df):,} contracts")

    # Blended reward / safety score. Percentile ranks put both on a 0-100
    # scale within this scan, so neither dominates because of its units.
    df["return_rank"] = df["annual_return"].rank(pct=True) * 100
    df["safety_rank"] = (-df["delta"].abs()).rank(pct=True) * 100  # smaller |delta| = safer
    w = cfg.score_weight
    df["score"] = w * df["return_rank"] + (1 - w) * df["safety_rank"]
    df["pricing_date"] = str(day)
    return df.sort_values(cfg.sort_by, ascending=False)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    d = Settings()
    p.add_argument("--as-of", help="YYYY-MM-DD; default latest session (live snapshot)")
    p.add_argument("--min-dte", type=int, default=d.min_dte)
    p.add_argument("--max-dte", type=int, default=d.max_dte)
    p.add_argument("--min-price", type=float, default=d.min_price)
    p.add_argument("--min-market-cap", type=float, default=d.min_market_cap)
    p.add_argument("--min-adv", type=float, default=d.min_adv_usd, help="20d avg dollar volume")
    p.add_argument("--max-collateral", type=float, default=d.max_collateral)
    p.add_argument("--delta", type=float, nargs=2, default=[d.delta_min, d.delta_max],
                   metavar=("MIN", "MAX"), help="e.g. --delta -0.30 -0.15")
    p.add_argument("--min-oi", type=int, default=d.min_open_interest)
    p.add_argument("--min-annual-return", type=float, default=d.min_annual_return)
    p.add_argument("--earnings-sources", default="nasdaq,sec",
                   help="comma list from nasdaq,sec (nasdaq = confirmed dates, "
                        "sec = estimate from past 8-K filings); empty to skip")
    p.add_argument("--earnings-buffer", type=int, default=d.earnings_buffer_days,
                   help="days after expiry an estimated date still counts as 'maybe'")
    p.add_argument("--exclude-earnings", action="store_true")
    p.add_argument("--score-weight", type=float, default=d.score_weight,
                   help="weight on return in the blended score; the rest goes to delta "
                        "safety (0.5 = 50/50, 1 = return only, 0 = safest delta only)")
    p.add_argument("--sort", default=d.sort_by,
                   choices=["score", "annual_return", "iv_hv_ratio", "breakeven_cushion_pct"],
                   help="column to rank by, highest first")
    p.add_argument("--tickers", help="comma-separated watchlist")
    p.add_argument("--workers", type=int, default=d.workers)
    p.add_argument("--out-dir", default=d.out_dir)
    a = p.parse_args()

    cfg = Settings(
        as_of=a.as_of, min_dte=a.min_dte, max_dte=a.max_dte, min_price=a.min_price,
        min_market_cap=a.min_market_cap, min_adv_usd=a.min_adv, max_collateral=a.max_collateral,
        delta_min=min(a.delta), delta_max=max(a.delta), min_open_interest=a.min_oi,
        min_annual_return=a.min_annual_return, earnings_sources=tuple(x.strip() for x in a.earnings_sources.split(",") if x.strip()),
        earnings_buffer_days=a.earnings_buffer,
        exclude_earnings=a.exclude_earnings, workers=a.workers, out_dir=a.out_dir,
        score_weight=a.score_weight, sort_by=a.sort,
        tickers=[t.strip().upper() for t in a.tickers.split(",")] if a.tickers else None,
    )
    df = scan(cfg)
    if df.empty:
        return

    out = Path(cfg.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = df["pricing_date"].iloc[0]
    df.to_csv(out / f"put_scan_{stamp}_full.csv", index=False)  # every column

    # Key fields, readable units, best contract per stock marked.
    pct = lambda c: (df[c] * 100).round(1)  # noqa: E731
    x = pd.DataFrame({
        "best_for_ticker": np.where(~df["underlying_ticker"].duplicated(), "Y", ""),
        "ticker": df["underlying_ticker"],
        "industry": df["industry"].str.title(),
        "option_symbol": df["ticker"].str[2:],
        "expiration": df["expiration_date"].dt.strftime("%Y-%m-%d"),
        "dte": df["dte"],
        "stock_price": df["underlying_price"].round(2),
        "strike": df["strike_price"],
        "premium": df["premium"],
        "premium_source": df["premium_source"],
        "premium_per_contract": (df["premium"] * 100).round(0),
        "collateral": df["collateral"].round(0),
        "breakeven": df["breakeven"].round(2),
        "cushion_pct": pct("cushion_pct"),
        "breakeven_cushion_pct": pct("breakeven_cushion_pct"),
        "return_pct": (df["period_return"] * 100).round(2),
        "annualized_return_pct": pct("annual_return"),
        "delta": df["delta"].round(3),
        "prob_otm_pct": (df["prob_otm_approx"] * 100).round(0),
        "score": df["score"].round(1),
        "return_rank": df["return_rank"].round(0),
        "safety_rank": df["safety_rank"].round(0),
        "iv_pct": pct("implied_volatility"),
        "hv30_pct": pct("hv30"),
        "iv_hv_ratio": df["iv_hv_ratio"].round(2),
        "open_interest": df["open_interest"],
        "volume": df["volume"],
        "last_trade_et": df["last_trade_et"].dt.strftime("%Y-%m-%d %H:%M"),
        "covers_earnings": df["covers_earnings"],
        "next_earnings": df["next_earnings"].dt.strftime("%Y-%m-%d"),
        "earnings_source": df["earnings_source"],
        "last_earnings": df["last_earnings"].dt.strftime("%Y-%m-%d"),
        "market_cap_bn": (df["market_cap"] / 1e9).round(1),
        "above_sma200": df["above_sma200"],
        "sma200": df["sma200"].round(2),
        "pct_vs_sma200": pct("pct_vs_sma200"),
        "high_52w": df["high_52w"].round(2),
        "pct_below_52w_high": pct("drawdown_52w"),
    })
    path = out / f"put_candidates_{stamp}.csv"
    x.to_csv(path, index=False)
    best = x[x["best_for_ticker"] == "Y"]
    print(f"\nSaved {len(x):,} contracts ({len(best):,} stocks), sorted by {cfg.sort_by}, "
          f"to {path}\n")
    print(best.head(25)[["ticker", "expiration", "strike", "stock_price", "premium", "delta",
                         "annualized_return_pct", "score", "covers_earnings"]]
          .to_string(index=False))

if __name__ == "__main__":
    main()
