# Stocks holding up while the market falls: pre-registered plan

Written before any result is looked at.

**Idea:** in a market pullback, stocks that stay flat or rise are showing strength (demand), and they outperform afterwards, during and after the recovery.

## Setup
- **Universe:** common stock, close >= $10, 20-day ADV >= $20M. Large-cap subset: the top 300 by 60-day ADV.
- **Pullback:** SPY's 10-day total return <= -3%.
- **Formation:** the last trading day of each week on which the pullback condition holds.
- **Groups**, by the stock's own 10-day return over the same window:
  - HELD (>= 0%), the primary group;
  - ROSE (>= +3%);
  - FELL (<= SPY's 10-day return, i.e. worse than the market);
  - ALL (the universe).
- **Beta:** 60-day beta to SPY, ending at formation.

## Forward returns
- 5, 21 and 63 trading days, compounded.
- Measured both raw and beta-hedged (r - beta x r_SPY).
- **Beta-matched excess:** the stock's hedged return minus the average hedged return of universe stocks in the same beta quintile that week. This removes the "they are just low-beta or defensive" explanation.

## Statistics
- Consecutive pullback weeks form one episode. Results are averaged per episode and t is computed across episodes, because the weeks within an episode overlap.
- **Costs:** 20 bp round trip.

## Periods
explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-12 (formations that have the forward window available).

## Pass
- HELD's 21-day beta-matched excess, net, > 0 with t >= 2 in explore and > 0 with t >= 1.5 in validate.
- Validate has fewer episodes, so its bar is lower but it must be the same sign.
- The test period is opened once, only if it passes.
