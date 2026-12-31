# Eight information-based ideas: pre-registered plan

Written before any result is looked at.

## Common rules for the stock event studies (1-4)
- **Universe:** common stock, prior close >= $5, prior ADV20 >= $5M.
- **Excess:** against the equal-weight universe, close to close over the same window.
- **Costs:** 10 bp per side if price >= $10 and ADV >= $20M, else 25 bp. Shorts add 1%/yr borrow.
- **t:** on monthly clusters of entry months.
- **Periods:** explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-11. The test period is opened once, only for what passes.
- **Pass:** primary excess (in the trade's direction) > 0 with t >= 2 in explore and validate.
- **Timing:** filing time of day is unknown for non-earnings 8-Ks, so entries are at the close of the trading day after the filing date (after the first reaction; conservative).

## 1. Earnings-announcement premium (EAP)
- **Expected date:** E = a company's earnings 8-K (Item 2.02) filing date one year earlier + 364 days (the same weekday), moved to the next trading day. It is known a year in advance.
- **Trade:**
  - EAP (primary): buy at the close 6 trading days before E, sell at the close the day before E;
  - EAP_THRU: hold to the close of E+1.
- If the company reports early, the trade simply includes the release: no lookahead filter.

## 2. Late reporters (LATE)
- **Signal:** at the close of E+3, the company has not filed an Item 2.02 8-K since E-25 calendar days.
- **Trade:** short, covering at the close of the trading day after its actual filing date, or after 30 trading days.
- **Primary:** short-side excess.

## 3. 8-K warning signs (short side, 20-day primary, 60-day secondary)
- **Data:** Massive 8-K filings with item text, 2017-11 to 2026-12. Item codes are parsed from the text.
- **Events:**
  - Item 4.02 (non-reliance on prior financials / restatement);
  - Item 4.01 (auditor change);
  - Item 3.01 (delisting / listing-standard notice);
  - Item 2.06 (material impairment);
  - CFO_OUT: Item 5.02 whose text mentions "chief financial officer" together with resign / depart / terminat / retire / step down;
  - Item 1.05 (cybersecurity; it only exists from late 2023, so validate and test only).
- **Primary:** the combined basket (4.02, 4.01, 3.01, 2.06, CFO_OUT), shorted for 20 days. A firm's repeat events within 20 days are dropped.
- **CIK to ticker:** taken from the earnings 8-K mapping, otherwise from reference tickers with a single common-stock match.

## 4. Positive corporate events (long, 20-day primary, 60-day secondary)
- **BUYBACK:** an 8-K with Item 8.01 or 7.01 whose text contains "repurchase" and "authoriz/authoris".
- **Dividends** (Massive dividends, declaration date):
  - DIV_INIT: the first regular cash dividend after at least 365 days without one, for a ticker with at least 365 days of history in the data;
  - DIV_UP: a regular dividend at least 10% above the previous one of the same frequency.
- **Entry:** the close of the trading day after the filing or declaration date.
- **Primary:** BUYBACK, 20 days.

## 5. Options positioning (options daily bars, Dec 2024 to Dec 2026)
- **Universe:** the 200 most-traded common stocks by ADV20 on 2024-12-12 (fixed in advance).
- **Formation:** each Friday close, at the expiry nearest 30 days (21-45):
  - ATM call and ATM put (strike nearest S), and an OTM put (strike nearest 0.90 S);
  - IV by Black-Scholes from each contract's close; all three must have traded that day.
- **Signals:**
  - SKEW = IV(OTM put) - IV(ATM call);
  - CPIV = IV(ATM call) - IV(ATM put).
- **Portfolios:** quintiles each Friday, holding the next week (Friday to Friday, total return), equal weight.
  - SKEW (primary): long the lowest-skew quintile, short the highest.
  - CPIV: long the highest, short the lowest.
- **Costs:** 5 bp per side on turnover.
- **Periods:** H1 2024-12 to 2025-11, H2 2025-12 to 2026-12.
- **Pass:** net > 0 with t >= 2 (weekly) in both halves.

## 6. Volatility-managed SPY (VM)
- **Data:** SPY total return and 3-month T-bills, daily from 2003.
- **Rule:** at each month start, weight = min(cap, 16% / realised volatility of the prior calendar month), with the rest in T-bills.
  - Leverage above 1 pays the T-bill rate + 1%.
  - Caps: VM1 = 1.0 (primary, no leverage) and VM15 = 1.5.
- **Costs:** 2 bp per side on the change in weight.
- **Periods:** explore 2004-2014, validate 2015-2020, test 2021-01 to 2026-11.
- **Pass:** a higher Sharpe than SPY in explore and validate.

## 7. Seasonality
- **7a OPEX:**
  - SPY Friday-to-Friday weekly returns, comparing weeks ending on the monthly options expiration (third Friday) with all other weeks;
  - Welch t;
  - periods 2003-10 to 2014 / 2015-2020 / 2021-2026.
  - **Pass:** t >= 2 in explore and the same sign with t >= 1.5 in validate.
- **7b SAME_MONTH (Heston-Sadka):**
  - monthly total returns from daily_long;
  - signal for month m = the mean of the stock's returns in the same calendar month of all prior years available (at least 3, so from 2020);
  - universe as in the event studies, at the prior month end;
  - decile long-short, equal weight, 10 bp per side on turnover;
  - periods: explore 2020-01 to 2022-12, validate 2023-01 to 2024-06, test 2024-07 to 2026-11.
  - **Pass:** net > 0 with t >= 2 in explore and validate.

## 8. Pairs trading (distance method, Gatev-Goetzmann-Rouwenhorst)
- **Universe:** the top 500 common stocks by ADV20 at formation, price >= $10, known SIC-2.
- **Formation:** 12 months (252 days) of normalized total-return price indices. Pairs come from the same SIC-2 industry; the 20 pairs with the smallest sum of squared differences are chosen.
- **Trading period:** the next 6 months (non-overlapping, starting January and July).
  - Prices are renormalized at the start; sigma = the standard deviation of the formation spread.
  - Open when |spread| > 2 sigma (long the cheaper leg, short the richer, equal dollars).
  - Close when the spread crosses zero, or at the period end. Re-opening is allowed.
- **Costs:** 10 bp per side per leg, plus 1%/yr borrow on the short leg.
- **Returns:** on committed capital (1 unit per pair), averaged across the 20 pairs, monthly.
- **Periods:** trading periods starting 2018-01 to 2021-07 (explore), 2022-01 to 2023-07 (validate), and 2024-01 to 2026-07 (test).
- **Pass:** monthly mean > 0 with t >= 2 in explore and validate.
