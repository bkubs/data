# Swing breakouts + market filter: plan, committed before any results are looked at

Base systems from swing_plan.md (with its two bug fixes): S1 E_STOP, S1 E_CLOSE, S2 E_STOP,
and the RANDOM control (trend-template stocks on random days), each with exits X1/X2/X3.
New entries are only allowed when the market filter is ON as of the PRIOR day's close:
- M1: SPY close > SPY 200-day SMA.
- M2: SPY close > SPY 50-day SMA.
- M3: SPY close > 50-day SMA and 50-day SMA > 200-day SMA.
- M4: breadth: > 50% of universe stocks (>= $10, ADV >= $20M) close above their 50-day SMA.
Optional market exit (+MX): close any open position at the first close where SPY closes
below its 50-day SMA (O'Neil: sell in a market correction).
Variants: 4 systems x 3 exits x 4 filters x {no MX, +MX} = 96 (RANDOM rows are controls).

TRAIN = explore (2017-12 .. 2021-12) only. Candidate = highest train t (excess vs. the
equal-weight universe, monthly clusters) among non-RANDOM variants with >= 300 trades,
positive excess in both train halves (split 2019-12-31), AND excess above the RANDOM
control with the same exit/filter/MX. If none qualifies, stop.
VALIDATE (2022-01 .. 2023-12) once on the frozen candidate: pass = excess > 0 with t >= 2
and above its RANDOM control. TEST (2024-01 .. 2026-11) once, only if it passes.
Also reported for the candidate: account view (max 10 positions x 10%) vs. SPY.
