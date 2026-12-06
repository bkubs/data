# Post-earnings drift (PEAD): plan, committed before any results are looked at

Data: daily bars 2019-06 .. 2026-12 (grouped daily, split-adjusted, dividends not
adjusted); earnings dates = 8-K Item 2.02 filing dates (reliable from 2020-01).

Event: filing date F, moved to the next trading day if needed = day D (index d).
- Reaction (EAR): stock return from close(d-2) to close(d+1) minus SPY over the same
  window. Covers pre-market releases on D and after-close releases on D-1.
- Surprise score z = EAR / (vol60 at d-2 x sqrt(3)) (vol60 = prior 60-day daily std).
- Decile of z: cutoffs from all events in the 12 calendar months BEFORE the event's
  month (no lookahead).
- Entry: close of d+2 (known after the reaction is complete; a market-on-close order).
- Hold h trading days, exit at close(d+2+h); h in {5, 10, 20, 40}. If the stock stops
  trading during the hold, the last available close is used.
- Returns vs. SPY over the holding window. One event per ticker per 30 days (first kept).

Universe at entry: common stock / ADR / ordinary shares, close(d+1) >= $5, prior 20-day
average dollar volume >= $5M, vol60 available.

Costs (round trip): 10 bp if ADV >= $100M, 20 bp if $20-100M, 40 bp if $5-20M.
Short borrow fees not modelled (reported as a caveat).

Periods (by event date D):
- Explore 2020-01-01 .. 2022-12-31: anything may be looked at.
- Validate 2023-01-01 .. 2024-06-30: only the frozen main spec + listed variants.
- Test 2024-07-01 .. 2026-10-30: run once on the final frozen spec.

Main spec (to be confirmed or replaced in explore, then frozen before validate):
long decile 10, short decile 1, h = 20, equal weight, vs. SPY, net of costs.
Pass on validate and test: mean net long-short return per event-pair > 0 AND t >= 2,
with t computed on monthly averages (events in the same month are correlated).

Lookahead checklist: z uses only closes up to d+1 and vol60 up to d-2; cutoffs from
prior months; entry at d+2 close; universe filters use data up to d+1.
