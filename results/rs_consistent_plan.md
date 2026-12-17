# Consistent relative strength in large caps: pre-registered plan

Written before any result is looked at.

**Idea:** a large cap that has beaten SPY steadily (many small wins rather than one jump) keeps doing so, and holds up when the market falls.

## Universe
- **Large caps:** each day, the 300 common stocks with the highest 60-day average dollar volume (prior data only), close >= $10.
- **Excluded:** earnings days (-1/0/+1) for the next-day tests.

## Signals
All at the prior close, from prior data only.
- **Residual:** e_t = r_t - beta x r_SPY,t, with beta from the 60 days before. This removes the "high beta in a rising market" effect.
- **IR60 (primary):** mean(e) / sd(e) x sqrt(60) over the last 60 days, i.e. how consistently the stock beat its beta-adjusted benchmark.
- **WIN60:** the share of the last 60 days the stock's return beat SPY's (a trader-style measure).
- **CONS_RS:** RS60 > 0 and WIN60 in the top quintile (strong and steady).
- **Ranking:** quintiles each day (Q5 most consistent, Q1 least).

## Tests (daily data)
- **Periods:** explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-12-11.
- **A, persistence (primary):**
  - Each month-end, form quintiles and hold 21 trading days (non-overlapping).
  - Return is beta-hedged: sum of e over the next 21 days.
  - Report Q5, Q1, Q5 - Q1 and Q5 minus the large-cap average, with t on monthly observations.
- **B, cushion:** next-day beta-hedged return of Q5 vs Q1, split by whether SPY's next day was up or down (as in rs_plan Part 1).
- **C, drawdown months:** in months where SPY fell more than 3%, the Q5 vs Q1 vs universe raw and hedged returns.

## Pass
- **A:** Q5 minus the universe, hedged, > 0 with t >= 2 in explore and validate, using IR60.
- **Costs:** a 20 bp round trip per month.
- **Test:** the test period is opened once, only if it passes.
