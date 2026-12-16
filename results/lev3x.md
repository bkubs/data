# 3x leveraged index funds: buy and hold vs a 200-day moving-average filter

Method: docstring of `mdata/lev3x.py`. Total returns (dividends included). 3x funds before the real funds existed are synthetic (3x daily index return, financed at the T-bill rate, with a cost calibrated to the real fund).

### How well the synthetic 3x funds match the real ones

| fund | since | days | annual cost used % | daily correlation | real CAGR % | synthetic CAGR % |
|---|---|---|---|---|---|---|
| UPRO | 2009-06-26 | 4388 | 0.35 | 0.9966 | 33.6 | 33.6 |
| TQQQ | 2010-02-12 | 4229 | 1.8 | 0.9989 | 39.3 | 39.3 |

### Whole period (2003-09 start; the filter strategies start after the 200-day warm-up, about 2004-06)

| index | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| S&P 500 (UPRO-like) | 1x index, buy and hold | 10.6 | 95675 | -55.2 | 18.8 | 0.54 | -37 | 100 | 0 |
| S&P 500 (UPRO-like) | 1x index, 200-day filter | 7 | 45514 | -20 | 11.3 | 0.52 | -15 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 3x, buy and hold | 17.3 | 355759 | -95.4 | 56.4 | 0.54 | -85 | 100 | 0 |
| S&P 500 (UPRO-like) | 3x, 200-day filter | 14.6 | 213433 | -51.5 | 33.8 | 0.53 | -40 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 3x, 200-day filter with 2% band | 17.6 | 382752 | -53 | 33.9 | 0.6 | -42 | 77 | 2 |
| S&P 500 (UPRO-like) | 3x, 200-day filter, one extra day of lag | 15.6 | 259870 | -56.2 | 33.9 | 0.55 | -43 | 78 | 6.9 |
| Nasdaq 100 (TQQQ-like) | 1x index, buy and hold | 14.5 | 209544 | -53.4 | 21.6 | 0.66 | -42 | 100 | 0 |
| Nasdaq 100 (TQQQ-like) | 1x index, 200-day filter | 10.9 | 101264 | -26.7 | 15.2 | 0.65 | -17 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 3x, buy and hold | 23.9 | 1228622 | -94.6 | 65 | 0.63 | -88 | 100 | 0 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter | 22 | 872572 | -63.6 | 45.7 | 0.63 | -45 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter with 2% band | 20 | 598960 | -66.6 | 45.7 | 0.6 | -45 | 79 | 2.2 |
| Nasdaq 100 (TQQQ-like) | 3x, 200-day filter, one extra day of lag | 21.6 | 804948 | -56.8 | 46.4 | 0.62 | -42 | 79 | 6.2 |

### Crisis and rebound windows (return over the window, and the worst drawdown inside it)

| index | window | strategy | return % | max drawdown % |
|---|---|---|---|---|
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -95.4 | -95.4 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 3x, buy and hold | 465.3 | -42.8 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 3x, buy and hold | -0.1 | -76.3 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -20.1 | -63.1 |
| S&P 500 (UPRO-like) | 2024-01 to now | 3x, buy and hold | 148.3 | -48.8 |
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -27.3 | -27.8 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 3x, 200-day filter | 48.9 | -44.8 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 3x, 200-day filter | -7.8 | -49.2 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | -24.5 | -51.5 |
| S&P 500 (UPRO-like) | 2024-01 to now | 3x, 200-day filter | 113 | -28.1 |
| S&P 500 (UPRO-like) | 2007-10 to 2009-03 (financial crisis) | 1x index, buy and hold | -55.2 | -55.2 |
| S&P 500 (UPRO-like) | 2009-03 to 2010-12 (rebound) | 1x index, buy and hold | 92.6 | -15.7 |
| S&P 500 (UPRO-like) | 2020-02 to 2020-12 (Covid) | 1x index, buy and hold | 12.6 | -33.7 |
| S&P 500 (UPRO-like) | 2021-11 to 2023-12 (rate shock) | 1x index, buy and hold | 5 | -24.5 |
| S&P 500 (UPRO-like) | 2024-01 to now | 1x index, buy and hold | 59.1 | -18.8 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 3x, buy and hold | -94.1 | -94.6 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 3x, buy and hold | 652.5 | -43.5 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 3x, buy and hold | 56.5 | -69.8 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 3x, buy and hold | -39.4 | -81.2 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 3x, buy and hold | 117 | -57.8 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 3x, 200-day filter | -52.9 | -56.6 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 3x, 200-day filter | 110.4 | -50.5 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 3x, 200-day filter | 48.6 | -55.5 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 3x, 200-day filter | 11.8 | -54 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 3x, 200-day filter | 88.4 | -44.7 |
| Nasdaq 100 (TQQQ-like) | 2007-10 to 2009-03 (financial crisis) | 1x index, buy and hold | -51.6 | -53.4 |
| Nasdaq 100 (TQQQ-like) | 2009-03 to 2010-12 (rebound) | 1x index, buy and hold | 114.3 | -15.8 |
| Nasdaq 100 (TQQQ-like) | 2020-02 to 2020-12 (Covid) | 1x index, buy and hold | 33.3 | -28.6 |
| Nasdaq 100 (TQQQ-like) | 2021-11 to 2023-12 (rate shock) | 1x index, buy and hold | 2.9 | -35.1 |
| Nasdaq 100 (TQQQ-like) | 2024-01 to now | 1x index, buy and hold | 64.9 | -22.8 |

### Moving-average length (3x, filtered)

| index | average | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| S&P 500 (UPRO-like) | 100-day | 12.8 | 154933 | -53.9 | 32.4 | 0.49 | -45 | 73 | 11.1 |
| S&P 500 (UPRO-like) | 150-day | 11 | 106673 | -59.2 | 33.3 | 0.44 | -47 | 76 | 10.2 |
| S&P 500 (UPRO-like) | 200-day | 14.6 | 213433 | -51.5 | 33.8 | 0.53 | -40 | 78 | 6.9 |
| S&P 500 (UPRO-like) | 250-day | 16 | 270939 | -51.6 | 34.8 | 0.56 | -37 | 80 | 6.1 |
| Nasdaq 100 (TQQQ-like) | 100-day | 13.5 | 180877 | -69 | 42.3 | 0.48 | -42 | 73 | 11.8 |
| Nasdaq 100 (TQQQ-like) | 150-day | 24.8 | 1495156 | -62.6 | 44.7 | 0.69 | -37 | 78 | 7.4 |
| Nasdaq 100 (TQQQ-like) | 200-day | 22 | 872572 | -63.6 | 45.7 | 0.63 | -45 | 79 | 6.2 |
| Nasdaq 100 (TQQQ-like) | 250-day | 20.8 | 668981 | -64.2 | 46.7 | 0.61 | -50 | 81 | 6.6 |

### Real funds only (UPRO since 2009-06, TQQQ since 2010-02)

| fund | strategy | CAGR % | $10k | MaxDD % | vol % | Sharpe | worst year % | in market % | switches / yr |
|---|---|---|---|---|---|---|---|---|---|
| UPRO | real fund, buy and hold | 33.6 | 1560478 | -76.8 | 51.2 | 0.8 | -57 | 100 | 0.1 |
| UPRO | real fund, 200-day filter (signal from the full index history) | 21.6 | 303190 | -52.4 | 35.5 | 0.7 | -40 | 83 | 6 |
| TQQQ | real fund, buy and hold | 39.2 | 2589117 | -81.6 | 61.7 | 0.83 | -79 | 100 | 0.1 |
| TQQQ | real fund, 200-day filter (signal from the full index history) | 29.5 | 775873 | -54.9 | 46.9 | 0.76 | -44 | 84 | 5.8 |

## Reading

- **The filter cuts the deepest drawdown a lot but costs return.**
  - **S&P 500, 3x, 2004-06 to 2026-12:** buy and hold made 17.3% a year with a maximum drawdown of -95%. The 200-day filter made 14.6% with a maximum drawdown of -52%.
  - **Nasdaq 100, 3x:** 23.9% with -95% against 22.0% with -64%.
  - **Sharpe ratios are the same** (0.53 vs 0.54 and 0.63 vs 0.63), so risk-adjusted performance does not improve; the same return is just spread differently.
- **Most of the benefit comes from 2008.** In the 2007-10 to 2009-03 window, 3x S&P buy and hold lost 95% and the filtered version lost 27%; for the Nasdaq the figures are -94% and -53%. The filter missed fast crashes: in 2020 the filtered 3x S&P still fell 49% inside the window, and over 2021-11 to 2023-12 it lost 24.5%, no better than buy and hold (-20.1%). It did help the Nasdaq in the 2022 rate shock (+11.8% vs -39.4%).
- **In real bull markets the filter gives up a lot.** On the real funds (UPRO since 2009, TQQQ since 2010), the filter returned 21.6% a year vs 33.6% for UPRO and 29.5% vs 39.2% for TQQQ, because it sold dips that recovered. The drawdowns improved from -77% to -52% (UPRO) and from -82% to -55% (TQQQ).
- **Switching is frequent.** About 6-7 switches a year (3 round trips) on a 200-day average, so about 20% of the time is spent in cash. Taxes were ignored; in a taxable account each round trip realizes a short-term gain.
- **No variant is reliably better.**
  - 100-day averages are worst (12.8% and 13.5%).
  - The 250-day average is best for the S&P (16.0%) and the 150-day for the Nasdaq (24.8%).
  - A 2% band halves the switches. It improves the S&P (17.6%) and lowers the Nasdaq (20.0%).
  - One extra day of lag changes the result by about a point in each direction.
- **Not covered:** 2000-02 (data starts in 2003-09), and the 3x funds before 2009-06 are synthetic. The synthetic funds match the real ones with daily correlations of 0.997-0.999, but the annual cost had to be calibrated (0.35% for UPRO, 1.8% for TQQQ) and adds some uncertainty.
