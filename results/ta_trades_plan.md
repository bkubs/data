# Trading the level effects: plan, committed before any results are looked at

Universe: the 1,410 securities (> $50, ADV >= $5M), daily bars, split-adjusted prices.
Costs 10 bp per side. One trade per ticker per rule per 10 trading days. Returns are
reported raw and market-neutral (minus the equal-weight universe return over the same
holding window, entry-day close-to-close as the proxy); market-neutral is the primary.

Rules (L = level known before the day opens):
- H52_LIMIT: short at L = prior 252-day high when price rises into it from below (prior
  close >= 0.5% below L, today's high >= L); fill at max(open, L). Exit at the first
  close above L x 1.01 (stop) or at the 5th close (t .. t+4).
- H52_CONFIRM: short at the close if today's high >= L but the close is back below L;
  exit at the first close above L x 1.01 or the 5th close after entry.
- L52_LIMIT / L52_CONFIRM: mirror images at the prior 252-day low (long).
- GAPDN_TARGET: buy at the open when open <= prior close x 0.99; sell at the prior close
  if it trades there (limit), otherwise at the 5th close (t .. t+4).
- GAPDN_BRACKET: same with a stop at the mirror level open - (prior close - open); if
  target and stop are both touched the same day, assume the stop came first.
Gap trades are also broken down by gap size (1-2%, 2-4%, >= 4%) for information only.

Periods: explore 2017-12 .. 2021-12, validate 2022-01 .. 2023-12, test 2024-01 .. 2026-11
(once, for rules that pass). Pass: market-neutral net mean > 0 with t >= 2 (monthly
clusters) in explore AND validate.

Caveat: the hold-rate screen that motivated these rules used 2017-12 .. 2026-11, so the
test period is not fully independent for this hypothesis family.

52-week lows: the hold-rate result is already in ta_levels.md (support excess +1.7 /
+2.0 points, t 1.3 / 1.3: not significant); reported again here with a breakdown and as
the L52 trades above.

## Correction made after the first explore run (bias fix, not tuning)
The planned market-neutral proxy (universe close-to-close from the day before entry) put
the market's overnight move into the benchmark for trades entered at the open or
intraday. On gap-down days the whole market usually gaps down too, which made the
market-neutral result look far better than it was (and the 52-week-high shorts likewise).
Fixed: open/intraday entries are benchmarked from the entry day's open (universe
open->close that day, then close->close to the exit); close entries from that close.
Intraday limit fills happen after the open, so their benchmark is still approximate.
