# Mean reversion on daily bars: plan, committed before any results are looked at

Data: daily bars 2016-12 .. 2026-11 (split-adjusted, total returns, delisted names kept),
3-month T-bill for idle cash. Signals at the close of day t; entries at that close
(E_CLOSE) or with a limit order 2% below it on day t+1 (E_LIMIT2: fill at min(open, limit)
if the low reaches it). One open trade per instrument per rule.

## A. ETFs (18: SPY QQQ IWM DIA EFA EEM TLT IEF GLD + 9 sector SPDRs), long only
- A1 RSI2: RSI(2) < 10 and close > 200-day SMA; exit at the first close above the 5-day SMA
  (Connors); max 10 days.
- A2 DOUBLE7: close at a 7-day low and above the 200-day SMA; exit at the first close at a
  7-day high; max 10 days.
- A3 IBS: internal bar strength (close - low) / (high - low) < 0.2; exit next close.
- A4 DOWN3: three lower closes in a row, close > 200-day SMA; exit at the first close above
  the 5-day SMA; max 10 days.
Costs 3 bp per side (ETFs). Pooled per-trade net return; also an equal-weight portfolio of
each rule across the 18 ETFs (idle cash in T-bills) vs. equal-weight buy & hold.

## B. Liquid stocks (common, >= $10, ADV >= $20M), long only
- B1 RSI2_STOCK: RSI(2) < 5 and close > 200-day SMA; exit close > 5-day SMA; max 10 days.
- B2 DROP3: 3-day return <= -10% and close > 200-day SMA; same exit.
Each with E_CLOSE and E_LIMIT2. Costs 10 bp per side. Excess vs. the equal-weight universe
over the same days; RANDOM control: stocks above their 200-day SMA on random days, same
exit.

## C. Weekly cross-sectional reversal (stat-arb style), market-neutral
Universe: common, >= $10, ADV >= $50M. Each Friday close: 5-day return minus the SIC-2
industry mean; long the bottom decile, short the top decile, equal weight, hold one
week. Costs 5 bp per side (ADV >= $100M) / 10 bp, on actual turnover; 1%/yr borrow.

Periods: explore 2017-12 .. 2021-12, validate 2022-01 .. 2023-12, test 2024-01 .. 2026-11
(once, only for passes). Pass (each rule): net mean > 0 with t >= 2 (monthly clusters;
for C, weekly returns) in explore AND validate; for B also above RANDOM. Primaries:
A1 (pooled), B1 E_CLOSE, C. Everything else exploratory.
