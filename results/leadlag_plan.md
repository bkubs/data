# Lead-lag between stock pairs at 1 and 5 minutes: pre-registered plan

Written before any result is looked at.

**Question:** does one stock's (or ETF's) return in bar t predict another's return in bar t+1 at 1-minute or 5-minute frequency? And can that be traded after the bid-ask spread?

## Universe
- The 100 most-traded common stocks by ADV20 on 2024-11-29, fixed in advance (no lookahead).
- 16 ETFs: SPY QQQ IWM DIA SMH XLK XLF XLE XLV XLY XLP XLI XLB XLU XLRE XLC.
- That gives 116 instruments and 13,340 ordered pairs.
- **Bars:** regular hours, 09:35-15:59, close-to-close log returns. Missing minutes count as zero return. Nothing crosses days.

## Periods
- explore 2024-12-02 to 2026-02-27 (selection);
- validate 2026-03-02 to 2026-08-31;
- holdout 2026-09-01 to 2026-12-11, run once, only if it passes.

## Step 1: screen (explore)
- **Raw lag-1 cross-correlation:** corr(r_A,t, r_B,t+1) for every ordered pair, at 1 and 5 minutes.
- **Residual version:** the same on returns with the market removed (e = r - beta x r_SPY, contemporaneous beta from explore). This isolates pair or sector lead beyond the market's own lead.
- **Selection:** at each frequency, the top 20 pairs by raw lag correlation and the top 20 by residual lag correlation (excluding A = B).

## Step 2: trading test (explore in-sample, validate out of sample)
- **Signal:** |r_A,t| >= 2 standard deviations (sd from explore).
- **Trade:** take B in the direction of A's move:
  - enter at the first trade of bar t+1 (its open);
  - exit at the close of bar t+1;
  - so the whole holding window comes strictly after the signal.
- **Hedged version:** minus beta_B x SPY's return over the same window.
- **Costs:** the full bid-ask spread of B (buy at the ask, sell at the bid). The median relative NBBO spread comes from Massive quotes at 30 random times per follower during validate, plus 0.1 bp fees. The hedged version also pays SPY's spread.
- **t:** on daily averages, pooled across the selected pairs.

## Pass
- The selected pairs' pooled mean net P&L per trade > 0 with t >= 2 in validate (selection was done on explore, so explore is in-sample).
- The holdout is opened once, only if it passes.

## Also reported
- Persistence: the correlation in validate of the explore-selected pairs.
- The average lag correlation of the market's lead (SPY to each stock).

## Clarification before any results (data hygiene)
- The raw ADV top-100 includes thinly traded or glitchy symbols (BH.A, FNWD, LPBB, MTVA) and duplicate share classes (GOOG vs GOOGL, BRK.A vs BRK.B).
- **Rule:** rank by ADV20 on 2024-11-29 and drop GOOG and BRK.A. Keep a name only if it has a regular-hours bar in >= 95% of minutes over 20 sample days in November 2024 (before the study window). Take the first 100 that remain.
