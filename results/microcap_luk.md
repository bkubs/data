# Mechanical Martin Luk-style momentum swing trading, 2017-2026

## Verdict

**A rules-based copy of his method loses money, even though it reproduces his reported win/loss profile almost exactly.**

| | Win rate | Average win | Average loss |
|---|---|---|---|
| Luk, 2024 (reported) | 23% | +15% | -3% |
| This replica, 2017-26 (12,762 trades) | 23.5% | +7.3% | -2.35% |

**The missing half of the average win is the whole difference.**
- **Per trade:** with a 2% median stop, the replica earns about +0.05R before costs. A 0.1% slippage per side, the cost of trading liquid momentum names, takes that to -0.05R (t = -3.9).
- **The edge is concentrated:** without the best 5% of trades, the average trade is -1.3%.
- **Account:** a $13k cash account risking 0.5% a trade loses 16% a year from 2017 to 2026 (86% drawdown). Every variant loses:
  - Margin, 1% risk, and a QQQ trend filter all lose more or about the same.
  - A 21-day-EMA trail loses least, at -9% a year.
- **Benchmarks:** SPY made 12.6% a year and QQQ 18.7% over the same period, price only.

**When it works.** The years that pay are strong momentum markets.
- **2020:** +0.39R a trade; the cash account made +137%.
- **2025, Luk's record year:** +0.15R a trade and an average win of +10.9%, the best since 2020.
- **Other years:** small losses per trade.

So his record year was also a year in which this style had a tailwind.

**Why the tight stops hurt.** Trades with stops under 1.5% are the worst group (-0.20R a trade). Noise and costs are a large share of such a small risk. Trades whose stop happened to be 3% or more away were the only group positive in all three periods. Even that subset, picked with hindsight, compounds at only +4.6% a year (53% drawdown) for 2017-26.

**Luck.** Identical rules give very different results depending on which of the day's signals a trader takes:
- **2025:** with 0.5% risk and 2x margin, the median trader lost 32%, the best made +29%, and the worst lost 65%.
- **2017-26:** every one of the 300 simulated traders was wiped out, ending below $1,000.

With hundreds of contest entrants trading similar styles, the winner is partly the one who happened to hold IREN, NEGG or DFDV in the right weeks.

**What a mechanical copy cannot capture:**
- **Stock selection:** which leaders and themes to focus on.
- **Trade management:** holding the best winners for weeks while cutting the rest, adding to winners, trading larger on his best setups.
- **Intraday reads:** the hourly chart and anchored-VWAP levels he uses.

Doubling the average winner from +7% to +15% at the same win rate is exactly what turns this from -16% a year into a strong positive return. That skill, or luck, is what the public description of the method does not contain.

**Practical points for a $13k account:**
- **Day trades:** stops and same-day cuts are day trades. Under $25k on margin, the pattern-day-trader rule allows only 3 in 5 days, and this method needs about 1.5 a day.
- **Margin:** 280% exposure needs portfolio margin (about $110k+ at most brokers). Reg T allows 200% overnight.

Rules: docstring of `mdata/microcap/luk.py` (fixed before results were seen). Daily data: all U.S. common stocks including delisted ones; entries and the entry day on one-minute bars.

Setup days and what happened on the entry day (base rules): BO entered 348; BO no trigger 608; BO stop too wide 147; PB entered 12,414; PB no trigger 9,570; PB stop too wide 3,318.

## Per trade (net of slippage, before commission)

For comparison, the reported 2024 numbers for Luk himself: 23% winners, average win +15%, average loss -3%.

| rules | setup | period | trades | win % | avg win % | avg loss % | stop % (median) | net % / trade | R / trade | t (days) | >= +20 % | hold days (median) | cut day 1 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | PB | 2017-2020 | 3861 | 25 | 6.2 | -1.95 | 1.72 | 0.08 | -0 | -0.91 | 1.7 | 1 | 60 |
| base | PB | 2021-2023 | 4003 | 23.4 | 6.7 | -2.4 | 2.1 | -0.26 | -0.138 | -4.97 | 1.5 | 1 | 62.4 |
| base | PB | 2024-2026 | 4550 | 22.3 | 8.8 | -2.63 | 2.26 | -0.09 | -0.026 | -3.07 | 2.4 | 1 | 61.7 |
| base | PB | 2017-2026 | 12414 | 23.5 | 7.3 | -2.35 | 2.02 | -0.09 | -0.054 | -4.09 | 1.9 | 1 | 61.4 |
| base | BO | 2017-2020 | 128 | 28.9 | 7.6 | -2.2 | 1.77 | 0.62 | 0.35 | 0.64 | 3.1 | 1 | 55.5 |
| base | BO | 2021-2023 | 87 | 20.7 | 5.5 | -2.3 | 2.29 | -0.68 | -0.329 | -1.65 | 2.3 | 2 | 46 |
| base | BO | 2024-2026 | 133 | 21.1 | 8.5 | -2.32 | 2.12 | -0.03 | -0.148 | -1.12 | 2.3 | 1 | 57.1 |
| base | BO | 2017-2026 | 348 | 23.9 | 7.5 | -2.27 | 2.04 | 0.05 | -0.01 | -0.48 | 2.6 | 1 | 53.7 |
| base | all | 2017-2020 | 3989 | 25.2 | 6.2 | -1.96 | 1.72 | 0.09 | 0.011 | -0.72 | 1.7 | 1 | 59.9 |
| base | all | 2021-2023 | 4090 | 23.4 | 6.7 | -2.4 | 2.1 | -0.27 | -0.142 | -4.93 | 1.6 | 1 | 62.1 |
| base | all | 2024-2026 | 4683 | 22.3 | 8.8 | -2.62 | 2.26 | -0.09 | -0.03 | -3.15 | 2.3 | 1 | 61.6 |
| base | all | 2017-2026 | 12762 | 23.5 | 7.3 | -2.35 | 2.02 | -0.09 | -0.053 | -3.92 | 1.9 | 1 | 61.2 |
| stop up to 1.0 x ADR | all | 2017-2026 | 15963 | 23 | 7.9 | -2.48 | 2.35 | -0.1 | -0.046 | -4.08 | 2.1 | 1 | 59 |
| trail 21 EMA | all | 2017-2026 | 12762 | 23.2 | 7.9 | -2.45 | 2.02 | -0.06 | -0.035 | -2.87 | 2.2 | 1 | 61.2 |
| no same-day cut | all | 2017-2026 | 12762 | 25.7 | 7.5 | -2.7 | 2.02 | -0.08 | -0.052 | -3.79 | 2.1 | 2 | 48.2 |
| partial at +2R | all | 2017-2026 | 12762 | 30.2 | 5 | -2.35 | 2.02 | -0.12 | -0.059 | -4.26 | 1.6 | 1 | 62.4 |
| slippage 0.25% | all | 2017-2026 | 12762 | 23.1 | 7.1 | -2.63 | 2.02 | -0.39 | -0.225 | -8.71 | 1.9 | 1 | 61.2 |

By year (base, all setups):

| year | trades | win % | avg win % | avg loss % | stop % (median) | net % / trade | R / trade | t (days) | >= +20 % | hold days (median) | cut day 1 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2017 | 769 | 22.9 | 3.4 | -1.62 | 1.49 | -0.47 | -0.246 | -3.29 | 0.7 | 1 | 61.1 |
| 2018 | 991 | 24.1 | 5.1 | -1.81 | 1.6 | -0.14 | -0.079 | -1.19 | 1.5 | 1 | 60.9 |
| 2019 | 905 | 24 | 4 | -1.74 | 1.48 | -0.35 | -0.223 | -1.82 | 0.8 | 1 | 60.2 |
| 2020 | 1324 | 28.1 | 9.5 | -2.45 | 2.3 | 0.9 | 0.387 | 2.15 | 3.2 | 1 | 58.2 |
| 2021 | 1526 | 24.6 | 8.3 | -2.69 | 2.45 | 0 | -0.029 | -0.98 | 2.4 | 1 | 62.9 |
| 2022 | 1443 | 21.8 | 5.7 | -2.25 | 2.01 | -0.52 | -0.241 | -4.92 | 1 | 1 | 61.6 |
| 2023 | 1121 | 23.7 | 5.8 | -2.21 | 1.86 | -0.31 | -0.169 | -3.65 | 1.2 | 1 | 61.5 |
| 2024 | 1393 | 20.7 | 8.4 | -2.52 | 2.16 | -0.26 | -0.121 | -1.8 | 1.7 | 1 | 65.5 |
| 2025 | 1535 | 22.7 | 10.9 | -2.74 | 2.35 | 0.34 | 0.154 | -0.71 | 3.6 | 1 | 60.6 |
| 2026 | 1755 | 23.2 | 7.2 | -2.61 | 2.27 | -0.32 | -0.118 | -3.57 | 1.7 | 1 | 59.4 |

Largest winners (base): OSTK 2020-06-19 +257%, AMC 2021-05-24 +165%, IREN 2025-08-22 +144%, VKTX 2024-02-06 +143%, NEGG 2025-07-22 +142%, AMC 2021-05-25 +139%, DFDV 2025-05-09 +130%, NEGG 2025-07-23 +120%, SPCE 2020-01-09 +99%, RIOT 2020-12-15 +97%

Mean net % per trade without the best 5% of trades (638): -1.32% (all trades: -0.09%).


## $13k account (commission, margin interest, T-bill interest on cash)

| account | trades taken | end $ | CAGR % | MaxDD % | Sharpe |
|---|---|---|---|---|---|
| base: 0.5% risk, cash account | 3731 | 2360 | -15.8 | -86.1 | -0.38 |
| 0.5% risk, 2x margin | 2293 | 988 | -22.9 | -92.4 | -0.81 |
| 1% risk, cash | 2725 | 1287 | -20.8 | -92 | -0.38 |
| 1% risk, 2x margin | 2657 | 986 | -22.9 | -92.6 | -0.35 |
| 0.5% risk, cash, QQQ > 21 EMA filter | 2768 | 2238 | -16.3 | -84.8 | -0.47 |
| 0.5% risk, 2x margin, QQQ filter | 2841 | 996 | -22.8 | -92.4 | -0.65 |
| 0.5% risk, cash, rules: slippage 0.25% | 1965 | 994 | -22.8 | -92.4 | -1.01 |
| 0.5% risk, cash, rules: trail 21 EMA | 3261 | 5139 | -8.9 | -71.7 | -0.07 |
| 0.5% risk, cash, rules: stop up to 1.0 x ADR | 3660 | 1684 | -18.6 | -90.2 | -0.51 |
| SPY buy and hold (price only) | 0 | 42022 | 12.6 | -34.1 | 0.74 |
| QQQ buy and hold (price only) | 0 | 71167 | 18.7 | -35.6 | 0.86 |

Calendar-year returns %:

| account | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| base: 0.5% risk, cash account | -22.1 | -32.5 | -17.1 | 136.9 | -41.2 | -40.6 | -15.6 | 9.8 | -17.5 | -34.2 |
| 0.5% risk, 2x margin | -47.9 | -49.6 | -46.7 | 6.9 | -19.1 | -35.1 | -2.5 | 0.5 | 0.1 | -1.2 |
| 1% risk, 2x margin | -46 | -61.6 | -32.8 | 335.1 | -65.6 | -63.3 | 0.3 | -1.8 | 1.5 | -0.9 |
| 0.5% risk, 2x margin, QQQ filter | -53.7 | -36.8 | -37.1 | 187.2 | -44.3 | -40.1 | -46.4 | -18.6 | -0.3 | -0.1 |
| SPY | 18.5 | -6.3 | 28.8 | 16.2 | 27 | -19.5 | 24.3 | 23.3 | 16.4 | 6.8 |
| QQQ | 30.3 | -1 | 37.8 | 47.6 | 26.8 | -33.1 | 53.8 | 24.8 | 20.2 | 6.5 |

## Exploratory splits (data-mined; base trades, R per trade)

'R before costs' adds back the 0.2% round-trip slippage. A real edge should be positive in all three periods.

| split | bucket | trades | win % | R before costs | R net 0.1% | 2017-20 | 2021-23 | 2024-26 |
|---|---|---|---|---|---|---|---|---|
| momentum rank (best of 1/3/6-month) | top 1% | 4942 | 23.5 | 0.024 | -0.072 | -0.064 | -0.026 | -0.127 |
| momentum rank (best of 1/3/6-month) | top 1-3% | 7820 | 23.5 | 0.085 | -0.041 | 0.063 | -0.221 | 0.023 |
| ADR | 4-6% | 5274 | 22.9 | 0.029 | -0.127 | -0.083 | -0.265 | -0.045 |
| ADR | 6-9% | 3851 | 24 | 0.077 | -0.03 | 0.11 | -0.188 | -0.008 |
| ADR | >= 9% | 3637 | 23.9 | 0.092 | 0.029 | 0.123 | 0.046 | -0.036 |
| QQQ vs its 21-day EMA (day before) | above | 8602 | 23.1 | 0.044 | -0.07 | 0.024 | -0.191 | -0.061 |
| QQQ vs its 21-day EMA (day before) | below | 4160 | 24.4 | 0.098 | -0.018 | -0.03 | -0.058 | 0.026 |
| entry time | 9:35-9:40 | 6582 | 23.8 | 0.062 | -0.07 | -0.027 | -0.179 | -0.011 |
| entry time | 9:41-10:30 | 4765 | 23.6 | 0.05 | -0.053 | 0.076 | -0.146 | -0.079 |
| entry time | after 10:30 | 1415 | 22.3 | 0.098 | 0.024 | -0.029 | 0.046 | 0.049 |
| stop distance | 1.5-3% | 6132 | 23.1 | 0.074 | -0.024 | 0.065 | -0.118 | -0.014 |
| stop distance | < 1.5% | 3567 | 24.8 | -0.001 | -0.204 | -0.118 | -0.361 | -0.178 |
| stop distance | >= 3% | 3063 | 23 | 0.11 | 0.064 | 0.188 | 0.021 | 0.046 |
| price | $10-50 | 6339 | 24.1 | 0.153 | 0.041 | 0.102 | -0.005 | 0.025 |
| price | $3-10 | 2265 | 21.5 | -0.104 | -0.177 | -0.086 | -0.178 | -0.229 |
| price | >= $50 | 4158 | 23.9 | 0.012 | -0.129 | -0.091 | -0.35 | 0.014 |

$13k cash account, 0.5% risk, on those subsets (selected with hindsight, so an upper bound):

| subset | period | trades taken | end $ | CAGR % | MaxDD % | Sharpe |
|---|---|---|---|---|---|---|
| all trades (base) | 2017-2026 | 3731 | 2360 | -15.8 | -86.1 | -0.38 |
| all trades (base) | 2024-2026 | 1390 | 7335 | -17.8 | -56 | -0.33 |
| stop >= 3% | 2017-2026 | 2364 | 20378 | 4.6 | -53 | 0.3 |
| stop >= 3% | 2024-2026 | 1074 | 18764 | 13.4 | -38.8 | 0.52 |
| ADR >= 9% | 2017-2026 | 2484 | 12231 | -0.6 | -56.2 | 0.14 |
| ADR >= 9% | 2024-2026 | 1072 | 9868 | -9 | -46.2 | -0.06 |
| entry after 10:30 | 2017-2026 | 1303 | 16815 | 2.6 | -26.3 | 0.25 |
| entry after 10:30 | 2024-2026 | 481 | 16320 | 8.1 | -23.8 | 0.51 |

## Luck: the same rules, different signals taken

300 simulated traders per row. Each follows the base rules exactly, but takes the day's signals in a random order instead of time order, so when the account is full they end up holding different stocks.

| traders running identical rules | runs | median %/yr | 10th pct | 90th pct | best | worst | share positive % |
|---|---|---|---|---|---|---|---|
| 2025 only, 0.5% risk, 2x margin | 300 | -32.3 | -48.3 | -11.6 | 29 | -65.2 | 2.7 |
| 2025 only, 1% risk, 2x margin | 300 | -37.2 | -63.3 | -4.1 | 44.9 | -82.2 | 7.7 |
| 2024 only, 0.5% risk, 2x margin | 300 | -44.9 | -59.3 | -27.9 | 1.3 | -71.1 | 0.3 |
| 2017-2026, 0.5% risk, 2x margin | 300 | -22.8 | -22.9 | -22.8 | -22.6 | -22.9 | 0 |
