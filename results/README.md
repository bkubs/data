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

## Microcap "volatility harvesting" (daily, 2012-2026): `microcap_report.md`

Buying a basket of low-priced, high-volatility biotech microcaps and selling into
spikes: 37% of positions double within a year, but there's no positive expected return after costs
(0 of 192 exit rules with t > 2; 2017-2026 portfolio CAGR about -2% with a -74% drawdown
vs. XBI +10.6%). Tables in `microcap_tables.md`, CSVs in `microcap/`.
Follow-up `microcap_loosen.md`: widening to all ~280 listed stocks under $1 adds names but
not returns (per-position means stay between -6% and +0%, all |t| < 1.3); $10K split equally vs 100 shares
each differ by <= 2 points per basket. Under $0.35 is clearly worse.
Follow-up `microcap_filters.md`: one filter written down in advance (biotech, assets > liabilities, >= 4 quarters
of cash runway, no reverse split, no 2x spike, >= $0.35) was the only one positive in the 2022-25 holdout
(+6.3% CAGR, -39% drawdown vs. XBI +7.1%). But Massive's financial statements cover 92% of surviving issuers
and only 35% of later-delisted ones, so that result is survivorship-biased. The bias-free price-only
part lost 13% a year. Greedy and regression-selected filters overfit (strong in training, negative in holdout).
With survivorship-free SEC EDGAR fundamentals the same filter lost 7.5% a year in the holdout.
Follow-up `microcap_short.md` (`python -m mdata.microcap.short`): shorting the same names also loses over 2012-25.
Most names fall, but about 17% trade at 3x entry within a year, and the worst moves are real squeezes (QMMM 394x).
The main setup (+100% buy-stop, 2% per name, 30% borrow fee) gave -11.6% a year over 2012-25 (87% drawdown) and +2.1% in 2022-25.
Puts cap the loss, but they are rarely listed and lost 40% on average.
Follow-up `microcap_special.md` (`python -m mdata.microcap.special`) tests net-cash stocks and share offerings.
The pre-registered net-cash screen fails: -13.9% a year in 2022-25.
The strictest screen (net cash after a year of burn >= market value) is positive in every period: +6.4% a year over 2012-25 and +11.2% in 2022-25.
That screen was one of four tested, its gains are concentrated in 2022 and 2025, and only about 4 names a month qualify now.
Offerings: prices keep drifting down afterwards, but shorting that drift doesn't pay after costs.
`mdata/microcap/split_audit.py` catches 1:2-1:10 reverse splits missing from the split feed (they showed up as fake 20x gains).
The earlier long-side reports predate this audit, so their already-negative results are, if anything, slightly optimistic.

**Gap-and-go day trading** (`mdata/microcap/gapgo.py`, `results/microcap_gapgo.md`) is a mechanical test of the low-float momentum style popularized by educators.
- **Data:** one-minute bars including pre-market, 2017-2026, about 99k candidate stock-days, 5,052 of which pass the 9:30 screen.
- **Result:** every pre-registered variant loses in every period, even at 0.1% slippage.
- **Why:** low-float gappers fade after the open on average (median 9:30-11:00 move -6% to -11%).
- **Grid:** none of 64 data-mined exit and filter variants is positive across all three periods.
- **Follow-ups (`gapgo_pm.py`, `gapgo_spike.py`):**
  - **Pre-market-only entries** with stops at the prior one-minute bar's low lose too.
  - **Spike test:** an extra 134k-day download adds stocks that spiked pre-market and faded before 9:30. Spikes (>= 10% in 5 minutes) had a small gross continuation edge in 2017-20, but since 2021 they fade. In 2024-26 the median move from the spike to 9:29 is -12%. Every entry style loses net of costs.

**Martin Luk-style momentum swing trading** (`mdata/microcap/luk.py`, `luk_sim.py`, `luk_explore.py`, `luk_luck.py`; report `results/microcap_luk.md`).
- **Rules:** first pullbacks to rising 9/21 EMAs and tight-range breakouts in top-3% momentum leaders; entries on one-minute bars above the opening-range high, stop at the low of the day, 0.5% risk, 1/3 sold at +3R, the rest trailed on the 9 EMA.
- **Win/loss profile:** reproduces his reported 23% win rate and small losses, but with half his average winner (+7% vs +15%).
- **Result:** -0.05R a trade net (t -3.9); a $13k account loses 16% a year from 2017 to 2026, against SPY +12.6% and QQQ +18.7%.
- **Best years:** 2020 and 2025.
- **Luck:** with identical rules, 2025 outcomes ranged from -65% to +29% depending only on which signals were taken.
- **Exit study (`luk_exits.py`):** 23 exit schemes tested, from partial sales at 2-3R to no partials with a 50-EMA trail. None is positive in all three periods. Only 14% of entries ever reach +15%, so the average-winner gap comes from the entries, not the exits.
- **Stop study (`luk_stops.py`):** 16 initial-stop rules x 2 exit styles on identical entries.
  - Half of the eventual +20% winners first traded below the entry day's low, and 30% went more than 5% below entry.
  - Rules picked on 2017-21 lose in 2022-26.
  - No stop is positive out of sample, apart from wide-stop rows whose small positions leave the account mostly in T-bills.
- **Pre-market short study (`gapgo_short.py`):** shorting the spike fade with every position covered by 9:29. A 5-15% stop is stopped out 43-70% of the time and loses.
  - Only a 25% stop is near break-even, and a handful of such rules are positive in all three periods under base costs.
  - Costs of about 0.8-1.0% per side erase the edge, and the walk-forward pick on 2017-21 loses on 2022-26.
  - Borrow availability, pre-market spreads and gap-through stop fills (up to -134% on a position) are not fully modeled.
- **Short-side spike filters (`gapgo_catalyst.py`, `gapgo_catalyst_robust.py`):**
  - **Catalyst and size:** spikes with news or an 8-K or offering filing do not fade. Catalyst-free spikes up at least 100% fade enough to make a wide-stop short profitable after costs: about +0.14R per trade, +7-12% a year at 1% risk on a $13k account.
  - **Fragility:** most of that edge comes from spikes already present at the 4:00-4:10 prints; without them it falls to about zero, except for one rule.
  - **Constraints:** each position is small (about 4% of equity), about 80 trades a year, and it needs shares located pre-market.
