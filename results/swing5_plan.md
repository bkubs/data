# Five swing candidates: pre-registered plan

Written before any result is looked at.

**Context:** these are the five closest leads from earlier studies. Each is tested once on explore and validate. The test period is opened only for those that pass.

## 1. Weekly industry-relative reversal, lower turnover (REV)
- **Base** (mr_plan C):
  - common stock, close >= $10, ADV20 >= $50M;
  - each Friday, rank the 5-day total return minus the SIC-2 industry mean (industries with >= 5 names);
  - long the bottom decile, short the top decile, equal weight.
- **Costs:**
  - per side on traded weight: 5 bp if ADV >= $100M, else 10 bp;
  - plus 1%/yr borrow on the short leg.
  - Turnover is measured as the sum of |change in weight|.
- **Variants:**
  - REV0: the base, weekly, no buffer (replication).
  - REV1 (primary): buffer. A name enters the long leg in the bottom 10% and stays until it is above the 30th percentile; the short leg mirrors this (enter in the top 10%, stay until below the 70th).
  - REV2: REV1 restricted to the top 500 by ADV.
  - REV3: biweekly. Form every second Friday and hold 2 weeks, deciles, no buffer.
- **Periods:** explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-11. t on weekly (REV3: biweekly) net returns.
- **Pass:** net > 0 with t >= 2 in explore and validate.

## 2. 52-week-low limit buy, wider universe (L52)
- **Rule** (ta_trades L52_LIMIT):
  - the prior close is >= 0.5% above the prior 252-day low L, and today's low reaches L;
  - buy at min(open, L);
  - exit at the first close below L x 0.99, or at the 5th close (t to t+4);
  - one trade per ticker per 10 days;
  - 10 bp per side;
  - market-neutral against the equal-weight universe from the entry day's open.
- **Variants:**
  - L52W (primary): a point-in-time universe of common stock, prior close >= $10, prior ADV20 >= $20M. The earlier test used a fixed list of 1,410 names above $50.
  - L52I: L52W, but only stock-specific lows: the stock's 20-day return minus its SIC-2 industry's equal-weight 20-day return <= -5% at the prior close. The complement is reported for information.
- **Periods:** as in 1. t on monthly clusters.
- **Pass:** market-neutral net > 0 with t >= 2 in explore and validate.

## 3. Cross-asset trend with volatility scaling (TREND)
- **ETFs** (10): SPY EFA EEM IEF TLT TIP LQD GLD DBC VNQ.
  - Daily bars from Massive back to 2003-09 (split-adjusted), plus cash dividends on ex-dates for total returns.
  - Each ETF enters once it has 12 months of history.
- **Rule:** at each month-end close:
  - weight_i = min(1, 10% / vol_i) / N, where vol_i is the 63-day realised volatility and N is the number of ETFs available, if its signal is on; otherwise 0, with idle cash in 3-month T-bills;
  - TREND1 (primary): signal = 12-month total return above the 12-month T-bill return (time-series momentum);
  - TREND2: signal = close above its 10-month (210-day) SMA.
- **Costs:** 5 bp per side on turnover.
- **Benchmarks:**
  - ALWAYS: the same volatility-scaled weights, always on;
  - 60/40 SPY/IEF, rebalanced monthly;
  - SPY.
- **Periods:** explore 2005-01 to 2014-12, validate 2015-2020, test 2021-01 to 2026-11.
- **Pass:** TREND1 has a higher Sharpe than ALWAYS and a smaller maximum drawdown, in both explore and validate.

## 4. Calendar effects in SPY (CAL)
- **Data:** SPY daily total returns, 2003-10 to 2026-11.
- **Windows:**
  - TOM (turn of month): the last trading day of a month plus the first three trading days of the next.
  - PREHOL: any trading day whose next trading day is not the next weekday (the day before a market holiday).
- **Tests:**
  - mean daily return in the window minus all other days (Welch t);
  - strategy: hold SPY on TOM or PREHOL days, otherwise T-bills, 2 bp per side, compared with buy and hold.
- **Periods:** explore 2003-10 to 2014-12, validate 2015-2020, test 2021-01 to 2026-11.
- **Pass:** TOM minus other > 0 with t >= 2 in explore and t >= 1.5 in validate.

## 5. Earnings-gap continuation, bigger sample and tighter filters (EP)
- **Events:**
  - common stock, prior close >= $5, prior ADV20 >= $5M (the earlier test used $10 / $20M);
  - an 8-K Item 2.02 filing on day 0, with the gap day being day 0 or +1 (the first qualifying);
  - open >= 10% above the prior close;
  - volume >= 3x the prior 50-day average.
- **Entry:** at the gap day's close.
- **Exits:** fixed holds of 20 trading days (H20, primary) and 60 days (H60).
- **Costs:** 10 bp per side if the price is >= $10 and ADV >= $20M, else 25 bp.
- **Excess:** against the equal-weight universe, close to close, over the same window.
- **Variants:**
  - EP0: all events;
  - EPC: strong close (close >= open, and the close in the top 30% of the day's range);
  - EPN: neglected (prior 63-day return between -20% and +20%);
  - EPB (primary): EPC and EPN together.
  - The events failing the filters are reported as a control.
- **Periods:** explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-09 (60 days of forward data needed). t on monthly clusters.
- **Pass:** EPB H20 excess net > 0 with t >= 2 in explore and validate.
