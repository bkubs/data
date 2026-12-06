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
