# Trend following on daily bars: plan, committed before any results are looked at

Data: daily bars 2016-12 .. 2026-12 (`daily_long`): split-adjusted, total return
(`ret_tr`, dividends added on ex-dates), delisted names included. Cash earns the
3-month T-bill (Massive treasury yields), daily accrual yield/252.

Execution: signals use closes up to day t; the position changes at the close of t+1
(one full day of lag), so the first return earned is close(t+1) -> close(t+2).
Costs: ETFs 5 bp per side, stocks 10 bp per side (liquid universe), charged on every
change in position.

## A. Market timing on ETFs (18 instruments)
SPY QQQ IWM DIA EFA EEM TLT IEF GLD XLB XLE XLF XLI XLK XLP XLU XLV XLY.
Long the ETF or in T-bills:
- SMA200: close > 200-day simple moving average.
- X50_200: 50-day SMA > 200-day SMA (golden/death cross).
- M10: month-end close > 10-month (210-day) SMA, held for the next month (Faber).
- TSMOM12: month-end 252-day total return > 0, held for the next month.
- DONCH55_20: enter on a close above the prior 55-day high close, exit on a close
  below the prior 20-day low close.
Benchmark: buy-and-hold total return of the same ETF. Also an equal-weight portfolio of
the rule across all 18 ETFs vs. equal-weight buy-and-hold (daily rebalanced).
Metrics: CAGR, volatility, Sharpe (excess over T-bills), max drawdown, time invested,
trades per year.

## B. Trend on individual stocks
Universe each day: common stock / ADR / ordinary shares, close >= $5, 20-day ADV >= $20M.
- B1 ABOVE200: equal-weight portfolio of universe stocks with close > 200-day SMA,
  rebalanced weekly (Friday close signal, Monday close trade) vs. equal-weight universe.
- B2 HIGH52: event when a stock closes at its highest close of the prior 252 days for the
  first time in 60 days; long, hold 20 / 60 days; vs. same-day, same-liquidity-tier peers
  (buy-and-hold).

## Periods
explore 2017-12-01 .. 2021-12-31 (needs a year of history) | validate 2022-01-01 ..
2023-12-31 | test 2024-01-01 .. 2026-11-30 (run once on frozen specs).

## Pass criteria (each validate and test)
- A, per rule: the 18-ETF equal-weight trend portfolio has a higher Sharpe AND a smaller
  max drawdown than equal-weight buy-and-hold.
- B1: mean weekly excess return vs. benchmark > 0 with t >= 2 (net of costs).
- B2: mean net excess vs. peers > 0 with t >= 2 on monthly averages.
No parameter tuning: the settings above are the textbook ones and stay fixed.
