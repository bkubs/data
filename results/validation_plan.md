# Validation plan (frozen before looking at validation data)

Committed before any study is run on 2026-03-02 .. 2026-08-31. The definitions
below may not be changed after seeing validation results; a changed setup counts as
a new variant and needs fresh out-of-sample data.

Universe and data: `universe_equity` (common/ADR, prior close >= $2, 20d ADV >= $2M,
>= 20 days history), stock printed in the 09:30 minute. gap = first RTH print /
prior close - 1 (split-adjusted). Entry at the close of the 09:30 1-minute bar
(~09:31); exit at the last RTH 1-minute close. One trade per ticker-day; all trades
equal-weighted.

**A. Low-volume gap-up fade (short).** gap >= +4% and pre-market relative volume
ratio (pre-market shares / 20-day average pre-market shares) < 1.
Trade P&L = -(exit / entry - 1).

**B. Large gap-down continuation (short).** gap <= -10%.
Trade P&L = -(exit / entry - 1).

Costs: round trip 2 x (30 bp under $5 entry, 15 bp $5-20, 5 bp >= $20).
Borrow fees not included (reported as a caveat).

Pass criteria for each setup, on the validation period:
1. Mean net P&L per trade > 0 using **unclipped** returns.
2. t-stat of the daily equal-weighted net P&L >= 2.0.
3. Same sign as in exploration.

Reported for both periods: trades, days traded, mean (raw and 1/99%-clipped),
median, hit rate, net mean, daily-portfolio Sharpe (annualized, sqrt(252) over
days with trades), worst trade, worst day, and the share of P&L from the top 1%
of trades.
