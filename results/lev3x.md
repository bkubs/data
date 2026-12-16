# 3x leveraged index funds: buy and hold vs a 200-day moving-average filter

Method: docstring of `mdata/lev3x.py`. Total returns (dividends included). 3x funds before the real funds existed are synthetic (3x daily index return, financed at the T-bill rate, with a cost calibrated to the real fund).

### How well the synthetic 3x funds match the real ones

| fund | since | days | annual cost used % | daily correlation | real CAGR % | synthetic CAGR % |
|---|---|---|---|---|---|---|
| UPRO | 2009-06-26 | 4388 | 2.4 | 0.9983 | 30.9 | 30.9 |
| TQQQ | 2010-02-12 | 4228 | 1.9 | 0.9993 | 37.4 | 37.4 |

### Whole period (2003-09 start; the filter strategies start after the 200-day warm-up, about 2004-06)

| index | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| S&P 500 (UPRO-like) | 1x index, buy and hold | 10.6 | 95675 | -55.2 | 18.8 | 0.54 | -37 | 100 | 0 |
| S&P 500 (UPRO-like) | 1x index, 200-day filter | 7 | 45954 | -20 | 11.3 | 0.51 | -15 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 3x, buy and hold | 14.6 | 214343 | -95.7 | 56.4 | 0.5 | -86 | 100 | 0 |
| S&P 500 (UPRO-like) | 3x, 200-day filter | 12.7 | 146531 | -53.2 | 33.8 | 0.48 | -40 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 3x, 200-day filter with 2% band | 15.8 | 266484 | -53.3 | 33.9 | 0.55 | -42 | 77 | 2 |
| S&P 500 (UPRO-like) | 3x, 200-day filter, one extra day of lag | 13.7 | 178491 | -56.9 | 33.9 | 0.5 | -43 | 78 | 6.9 |
| Nasdaq 100 (TQQQ-like) | 1x index, buy and hold | 14.5 | 209544 | -53.4 | 21.6 | 0.66 | -42 | 100 | 0 |
| Nasdaq 100 (TQQQ-like) | 1x index, 200-day filter | 10.9 | 102037 | -26.2 | 15.2 | 0.65 | -17 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 3x, buy and hold | 23.5 | 1145818 | -94.7 | 65 | 0.63 | -89 | 100 | 0 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter | 21.8 | 836513 | -63.8 | 45.7 | 0.63 | -45 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter with 2% band | 19.8 | 573165 | -66.8 | 45.7 | 0.59 | -45 | 79 | 2.2 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter, one extra day of lag | 21.4 | 770232 | -56.8 | 46.4 | 0.62 | -42 | 79 | 6.2 |

### Crisis and rebound windows (return over the window, and the worst drawdown inside it)

| index | window | strategy | return % | max drawdown % |
|---|---|---|---|---|
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -95.7 | -95.7 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 3x, buy and hold | 444.3 | -43 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 3x, buy and hold | -1.9 | -76.3 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -23.4 | -63.7 |
| S&P 500 (UPRO-like) | 2024-01 to now | 3x, buy and hold | 133.9 | -49 |
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -27.3 | -28.1 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 3x, 200-day filter | 45 | -45 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 3x, 200-day filter | -9 | -49.4 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | -26.2 | -51.8 |
| S&P 500 (UPRO-like) | 2024-01 to now | 3x, 200-day filter | 101.7 | -28.3 |
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 1x index, buy and hold | -55.2 | -55.2 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 1x index, buy and hold | 92.6 | -15.7 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 1x index, buy and hold | 12.6 | -33.7 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 1x index, buy and hold | 5 | -24.5 |
| S&P 500 (UPRO-like) | 2024-01 to now | 1x index, buy and hold | 59.1 | -18.8 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -94.3 | -94.7 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 3x, buy and hold | 650.7 | -43.5 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 3x, buy and hold | 56.3 | -69.8 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -39.5 | -81.2 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 3x, buy and hold | 116.4 | -57.8 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -53.1 | -56.8 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 3x, 200-day filter | 110 | -50.5 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 3x, 200-day filter | 48.5 | -55.5 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | 11.7 | -54 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 3x, 200-day filter | 87.9 | -44.8 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 1x index, buy and hold | -51.6 | -53.4 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 1x index, buy and hold | 114.3 | -15.8 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 1x index, buy and hold | 33.3 | -28.6 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 1x index, buy and hold | 2.9 | -35.1 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 1x index, buy and hold | 64.9 | -22.8 |

### Moving-average length (3x, filtered)

| index | average | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| S&P 500 (UPRO-like) | 100-day | 11 | 109462 | -54.7 | 32.4 | 0.44 | -46 | 73 | 11.1 |
| S&P 500 (UPRO-like) | 150-day | 9.3 | 74299 | -60.7 | 33.3 | 0.38 | -47 | 76 | 10.2 |
| S&P 500 (UPRO-like) | 200-day | 12.7 | 146531 | -53.2 | 33.8 | 0.48 | -40 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 250-day | 14 | 185066 | -51.8 | 34.8 | 0.5 | -37 | 80 | 6.1 |
| Nasdaq 100 (TQQQ-like) | 100-day | 13.3 | 173257 | -69.7 | 42.3 | 0.47 | -42 | 73 | 11.8 |
| Nasdaq 100 (TQQQ-like) | 150-day | 24.5 | 1430469 | -62.8 | 44.7 | 0.68 | -37 | 78 | 7.4 |
| Nasdaq 100 (TQQQ-like) | 200-day | 21.8 | 836513 | -63.8 | 45.7 | 0.63 | -45 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 250-day | 20.6 | 641364 | -64.3 | 46.7 | 0.6 | -50 | 81 | 6.6 |

### Real funds only (UPRO since 2009-06, TQQQ since 2010-02)

| fund | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| UPRO | real fund, buy and hold | 30.8 | 1085924 | -76.8 | 51.2 | 0.76 | -57 | 100 | 0.1 |
| UPRO | real fund, 200-day filter (signal from the full index history) | 19.3 | 217687 | -52.8 | 35.4 | 0.64 | -40 | 83 | 6 |
| TQQQ | real fund, buy and hold | 39 | 2530725 | -81.7 | 61.8 | 0.82 | -79 | 100 | 0.1 |
| TQQQ | real fund, 200-day filter (signal from the full index history) | 29.1 | 730517 | -54.9 | 46.9 | 0.75 | -44 | 84 | 5.8 |


# 2x vs 3x: do lower leverage funds survive crashes better?

Method as above; the real 2x funds SSO and QLD (launched 2006-06) cover the 2008 crash, so the synthetic series can be checked there.

### Calibration of the synthetic series

| fund | since | days excluded (corrupt) | annual cost used % | daily correlation | real CAGR % | synthetic CAGR % |
|---|---|---|---|---|---|---|
| SSO | 2006-06-22 | 1 | 1.5 | 0.9957 | 13.5 | 13.6 |
| UPRO | 2009-06-26 | 0 | 2.4 | 0.9983 | 30.9 | 30.9 |
| QLD | 2006-06-22 | 1 | 1.65 | 0.9962 | 23.5 | 23.5 |
| TQQQ | 2010-02-12 | 1 | 1.9 | 0.9993 | 37.4 | 37.4 |

Check on the 2008 crash, real vs synthetic 2x fund:

| fund | window | real % | synthetic % |
|---|---|---|---|
| SSO | 2007-10-09 to 2009-03-09 | -87.3 | -87.8 |
| QLD | 2007-10-09 to 2009-03-09 | -82.1 | -81.6 |

### Whole period, 2004-06 to 2026-12 (same start for every row)

| index | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr | gain needed to recover from max DD % | longest underwater (yrs) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S&P 500 | 1x, buy and hold | 10.6 | 95675 | -55.2 | 18.8 | 0.54 | -37 | 100 | 0 | 123 | 4.9 |
| S&P 500 | 1x, 200-day filter | 7 | 45954 | -20 | 11.3 | 0.51 | -15 | 78 | 6.9 | 25 | 2.3 |
| S&P 500 | 2x, buy and hold | 14.3 | 201319 | -84.5 | 37.6 | 0.5 | -67 | 100 | 0 | 546 | 6 |
| S&P 500 | 2x, 200-day filter | 10.3 | 90102 | -37.6 | 22.5 | 0.47 | -28 | 78 | 6.9 | 60 | 3 |
| S&P 500 | 3x, buy and hold | 14.6 | 214343 | -95.7 | 56.4 | 0.5 | -86 | 100 | 0 | 2221 | 9 |
| S&P 500 | 3x, 200-day filter | 12.7 | 146531 | -53.2 | 33.8 | 0.48 | -40 | 78 | 6.9 | 114 | 3.2 |
| Nasdaq 100 | 1x, buy and hold | 14.5 | 209544 | -53.4 | 21.6 | 0.66 | -42 | 100 | 0 | 115 | 3.1 |
| Nasdaq 100 | 1x, 200-day filter | 10.9 | 102037 | -26.2 | 15.2 | 0.65 | -17 | 79 | 6.2 | 35 | 2.1 |
| Nasdaq 100 | 2x, buy and hold | 21 | 718374 | -82.7 | 43.3 | 0.62 | -72 | 100 | 0 | 479 | 4.4 |
| Nasdaq 100 | 2x, 200-day filter | 17 | 337036 | -47.8 | 30.4 | 0.61 | -32 | 79 | 6.2 | 92 | 2.4 |
| Nasdaq 100 | 3x, buy and hold | 23.5 | 1145818 | -94.7 | 65 | 0.63 | -89 | 100 | 0 | 1793 | 5.9 |
| Nasdaq 100 | 3x, 200-day filter | 21.8 | 836513 | -63.8 | 45.7 | 0.63 | -45 | 79 | 6.2 | 176 | 2.5 |

### Crashes

| index | window | strategy | return % | max drawdown % |
|---|---|---|---|---|
| S&P 500 | 2007-10 to 2009-03 (financial crisis) | 1x, buy and hold | -55.2 | -55.2 |
| S&P 500 | 2020-02-19 to 2020-03-23 (Covid crash) | 1x, buy and hold | -33.7 | -33.7 |
| S&P 500 | 2021-11 to 2023-12 (rate shock) | 1x, buy and hold | 5 | -24.5 |
| S&P 500 | 2007-10 to 2009-03 (financial crisis) | 2x, buy and hold | -84.5 | -84.5 |
| S&P 500 | 2020-02-19 to 2020-03-23 (Covid crash) | 2x, buy and hold | -58.9 | -58.9 |
| S&P 500 | 2021-11 to 2023-12 (rate shock) | 2x, buy and hold | -7.3 | -46.5 |
| S&P 500 | 2007-10 to 2009-03 (financial crisis) | 2x, 200-day filter | -18.2 | -19.1 |
| S&P 500 | 2020-02-19 to 2020-03-23 (Covid crash) | 2x, 200-day filter | -32.4 | -32.5 |
| S&P 500 | 2021-11 to 2023-12 (rate shock) | 2x, 200-day filter | -15 | -37.6 |
| S&P 500 | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -95.7 | -95.7 |
| S&P 500 | 2020-02-19 to 2020-03-23 (Covid crash) | 3x, buy and hold | -76.3 | -76.3 |
| S&P 500 | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -23.4 | -63.7 |
| S&P 500 | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -27.3 | -28.1 |
| S&P 500 | 2020-02-19 to 2020-03-23 (Covid crash) | 3x, 200-day filter | -45 | -45.1 |
| S&P 500 | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | -26.2 | -51.8 |
| Nasdaq 100 | 2007-10 to 2009-03 (financial crisis) | 1x, buy and hold | -51.6 | -53.4 |
| Nasdaq 100 | 2020-02-19 to 2020-03-23 (Covid crash) | 1x, buy and hold | -27.9 | -28.6 |
| Nasdaq 100 | 2021-11 to 2023-12 (rate shock) | 1x, buy and hold | 2.9 | -35.1 |
| Nasdaq 100 | 2007-10 to 2009-03 (financial crisis) | 2x, buy and hold | -81.7 | -82.7 |
| Nasdaq 100 | 2020-02-19 to 2020-03-23 (Covid crash) | 2x, buy and hold | -51.5 | -52 |
| Nasdaq 100 | 2021-11 to 2023-12 (rate shock) | 2x, buy and hold | -16.5 | -63.4 |
| Nasdaq 100 | 2007-10 to 2009-03 (financial crisis) | 2x, 200-day filter | -37.9 | -41.5 |
| Nasdaq 100 | 2020-02-19 to 2020-03-23 (Covid crash) | 2x, 200-day filter | -40.4 | -40.5 |
| Nasdaq 100 | 2021-11 to 2023-12 (rate shock) | 2x, 200-day filter | 13.7 | -39.1 |
| Nasdaq 100 | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -94.3 | -94.7 |
| Nasdaq 100 | 2020-02-19 to 2020-03-23 (Covid crash) | 3x, buy and hold | -69.7 | -69.8 |
| Nasdaq 100 | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -39.5 | -81.2 |
| Nasdaq 100 | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -53.1 | -56.8 |
| Nasdaq 100 | 2020-02-19 to 2020-03-23 (Covid crash) | 3x, 200-day filter | -55.4 | -55.5 |
| Nasdaq 100 | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | 11.7 | -54 |

### Real 2x funds only (SSO and QLD since 2006-06)

| fund | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr | longest underwater (yrs) |
|---|---|---|---|---|---|---|---|---|---|---|
| SSO | real 2x fund, buy and hold | 15 | 174799 | -83.8 | 38.4 | 0.52 | -66 | 100 | 0 | 5.8 |
| SSO | real 2x fund, 200-day filter | 11.5 | 93256 | -38.2 | 22.9 | 0.53 | -28 | 77 | 6.5 | 3 |
| QLD | real 2x fund, buy and hold | 23.5 | 751645 | -83.2 | 44.2 | 0.66 | -73 | 100 | 0 | 4.4 |
| QLD | real 2x fund, 200-day filter | 19.7 | 397131 | -45.2 | 30.9 | 0.69 | -32 | 80 | 6 | 2.1 |

## Reading

**Correction.** The first version of this study added dividends in pre-split shares to split-adjusted prices, which overstated the total return of funds that had many splits (SSO, UPRO, TQQQ). It was found when the real SSO fund appeared to beat its own synthetic version even at zero cost. After the fix, the calibrated fund costs are realistic (about 1.5-2.4% a year: the fee plus swap financing) and the 3x results are lower than first reported: S&P 3x buy and hold 14.6% a year (first reported 17.3%), filtered 12.7% (14.6%); Nasdaq 3x 23.5% (23.9%) and 21.8% (22.0%); real UPRO 30.8% (33.6%) and 19.3% filtered (21.6%); real TQQQ 39.0% (39.2%) and 29.1% filtered (29.5%). The conclusions did not change. The price-only comparison in the first answer (no dividends) was not affected.

- **3x:**
  - **Return:** it adds almost no return over 2x for the S&P, because volatility drag grows with the square of leverage: 14.6% a year for 3x against 14.3% for 2x and 10.6% for 1x. For the Nasdaq it is 23.5% against 21.0% and 14.5%.
  - **Risk:** the maximum drawdowns are -96% (3x S&P) and -95% (3x Nasdaq) against -84% and -83% for 2x. Recovering from -96% takes a +2,200% gain, and the 3x S&P fund spent 9 years under its old high.
  - **Sharpe:** it is the same at every leverage (0.50-0.54 for the S&P, 0.62-0.66 for the Nasdaq), so leverage does not add risk-adjusted return.
- **2x holds up better in crashes, but still not well.**
  - **Financial crisis:** the real SSO and QLD lost 87.3% and 82.1%, and the synthetic series matches (-87.8% and -81.6%). The 2007-10 to 2009-03 loss for 2x S&P was -84.5% against -95.7% for 3x.
  - **Covid:** the 2020 crash took 2x S&P down 59% and 2x Nasdaq down 52% (3x: -76% and -70%).
  - **Rate shock:** it cost 2x Nasdaq 63% peak to trough in 2021-23.
  - **Recovery:** a -84% drop needs +546% to recover, and 2x S&P buy and hold took 6 years to get back to a high.
- **Filter on 2x:** it brings the drawdown to -38% (S&P) and -48% (Nasdaq), and the longest time under water from 6.0 and 4.4 years to 3.0 and 2.4. It costs about 4 points a year (S&P 14.3% to 10.3%, Nasdaq 21.0% to 17.0%).
  - **Against plain 1x buy and hold:** with the filter, 2x S&P returns about the same (10.3% against 10.6%) with a smaller drawdown (-38% against -55%), and 2x Nasdaq returns more (17.0% against 14.5%) with a smaller drawdown (-48% against -53%). That is a hindsight comparison over one 22-year sample.
  - **Fast crashes:** in 2020 the filtered 2x S&P still fell 32% and the filtered 2x Nasdaq 40%.
- **Real 2x funds only, 2006-06 to 2026-12:**
  - **SSO:** buy and hold 15.0% a year with a maximum drawdown of -84%; filtered 11.5% with -38%.
  - **QLD:** buy and hold 23.5% with -83%; filtered 19.7% with -45%.
- **Limits.**
  - **Dot-com:** data starts in 2003-09, so 2000-02 is not covered.
  - **Synthetic funds:** before the real funds existed, they are fitted to them. Daily correlations are 0.996-0.999.
  - **Taxes:** ignored. The filter switches about 6-7 times a year.
  - **Corrupt data:** one corrupt day (2007-12-20, a split that the data does not adjust) was dropped for SSO and QLD.
