# Quant equity factors (market-neutral long/short): plan, committed before any results

Data: daily bars 2016-12 .. 2026-11 (total returns, delisted names included),
quarterly income / balance / cash-flow statements since 2015, FINRA short interest since
2017-12, SIC codes.

Formation: last trading day of each month (F). Universe at F: common stock (CS), raw
close >= $5, 20-day ADV >= $5M, >= 252 trading days of history.
Availability of a quarterly statement = min(filing date, period end + 75 days; + 100 days
for fiscal Q4) -- SEC deadlines. Caveat: values may be later restatements (mild lookahead).
Market cap = split-adjusted close x shares (basic weighted shares of the latest
available quarter, put on the same split basis).

Factors (higher = buy):
- MOM12_1: total return from t-252 to t-21 trading days.     MOM_IND: minus SIC-2 industry mean.
- REV1M: minus the last 21 days' return.                      REV1M_IND: minus industry mean.
- LOWVOL: minus the std of daily returns, last 63 days.       LOWBETA: minus 252-day beta to SPY.
- EP: TTM net income / market cap.  BP: book equity / market cap (equity > 0).
- CFP: TTM operating cash flow / market cap.
- GP_A: TTM gross profit / total assets.  ROE: TTM net income / book equity (equity > 0).
- ACCRUALS: minus (TTM net income - TTM operating cash flow) / total assets.
- INVEST: minus year-over-year total-asset growth.
- SHORT: minus short interest / shares (latest settlement at least 10 days before F).
- COMBO (PRIMARY): average of cross-sectional z-scores (winsorized at +/-3) of the 14
  factors above, requiring >= 7 available.

Portfolio: equal-weight top quintile long, bottom quintile short, held one month (total
returns; a stock that stops trading is closed at its last close). Costs per side by
ADV: 5 bp (>= $100M), 10 bp ($20-100M), 20 bp ($5-20M), on actual monthly turnover;
short borrow 1% per year on the short leg. Also reported: long leg minus the
equal-weight universe (for investors who can't short).

Periods (by formation month): explore 2017-12 .. 2021-11 (48 months), validate 2021-12
.. 2023-11 (24), test 2023-12 .. 2026-10 (35), run once on frozen specs.
Pass: net long-short mean > 0 with t >= 2 in explore AND validate (COMBO primary;
individual factors reported, many comparisons). No weights or parameters are tuned.
