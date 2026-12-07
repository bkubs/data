# Intraday strategy research: data layer

Builds a clean, research-ready dataset of U.S. equity 1-minute and 5-minute bars
(all tickers, delisted included) from the **Massive** (formerly Polygon.io) Stocks
Developer plan.

Research only, not financial advice.

## What it produces

| Path (under `DATA_DIR`) | Contents |
|---|---|
| `raw/us_stocks_sip/minute_aggs_v1/YYYY/MM/*.csv.gz` | Untouched mirror of Massive flat files |
| `ref/tickers.parquet` | Active **and delisted** tickers: type, exchange, FIGI, delisting date |
| `ref/splits.parquet`, `ref/dividends.parquet` | Corporate actions |
| `clean/bars_1m/YYYY-MM-DD.parquet` | Clean 1m bars, all sessions, **unadjusted** prices |
| `clean/bars_5m/YYYY-MM-DD.parquet` | 5m bars built from the 1m bars, aligned to 09:30 ET |
| `clean/daily.parquet` | One row per ticker-day: RTH OHLCV, VWAP, pre/post-market stats, split factor, adjusted prices, prior close, gap, 20-day ADV/volume/volatility, universe flag |
| `clean/calendar.parquet` | Trading days, early-close flag |

Bar columns: `date, ticker, ts (ET), minute_of_day, session, open, high, low, close,
volume, transactions, spike, ohlc_fixed` (5m: `n_1m`, `n_spike` instead of flags).

## Setup (on the machine with the disk)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in the three keys + DATA_DIR
```

Keys are on https://massive.com/dashboard/keys. **Flat Files need the S3 Access
Key + Secret Key**, which are different from the REST API key.

Disk: ~13 GB raw flat files (or ~18 GB of REST Parquet) + ~15-20 GB cleaned. RAM: ~3 GB per
`clean` worker.

## Run

Two interchangeable sources produce the same `clean/` outputs:

**A. REST API only** (what this project currently uses; needs just `MASSIVE_API_KEY`):

```bash
bash scripts/run_all_rest.sh 2024-10-01 2026-12-04
```

`mdata.rest_ingest` pulls grouped daily bars for every stock, selects tickers
that were liquid on at least one day (close >= $1 and >= $500k traded; ETFs only
with a median of >= $1M/day; no warrants/rights/units/preferreds), then downloads
their full-range 1m bars (with per-bar VWAP), roughly 9k tickers and ~50 min at
16 threads. Never-liquid names are skipped, and they're outside any tradable
universe anyway.

**B. Flat files over S3** (all tickers; needs the S3 keys):

```bash
bash scripts/run_all.sh 2024-10-01          # everything, through the latest file
```

or step by step (each step is resumable / skips finished work):

```bash
python -m mdata.fetch_reference --since 2024-10-01   # ~20 s
python -m mdata.download --start 2024-10-01          # ~13 GB
python -m mdata.clean --start 2024-10-01 --workers 2 # --force to redo days
python -m mdata.build_daily                          # --min-price / --min-adv for universe
python -m mdata.validate --rest-check 2026-11-20     # READ THIS OUTPUT
```

The start date includes ~2 months of warm-up so 20-day rolling features are
valid when the ~2-year study window begins.

## Using the data

```python
from mdata.io import daily, bars, duck
d  = daily(universe=True)                       # tradable equity ticker-days
b5 = bars("5m", "2025-01-02", "2025-01-31", tickers=["AAPL"], session="rth")
con = duck()                                    # DuckDB views: bars_1m, bars_5m, daily, calendar
con.sql("select date, count(*) from bars_5m where session='rth' group by 1").show()
```

## Cleaning decisions (and why)

- **Unadjusted prices in bar files.** Flat files are unadjusted; intraday work
  doesn't need adjustment. `daily.split_factor` (multiply prices, divide volume)
  puts any day on the latest share basis; `bars(..., adjust=True)` applies it.
- **Sessions by ET clock:** overnight 20:00-04:00, pre 04:00-09:30, rth
  09:30-16:00 (13:00 on early-close days, detected from volume), post 16:00-20:00.
  Massive adds the overnight session to files from 2026-12-07 on; those bars are
  tagged `overnight` and kept out of RTH stats.
- **Dropped:** exchange test symbols, non-positive prices or volume, duplicate bars.
- **Flagged, not dropped:** `ohlc_fixed` (high/low widened to contain open/close) and
  `spike`, an isolated wick more than 10% (20% under $5) beyond the median close of
  both the 5 bars before and the 5 after. Real breakouts persist and aren't
  flagged. 5m and daily highs/lows ignore spike wicks.
- **Daily open/close** = first/last RTH minute bar, a proxy for the auction
  prints (median 0.06% from Massive's official close in testing). `open_minute`
  shows when the first RTH trade printed.
- **No lookahead in daily features:** `adv20`, `avg_vol20`, `vol20`, `n_hist`,
  `prev_close_*` and `universe_equity` use prior days only. Rolling windows count
  market days; a day with no trades counts as zero volume.
- **Survivorship:** delisted tickers are included; ticker attributes are joined
  point-in-time (by delisting date), so a recycled symbol maps to the right issuer.

## Known gaps / caveats

- Symbol changes (e.g. a rename) break a ticker's history: the new symbol starts
  with `n_hist = 0` and drops out of the universe for 20 days.
- Halts aren't marked explicitly; they show up as missing minutes.
- VWAP: exact per-bar VWAP from REST; with flat files it's approximated from typical price × volume.
- Minute aggregates follow Massive's trade-condition rules (odd lots, out-of-sequence
  prints, etc.); we don't rebuild bars from ticks.
- `mdata.sample_from_rest` builds a few-ticker sample via REST in the same layout
  (pipeline testing only; don't mix it into a real mirror).

## Tests

```bash
python -m pytest tests -q
```

## Put-selling scanner

`scripts/put_scan.py` lists cash-secured put candidates (30-45 DTE, delta
-0.15 to -0.30) on liquid, large-cap common stocks (200-day SMA and 52-week-high position flagged, not filtered),
with return on collateral, cushion, IV vs realized vol and an earnings flag.
Earnings: `covers_earnings` is `Y` when Nasdaq's calendar dates a release
before expiry, `likely` when an estimate from past SEC 8-K Item 2.02 filings
(last year's date + 52 weeks) falls before expiry, `maybe` when the estimate
is within 7 days after it, else `N` (or `unknown` for foreign filers Nasdaq
doesn't cover). `--exclude-earnings` drops Y/likely/maybe. Set `SEC_USER_AGENT`.
Ranking: `score` blends a percentile rank of annualized return with one of
delta safety (smaller |delta|), 50/50 by default (`--score-weight 0.7` = 70%
return). `--sort` switches to annual_return, iv_hv_ratio or breakeven_cushion_pct.
Output: `put_candidates_<date>.csv` (key fields) and `put_scan_<date>_full.csv`.
It skips adjusted contracts (e.g. `HON2` after a spinoff) and stale
last-trade prices. `--help` lists the knobs; `--as-of` runs it point-in-time.
Option quotes aren't on the current plan, so premiums are last trades: confirm
the bid in your broker before trading.
