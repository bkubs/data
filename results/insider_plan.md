# Insider buying: plan, committed before any results are looked at

Data: Form 4 open-market purchases (transaction code P), filed 2016-12 .. 2026-12
(453k rows, 8.1k issuers); daily bars 2016-12 .. 2026-12 (`daily_long`, split-adjusted,
delisted names included; dividends not adjusted).

Qualifying purchase: form 4 (not 4/A), non-derivative, acquired (A), price > 0,
shares > 0, NOT under a Rule 10b5-1 plan, by an officer or director (10%-only owners
excluded: mostly funds).

Issuer mapping: issuer CIK -> ticker trading on the filing date (ticker reference by
CIK, highest-ADV share class if several); fallback to the Form 4 ticker.

Event = (issuer, filing date F). Public after F's close at the latest, so ENTRY is the
close of the first trading day after F (d+1). Exit at close(d+1+h), h in {5, 10, 20, 60}
trading days; last available close if the stock stops trading. Returns vs. SPY.
Long only (no shorting needed).

Universe at entry: common stock / ADR / ordinary shares, close >= $2, prior 20-day ADV
>= $1M. Costs (round trip): 80 bp ADV < $5M, 40 bp $5-20M, 20 bp $20-100M, 10 bp >= $100M.

Signals reported (all on explore):
- ALL: any qualifying purchase (first per issuer per 30 days).
- VALUE: issuer-day total >= $100k.
- CLUSTER (main spec): >= 2 distinct qualifying insiders buying within 30 calendar days
  (by filing date), combined >= $100k; event on the filing date the cluster completes;
  one event per issuer per 60 days.
- CEO/CFO: a purchase by an officer whose title contains CEO/Chief Executive/CFO/
  Chief Financial, >= $50k.

Periods (by F): explore 2017-01-01 .. 2020-12-31 | validate 2021-01-01 .. 2023-06-30 |
test 2023-07-01 .. 2026-09-30 (run once on the frozen spec).

Main spec (confirm or replace in explore, then freeze): CLUSTER, h = 20, net of costs.
Pass on validate and test: mean net abnormal return per event > 0 AND t >= 2 with t on
monthly averages; also report a calendar-time equal-weight portfolio (monthly returns).

Lookahead checklist: signal uses filings up to F only; entry the trading day after F;
universe filters use data up to d+1 close; no future fundamentals.
