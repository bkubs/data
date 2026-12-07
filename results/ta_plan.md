# Technical-indicator batch: plan, committed before any results are looked at

Universe: the 1,410 securities of the SMA screen (median and latest close > $50, median
20-day ADV >= $5M, all security types), daily bars 2017-12 .. 2026-11.

## 1. Levels (support / resistance), tested exactly like the SMA screen
Touch: prior close >= 0.5% on one side of the level, today's low (support) / high
(resistance) within 0.25% of it. Held: none of the next 5 closes more than 1% through it.
One event per ticker / indicator / variant / side per 10 trading days.
Each real level is compared with placebo levels through the identical procedure:
- ROUND: nearest multiple of $10 (price < $200), $50 (< $1,000), $100 (above), on raw
  (unadjusted) prices; placebos: the same grid shifted by 23% / 41% / 67% / 83% of a step.
- HIGH52 / LOW52: highest high / lowest low of the prior 252 days; placebos x(1 +/- 2/3/4%).
- SWING20: highest high / lowest low of the prior 20 days; placebos x(1 +/- 2/3/4%).
- PRIORDAY: prior day's high (resistance) / low (support); placebos x(1 +/- 1/1.5/2%).
- FIB: 60-day swing (range >= 10%); retracement ratios 0.382 / 0.5 / 0.618 vs. placebo
  ratios 0.30 / 0.44 / 0.56 / 0.70 (support in up-swings, resistance in down-swings).
- PIVOT (intraday, 1-minute data 2024-12 .. 2026-11): floor-trader pivots P, S1, R1 from
  the prior day; touch/hold on 5-minute bars (hold = 30 minutes without a close more than
  0.25% through); placebos x(1 +/- 0.5/0.75/1%).
- GAPFILL: gap >= 1% at the open; filled = the prior close is reached within 5 days.
  Placebo: probability of reaching a level the same distance from the open (in units of
  the stock's daily volatility) on no-gap days.
"Better than random": pooled excess hold rate (real - placebo) > 0 with t >= 3 on monthly
clusters, positive in both halves (2017-12 .. 2022-05, 2022-06 .. 2026-11). Per-security
screen with FDR q < 0.05 and first-half / second-half persistence, as for SMAs.

## 2. Signals (forward returns vs. the same-day average of the universe)
Long signals: RSI2 < 10 with close > SMA200 (Connors); close below the lower Bollinger
band (20, 2); 3 consecutive lower closes; MACD(12,26,9) bullish cross; stochastic(14,3)
crossing up through 20; bullish engulfing; hammer; inverse head-and-shoulders; double
bottom. Short (sign-flipped) signals: MACD bearish cross; bearish engulfing; shooting
star; head-and-shoulders top; double top. Doji: absolute move (no direction).
Entry next day's close; hold 5 days (oscillators, candles) or 20 days (MACD, chart
patterns). Costs 10 bp per side. Excess vs. same-day equal-weight universe return.
Periods: explore 2017-12 .. 2021-12, validate 2022-01 .. 2023-12, test 2024-01 .. 2026-11
(once, only for signals that pass validation). Pass: net excess > 0 with t >= 2 on
monthly averages in explore AND validate.
