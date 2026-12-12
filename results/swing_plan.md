# Momentum swing trading (book systems) on daily bars: plan, committed before results

Universe: common stock, prior close >= $10, 20-day ADV >= $20M, daily bars 2016-12 ..
2026-11 (split-adjusted OHLC, total returns, delisted names kept). Signals use data up to
the prior close unless an entry explicitly waits for the close. Costs 10 bp per side.
RS = percentile rank (across the universe, each day) of 0.4 r63 + 0.2 r126 + 0.2 r189
+ 0.2 r252 (IBD-style relative strength).

Setups:
- S1 TREND_BREAKOUT (Minervini trend template / O'Neil): close > SMA50 > SMA150 > SMA200,
  SMA200 above its value 21 days ago, close >= 1.3 x 52-week low and >= 0.75 x 52-week
  high, RS >= 70; base = prior 20 days with (high - low) / high <= 15%; pivot = base high.
- S2 MOMENTUM_BREAKOUT (Qullamaggie): 63-day return in the top 5% of the universe, close
  above SMA20 and SMA50, prior 10 days' range <= 10% (tight flag); pivot = 10-day high.
- S3 EPISODIC_PIVOT: earnings day (8-K Item 2.02 date, day 0 or +1) with open >= 10%
  above the prior close and volume >= 3 x the 50-day average; entry at that day's close.
- S4 PULLBACK: S1 trend template with RS >= 80; the day's low touches SMA20 from above
  (prior close above SMA20) and the close is back above SMA20; entry at the close.
Entries for S1/S2: E_STOP = buy stop at pivot x 1.001 (fill at max(open, stop) if the day's
high reaches it); E_CLOSE = buy at the close if it closes above the pivot on volume >= 1.5 x
the 50-day average.
Exits (each setup x each exit):
- X1 MINERVINI: stop 7% below entry; exit at the first close below SMA50; max 120 days.
- X2 FAST_TRAIL: stop at the entry day's low (S3: gap-day low); exit at the first close
  below SMA10; max 60 days.
- X3 FIXED: stop 7%, target +20%, else exit after 40 days.
Stops fill at the stop price, or at the open if the stock gaps below it; if the stop is
touched on the entry day it counts. One open trade per ticker per setup.

Controls: (1) trade return minus the equal-weight universe over the same days;
(2) RANDOM: S1 trend-template stocks entered at the close on randomly chosen days (no
breakout needed), same exits -> does the setup timing add anything?

Metrics: trades, net return per trade, win rate, average win / loss, return per unit of
initial risk (R), hold days, excess vs. universe; t on monthly clusters of entry dates.
Portfolio view for the primary: max 10 positions, 10% each, signals taken in RS order.

Periods: explore 2017-12 .. 2021-12, validate 2022-01 .. 2023-12, test 2024-01 ..
2026-11 (once, only for passes). PRIMARY = S1 E_STOP X1. Pass: net excess vs. universe
> 0 with t >= 2 in explore AND validate, and better than RANDOM. Others exploratory.

## Correction after the first explore run (bug fix, not tuning)
For buy-stop entries, a stop on the entry day was counted whenever the day's low was at or
below the stop. With the entry-day-low stop (X2) that is always true (the low is usually
made before the breakout), so 99% of X2 trades exited instantly. Fixed: on the entry day
a stop counts only if the entry was at the open (gap above the pivot).
- Second bug fix: the exit loop stepped through a ticker's rows as if consecutive; when a
  symbol was delisted and later reused by another company (APC, DNB, ...), a trade could
  "exit" years later in the new company. Now a trade closes at the last bar before any
  gap of more than 5 trading days, and holding periods count trading days.
