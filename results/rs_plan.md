# Relative strength vs SPY: pre-registered plan

Written before any result is looked at.

**Idea:** stocks that have been strong (weak) against SPY on the daily chart hold up (lag) when the market moves against them. That would give a cushion for going long strong names on red days, or short weak names on green days.

## Universe
- Common stock with a prior close >= $10 and prior 20-day average dollar volume >= $20M.
- Excluded: earnings days (-1/0/+1 around the 8-K Item 2.02 filing).

## Signals
All computed at the prior close, from prior data only.
- **RS20 (primary):** the stock's 20-day return minus SPY's 20-day return.
- **Also tested:** RS5 and RS60.
- **Beta:** a 60-day daily beta to SPY, used to beta-hedge.
- **Ranking:** deciles each day; D10 is the strongest, D1 the weakest.

## Part 1: daily cushion (descriptive)
- **Data:** daily_long, explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-12-11.
- **Measure:** next-day close-to-close return per decile, split by whether SPY's next day was up or down. Reported both as raw minus SPY and beta-hedged (r - beta x r_SPY).
- **Question:** on SPY-down days, does D10 beat D1 on a beta-hedged basis, i.e. after removing the low/high-beta effect?
- **Caveat:** this part is not tradable on its own, because the market's direction is only known after the close.

## Part 2: tradable intraday version (primary)
- **Data:** minute bars, explore 2024-12-02 to 2026-02-27, validate 2026-03-02 to 2026-08-31, holdout 2026-09-01 to 2026-12-11 (run once, only for trades that pass).
- **Red days** (SPY at 10:00 <= -0.3% vs its prior close): buy every D10 stock at the 10:00 price and sell at 15:55 (L_STRONG_RED).
- **Green days** (SPY at 10:00 >= +0.3%): short every D1 stock at 10:00 and cover at 15:55 (S_WEAK_GREEN).
- **Controls:**
  - the same trades in all universe stocks (ALL_RED, ALL_GREEN);
  - the mirror trades: D1 on red days and D10 on green days.
- **Costs:** 5 bp per side.
- **Returns reported:**
  - raw;
  - beta-hedged against SPY's 10:00-15:55 return, which is what you would earn hedging with SPY;
  - excess over the same-day universe average.
- **Statistics:** t on daily equal-weight averages.
- **Pass** (L_STRONG_RED or S_WEAK_GREEN): beta-hedged net mean > 0 with t >= 2 in both explore and validate, and beating the universe control (ALL_RED / ALL_GREEN) on the same days.
