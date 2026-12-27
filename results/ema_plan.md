# 9/21/50 EMA signals across all equities: pre-registered plan

Written before any result is looked at.

**Question:** do the common 9/21/50 EMA signals predict a stock's next-day, next-week or next-month return relative to other stocks? And do they add anything beyond the stock's own recent return, which the EMAs largely encode?

## Universe
- **Broad:** common stock, close >= $5, prior 20-day ADV >= $5M, at least 60 days of history.
- **Large-cap subset:** the top 500 by prior ADV each day.
- **Data:** daily_long, split-adjusted. EMAs on adjusted closes (span n, adjust=False).

## Signals (at the close of day t)
- **States:**
  - close above EMA9, EMA21, EMA50;
  - STACK_BULL (close > EMA9 > EMA21 > EMA50);
  - STACK_BEAR (close < EMA9 < EMA21 < EMA50).
- **Crosses:**
  - EMA9 crossing above / below EMA21;
  - close crossing above / below EMA21;
  - close crossing above / below EMA50.
- **BOUNCE21:** in STACK_BULL-type order (EMA9 > EMA21 > EMA50), the low touches EMA21 and the close is back above it.
- **Extension:** (close - EMA21) / EMA21; top vs bottom quintile.

## Forward returns
- Enter at the next open, t+1. Hold 1, 5 and 21 trading days to the close.
- **Excess:** the return minus the same-day average of the universe.
- **Controlled excess:** the return minus the same-day average of stocks in the same 21-day past-return decile. This isolates what the EMA adds beyond recent performance.

## Statistics
- **States:** the daily average of the signal group minus the non-signal group.
- **Crosses and BOUNCE21:** the daily average excess of the event rows.
- **t:** on daily means for 1 day. For 5 and 21 days, on non-overlapping dates (every 5th / 21st trading day).
- **Costs:** results are gross (this is a test of predictive value). Trading would cost about 10-20 bp round trip.

## Periods
explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-11 (opened once, only for signals that pass).

## Pass
- **Primary:** 5-day controlled excess, broad universe.
- **Bar:** |t| >= 3 in explore (about 12 signals tested) and the same sign with |t| >= 2 in validate.
- **Size:** |effect| > 20 bp, so it could cover costs.
