# VWAP rejection in weak stocks: plan, committed before any results are looked at

Idea (from live observation): in weak stocks (below the 200-day SMA), when price has been
below VWAP and rallies back up to it, it tends to reject and keep falling.

Universe per day: `universe_equity` (earnings days -1/0/+1 excluded), prior close >= $10,
20-day ADV >= $20M. WEAK = prior day's close below its 200-day SMA (daily, split-adjusted);
STRONG (control) = above.

Setup on 1-minute RTH bars (session VWAP from 09:30, per-bar VWAP x volume):
- "Was under": the previous 30+ consecutive 1-minute closes below VWAP, and at some point
  during that stretch price was >= 0.5% below VWAP.
- Touch: a bar's high reaches the VWAP level as of the previous bar. Entries 10:00-15:00.
  First qualifying touch per ticker per day.
Entries:
- E1 TOUCH: short at the VWAP level (limit order).
- E2 REJECT: short at the touch bar's close, only if it closed back below VWAP.
Exits (all reported; E2 + EOD is the PRIMARY test):
- time: +15 / +30 / +60 minutes, end of day (last RTH close)
- VWAP reclaim: first 1-minute close > VWAP x 1.001, else end of day
- stop/target pairs (% from entry): 0.5/0.5, 0.5/1.0, 1.0/1.0, 1.0/2.0, else end of day
- day-low target: target = the day's low before entry, stop 0.5% above entry, else EOD
If stop and target fall in the same bar, the stop is assumed first.

Costs: 3 bp per side (price >= $20), 6 bp ($10-20). Market-neutral = minus SPY over the
same minutes. Baselines: (1) the same short in STRONG stocks; (2) a random-minute short
(10:00-15:00) on the same weak ticker-day, held to the end of day.

Periods: explore 2024-12-02 .. 2026-02-27, validate 2026-03-02 .. 2026-08-31, holdout
2026-09-01 .. 2026-12-04 (once, only if the primary passes).
Pass: primary (WEAK, E2, EOD) market-neutral net > 0 with t >= 2 (daily clusters) in
explore AND validate, and better than the random-entry baseline. Other entry/exit
combinations are exploratory (many comparisons).
