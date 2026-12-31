# Research log

Data: Massive REST, 2024-10-01 .. 2026-12-04, 547 trading days, 9,255 tickers,
920M 1-minute bars. Default universe (`universe_equity`): common stock/ADRs, prior
close >= $2, 20-day ADV >= $2M, >= 20 days of history: ~3,070 names/day.

Periods: explore 2024-12-02 .. 2026-02-27 | validate 2026-03-02 .. 2026-08-31 |
holdout 2026-09-01 .. 2026-12-04 (locked). Every study run is appended to
`variants_log.jsonl`.

## 1. Gap continuation vs. fade (explore): `gap_explore.md`

Entry ~09:31 (close of the first minute), exit at the RTH close unless noted.
Returns vs. SPY, sign-adjusted (+ = gap continues, - = gap fades), bp, top/bottom
1% clipped, t-stats on daily averages. Baseline (|gap| < 2%): -2 bp, i.e. no drift.

| Setup | n | mean | t | first / second half t | net of costs* |
|---|---|---|---|---|---|
| Gap up > 10% | 3,172 | -140 | -5.9 | -4.1 / -4.2 | 111 |
| Gap up 4-6% | 9,563 | -62 | -4.1 | -3.7 / -2.0 | 36 |
| Gap up > 4%, pre-mkt rel. vol < 1x | 5,370 | ~-125 | (4-6%: -5.2; 6-10%: -3.5; >10%: -5.0) | all negative | 70-320 |
| Gap down < -10% (continues) | 2,706 | +100 | 3.4 | 2.9 / 2.0 | 66 |
| Gap up > 4%, pre-mkt rel. vol >= 10x | ~4,150 | ~0 | n.s. | | none |

\* net = |mean| minus round-trip spread/slippage (5-30 bp per side by price).
Borrow costs and short availability are NOT included yet.

Read-through:
- **Gap-ups fade, and the fade is concentrated in gaps without pre-market volume
  confirmation.** Gaps backed by heavy pre-market volume (news) don't fade. Broad:
  2,168 tickers, 69% fade on average; holds when the gap is visible pre-market.
- Monthly fade (bp): 24-12 -149, 25-01 -122, 25-02 -91, 25-03 -56, 25-04 -229,
  25-05 -46, 25-06 +36, 25-07 -109, 25-08 -119, 25-09 -127, 25-10 -32, 25-11 -255,
  25-12 -77, **26-01 +44, 26-02 +53** (the two most recent months went the other way).
- Big gap-downs keep falling, mostly in names under $20.
- Both trades are **shorts**. The plain (unclipped) mean of the > 10% gap-up fade is
  only -62 bp vs. -140 clipped: rare violent squeezes eat half the edge, so stops and
  sizing matter, and hard-to-borrow small caps may not be shortable at all.
- Multiple comparisons: ~100 cells x 6 horizons were looked at. Effects with
  |t| > 4 that hold in both halves are unlikely to be pure chance; anything weaker
  needs the validation period.

Candidate setups to freeze for validation (not yet run on validate data):
1. Short gap-ups >= 4% with pre-market relative volume < 1x, 09:31 -> close.
2. Short gap-downs <= -10% (continuation), 09:31 -> close.

## 2. Opening-range breakout (explore): `orb_explore.md`

First 1m close outside the 5/15/30-minute opening range (before 15:00), entry at that
bar's close, exits +15/30/60 min and close, vs. SPY. 2.75M events.

- **No follow-through anywhere.** On average breakouts *fail*: -4 to -12 bp (t -3 to
  -12, both halves), similar for long and short breakouts. That's smaller than costs,
  and a few bp of it is bid-ask bounce (the breakout bar's close tends to print at
  the ask/bid), so plain ORB, either way, is not tradable here.
- The bigger failures are **upside breakouts in already-hot names**: OR volume >= 10x
  its normal pace (-37 bp to close, t -5.5), breaking out in the direction of a gap
  up (-36 bp, t -5.4), range >= 3% wide (-32 bp, t -6.7), under $5 (-24 bp). All
  consistent across halves, but net of costs only ~0-16 bp, and largely the **same
  phenomenon as the gap-up fade** (gap-up names making new highs, then fading).
- Downside breakouts: no sizeable effect in any cut.

Takeaway: no new independent edge; reinforces "strength early in the day in
gappy/hot names tends to reverse by the close."

## 3. VWAP reversion vs. hold (explore): `vwap_explore.md`

5.7M checkpoint samples (10:00 ... 15:00). Long return vs. SPY by distance from
session VWAP (in daily-vol units) and by share of the session spent above VWAP.

- Mild, monotone **reversion toward VWAP**: far below (< -1 sd) +2.5 bp to close,
  far above (> +1 sd) -18 bp (t -4.6). Every bucket is below round-trip costs.
- Largest: > +1 sd above VWAP at 10:00, -33 bp (t only -1.6). Same "early strength
  fades" theme.
- **VWAP hold** (held above/below VWAP all session): **no effect** at any time of day.

## 4-6. Volume spikes, overnight drift, intraday momentum (explore): `spike_mom_explore.md`

- **First-5-minute volume spike** (>= 5x normal pace, 99k events): up-moves on a spike
  fade (with a gap up: -28 bp, t -3.1); down-moves **against** a gap up (gap up, then
  sold hard in the first 5 minutes) keep falling (+42 bp, t 3.4). Both are the
  gap-up fade again; nothing independent.
- **Overnight vs. intraday**: SPY +2.7 bp/night vs. ~0 intraday. Stocks under $5 lose
  -22 bp/day intraday (t -2.5): a headwind for any long intraday trade in cheap names.
- **Intraday momentum**: none. SPY first 30 min vs. last 30 min: corr 0.10,
  0.1 bp/day (t 0.06). Cross-sectionally the last 30 min barely depends on the
  morning move (< 3 bp).

## Synthesis after exploration

One theme recurs in five of six studies: **early strength in gappy/hot names fades
by the close** (gap-up fade, failed upside breakouts, up volume-spike fade, far above
VWAP). The other robust effect is **continuation of large gap-downs**. Breakout
follow-through, VWAP-hold trends and intraday momentum show nothing. Two setups go
to validation; see `validation_plan.md`.

## Validation (2026-03-02 .. 2026-08-31): `candidates_explore.md`, `candidates_validate.md`

Frozen setups from `validation_plan.md`, short 09:31 -> close, equal weight, raw P&L.

| | A explore | A validate | B explore | B validate |
|---|---|---|---|---|
| trades | 5,370 | 2,729 | 2,706 | 1,237 |
| mean / median per trade (bp) | +155 / +171 | +45 / +78 | +129 / +90 | -57 / -54 |
| net of costs (bp) | +124 | +20 | +95 | -91 |
| hit rate | 65% | 58% | 54% | 47% |
| t (daily, net) | 1.39 | 0.37 | 2.49 | -0.74 |
| worst trade / worst day | -131% / -34% | -89% / -18% | -289% / -32% | -216% / -18% |
| vs. SPY (diagnostic) | | +51 bp, 5 of 6 months > 0 | | -50 bp, 4 of 6 months < 0 |

**Both fail the pre-registered criteria.**
- **B (big gap-down continuation) is rejected**: it reversed sign out of sample.
- **A (low-volume gap-up fade) is weaker, not gone**: still positive in 5 of 6 months
  and +51 bp vs. SPY, but about a third of its exploration size and far from
  significant once the squeeze tail is counted. Even in exploration its daily
  t-stat was only 1.4 because of squeeze days (worst trade -131%). As frozen, it is
  not a strategy. Any fix (stops, size caps, borrow filters) is a NEW variant and
  needs fresh out-of-sample data.
- Market moves don't explain it: SPY rose ~12-14% in both periods and moved ~+6 bp
  on average over the trade windows.
- The holdout (2026-09-01 .. 2026-12-04) remains untouched.

## Side study: is VWAP a real ML feature for MPWR (1m/5m)? `ml_vwap.md`

LightGBM direction classifiers per ticker, causal features, trained on explore,
scored on validate. Significance = out-of-sample AUC lost when a feature group is
removed and the model retrained (95% day-block bootstrap CI).

**MPWR results**
- **Session VWAP** (distance from the running VWAP, its slope, time above it): removing
  it *raises* AUC slightly (-0.001 to -0.011). Not predictive beyond recent returns.
- **The bar's own VWAP vs. its close** (`bar_vw_dev`): top feature in every model.
  Removing it costs 0.014-0.017 AUC on the close-to-close target (CI excludes 0).
  Out of sample: close printed below where the bar's volume traded -> next 5 min
  +3.4 bp; above -> -4.7 bp (top-bottom decile spread 8 bp).
- **Full-day VWAP (lookahead)**: AUC 0.53 -> 0.60-0.69. Any model using daily-bar
  VWAP (e.g. the `vw` field of daily aggregates) on intraday rows is leaking.
- Targets built from VWAPs (e.g. next bar's VWAP vs. this bar's) give AUC up to 0.78,
  but that is mechanical: an average lags the latest price, so it "predicts" itself.

**Why**: the last trade of a 1-minute bar is a noisy estimate of price (bid/ask
bounce, odd lots, small temporary impact); the bar VWAP averages that noise out, so
close - VWAP is mostly noise that reverts. It's strongest where prints are sparse
and expensive: MPWR has ~83 trades and ~755 shares per minute at ~$1,380
(top-bottom spread 8 bp), vs. NVDA ~4,240 trades/min (0.7 bp), AAPL 0.4, MSFT 0.2.
Similar pattern in other high-priced, thinner names (ADI 3.4, COST 2.1, LLY 2.0, KLAC 1.9).

**Tradability**: ~3-5 bp per side from the extremes is about the size of MPWR's
half-spread, so with market orders it's gone. It's a liquidity-provision
(limit-order) effect, not a directional signal.

### Follow-up: is there any ticker where it beats the spread? `barvw_scan.md`

1,541 liquid names (median ADV >= $20M, price >= $10). Signal = top 10% of
|bar VWAP / close - 1| per ticker (threshold from explore); edge = signed 5-minute
forward return; cost = Roll (1984) effective-spread estimate from 1m closes (no
quote data on the current plan).

| Roll spread | tickers | median spread | median 5-min edge | edge / spread | share with edge > spread |
|---|---|---|---|---|---|
| < 2 bp | 135 | 1.5 | 0.3 | 0.20 | 1.5% |
| 2-4 bp | 388 | 3.0 | 1.1 | 0.37 | 0.3% |
| 4-8 bp | 538 | 5.6 | 3.2 | 0.61 | 0% |
| >= 8 bp | 468 | 11.3 | 7.9 | 0.69 | 0.2% |

- Cross-ticker corr(edge, spread) = 0.94. The edge *is* the spread: the last print
  sits at the bid or ask and drifts back toward the mid, worth roughly half to
  two-thirds of a spread. Wider-spread names have bigger edges, but never bigger
  than what you pay to trade them.
- Only 0.1% of tickers clear the spread in both periods (one name, where the Roll
  estimate itself failed). Nothing to trade with market orders.
- Market and limit orders: the effect can only be harvested by *providing*
  liquidity (posting at the bid/ask), i.e. market making, where the problems are
  queue position and adverse selection. That can't be tested without quote and
  trade data (not on the current plan: /v3/quotes and /v3/trades return
  NOT_AUTHORIZED).

## Bar-based features for the next 30 minutes (500 liquid names): `xs_features.md`

Panel of 2.6M ticker x half-hour rows (10:00 ... 15:30). Target: next-30-minute return
minus SPY. IC = daily mean cross-sectional rank correlation; q5-q1 = top-minus-bottom
quintile; cost = Roll-spread round trip on both legs (~9-10 bp).

| Feature | IC explore (t) | IC validate (t) | q5-q1 validate | verdict |
|---|---|---|---|---|
| seas_1: same half-hour, previous day (Heston-Korajczyk-Sadka) | +0.008 (3.3) | +0.014 (3.2) | +2.1 bp | real, tiny |
| seas_20: same half-hour, prior 20 days | +0.006 (2.9) | +0.014 (3.2) | +2.0 bp | real, tiny |
| rel_r30: 30-min move vs. industry peers (reversal) | -0.014 (-6.4) | -0.015 (-4.9) | -1.4 bp | real, tiny |
| r30: own 30-min move vs. SPY (reversal) | -0.017 (-5.1) | -0.016 (-3.2) | -1.0 bp | real, tiny |
| vwap_dev: distance from session VWAP (reversal) | -0.010 (-3.6) | -0.012 (-2.7) | -1.0 bp | real, tiny |
| bvc_30 / clv_30: order-flow proxies from bars (reversal) | -0.009 (-4.8) / -0.007 (-4.4) | -0.008 (-2.4) / -0.008 (-2.7) | ~-0.7 bp | real, tiny |
| ind_r30: industry catch-up (lead-lag) | -0.006 (-1.9) | -0.007 (-1.4) | | none (if anything, reverses) |
| vsurp, rv_ratio, gap, r_open, r_prev_day | ~0 | ~0 | | none |

LightGBM on all features (trained on explore): validate IC 0.017 (t 3.9), but q5-q1
only 1.3 bp per 30 min, and even its top/bottom 1% of predictions move only +2.1 /
-0.6 bp vs. ~6 bp round trip per name. Typical |30-min move vs. SPY| is ~24 bp.
Most important inputs: own 30-min reversal, then intraday seasonality.

**Verdict**: several features are statistically real and stable out of sample
(seasonality, short-term/industry-relative reversal, VWAP distance, bar order-flow
proxies), but at a 30-minute holding period they predict ~1-2 bp of a ~24 bp move,
about a fifth of the cost of trading on them. They are only useful where trading
cost is already being paid for another reason (execution timing), or if combined
into a much slower signal. The bar-derived order-flow proxies are weak stand-ins for
real signed trades and quotes.

## Earnings-day exclusion (added after validation)

Earnings dates = filing dates of SEC 8-Ks containing **Item 2.02** (Results of
Operations), from Massive's 8-K text endpoint (the categorized disclosure feed misses
most releases). 38.5k releases for 4.7k tickers (median 9 per ticker over the
period; MPWR: all 10 quarters). A filing on a non-trading day moves to the next
trading day. Trading days -1, 0, +1 are flagged `near_earnings` and removed from the
default `universe_equity` (the old universe is kept as `universe_all`). That's 4.2% of
universe days. **Not covered**: foreign issuers that file 6-K instead of 8-K (most
ADRs).

Re-run (`*_incl_earnings.md` keep the earlier versions). Validation data had already
been seen, so this is a sensitivity check, not a fresh test:

| | A explore | A validate | B explore | B validate |
|---|---|---|---|---|
| trades (vs. incl. earnings) | 4,976 (-7%) | 2,532 (-7%) | 1,698 (-37%) | 772 (-38%) |
| net per trade (bp) | +130 (was +124) | +26 (was +20) | +143 (was +95) | -102 (was -91) |
| t (daily, net) | 1.27 | 0.71 | 2.43 | -0.25 |

Gap study (explore) without earnings days: the gap-up fade gets *stronger*
(4-6%: -70 bp, t -5.7, was -62; >10%: -133 bp, t -6.4), consistent with "gaps
without news fade". Verdicts unchanged: A positive but not significant out of
sample, B fails.

## Quote/trade features (NBBO + trades, now on the plan): `quotes.md`

17 stocks (MPWR + 4 per spread tier: mega caps to volatile small caps), 45 explore
+ 35 validate random days (earnings windows and half-days excluded), 10-second
snapshots 09:35-15:50. Features: bid/ask size imbalance, order-flow imbalance
(Cont-Kukanov-Stoikov), signed trade volume (Lee-Ready), last-trade position in the
spread, past mid moves, spread level. Targets: mid 60 s / 300 s ahead.

**Costs, measured for real now.** Quoted NBBO spread vs. effective spread (what trades
actually pay): MPWR 25.9 vs 8.1 bp. The NBBO only shows round lots, and in high-priced
stocks much liquidity is odd lots inside it. AAPL 0.96 vs 0.66, QBTS 5.5 vs 4.2.

**Single features don't beat the spread** (best: 10-s signed trade flow, +1.3 bp mid
move top-vs-bottom decile vs. 3.7 bp effective spread).

**LightGBM, 5-minute horizon** (trained on explore days; P&L on validate days, market
orders paying the NBBO, with entry delayed 0.25 / 1 / 5 s, exchange fees 0.3c/share
per side):
- Overlapping signals, predicted move >= 1 spread: +3.3 bp/trade at the signal quote,
  +3.2 (0.25 s), +3.15 (1 s), +3.1 (5 s): **not a latency artifact**. After fees +2.3 bp,
  86% of 35 days positive. 1-minute horizon: no edge.
- Not momentum or reversal: trading the last 5-min move either way loses (-3.1 / -2.5
  bp); the model agrees with the last 5-min move only 46% of the time.
- Concentrated **before noon** (09:35-10:00 +11.7 bp, 10-11 +6.1, after 13:00
  negative) and in **volatile names** (QBTS, INTC, CRWV, NFLX, GOOGL, IONQ net +2.4 to
  +5.9; MPWR, GEV, META, LLY, OKLO negative).
- One position per ticker at a time (`quotes_sim.py`), 1 s delay, fees:

| rule | trades / ticker / day | net / trade | daily t | positive days |
|---|---|---|---|---|
| >= 1 spread, all day | 28.8 | +0.7 bp | 2.7 | 77% |
| >= 1 spread, before 12:00 | 13.2 | +3.1 bp | 7.4 | 86% |
| >= 1.5 spread, before 12:00 | 7.5 | +5.7 bp | 10.0 | 97% |

Caveats: the before-noon cutoff and thresholds were chosen after seeing validation;
35 validation days, one market regime; per-trade size limited to top-of-book depth
(capacity small); shorting assumed available; the model was trained on only 45 days.
**Next: one frozen test on the untouched holdout** (`holdout_plan_quotes.md`).

## HOLDOUT RESULT: quote model (2026-09-01 .. 2026-12-04, run once): `holdout_quotes.md`

Frozen per `holdout_plan_quotes.md`: model trained on explore days only, 17 tickers,
66 days (51 earnings-window ticker-days skipped), entries 09:35-12:00, market orders
1 s after the signal paying the NBBO both ways, 0.3c/share per side, one position per
ticker, 5-minute hold.

| | trades / ticker / day | net / trade | daily t | positive days | verdict |
|---|---|---|---|---|---|
| k = 1.0 spread | 13.0 | **+1.27 bp** | 3.48 | 70% | PASS |
| k = 1.5 spread | 6.9 | **+3.01 bp** | 5.80 | 76% | PASS |
| (validate, for reference: k=1.0 / 1.5) | 13.2 / 7.5 | +3.09 / +5.68 | 7.4 / 10.0 | 86% / 97% | |

- About half the validation edge, as expected after choosing the rule on validation.
- Every holdout month positive (k=1.5: +2.1, +3.5, +3.7, +2.6 bp); longs and shorts
  both positive; 09:xx +5.5, 10:xx +3.2, 11:xx ~0 (k=1.5).
- Same ticker pattern as validation: volatile, lower-priced names make money (CRWV
  +6.3, INTC +6.0, NFLX +5.3, QBTS +5.0, GOOGL +4.1 at k=1.5); the high-priced names
  lose (MPWR -27, APP -19, GEV -8, LLY -7, META -3). Those are exactly the stocks
  whose round-lot NBBO is much wider than where they really trade (odd lots inside),
  so the spread-scaled signal and NBBO-crossing execution both work against them.
  Excluding them would be a new rule chosen after the holdout, so it needs paper-
  trading confirmation, not a backtest.

**Status: first setup in this project to pass a clean out-of-sample test.** No
untouched historical data remains; the next step is paper trading.

### Daily dollar P&L on the holdout (`holdout_quotes_pnl.md`)

Trade size capped at the displayed top-of-book depth (median $3k for OKLO/IONQ,
~$12-15k for most names, up to $46k for LLY). k = 1.5, entries before noon, all 17
tickers: **~$170/day at $5k per trade, ~$320/day at $10k, ~$420/day at $25k**
(118 trades/day, 77-80% up days, worst day -$420 to -$890). Sizes beyond ~$25k add
nothing because depth caps the average trade at ~$14k, and the extra size lands in
the deep, high-priced names that lose. k = 1.0: ~$150-300/day with more variance.
Backtest Sharpe ratios of 7-16 are typical of microstructure backtests and will not
survive live trading intact; expect real fills to cut this materially.

### Which ticker to paper trade first (`mdata/studies/quotes_rank.py`)

k = 1.5, before noon, 1 s delay, fees; validate / holdout:

| ticker | trades/day | net bp/trade | t | $/day at $10k (depth-capped) |
|---|---|---|---|---|
| INTC | 17 / 19 | +13.3 / +6.0 | 5.7 / 4.3 | 229 / 113 |
| NFLX | 12 / 9 | +5.4 / +5.3 | 4.8 / 6.3 | 64 / 50 |
| GOOGL | 10 / 11 | +5.9 / +4.1 | 4.6 / 4.7 | 61 / 44 |
| AMZN | 11 / 10 | +3.7 / +3.4 | 4.0 / 3.4 | 42 / 34 |

INTC: best in both periods, tight effective spread (1.4 bp), ~$95 price (fees ~0.6 bp),
easy to borrow, ~$12.5k touch depth. Avoid for now: CRWV (negative in validation),
QBTS/IONQ/OKLO (weak or insignificant on holdout, thin depth, borrow risk), and the
high-priced names (MPWR, APP, GEV, LLY, META), which lose in both periods.
Picking the best ticker out of 17 overstates what to expect from it.

## RETRACTION: the quote-model edge was a lookahead bug

Asked to explain the buy/sell rule, the model's two largest drivers turned out to be
`spr_rel` (spread / **whole-day** median spread) and `spread_bp`. For stocks whose
spread is pinned at one tick (INTC, mega caps), spread in bp ~ 1 cent / price, so the
whole-day median spread encodes the day's average price, **including the future**.
The model recovered "where the price will average today" from spread_bp / spr_rel and
traded toward it. That explains everything that looked convincing: robust to latency
(the leak does not depend on speed), strongest in the morning (most of the day still
ahead), best in cheap one-tick-spread names, failing in high-priced names (spreads
not tick-constrained). `ntr_60` and the OFI depth scaling also used whole-day values.

Fix: trailing 30-minute medians/averages only (`quotes.py`). Quick re-test on stored
data with a causal spread ratio and `ntr_60` removed: validate rank corr of the
prediction with the next 5-min mid move falls from 0.072 to **0.009**; net per trade
at k = 0.5 / 1.0 is **-7.6 / -4.0 bp**; k = 1.5 never triggers. **No edge.**

Consequences:
- `quotes.md`, `holdout_quotes*.md`, the P&L estimates and the ticker ranking are
  INVALID (marked at the top of each file); the frozen model is renamed `_INVALID_lookahead`.
- The holdout has been looked at, so it is no longer a clean test for anything.
  Future candidates must be validated by paper trading / new data after 2026-12-04.
- The single-feature quote results are essentially unaffected (imbalance, signed
  trades and last-trade position use no normalizer; OFI's whole-day depth scaling
  carries no direction), and none of them beat the spread either.
- Other studies were checked for the same issue: their normalizers use prior days only
  (adv20, vol20, 20-day slot baselines). The full-day VWAP in `ml_vwap` was a
  deliberate leakage demo.

## Post-earnings drift (explore 2020-2022): `pead_*_explore.md`, plan `pead_plan.md`

Data: grouped daily bars 2019-06 .. 2026-12 (`mdata/daily_long.py`, split-adjusted,
23.5k tickers incl. delisted), earnings dates from 8-K Item 2.02 (116.6k releases,
2020-2026, ~16-17k/yr), quarterly EPS from Massive income statements (179k rows;
latest restated values, a mild lookahead caveat). Universe: common/ADR, >= $5,
ADV >= $5M. Entry at the close 2 days after the release, returns vs. SPY,
decile cutoffs from the prior 12 months, costs 10-40 bp round trip by liquidity.
Long-short = top minus bottom decile, t on monthly averages (33 months).

| signal | h (days) | long-short gross | net | t |
|---|---|---|---|---|
| price reaction (EAR, d-2 .. d+1 vs SPY, vol-scaled) | 5 / 10 / 20 / 40 | +8 / -45 / -40 / +21 bp | -41 / -95 / -89 / -28 | 0.1 / -0.6 / -0.6 / 0.1 |
| EPS surprise (SUE, seasonal random walk) | 5 / 10 / 20 / 40 | +12 / +71 / +81 / +58 | -33 / +26 / +36 / +13 | 0.3 / 0.9 / 0.8 / 0.4 |
| SUE, only when price reaction agrees | 5 / 10 / 20 / 40 | +4 / +31 / +69 / +161 | -41 / -15 / +24 / +115 | 0.1 / 0.4 / 0.6 / 1.1 |

- Price-reaction drift: none. Both extreme deciles lag the middle ones.
- EPS-surprise drift: right sign (top SUE decile +134 bp over 20 days vs. SPY), but
  with 12 combinations tried, a best t of 1.1 is what chance produces. Consistent with
  the literature finding PEAD has largely disappeared in liquid US stocks.
- Per the plan, nothing passed exploration, so the validation and test periods were
  NOT used; they remain clean for a future PEAD-type idea.

## Insider buying (explore 2017-2020): `insider_explore.md`, plan `insider_plan.md`

Form 4 open-market purchases (code P, 453k rows 2016-2026, 8.1k issuers), officers and
directors only, no 10b5-1 plans, no amendments; issuer CIK mapped to the ticker trading
on the filing date (delisted names kept). Long at the close of the first trading day
after the filing; universe >= $2, ADV >= $1M; costs 10-80 bp round trip by liquidity.

Two benchmarks:
1. **vs. SPY (pre-registered)**: misleading here, because insider-bought stocks are mostly
   small caps and small caps lagged SPY in 2017-2020.
2. **vs. same-day, same-liquidity-tier stocks, buy-and-hold** (`insider_bench.py`; a
   daily-rebalanced equal-weight benchmark was also tried and rejected: it is inflated
   by bid-ask bounce in small stocks).

| signal | events | 20d vs SPY | 20d vs size peers | 60d vs SPY | 60d vs size peers | net t (60d, peers) |
|---|---|---|---|---|---|---|
| ALL purchases | 9,298 | -19 bp | -16 | +77 | 0 | -1.5 |
| VALUE >= $100k | 5,169 | -16 | -10 | +101 | +13 | -0.9 |
| CLUSTER >= 2 insiders / 30 d, >= $100k | 2,691 | -24 | -12 | +195 | +48 | -1.0 |
| CEO/CFO >= $50k | 1,626 | -92 | -78 | +124 | +9 | -1.5 |

Medians vs. peers are negative everywhere (-35 to -178 bp). **No signal beats
similar-size stocks after costs.** Nothing passed exploration, so validation (2021-23)
and test (2023-26) remain untouched. Bug found and fixed during the run: two issuer
CIKs mapping to one ticker/day multiplied rows across the horizon joins.

## Trend following on daily bars (plan `trend_plan.md`): `trend_etf_*.md`, `trend_stocks_*.md`

Added first: dividends 2016-2026 (426k) -> total-return column `ret_tr` in `daily_long`
(SPY 2017-2026: 3.28x price, 3.82x total return); 3-month T-bill yields for cash.
Signals at close t, trade at close t+1; ETFs 5 bp / stocks 10 bp per side; textbook
settings, no tuning.

**A. Market timing, equal-weight across 18 ETFs** (SPY QQQ IWM DIA EFA EEM TLT IEF GLD +
9 sector SPDRs), long or T-bills:

| rule | explore 2017-21: CAGR / Sharpe / maxDD | validate 2022-23: CAGR / Sharpe / maxDD | pass? |
|---|---|---|---|
| buy & hold | 13.2% / 0.75 / -29.6% | 1.3% / -0.08 / -19.4% | |
| close > 200d SMA | 8.5 / 0.82 / -9.7 | -1.2 / -0.78 / -10.3 | explore yes, validate no |
| 50d > 200d SMA | 6.3 / 0.45 / -25.2 | 1.0 / -0.37 / -7.1 | no |
| month-end > 10-month SMA | 9.4 / 0.92 / -8.3 | -1.0 / -0.70 / -9.1 | explore yes, validate no |
| 12-month momentum > 0 | 6.0 / 0.45 / -19.9 | 0.5 / -0.38 / -9.0 | no |
| Donchian 55/20 | 4.1 / 0.48 / -6.9 | 3.2 / -0.09 / -5.0 | no (Sharpe -0.09 vs -0.08) |

2017-12 .. 2023-12 combined: buy & hold 9.2% / Sharpe 0.50 / maxDD -29.6%; 10-month SMA
5.9% / 0.50 / -9.1%; 200d SMA 5.2% / 0.42 / -10.3%. SPY alone: 12.1% / 0.57 / -33.7%
vs. SPY with 200d SMA 8.0% / 0.52 / -21.4%.

Every rule cut drawdowns sharply (to roughly a third) but gave up 3-6 points of annual
return. Risk-adjusted it is a wash at best: 2018-21 crashes favoured timing; 2022's
whipsaws, the fast 2023 recovery and 4-5% T-bill yields (the hurdle for "out" days)
did not. **No rule passed validation**, so the 2024-26 test was not used.

**B. Individual stocks** (universe >= $5, ADV >= $20M):
- Above the 200d SMA (weekly, ~46-62% of names): explore 11.3% vs. 12.7% universe
  (t -0.4), validate -3.4% vs. +0.4% (t -0.8). Slightly lower volatility, no excess. Fail.
- First 52-week high in 60 days, 60-day hold vs. same-liquidity peers: explore +110 bp net
  (t 1.0), validate +68 bp (t 0.3). Consistently positive, never significant. Fail.

## Do securities "respect" their 50/100/200-day SMA? `sma_respect.md`

1,410 securities with median and latest price > $50 and median ADV >= $5M (stocks, ETFs,
ADRs, ...), 2017-12 .. 2026-11. A touch = approach the SMA from one side (prior close
>= 0.5% away) and reach it intraday; held = no close more than 1% through it in the next
5 days. Compared with the identical test at placebo levels SMA +/- 2/3/4%.

- Pooled over all securities, the SMA is not special: hold rate at the SMA vs. placebo
  levels differs by -0.2 to +0.5 points (z -0.7 to 2.1) across the six SMA/side cases.
- Per security: 3,941 ticker x SMA tests; 185 nominally significant at p < 0.05 vs. ~197
  expected by pure chance; **0 survive the false-discovery correction**.
- No persistence: correlation of a security's "respect" between 2017-22 and 2022-26 is
  0.01 / 0.06 / 0.04 (50 / 100 / 200 day). The 50 most SMA-respecting securities in the
  first half (+17 to +22 points above placebo) were back to +2 / +3 / -1 points in the
  second half, about the same as everyone else.
- High hold rates in some names (HYG, JNK, HYS, LDUR, EEMV) reflect low volatility: they
  hold just as often at the placebo levels.

## Technical-indicator batch vs. random (plan `ta_plan.md`): `ta_levels.md`, `ta_pivots.md`, `ta_signals_*.md`

Same 1,410 securities (> $50, ADV >= $5M). Levels: touch-and-hold vs. placebo levels,
first with price-offset placebos, then with **distance-matched** placebos (the same
stock's level-to-prior-close distance from 5/10/20 days earlier), which removed several
artifacts. "Better than random" = excess > 0, t >= 3 on monthly clusters, both halves.

| level | excess hold rate (offset placebos) | excess (distance-matched / mirror) | verdict |
|---|---|---|---|
| Round numbers ($10/$50/$100) | -0.2 / +0.2 pts | n/a | random |
| Fibonacci 38.2 / 50 / 61.8% | -1.2 .. +1.5 pts, mixed signs | n/a | random (fewer significant names than chance) |
| Prior day high / low | +8.4 / +6.2 (t 8.9 / 7.2) | +1.8 / +2.1 (t 1.9 / 2.6) | artifact, fails |
| 20-day low / 52-week low (support) | -0.2 / +1.7 | -0.1 / +2.0 (t < 1.3) | random |
| **20-day high (resistance)** | +4.5 (t 7.2) | **+3.0 (t 3.5)** | **better than random** |
| **52-week high (resistance)** | +4.0 (t 5.4) | **+4.8 (t 4.9)** | **better than random** |
| Pivot P / S1 (intraday, 5-min) | +0.9 / +1.7 | +0.2 / +0.5 | random |
| **Pivot R1 (intraday resistance)** | +1.9 (t 8.1) | **+1.0 (t 5.0)** | better than random, tiny |
| Gap fill, gap up | +3.7 (vs. no-gap days) | -0.6 vs. mirror level, same day | random |
| **Gap fill, gap down** | +7.3 (t 8.3) | **+8.5 vs. mirror (t 5.1)** | **better than random** |

Per-security screens: no individual-security effects beyond chance except a handful for
prior-day and 20-day levels; persistence across halves ~0 (0.00-0.16).

Signals (net excess per trade vs. same-day universe, 10 bp per side):

| signal | explore 2017-21: net bp (t) | validate 2022-23: net bp (t) |
|---|---|---|
| RSI(2) < 10 in uptrend (long 5d) | -12.6 (-1.0) | -25.2 (-1.9) |
| close below lower Bollinger band (long 5d) | +0.1 (0.9) | -15.7 (-0.6) |
| 3 down days (long 5d) | -11.0 (-1.6) | -12.3 (-1.6) |
| MACD bullish / bearish cross (20d) | -14.6 (-1.2) / -19.8 (-2.0) | -30.1 (-2.3) / -10.9 (-0.8) |
| stochastic cross up through 20 (5d) | -27.4 (-2.4) | -29.0 (-4.3) |
| bullish / bearish engulfing (5d) | -9.6 (-1.4) / -20.5 (-3.3) | -30.4 (-5.5) / -30.5 (-5.3) |
| hammer / shooting star (5d) | -20.1 (-3.1) / -19.2 (-3.9) | -3.9 (-0.2) / -21.4 (-2.3) |
| doji (bigger move than usual?) | -0.6 (-0.1) | -0.7 (0.0) |
| inverse / regular head & shoulders (20d) | -60.0 (-3.2) / +2.7 (-0.1) | -27.2 (0.0) / -41.6 (-0.3) |
| double bottom / double top (20d) | -21.0 (-1.4) / -38.0 (-1.6) | -18.0 (-0.6) / -32.0 (-1.4) |

**No signal passes**; most are negative after costs, and the bearish candlestick
"sell" signals are significantly wrong-way (the stocks outperform afterwards:
short-term reversal). The 2024-26 test period was not used.

Overall: the only things better than random are (a) recent HIGHS acting as resistance
(20-day, 52-week, intraday R1; +1 to +5 points of hold probability) and (b) gap-downs
filling more often than equally large continuations. Lows don't act as support, round
numbers and Fibonacci levels are random, and no signal indicator beats the market.

## Trading the level effects (plan `ta_trades_plan.md`): `ta_trades_explore.md`, `ta_trades_validate.md`

Same 1,410 securities, 10 bp per side, one trade per ticker per rule per 10 days,
market-neutral = minus the equal-weight universe from the entry time (bias fix noted in
the plan: the first version measured the hedge from the prior close, which flattered
open/intraday entries on market-wide gap days).

| rule | explore net / mkt-neutral (t) | validate net / mkt-neutral (t) | win rate | verdict |
|---|---|---|---|---|
| short at the 52-week high (limit at the level) | -31 / -4 bp (0.0) | -2 / +12 (1.1) | 35-39% | fail |
| short after a close back below the 52-week high | -47 / -21 (-1.2) | -11 / -19 (-1.8) | 37-43% | fail |
| **buy at the 52-week low (limit at the level)** | -69 / **+47** (1.5) | +17 / **+38** (2.4) | 31-36% | fail (explore t < 2); only rule positive in both |
| buy after a close back above the 52-week low | -126 / -40 (-0.4) | +42 / -11 (0.8) | 34-45% | fail |
| buy gap-down at open, sell at prior close or day 5 | -27 / -22 (-4.8) | -19 / -25 (-6.6) | **72-74%** | fail |
| same with a mirror stop | -29 / -32 (-8.6) | -27 / -36 (-7.2) | 47% | fail |

- The 52-week-high resistance effect (+4-5 points of "holding" probability) is too small
  to pay for being short a stock making new highs: about half the trades get stopped out
  and the rest earn little.
- Gap-down fills: wins 72-74% of the time and still loses; gains are capped at the gap,
  losses are not. Significantly negative in both periods.
- 52-week lows: as levels they do NOT hold better than random (hold rate +1.7 / +2.0
  points vs. placebos, t 1.3 in `ta_levels.md`). Buying at the level with a limit order
  is the one rule positive in both periods, market-neutral, but only significant in
  validation; intraday fills make its hedge timing approximate. Not a pass.
- Nothing passed, so the 2024-26 test period was not used.

## VWAP rejection in weak stocks (plan `vwap_reject_plan.md`): `vwap_reject_explore_validate.md`

Liquid stocks (>= $10, ADV >= $20M, earnings days excluded). WEAK = prior close below the
200-day SMA. Setup: 30+ one-minute closes below session VWAP, at least 0.5% below at
some point, then a bar reaches VWAP (10:00-15:00, first per stock-day). Short at the touch
(E1) or at the bar's close if it closed back below (E2). 10 exits; 3-6 bp per side;
market-neutral = SPY over the same minutes; t on daily clusters.

Primary (WEAK, E2 reject-confirmed, hold to close):
| | trades | gross | net | mkt-neutral | win | t | random-minute short, same stock-days |
|---|---|---|---|---|---|---|---|
| explore 2024-12 .. 2026-02 | 28,914 | -6.3 bp | -13.3 | -8.8 | 46% | -2.5 | -6.2 gross / -9.2 mkt-neutral |
| validate 2026-03 .. 08 | 13,495 | +1.1 | -6.0 | -5.5 | 49% | -1.6 | -0.3 / -8.7 |

- Gross returns of every entry x exit combination are within about +/-6 bp of zero in
  both periods (best: +2 bp), i.e. the costs, not the setup, decide the outcome.
- WEAK stocks behave the same as STRONG stocks, and the VWAP-rejection entry does no
  better than shorting the same stocks at a random minute.
- After touching VWAP from below, price closes back above it within a few minutes in
  ~85% of cases (VWAP-reclaim exit: 13-16% win rate, median hold 6-15 minutes); the
  "rejections" that look obvious on a chart are the minority, and they're not
  predictable at the touch.
- Fails; holdout not used.

### Refinement round (plan `vwap_reject2_plan.md`): `vwap_reject2_train.md`, `vwap_reject2_validate.md`

Eight pre-named filters (market below its VWAP, stock red on the day, low-volume rally,
deeper / longer below VWAP, afternoon, strong downtrend, rejection wick) and a
bar-high stop with a 2R target. TRAIN = explore period only.

- 108 variants (8 single filters + 28 pairs, x 3 exits): **0 qualify** (>= 1,000 trades
  and positive in both train halves). Best: market-below-VWAP (+ wick), about -4 bp per
  trade market-neutral vs. -9 bp unfiltered; near zero in the second half of train, still
  negative overall. So candidate A does not exist.
- Candidate B (LightGBM on the features, top 20% of predictions): +0.5 bp on its
  internal test months (t -0.1); on VALIDATE -4.6 bp (t -1.2) vs. -5.5 bp unfiltered.
  Fail.
- Holdout not used. The VWAP-rejection short in weak stocks has no edge in this data,
  with or without these filters.

## VWAP reclaim in weak stocks, long (plan `vwap_reclaim_plan.md`): `vwap_reclaim_train.md`, `vwap_reclaim_validate.md`

Buy the first 1-minute close back above VWAP (x 1.001) after 30+ minutes below (>= 0.5%
deep), 10:00-15:00, weak stocks; 5 exits, 8 filters (market above its VWAP, green day,
high-volume rally, deep / long below, afternoon, mild weakness, strong close).

- TRAIN: base -1 to -9 bp market-neutral (t -4.6 to -11). 180 filtered variants:
  **0 qualify**. Some look positive per trade (e.g. deep + long below, hold to close:
  +7.6 bp), but only because of the first half (+21 bp); the second half is -15 bp and
  the daily-clustered t is negative (-2.3), i.e. a few busy days carry the average.
- Candidate B (LightGBM): -25.6 bp on its internal test months; VALIDATE -8.5 bp
  (t -1.9). Fail. Base on VALIDATE: -7 to -10 bp for every exit.
- Holdout not used. Buying the VWAP reclaim is no better than shorting the rejection:
  price moves after VWAP crossings in weak stocks are not predictable enough to beat
  even 6-12 bp of round-trip costs.

## Quant equity factors, market-neutral (plan `factors_plan.md`): `factors_explore.md`, `factors_validate.md`

~2,100 US common stocks per month (>= $5, ADV >= $5M), equal-weight quintile long/short,
monthly, total returns, costs 5-20 bp per side on actual turnover, 1%/yr borrow on
shorts. Fundamentals from quarterly statements available at min(filing date, SEC
deadline); short interest from FINRA. Coverage ~100% of the universe for every factor.

Net long-short per month (t):
| factor | explore 2018-21 | validate 2022-23 |
|---|---|---|
| COMBO (primary, z-score average) | +27 bp (0.5) | +35 (0.3) |
| momentum 12-1 / industry-adj. | +16 (0.2) / +21 (0.4) | +67 (0.7) / +25 (0.3) |
| reversal 1m / industry-adj. | -7 / +1 | -46 / -36 |
| low vol / low beta | -55 / -119 | +66 / +39 |
| earnings yield / book-to-price / cash-flow yield | -100 / -146 / -74 | +86 / +39 / +128 |
| gross profitability / ROE | +68 (1.7) / -37 | -9 / +82 |
| low accruals / low asset growth | +48 (1.3) / -20 | -40 / +85 (1.4) |
| low short interest | -17 | +129 (1.3) |

- **No factor passes** (t >= 2 in both); test period (2024-26) not used.
- Classic factor regime rotation: 2020 crushed value (-27 to -43%) and low volatility
  (-51%); 2021-22 reversed it; quality led 2018-21 then lagged. Only momentum and the
  COMBO are positive in both periods, with tiny t-stats.
- **Power, not just performance:** a factor with a true Sharpe of ~0.5 needs ~16 years for
  t = 2 (t ~ Sharpe x sqrt(years)). With 4 + 2 years we can neither confirm nor reject
  the long-run premia that funds rely on (they use 50-90 years across many countries).
  What this sample does show: over 2018-2023, harvesting these factors in US equities
  delivered little after costs, with long painful stretches.
- Long-only tilts (long leg vs. the equal-weight universe): quality +51 bp/mo (t 2.9)
  and low accruals +61 (t 2.2) in 2018-21, but -12 and -16 in 2022-23.

## Momentum swing-trading systems (book rules) on daily bars (plan `swing_plan.md`): `swing_explore.md`, `swing_validate.md`, `swing_portfolio.md`

Universe: common stock >= $10, ADV >= $20M; 10 bp per side; stops fill at the stop or a
worse gap open; excess = minus the equal-weight universe over the same days; t on monthly
clusters. Two bug fixes during the run (documented in the plan): same-day stops for
intraday buy-stop entries, and exits jumping across a ticker's history gap when a symbol
was later reused by another company (16 primary trades; negligible for the earlier
level-trade study: 0.01% of events).

| system | explore 2018-21: net / excess (t) | validate 2022-23: net / excess (t) | win rate | avg win / loss |
|---|---|---|---|---|
| S1 Minervini/O'Neil breakout, buy stop, 7% stop, SMA50 exit (PRIMARY) | -0.15% / -0.22% (-1.3) | -0.56% / +0.19% (-0.4) | 26-29% | +11-12% / -5% |
| S1 with 7% stop / +20% target | -0.25% / -0.21% | -1.03% / -0.08% | 34-39% | +10% / -7% |
| S1 entry on high-volume close | -0.60% / -0.22% | -0.51% / +0.25% | 30% | +11% / -5.5% |
| S2 Qullamaggie momentum breakout (top 5% 3-month return, tight flag) | -0.57% / -0.91% | -0.79% / -0.37% | 29% | +12% / -6% |
| S3 episodic pivot (earnings gap >= 10%, 3x volume) | +1.51% / -0.20% | +0.22% / +0.16% (0.8) | 28-30% | +15-22% / -6% |
| S4 pullback to SMA20 in a leader | +0.43% / 0.00% | -0.86% / +0.05% | 21-27% | +13-14% / -5% |
| RANDOM days in the same trend-template stocks | +0.56% / +0.01% | -0.75% / -0.05% | 23-28% | +12-14% / -5% |

Fast-trail exits (entry-day low stop, SMA10 trail) are the worst in every setup.
Account view of the primary (max 10 positions x 10%, 2018-2023): about -2.4% per year,
max drawdown -43%, vs. SPY +13.6% per year, -34%.

**No system passes.** The books' trade statistics are reproduced (win rates near 30%,
wins 2-3x losses, occasional +20% episodic pivots), but after costs nothing beats simply
owning the average stock, and the breakout/pullback timing adds nothing over entering
the same strong stocks on random days. Test period (2024-26) not used.

### + Market filter (plan `swing_mkt_plan.md`): `swing_mkt_train.md`

Entries only when the market filter is on (prior close): M1 SPY > 200d, M2 SPY > 50d,
M3 SPY > 50d > 200d, M4 breadth > 50% of stocks above their 50d; optional market exit
(+MX: sell when SPY closes below its 50d). 72 breakout variants + matching RANDOM
controls, TRAIN = 2018-21 only. Filters were ON 74% / 71% / 56% / 66% of days.

- **0 of 72 qualify** (positive excess in both train halves and above the RANDOM control
  with the same filter). Typical pattern: positive in 2018-19, negative in 2020-21. The
  RANDOM control with the same filter does as well as or better than the breakouts
  (e.g. M1 / X3: breakouts -0.15% excess vs. random 0.00%). Validation and test not used.
- Account view (S1 breakout, X1 exit, max 10 positions; train period only, diagnostic):
  no filter 0.7%/yr, max DD -24%; M1 -1.0%, -31%; **M3 5.9%, -17%**; M3 + market exit
  -3.1%, -25%; M2 + market exit -1.9%, -25%. SPY: 17.5%/yr, -34%. The confirmed-uptrend
  filter (M3) helps the account (fewer entries into weak markets), but the system still
  trails SPY by ~12 points a year; the market exit hurts (whipsaws).

## Mean reversion (plan: results/mr_plan.md; code: mdata/studies/mr.py)

Daily bars. Explore 2017-12..2021-12, validate 2022-2023. Costs: ETFs 3 bp/side, stocks 10 bp/side, weekly L/S 5-10 bp/side on turnover + 1%/yr borrow.
Pass = net > 0 with t >= 2 in both periods (B must also beat RANDOM). **Nothing passed; test period not opened.**

**A. ETF rules (18 ETFs, pooled per trade, t on monthly clusters)**

| rule | explore net/trade | t | validate net/trade | t | portfolio CAGR expl / val (B&H) |
|---|---|---|---|---|---|
| A1 RSI2<10 >SMA200 -> close>SMA5 | +0.06% (win 67%) | 0.03 | +0.00% | 0.25 | 1.7% / 3.6% (13.2% / 1.3%) |
| A2 7-day low -> 7-day high | +0.16% | 0.91 | -0.35% | -0.9 | 2.8% / 1.2% |
| A3 IBS<0.2 -> next close | +0.02% | 0.33 | +0.01% | 0.53 | 2.1% / 3.8% |
| A4 3 down closes | +0.18% (win 70%) | 0.32 | +0.08% | 0.34 | 2.7% / 4.0% |

The well-known ETF patterns still win often (60-70%) but net about zero per trade after 2017; they are in the market only 7-25% of the time, so most of the portfolio return is T-bill interest. Low drawdowns (-2% to -10%) are mostly cash.

**B. Liquid stocks (>= $10, ADV >= $20M), excess vs equal-weight universe; paired monthly test vs random entries with the same entry type**

| rule | explore excess | vs random (t) | validate excess | vs random (t) |
|---|---|---|---|---|
| B1 RSI2<5 E_CLOSE (primary) | -0.08% | +0.10% (1.2) | -0.28% | -0.15% (-1.1) |
| B1 E_LIMIT2 | +0.50% | +0.26% (1.8) | -0.06% | +0.04% (0.2) |
| B2 3-day drop >=10% E_CLOSE | -0.30% | +0.09% (0.4) | -0.61% | -0.09% (-0.2) |
| B2 E_LIMIT2 | +0.40% | +0.17% (0.7) | -0.43% | -0.15% (-0.3) |

Bias caught: limit entries look strong against the universe (B1 E_LIMIT2 t=3.3) but *random* stocks bought with the same 2%-below limit also show +0.27% (t=4.4). A 2% limit fill usually comes on a market-down day, and part of that move happens before the fill. So limit-entry excess is benchmarked from the entry-day open, and judged only against the matched random control. On that basis the edge is +0.26% (t 1.8) in explore and gone in validate.

**C. Weekly industry-relative reversal, decile L/S (ADV >= $50M)**: gross +31 bp/wk (t 1.4) explore, +39 bp/wk (t 1.7) validate. The reversal effect is real but turnover is 84%/week, and costs take ~25 bp/wk: net +6 bp (t 0.3) and +14 bp (t 0.6). Max drawdown -35%. It fails on costs, not on signal; it would need execution cost well below 5 bp/side.

## Next-minute direction classifier (plan: results/nn1m_plan.md; code: mdata/studies/nn1m_features.py, nn1m.py)

Common stocks with prior close >= $20, regular hours 09:35-15:58, earnings -1/0/+1 and early-close days excluded.
Random 5% of stock-minutes for training (6.6M rows, Dec 2024-Feb 2026), 10% for validate (Mar-Aug 2026, 6.1M) and holdout (Sep-Dec 2026, run once).
41 causal features; MLP 256-128-64 vs logistic and LightGBM. Two labels:
- **y_cc:** next close vs this close. Includes bid-ask bounce, so it is not tradable.
- **y_oc:** next bar's open to close, the part you can capture by acting on the next print.

| label | model | validate AUC | acc | holdout AUC | acc | top-10% conf. tradable bp/trade (val / hold) |
|---|---|---|---|---|---|---|
| y_cc | logistic | 0.566 | 54.9% | - | - | 0.10 |
| y_cc | MLP | 0.590 | 55.8% | 0.585 | 55.5% | 0.24 / 0.28 |
| y_cc | LightGBM | 0.588 | 55.7% | 0.583 | 55.4% | 0.31 / 0.31 |
| y_oc | logistic | 0.507 | 50.5% | - | - | 0.20 |
| y_oc | MLP | 0.513 | 50.9% | 0.515 | 51.0% | 0.65 / 0.63 |
| y_oc | LightGBM | 0.512 | 50.9% | 0.514 | 51.0% | 0.62 / 0.64 |

- **Predictive: yes, highly significant and stable out of sample.**
  - The NN beats logistic regression, and LightGBM matches the NN.
- **Tradable: no.**
  - The y_cc models predict 7.6-9 bp of close-to-close move on their top decile, but only ~0.3 bp survives from the next print; the rest is bid-ask bounce.
  - Even the model trained on the tradable label earns 0.6 bp per trade on its most confident 10%.
  - That is roughly 3x below a 2 bp round trip, and the spread at these names is 2-10 bp.
- **Features (y_cc):**
  - close vs the bar's own VWAP (by far the top: a close above the bar VWAP was likely a print at the ask);
  - SPY/QQQ last-minute return (index leads single stocks);
  - dollar volume;
  - close location in the bar.
- **Features (y_oc):** SPY last-minute return, then dollar volume, price, last 2-5 minute returns, time of day and cross-sectional market move.
- **Tickers:**
  - y_cc: 1,235 of 1,321 tickers are FDR-significant. Accuracy falls with liquidity, from 56.7% in the least-liquid fifth (ADV ~$34M) to 53.4% in the most liquid (~$630M), i.e. it is strongest where spreads are widest. Top names include STRL, CACI, ARW, WSO, BAP and MKL (61-64%).
  - y_oc: 0 of 1,074 tickers are FDR-significant (best ~53%).

## Wheel strategy (plan: results/wheel_plan.md; code: mdata/studies/wheel.py)

Option daily bars from Massive (the plan's options history is a rolling 2 years): 2024-12-13 to 2026-12-04.
SPY, QQQ, IWM plus the 40 most-traded stocks as of 2024-12-12.
Rules: sell ~35-day, 0.30-delta cash-secured puts; if assigned, sell 0.30-delta covered calls; hold every leg to expiry.
Fills at the daily close minus 3% (no option quotes on this plan) plus $0.65/contract; idle cash earns T-bills.

| variant | 40 stocks CAGR / Sharpe / maxDD | SPY+QQQ+IWM CAGR / Sharpe / maxDD |
|---|---|---|
| W1 primary (0.30 delta, hold) | 3.7% / 0.05 / -17.8% | 8.4% / 0.38 / -15.9% |
| W2 +50% profit-take | 3.5% / 0.04 / -19.3% | 5.7% / 0.18 / -17.0% |
| +80% profit-take (post hoc) | 4.8% / 0.12 / -19.7% | 7.3% / 0.30 / -17.2% |
| W3 0.20 delta | 7.7% / 0.29 / -16.0% | 7.9% / 0.35 / -12.4% |
| W4 calls never below assignment price | 11.1% / 0.45 / -18.2% | 15.2% / 0.75 / -16.4% |
| W4 + 80% profit-take (post hoc) | 9.2% / 0.35 / -20.5% | 13.0% / 0.62 / -18.6% |
| W1 slippage 0% / 6% | 4.5% / 3.0% | 8.8% / 8.0% |
| **Buy & hold** | **19.3% / 0.61 / -27.4%** | **11.1% / 0.42 / -21.7%** |

- **Premiums:** 2.4% of the stock price per ~33-day leg, for puts and calls alike. 28% of puts were assigned and 31% of calls called away.
- **Return and risk:** the wheel roughly halves volatility and cuts drawdown by about a third, but it gave up most of the upside.
  - On the 40 stocks it returned 3.7% a year versus 19.3% for buy and hold, below T-bills on a risk-adjusted basis.
  - The big winners show the cap: MU +172% held vs +17% wheeled, AMD +91% vs +9%, DELL +78% vs -3%.
  - The losers show the downside is not avoided, only trimmed: MSTR -49%, COIN -39%, MARA -27%, ORCL -29%.
- **What helped:** never writing calls below the assignment price (W4) roughly tripled CAGR versus W1. It avoids locking in losses by having shares called away cheaply just before a rebound; the April 2025 V-shaped rebound shows this at its clearest.
  - W4 was a pre-registered variant, but it is judged on one 2-year path, so treat it as a hypothesis rather than a result.
- **Where it beat buy and hold:** on flat or choppy names (AMZN, TSLA, UBER, COST, WMT, PFE) the wheel won on both return and Sharpe; on trending names it lost.
- **Caveats:** 2 years, one market path, fills estimated without quotes, and early assignment ignored.

Fix: expiry ties (two expiries equally close to 35 days) were broken by Python set order, which changes run to run. They now go to the earlier expiry, results are identical across runs, and the table above uses the fixed run (ETF W1 moved from 7.3% to 8.4%).
Profit-taking (results/wheel_profit_take.md, code wheel_takeprofit.py): buying back at 80% of max profit raised W1 slightly on stocks (3.7 -> 4.8%) but lowered it on ETFs (8.4 -> 7.3%) and lowered W4 on both. It beat hold-to-expiry on 23 of 43 underlyings, i.e. a coin flip. 50% profit-take was worse everywhere.

### Wheel on 15 more ETFs (robustness; code: mdata/studies/wheel_etfs.py, table: results/wheel_etfs.md)

Bug fixed first: XLB, XLE, XLK, XLU and XLY split 2:1 on 2025-12-05, and the simulator used raw prices, so the split looked like a 50% crash. It now scales shares, assignment basis and open contracts on split dates, OCC-style. The original 43 names had no splits and are unaffected.

| group | strategy | CAGR | vol | Sharpe | maxDD | 2025 | 2026 YTD |
|---|---|---|---|---|---|---|---|
| SPY QQQ IWM | Buy & hold | 11.1% | 20.0% | 0.42 | -21.7% | +17.1% | +9.0% |
| SPY QQQ IWM | W1 hold | 8.4% | 12.9% | 0.38 | -15.9% | +5.7% | +12.1% |
| SPY QQQ IWM | W4 calls >= assignment | 15.2% | 14.9% | 0.75 | -16.4% | +19.4% | +11.9% |
| 15 other ETFs | Buy & hold | 12.0% | 12.2% | 0.66 | -11.3% | +18.2% | +8.8% |
| 15 other ETFs | W1 hold | 8.4% | 7.9% | 0.54 | -8.8% | +10.9% | +6.5% |
| 15 other ETFs | W4 calls >= assignment | 12.1% | 8.7% | 0.89 | -8.7% | +16.3% | +8.5% |

- **On the 15 ETFs it was not run on before:**
  - W4 matched buy-and-hold on return with about 70% of the volatility (Sharpe 0.89 vs 0.66). It beat buy-and-hold's CAGR on 8 of 15 and its Sharpe on 11 of 15.
  - W1 lost about 3.6 points a year but still had lower volatility.
- **Index ETFs:** W4's lead over buy-and-hold on SPY/QQQ/IWM came almost all in 2025 (+19.4% vs +17.1%, a year containing the April crash and V-shaped rebound). In 2026 it roughly matched buy-and-hold.
- **Losers:**
  - GLD: -3.5% wheeled vs +19.6% held. Gold doubled, then fell 25% after the puts were assigned near the top.
  - XLK: +8% vs +17%.
  - EEM and XLV also trailed.
- **Winners:** TLT, IEF, XLF, XLU, XLB and XLY, which were flat, range-bound or recovering.
- **Conclusion:** on ETFs the wheel with the calls-never-below-assignment rule looks like a lower-volatility substitute for holding, not a source of extra return. One 2-year path; not confirmed.

## Option strategies (plan: results/opt_plan.md; code: mdata/studies/optlib.py, opt_*.py)

Massive option bars from 2024-12-13 to 2026-12-04, split into H1 (to 2025-11) and H2.
Fills at the last trade -/+ 3% (no quotes on this plan), $0.65/contract; 0% and 6% shown for sensitivity.

**Fixes made during the run (deviations from the plan, all documented in code):**
- **Credit study:**
  - Daily mark-to-market on last-trade prices was unusable for multi-leg trades: stale wing prints gave fake swings (IWM put spreads showed 1,076% vol) and fake profit-take/stop triggers.
  - Management exits now fire only on days when every leg printed.
  - The portfolio books P&L at exit, and per-trade statistics are primary.
- **Earnings:**
  - Exits with no option print near the exit minute were first dropped. That was survivorship bias: dropped events averaged -1.17%, and it inflated the straddle-at-close result from about +0.2% to +0.46%.
  - Missing exit legs are now valued at intrinsic.
- **Earnings timing:** taken from SEC 8-K acceptance times (data.sec.gov, generic client name).
- **Memory:** the per-day stock-price cache is restricted to the tickers each day needs.

**1. Earnings IV crush** (2,623 events, liquid stocks):
- Options imply a median 6.9% move; the realised median to the reaction-day close was 4.7%, and the realised move exceeded the implied in 35% of events.
- Before costs the short straddle earns only +0.16% (exit 10:00) to +0.27% (exit at close) of the stock price per event. At 3% slip it is -0.31% / -0.20%.
- The primary, an iron condor exiting at 10:00, is -4.9% of risk per trade (t -4.2).
- **FAIL.** The premium is real but smaller than four option spreads.

**2. 30-60 DTE credit structures (weekly ladder):**
- Primary, SPY iron condor closed at 50% profit or 21 DTE: -2.2% of risk per trade (t -0.9). At 0% slip +1.3%, at 6% -5.5%.
- No spread or condor is reliably positive. 50% profit-taking and stop-losses made results worse.
- Cash-secured 0.20-delta short puts (S4) beat T-bills in both halves (SPY 5.9% CAGR vs 4.3% T-bill, Sharpe 0.73), but the per-trade t is only 0.8.
- IWM strangles held to expiry did well (22.6% CAGR, Sharpe 1.6, H1 and H2 both positive), but QQQ strangles lost. Treat as one-path luck, not a result.
- **FAIL on the primary.**

**3. 0DTE iron condors** (SPY/QQQ, about 480 days each, hold-to-close rows only; the stop and take-profit rows use stale minute prints and are not trusted):
- Primary, SPY 10-delta at 10:00: +0.8% of risk per trade at 3% slip (t 1.0). **FAIL.**
- Not pre-registered as primary: the 20-delta condor opened at 14:00 and held to the close was +2.6% of risk (t 3.2) on SPY and +2.8% (t 2.9) on QQQ, positive in both halves and at 6% slip.
  - It is one of about 24 variants at 3% slip, so it needs fresh data before trusting.
  - The worst day loses about 100% of risk.

**4. Hedges (SPY):**

| Strategy | Cost vs buy-and-hold | Feb 19 - Apr 8 2025 drop | Max drawdown |
|---|---|---|---|
| Buy and hold | - | -18.8% | -18.8% |
| 5% OTM monthly put | 3.7 pts/yr | -12.7% | -12.7% |
| 10% OTM put | 1.7 pts/yr | -15.9% | -15.9% |
| Collars | 5.8-6.4 pts/yr | -11.7% | -11.7% |

- QQQ hedges cost more: 6.4 points a year for the 5% put and over 10 points a year for collars.
- Monthly protection limits a crash but does not remove it: the strike resets each month, so a slow two-month slide still passes through.

**5. VRP filter** (trade only when IV/RV >= 1.1):
- Did not help. Trades taken with high IV/RV averaged worse than the rest (for example iron condors held to expiry -4.0% vs +7.2% of risk), and the Spearman correlation of IV/RV with trade return was -0.02.
- **FAIL.**

### 0DTE iron condors on single stocks (plan: results/opt_0dte_stocks_plan.md; code: opt_0dte_stocks.py)

- **Sample:** the 40 most-traded stocks, earnings days excluded. Same-day expiries existed on 187 days (mostly Fridays), giving 2,300-3,800 condors per variant.
- **Primary, 14:00 Z2 (20 delta) at 6% slip:** -3.2% of risk per trade (t -2.2), negative in both halves (-5.0% and -2.1%). Only 23% of stocks were positive. **FAIL.**
- **Every variant is negative:**
  - all 12 combinations of entry time, delta and slippage;
  - even 3% slip is -2.0% to -3.2%;
  - the best case, 10:00 Z2 at 3%, is -2.0% (t -0.6).
- **Why:** stock options pay less relative to the risk (average credit $18-61 against $218-273 of risk) and single stocks jump on idiosyncratic news, so the losses are bigger. Index condors benefit from diversification: an index moves less than its stocks do on their own.
- **Per stock:** the few positive names (V, TGT, BAC, COST) have 5-26 trades each, which is noise. The heavily traded names (TSLA, NVDA, AAPL, AMZN, META, MSFT, AMD, MU) are all negative.

## Data update to 2026-12-11 (mdata/update.py)

An incremental updater appends new days without re-downloading history:
- reference data is appended (new symbols, dividends, earnings 8-Ks; splits refreshed);
- grouped daily bars and minute bars are fetched for the new range only (data/raw_rest_upd/);
- the clean per-day bars are built, then daily.parquet and daily_long.parquet are rebuilt.

Added 2026-12-07 to 2026-12-11: about 8,200 tickers a day. Run with:
`python -m mdata.update --start A --end B && python -m mdata.build_daily && python -m mdata.daily_long`

## Low-float premarket runners (plan: results/runners_plan.md; code: mdata/studies/runners.py)

- **Events:** 3,715 in explore and validate (Dec 2024 to Aug 2026). Each is a common stock at $1-20 trading at least 20% above the prior close in the premarket, with at least 500k shares and at least a normal full day's volume traded premarket. The holdout was not opened.
- **Float:** shares outstanding as of the event date, from Massive.
- **Fills:** at the real bid and ask from Massive quotes (buy at the ask, sell at the bid). Median entry spread 0.7-1.0%.

**What happens after the alert** (float <= 20M):
- They open a median +20% above the prior close, then fall a median 4-5% from the open to the close.
- 59-63% close below their open.
- About 75-79% never trade above their premarket high during the regular session.
- About half make their high of the day before 10:00.

**Trades** (float <= 20M, net of spread; explore / validate):

| trade | mean | median | win | t |
|---|---|---|---|---|
| Buy at the alert, sell at the open | -6.1% / -8.5% | -11% / -13% | 25% / 23% | -6.6 / -6.3 |
| Buy the open, sell 10:30 (primary) | -2.7% / -1.3% | -4.9% / -2.9% | 30% / 36% | -5.2 / -2.2 |
| Buy the open, sell 15:55 | -2.9% / -2.8% | -5.9% / -4.7% | 33% / 37% | -2.1 / -1.3 |
| Short the open, cover 15:55 (primary) | +0.6% / +0.1% | +3.7% / +2.1% | 59% / 54% | -0.1 / -0.4 |
| Short the open, cover 10:30 | +0.6% / -1.3% | +2.4% / +0.5% | 59% / 51% | 0.9 / -0.6 |

**Conclusions:**
- **Buying runners loses:** in every float bucket and at every exit. Chasing at the alert is worst, at -6% to -9% per trade.
- **Fading them is not an edge either:**
  - The typical short wins (median +2% to +4%), but squeezes of +100% or more (worst 1% at -110% to -130%) wipe out the mean.
  - The mean is about 0 before borrow fees. Borrow on these names is usually expensive or unavailable, which turns it negative.
- **Other float buckets:**
  - The 5-20M short to 10:30 was +2.2% (t 2.8) in explore but -1.1% in validate.
  - Floats over 20M behaved the same as the low floats.
- **Verdict: nothing passes.** These alerts identify stocks that already moved; on average the move is over by the open.

## Relative strength vs SPY as a cushion (plan: results/rs_plan.md; code: mdata/studies/rs.py; tables: results/rs_results.md)

**Setup:**
- **Universe:** common stock with a close >= $10 and ADV >= $20M, earnings days excluded.
- **Signal:** RS20 = the stock's 20-day return minus SPY's. RS5 and RS60 are also reported.
- **Ranking:** deciles each day (D10 strongest, D1 weakest).
- **Beta:** 60-day beta to SPY, used for beta-hedged returns.

**Part 1, next day by decile, split by SPY's direction** (RS20, beta-hedged, explore / validate / test):
- On SPY-down days, D10 beat D1 by +13 / +17 / **-11** bp (t 1.7 / 2.0 / -1.3).
- On SPY-up days, D10 lagged D1 by -15 / -25 / -0.3 bp.
- Unconditionally, D10 - D1 was -3 / -4 / -5 bp (t about -0.5 to -0.9).
- Fix: these numbers were first computed on a daily_long that the Dec-14 update had rebuilt from 2019-06 (the script's old default start). It is restored to 2016-12 and the default changed. Only this study ran on the short table; the explore column is now on the full period and the conclusion is unchanged.
- **Reading:** in 2017-2023 weak stocks moved more than their measured beta in both directions: they fell further on down days and rose further on up days. That is symmetric extra sensitivity, not a cushion: averaged over all days it is zero, and you only know which kind of day it was after the close. In 2024-2026 even that pattern reversed on down days. RS5 and RS60 look the same.

**Part 2, tradable intraday version** (buy D10 at 10:00 on days SPY is down >= 0.3% at 10:00, or short D1 when SPY is up >= 0.3%; exit 15:55; 5 bp per side; explore / validate):

| trade | vs universe same day | beta-hedged net | days |
|---|---|---|---|
| Buy strong stocks on red days | +1.0 / +3.9 bp (t 0.1 / 0.3) | -13.6 / -4.7 bp | 69 / 33 |
| Short weak stocks on green days | -11.7 / +3.9 bp (t -1.4 / 0.3) | -23.6 / +4.1 bp | 92 / 44 |
| Mirror: buy weak stocks on red days | +3.2 / -2.0 bp | | |

- Strong stocks did no better than the average stock on red days, and weak stocks no worse on green days.
- **Verdict: nothing passes.** Relative strength against SPY gave no cushion beyond what the stock's beta already implies. The holdout was not opened.

### Consistent relative strength in large caps (plan: results/rs_consistent_plan.md; code: rs_consistent.py)

**Setup:**
- **Universe:** the top 300 common stocks by 60-day dollar volume each day.
- **Signals:**
  - IR60 (primary): how steadily the beta-adjusted residual beat zero over 60 days, mean/sd x sqrt(60);
  - WIN60: the share of the last 60 days the stock beat SPY;
  - CONS_RS: RS60 > 0 and WIN60 in the top quintile.
- **Holding:** monthly rebalance, 21-day hold, beta-hedged, 20 bp round trip.

**A. Persistence (top quintile minus the large-cap average, net, explore / validate):**
- IR60: -0.09% / -0.83% a month (t -0.25 / -1.83). Top minus bottom: -0.04% / -1.37%.
- WIN60: -0.23% / -0.65%.
- CONS_RS: -0.23% / -0.49%.
- **FAIL.** Consistent outperformers did not keep outperforming once beta is removed; in 2022-23 they reversed.

**B. Cushion:**
- In months SPY fell more than 3% (9 + 5 months), the consistent-strength group fell about 0.8-2 points less than the average large cap in raw terms (for example IR60 -6.5% vs -7.3% in explore).
- On a beta-hedged basis the difference was -0.4 to +0.1 points, i.e. the cushion came from lower beta, not from relative strength.
- On next-day SPY-down days, top minus bottom IR60 quintile was +3 / +10 bp (t 0.5 / 1.4). It was offset by -7 / -23 bp on up days.

**Conclusion:** consistent relative strength in large caps tells you about the stock's beta and recent drift, not its future relative return. The test period was not opened.

### Stocks holding up while SPY falls (plan: results/rs_divergence_plan.md; code: rs_divergence.py; table: rs_divergence_results.md)

**Setup:**
- **Formation:** weekly, on weeks when SPY's 10-day return is <= -3%. That gives 21 weeks in 11 episodes in explore (2017-21) and 21 weeks in 10 episodes in validate (2022-23).
- **Groups:** HELD (stock 10-day return >= 0%), ROSE (>= +3%), FELL (worse than SPY).
- **Benchmark:** beta-matched excess, i.e. hedged return minus stocks of the same beta quintile. 20 bp cost.

**HELD, liquid universe** (beta-matched net, explore / validate):

| horizon | return | t |
|---|---|---|
| 1 week | -0.32% / -0.62% | -2.1 / -3.2 |
| 1 month (primary) | -0.11% / -0.69% | -0.3 / -1.5 |
| 3 months | +0.93% / +0.07% | 1.2 / 0.1 |

- **ROSE** was similar or worse: 1 month -0.18% / -0.86%.
- **Large caps** (top 300) were the same: HELD 1 month +0.17% / -0.82%.
- **Raw rebound:** over the following 1-4 weeks the stocks that held up lagged the universe (-0.2% to -0.8%), while those that fell hardest slightly led (+0.4% to +0.5%). That is a beta effect: the market bounces and high-beta names bounce most.
- **Profile:** HELD stocks average beta 0.74-0.93 versus about 1.0-1.1 for the universe.

**FAIL.** Holding up in a pullback does not predict outperformance afterwards. If anything they lag in the rebound. The 3-month number in explore (+0.9%, t 1.2) did not repeat in validate. Low power: about 10 episodes per period.

## Martin Luk-style EMA swing strategy (plan: results/luk_plan.md; code: mdata/studies/luk.py; tables: results/luk_results.md)

**Rules** (approximated from secondary descriptions of his method; the original articles could not be opened here):
- **Leaders:** top 10% 63-day momentum, EMA9 > EMA21 > EMA50 with EMA50 rising, close > EMA21, close >= $10, ADV >= $20M.
- **Setups:** S1, a pullback that tags the 9 EMA; S2, an inside day with the EMAs converged (EMA9 - EMA50 <= 6% of price).
- **A (primary, minute bars, Dec 2024 to Aug 2026):**
  - entry on a break of the 5-minute opening-range high before 11:00;
  - stop at the low of the day at entry, checked minute by minute;
  - exits: close below EMA9 (X9), close below EMA21 (X21), or 1/3 sold on day 3 with the rest trailed on EMA21 (XP);
  - 10 bp per side.
- **B (daily bars, 2018-2023):** entry on a prior-day-high break with the stop at the setup-day low. Reported with conservative and optimistic entry-day bounds.
- **Control:** RANDOM entries in the same leader stocks.

**A, intraday (S1 X9 primary; explore / validate):**

| | trades | net/trade | excess vs universe (t) | win | avg win / loss | avg R |
|---|---|---|---|---|---|---|
| S1 pullback, X9 | 13,773 / 6,191 | -0.18% / -0.71% | -0.28% (-2.7) / -1.00% (-7.2) | 17% | +8.6% / -2.3% | -0.05 / -0.18 |
| S1, X21 | same | -0.19% / -0.71% | -0.41% / -1.18% | 11% | +15% / -2.5% | -0.01 / -0.15 |
| S2 inside + convergence, X9 | 355 / 65 | -0.59% / -0.04% | -0.80% / -0.86% | 13-17% | +6-11% / -2% | |
| RANDOM leaders, X9 | 4,007 / 1,826 | -0.13% / -0.26% | -0.21% / -0.49% | 13% | +10% / -1.8% | |

- **Profile:** median risk 1.5-2.1%. About half of all trades end on the entry day, nearly all stopped at the low of day. The trade statistics look like the style: a 15-17% win rate with wins 4-6x the losses.
- **Before costs** the primary was about 0% (explore) and -0.5% (validate) per trade.
- **Against the control:** worse than entering the same leaders at 10:00 on random days.

**B, daily, 2018-2023:**
- S1 X9 excess -0.8% to -1.0% (explore) and -1.1% to -1.3% (validate), across both entry-day bounds. RANDOM was about -0.6%.
- S2 X9 excess -0.8% to -1.1% and -1.1% to -1.3%.

**Verdict: FAIL.** No version is positive against the universe, and the breakout/pullback timing does worse than random entries in the same stocks. The holdout and test periods were not opened.

**Caveat:** the rules are inferred from secondary sources. A discretionary trader's edge may sit in stock selection (a handful of names, not the ~45 signals a day this filter produces), sizing up in strong markets, and trade management, none of which a mechanical test captures.

## 9/21/50 EMA signals across all equities (plan: results/ema_plan.md; code: mdata/studies/ema.py; table: results/ema_results.md)

**Setup:**
- **Universe:** about 2,000-3,000 stocks a day (common stock, close >= $5, ADV >= $5M) plus the top-500 large caps, 2017-12 to 2023-12.
- **Signals:** 14 (above/below each EMA, bull/bear stacks, 9/21 crosses, price crosses of the 21/50, bounce off the 21 in an uptrend, over-extension from the 21).
- **Measurement:** enter at the next open, hold 1/5/21 days.
- **Excess:** relative to all stocks, and also relative to stocks with the same 21-day past return ("controlled": what the EMA adds beyond recent performance).

**Results:**
- **Primary (5-day controlled excess, broad):** 0 of 14 signals pass. The largest in explore was a close crossing above the 21 EMA: -19 bp (t -2.0), which went to -5 bp (t -0.4) in validate.
- **Direction:** the "bullish" signals were usually slightly negative and the "bearish" ones slightly positive, typically -5 to -20 bp vs +5 to +30 bp over 5 days, mostly |t| < 2. That is mild short-term reversal, the opposite of what the signals imply.
- **Across all horizons and scopes,** only one cell reached |t| >= 3: STACK_BEAR at 1 day, broad, +4.3 bp (t 4.1) in explore. It flipped to -1.2 bp in validate and is far below trading costs.
- **21-day signs** flip between periods (for example the 9/21 cross down was +99 bp, t 2.0, in explore and -165 bp, t -2.6, in validate). That is noise.

**Verdict:** across all equities, 9/21/50 EMA signals carry no reliable predictive value for relative returns. They describe what price already did, and once recent performance is controlled for they add nothing. The test period was not opened.

## Lead-lag between stock pairs at 1 and 5 minutes (plan: results/leadlag_plan.md; code: mdata/studies/leadlag.py; tables: results/leadlag_results.md)

**Setup:**
- **Instruments:** 116 (the 100 most-traded liquid stocks, fixed in advance, plus 16 ETFs), giving 13,340 ordered pairs.
- **Data:** regular-hours bars. Pairs were selected on explore (Dec 2024 to Feb 2026) and tested on validate (Mar-Aug 2026).
- **Trade:** when the leader moves >= 2 sd in bar t, trade the follower in the same direction from the first trade of bar t+1 to that bar's close.
- **Costs:** the follower's real NBBO spread (sampled from Massive quotes) plus fees.

**Lead-lag exists but is tiny:**
- The average lag-1 correlation from SPY to a stock is 0.020 at 1 minute and 0.010 at 5 minutes.
- The best pairs reach 0.05-0.07 in explore, and most shrink by half or more in validate.
- **Persistent ones:** the healthcare/staples complex leading AMGN (for example XLV to AMGN 0.057 to 0.054) and XLV to ABBV.
- **Followers:** the names that "lag" (SPOT, MA, AMGN, MCD) are the ones with wider spreads (MA about 5.5 bp, AMGN about 7 bp, versus AAPL 1 bp and QQQ 0.4 bp). That is consistent with slower price updating, not a free signal.

**Trading test** (20 top pairs per selection method, net of spread):

| bars | selection | gross explore / validate | spread | net validate (t) |
|---|---|---|---|---|
| 1 min | raw | +0.76 / +0.47 bp | 10.0 bp | -8.4 bp (-48) |
| 1 min | market-residual | +0.54 / +0.37 bp | 7.4 bp | -6.7 bp (-58) |
| 5 min | raw | +2.37 / +0.39 bp | 7.6 bp | -6.0 bp (-15) |
| 5 min | market-residual | +1.97 / +0.65 bp | 5.7 bp | -6.1 bp (-13) |

- The predictable move is real at 1 minute (validate gross t about 2.7-2.9), but it is 0.4-0.6 bp per trade, smaller than even AAPL's 1 bp spread.
- The best-cost pair, SPY to QQQ, makes 0.11 bp gross against a 0.33 bp spread.
- At 5 minutes the gross fades to insignificance out of sample.
- **Verdict: FAIL.** Lead-lag is measurable but not exploitable by crossing the spread. The holdout was not opened.
- **Not tested:** capturing it with passive limit orders. That runs into adverse selection and needs order-book data.

## Five swing candidates (plan: results/swing5_plan.md; code: mdata/studies/swing5.py; tables: results/swing5_*_results.md)

These are the five closest leads from earlier studies, each tested once on explore and validate.

**1. Weekly industry-relative reversal, lower turnover** (2018-21 / 2022-23, weekly):

| variant | gross bp/wk (t) | net bp/wk (t) | net %/yr | turnover |
|---|---|---|---|---|
| REV0 weekly deciles (replication) | +31.7 (1.4) / +38.4 (1.7) | +6.8 (0.3) / +13.7 (0.6) | 3.5 / 7.1 | 84% |
| REV1 buffer 10/30 (primary) | +25.7 (1.2) / +30.8 (1.5) | +5.5 (0.3) / +10.8 (0.5) | 2.9 / 5.6 | 66% |
| REV2 buffer, top-500 | +19.0 (0.9) / +38.2 (1.7) | +0.8 (0.0) / +22.2 (1.0) | 0.4 / 11.5 | 66% |
| REV3 biweekly | +34.7 / -82.8 per 2 wks | +7.2 / -109.4 | | 86% |

- The buffer cut turnover only from 84% to 66% and weakened the signal by about as much. **FAIL.**
- REV3 depends on which alternate Fridays are used (the other phase gives +13.7 / +67.0 bp gross): that is noise from 52 observations.
- The reversal signal is persistent in both periods but still not significant and not big enough after costs.

**2. 52-week-low limit buy, wider universe** (point-in-time: >= $10, ADV >= $20M; market-neutral net):
- L52W (primary): +38.9 / +35.0 bp per trade on about 6,100 trades a period. Monthly-cluster t is -0.7 / 1.7: crash months with many fills and big rebounds lift the trade-weighted mean, while the typical month is near zero.
- L52I, keeping only stock-specific lows (lagging the industry by >= 5%): +25 / +22 bp, t 1.5 / 0.7. The filter hurt; industry-wide lows did better (+60 / +42 bp, t -0.4 / 2.5).
- **FAIL.**

**3. Cross-asset trend with volatility scaling** (10 ETFs, history from 2003; explore 2005-14 / validate 2015-20):

| | CAGR | vol | Sharpe | maxDD |
|---|---|---|---|---|
| TREND1 12m momentum (primary) | 5.1 / 2.1% | 4.1 / 4.1% | **0.87** / 0.28 | **-5.1 / -8.7%** |
| TREND2 10-month SMA | 4.2 / 2.8% | 4.1 / 3.7% | 0.67 / 0.51 | -4.2 / -5.7% |
| ALWAYS (same weights, no signal) | 4.9 / 3.6% | 5.1 / 5.7% | 0.68 / 0.48 | -10.7 / -13.8% |
| 60/40 SPY/IEF | 7.2 / 9.7% | 11.3 / 10.3% | 0.54 / 0.86 | -31.4 / -19.1% |
| SPY | 7.6 / 12.7% | 20.3 / 18.3% | 0.39 / 0.69 | -55.2 / -33.7% |

- The signal roughly halved drawdowns in both periods, including 2008, versus the same portfolio always invested.
- Sharpe improved in 2005-14 but fell in 2015-20. **FAIL** on the pre-set Sharpe test.
- As before, it works as drawdown control, not a return enhancer. Low volatility here comes from the 10% per-asset volatility scaling with about half the money in T-bills.

**4. SPY calendar effects** (2003-14 / 2015-20):
- **Turn of month:** +3.5 / +1.8 bp a day versus other days (t 0.6 / 0.25).
- **Pre-holiday:** +7.8 / +0.1 bp (t 0.8 / 0.0).
- **Strategy** (SPY only on those days, about 21% of days): Sharpe 0.42 / 0.37 versus buy and hold 0.46 / 0.69.
- **FAIL.** The classic effects are not visible in 2003-2020.

**5. Earnings-gap continuation** (gap >= 10% on 3x volume, >= $5, ADV >= $5M; about 480 / 560 events):
- EPB, strong close plus a neglected stock (primary): H20 excess +0.94% (t -0.3) / +0.91% (t 1.7), on only 54 / 106 events.
- All events, H20: -0.68% / +1.75% (t -0.7 / 1.9).
- H60 flips sign between periods (EPB +10.7% / -2.5%).
- The tighter filters did not beat the events that failed them (the control). **FAIL.**
- Big up-gaps on earnings are rare: only about 1.4% of eligible filings open 10% or more higher on day 0.

**Verdict:** none of the five passes. The test period stays unopened. The most durable findings are descriptive:
- the weekly reversal signal exists before costs (t about 1.5 in both periods);
- trend filters roughly halve cross-asset drawdowns.

## Qullamaggie-style system, full replication (plan: results/qull_plan.md; code: mdata/studies/qull.py, qull_ps_check.py; tables: results/qull_results.md)

**Rules:**
- **Leaders:** top 2% by 1-, 3- or 6-month return, ADR20 >= 4%, a tight base with higher lows near the 10/20-day SMAs. Price >= $5, ADV >= $10M.
- **Setups:** BO (breakout above the 10-day high); EP (earnings gap >= 10%); PS (parabolic short: up >= 100% in 5 days, or >= 50% for large caps).
- **His management:** sell 1/3 after day 3, stop to breakeven, trail the rest on SMA10 (or SMA20). Optional QQQ 10/20-day switch.
- **Versions:** daily 2018-2023, and intraday (5-minute ORH/ORL entries, low/high-of-day stops) Dec 2024 to Aug 2026.
- **Bug fixed after the first run:** re-entries were allowed while a trade in the same ticker was open (QMMM counted three times at +900% to +1,600%). One open trade per ticker is now enforced.

**Per trade, excess vs the universe (explore / validate), M10 trail:**

| setup | version | trades | excess (t) | win | avg win / loss |
|---|---|---|---|---|---|
| BO, switch on, conservative (PRIMARY) | daily | 1,364 / 545 | -1.12% (-4.0) / -1.81% (-5.8) | 29-37% | +8-9% / -6% |
| BO, switch on, optimistic bound | daily | 1,289 / 509 | -0.55% / -1.39% | 32-41% | |
| RANDOM leaders, switch on | daily | 3,388 / 1,335 | -0.93% / -0.99% | 24-27% | +8-9% / -4% |
| EP, switch on | daily | 150 / 101 | -0.75% / -1.17% | 45% | +5-6% / -5% |
| BO, all days | intraday | 670 / 357 | +2.16% (0.7) / -1.97% (-2.3) | 23-26% | +24% / -5% (explore) |
| EP | intraday | 417 / 192 | -0.22% / -1.06% | 29-38% | |
| **PS (short), all days** | intraday | 362 / 193 | **+3.70% (3.1) / +3.20% (3.8)** | 31-35% | +27% / -7 to -10% |
| PS (short), conservative | daily | 327 / 107 | +1.63% (1.4) / +1.03% (0.7) | 52-59% | +17-19% / -18% |

- **Breakouts (the primary):**
  - **FAIL:** worse than random entries in the same leaders, in both periods.
  - The market switch helped (about +0.4 points) but did not make it positive.
  - Intraday breakouts were positive in explore only because of the top 1% of trades (more than 100% of P&L).
- **EP:** fail.
- **Portfolio** (0.5% risk per trade, at most 10 positions, realized P&L):
  - BO with the switch: -15% / -29% a year (QQQ +27% / +2%);
  - EP: +2% / -2%.
- **Parabolic shorts** were the only positive setup, and not driven by outliers (the top 1% of trades is about 15% of P&L). Realism check against Massive quotes:
  - real NBBO spreads at entry are 0.65-0.88% (median), about twice the modelled cost;
  - with real spreads and no borrow fee: +2.7% (t 2.3) / +1.6% (t 1.6);
  - with 100%/yr borrow: +1.3% / +0.2%; with 300%/yr: negative;
  - the short-sale restriction was already active at 38% of entries (shorting only above the bid, often unfillable). Excluding those, at 100%/yr borrow: +1.0% (t 1.6) / +2.4% (t 2.8);
  - borrow availability and rates are unknown with this data and are usually poor for these names (median price $16, 36% under $10).
- **Verdict:** the primary fails and no long setup has an edge. The parabolic short is a conditional lead: real before borrow, but only tradable if you can locate shares cheaply and outside short-sale-restriction days. The test and holdout periods were not opened.

### Parabolic short, intraday: holdout, run once (Sep 1 to Dec 11, 2026; code: qull_ps_holdout.py; table: qull_ps_holdout.md)

The evaluation rule was committed before running: real NBBO spreads, a borrow fee, and a primary pass of > 0 with t >= 1.5 at 100%/yr borrow.

| borrow | trades | median spread | excess before real costs | excess after real costs (t monthly / daily) | win |
|---|---|---|---|---|---|
| 0%/yr | 43 | 1.51% | +0.43% | -1.39% (-1.3 / -0.4) | 33% |
| **100%/yr (primary)** | 43 | 1.51% | +0.43% | **-2.67% (-1.7 / -0.8)** | 21% |
| 300%/yr | 43 | 1.51% | +0.43% | -5.21% (-2.3 / -1.7) | 21% |
| 100%/yr, no SSR at entry | 23 | 1.15% | +0.20% | -3.12% (-3.5 / -1.2) | 17% |

- **FAIL.** Even before real costs the edge shrank from +3.2-3.7% (explore and validate) to +0.4%.
- Spreads at entry were wider (median 1.5%), and the short-sale restriction was active at 47% of entries.
- **Few events:** the parabolic condition fired only 7-20 times a month (versus 12-52 earlier), so 43 trades. Monthly results were -0.4%, -11.9%, -8.2% and +0.4%.
- The sample is small, but the pre-registered test is negative.
- **Conclusion:** no Qullamaggie-style setup survives. The parabolic short's explore/validate edge did not hold up in the holdout once real trading costs are applied.

## Eight information-based ideas (plan: results/ideas8_plan.md; code: fetch_8k.py, events8.py, optpos.py, ideas_port.py; tables: events8_results.md, optpos_results.md, ideas_port_results.md)

**Data-coverage finding:** Massive's earnings 8-K data (earnings.parquet) and its 8-K text feed both start in 2020, not 2003.
- The pre-set periods were kept unchanged. "Explore 2017-12 to 2021-12" is effectively 2020-21 for the filing studies, and 2021 for the earnings-timing tests, which need the prior year's date.
- This also applies to earlier earnings-gap / EP tests (swing S3, swing5 EP, qull EP): their first period had only 2020-21 data.

| # | idea | primary | explore | validate | verdict |
|---|---|---|---|---|---|
| 1 | earnings-announcement premium (buy E-6, sell E-1) | excess | -0.39% (t -2.0), 8,787 events | -0.27% (t -2.3), 16,614 | FAIL (negative) |
| 2 | late reporters, short | short excess | +0.22% (0.7) | -0.55% (-1.1) | FAIL |
| 3 | 8-K warning-sign basket, short 20d | short excess | -0.69% (-1.9), 2,581 | +0.46% (2.2), 2,369 | FAIL (sign flip) |
| 4 | buyback authorizations, long 20d | excess | +0.54% (1.0), 720 | -0.16% (-0.3), 777 | FAIL |
| 5 | options IV skew, long low / short high, weekly | net | -14 bp/wk (-0.3) | -7 bp/wk (-0.1) | FAIL |
| 6 | volatility-managed SPY (cap 1.0) | Sharpe vs SPY | 0.60 vs 0.41 | 0.65 vs 0.69 | FAIL (Sharpe test) |
| 7a | options-expiration week, SPY | diff vs other weeks | -2.9 bp (-0.1) | -8.4 bp (-0.3) | FAIL |
| 7b | same-calendar-month seasonality, deciles | net | -1.0%/mo (-1.6) | -0.5%/mo (-0.9) | FAIL |
| 8 | pairs trading, distance method | monthly | -0.02% (-0.3) | -0.06% (-0.5) | FAIL |

**Details:**
- **3, individual warning signs** (short side, 20d / 60d):
  - delisting notices (3.01): -3.7% / +1.7% at 20d, -6.3% / +4.6% at 60d (sign flips; the 2020-21 meme and SPAC rallies hurt the shorts);
  - restatements (4.02): -3.3% / +0.7%;
  - CFO departure (a broad text proxy, about 3,400 a year): -0.4% / +0.3%.
  - Nothing consistent.
- **4, dividends:**
  - DIV_UP (raise >= 10%): +0.44% (t 0.6) / +1.02% (t 1.6) at 20d and +1.65% (0.9) / +1.87% (1.7) at 60d. Positive in both periods but not significant: the closest thing to a lead in this batch.
  - DIV_INIT: +1.4% / +1.8% at 20d with t about 0.
- **5, options:**
  - ~117 stocks a week qualify (all three contracts traded). Rank correlation with next-week excess: skew +0.016 (the wrong sign), CPIV -0.014 / -0.006.
  - Weekly turnover costs (~17 bp) exceed any gross effect.
  - Only two years of data.
- **6, volatility-managed SPY:** cut drawdowns (-35% vs -55% in 2004-14, -26% vs -34% in 2015-20), with average exposure 0.91. A better Sharpe in 2004-14 but slightly worse in 2015-20. As with trend filters, it is a risk tool, not an edge.
- **8, pairs:** about 0 after costs in both periods (20 same-industry pairs, 2-sigma entry, 6-month windows).

**Verdict:** none of the eight passes. The test periods were not opened.
