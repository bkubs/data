# VWAP reclaim in weak stocks (long): plan, committed before any results are looked at

Motivation: in the VWAP-rejection study, after weak stocks rallied up to VWAP from below
they closed back above it within minutes ~85% of the time. Is buying that reclaim
profitable? (The 85% figure describes crossings, not returns; returns after the reclaim
have not been looked at.)

Universe/costs/market-neutral: as in vwap_reject_plan.md (WEAK = prior close below the
200-day SMA; >= $10; ADV >= $20M; earnings days excluded; 3 bp per side >= $20, 6 bp
below; market-neutral = minus SPY over the same minutes).

Setup: 30+ consecutive 1-minute closes below session VWAP, at some point >= 0.5% below,
then the first 1-minute close above VWAP x 1.001 between 10:00 and 15:00 (first per
stock-day). Long at that close.
Exits: EOD; T+30m; T+60m; SL1%/TP2% (else EOD); VWAP_LOSS = first close below
VWAP x 0.999 (else EOD).
Filters (binary, at the entry bar):
- G1 MKT_STRONG: SPY above its session VWAP.
- G2 GREEN_DAY: entry close above the prior day's close.
- G3 HIGH_RALLY_VOL: volume of the last 10 bars > 10 x the day's average bar volume so far.
- G4 DEEP: max distance below VWAP during the run >= 1.0%.
- G5 LONG_BELOW: >= 60 closes below VWAP before the reclaim.
- G6 AFTERNOON: entry at or after 13:00.
- G7 MILD_WEAKNESS: prior close within 10% below the 200-day SMA.
- G8 STRONG_CLOSE: entry bar closes in the top half of its range.

TRAIN = explore (2024-12-02 .. 2026-02-27) only: base + 8 singles + 28 pairs x 5 exits.
Candidate A = highest train t (market-neutral net, daily clusters) among variants with
>= 1,000 trades and positive net in both train halves (split 2025-07-16); none -> stop.
Candidate B = LightGBM on the continuous features + minute of day, trained on train
months 1-10, top 20% threshold and exit chosen on months 11-15.
VALIDATE (2026-03-02 .. 2026-08-31) once on frozen A/B: pass = net > 0 with t >= 2.
HOLDOUT (2026-09-01 .. 2026-12-04) once, only for candidates that pass.
