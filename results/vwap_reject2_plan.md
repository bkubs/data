# VWAP rejection, refinement round: plan, committed before any results are looked at

Base setup, universe, costs, market-neutral definition: as in vwap_reject_plan.md, entry
E2 (short at the close of a touch bar that closed back below VWAP), WEAK stocks only.

Candidate filters (binary, evaluated at the touch bar):
- F1 MKT_WEAK: SPY's 1-minute close below SPY's session VWAP.
- F2 RED_DAY: touch-bar close below the prior day's close.
- F3 LOW_RALLY_VOL: volume of the last 10 bars < 10 x the day's average bar volume so far.
- F4 DEEP: max distance below VWAP during the run >= 1.0%.
- F5 LONG_BELOW: >= 60 consecutive closes below VWAP before the touch.
- F6 AFTERNOON: touch at or after 13:00.
- F7 DOWNTREND: prior close >= 10% below the 200-day SMA and below the 50-day SMA.
- F8 WICK: (high - close) / (high - low) of the touch bar >= 0.5.
Exits: EOD; SL1%/TP2%; BAR_HIGH stop (touch-bar high x 1.0005) with a 2R target, else EOD.

TRAIN = explore period (2024-12-02 .. 2026-02-27) only:
- all 8 single filters and 28 pairs, x 3 exits (108 rule variants);
- candidate A = the variant with the highest train t (market-neutral net, daily clusters)
  among those with >= 1,000 trades AND positive net in both train halves
  (split at 2025-07-16); if none qualifies, the round stops here;
- candidate B = LightGBM on the 8 features as continuous values plus minute of day,
  trained on train months 1-10, threshold = top 20% of predicted return chosen on train
  months 11-15, exit = the best of the 3 exits on months 11-15.
VALIDATE (2026-03-02 .. 2026-08-31), once, on A and B frozen: pass = market-neutral net
> 0 with t >= 2. HOLDOUT (2026-09-01 .. 2026-12-04), once, only for candidates that pass.
Note: the base rule (no filters) was already seen on validate (no edge); the filtered
rules were not.
