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

## Exits: can the average winner be doubled?

Same entries as the base rules (12,762); only the exits change. Exploratory: the best row is chosen after seeing the data. Net of 0.1% slippage per side; account = $13k cash, 0.5% risk, with commission.

### How far the entries ran before their original stop (within 60 sessions)

| period | entries | reach 1R % | reach 2R % | reach 3R % | reach 5R % | reach 10R % | reach +15% % | reach +30% % | median best gain % |
|---|---|---|---|---|---|---|---|---|---|
| 2017-2020 | 3989 | 52.1 | 35.3 | 27.7 | 19.4 | 11 | 13.4 | 7.1 | 1.9 |
| 2021-2023 | 4090 | 50.3 | 34.7 | 25.8 | 16.7 | 9 | 14.4 | 7.3 | 2.3 |
| 2024-2026 | 4683 | 49.2 | 32.4 | 24.9 | 16.5 | 9.1 | 14.2 | 8.3 | 2.2 |
| 2017-2026 | 12762 | 50.4 | 34 | 26 | 17.5 | 9.7 | 14 | 7.6 | 2.1 |

### Exit grid (sorted by R per trade; period columns are R per trade)

| partials | trail | same-day cut | win % | avg win % | avg loss % | R / trade | 2017-2020 | 2021-2023 | 2024-2026 | account CAGR % | account MaxDD % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 50 EMA | yes | 6 | 39 | -2.54 | -0.004 | 0.399 | -0.517 | 0.1 | 2.3 | -66.2 |
| none | 50 EMA | no | 6.7 | 39.4 | -2.88 | -0.016 | 0.479 | -0.563 | 0.04 | 3.7 | -61.7 |
| none | 21 EMA | yes | 9.2 | 24.3 | -2.49 | -0.022 | 0.2 | -0.329 | 0.057 | -10.6 | -81.1 |
| 1/3 @3R | 50 EMA | yes | 23.1 | 7.9 | -2.45 | -0.023 | 0.196 | -0.324 | 0.053 | -8.9 | -74 |
| 1/3 @3R | 21 EMA | yes | 23.2 | 7.9 | -2.45 | -0.035 | 0.089 | -0.233 | 0.032 | -8.9 | -71.7 |
| 1/2 @3R | 50 EMA | yes | 23.4 | 7.6 | -2.44 | -0.039 | 0.137 | -0.264 | 0.008 | -10.3 | -78.8 |
| 1/3 @3R | 21 EMA | no | 25.4 | 8.1 | -2.84 | -0.041 | 0.117 | -0.238 | -0.003 | -7.6 | -73.1 |
| 1/3 @2R | 50 EMA | yes | 30 | 5.3 | -2.43 | -0.042 | 0.142 | -0.289 | 0.017 | -15.1 | -87.8 |
| none | 9 EMA | yes | 14 | 13.8 | -2.32 | -0.046 | 0.033 | -0.191 | 0.013 | -18.5 | -91.2 |
| 1/3 @2R | 21 EMA | yes | 30.1 | 5.3 | -2.43 | -0.046 | 0.053 | -0.211 | 0.014 | -16 | -88.4 |
| 1/2 @3R | 21 EMA | yes | 23.5 | 7.6 | -2.43 | -0.048 | 0.056 | -0.195 | -0.007 | -12.9 | -82.2 |
| 1/3 @3R | 9 EMA | yes | 23.5 | 7.3 | -2.35 | -0.053 | 0.011 | -0.142 | -0.03 | -15.8 | -86.1 |
| 1/4 @3R, 6R, 10R | 50 EMA | yes | 23.2 | 7.6 | -2.42 | -0.055 | 0.079 | -0.196 | -0.048 | -14.9 | -82.2 |
| 1/2 @2R | 50 EMA | yes | 30.5 | 5.1 | -2.42 | -0.057 | 0.085 | -0.236 | -0.021 | -15.1 | -86.5 |
| 1/3 @2R | 9 EMA | yes | 30.2 | 5 | -2.35 | -0.059 | -0.012 | -0.14 | -0.028 | -17.8 | -90.7 |
| 1/2 @2R | 21 EMA | yes | 30.6 | 5.1 | -2.41 | -0.06 | 0.019 | -0.178 | -0.024 | -17.7 | -87.6 |
| 1/2 @3R | 9 EMA | yes | 23.8 | 7.1 | -2.35 | -0.06 | -0.002 | -0.126 | -0.052 | -18.9 | -89.1 |
| 1/4 @3R, 6R, 10R | 21 EMA | yes | 23.2 | 7.5 | -2.42 | -0.063 | 0.032 | -0.162 | -0.057 | -17.2 | -84.8 |
| 1/4 @3R, 6R, 10R | 9 EMA | yes | 23.5 | 7.2 | -2.34 | -0.064 | 0.002 | -0.112 | -0.079 | -20.3 | -89.6 |
| 1/3 @2R + 1/3 @4R | 50 EMA | yes | 30.5 | 5 | -2.4 | -0.067 | 0.045 | -0.19 | -0.055 | -16.7 | -86.1 |
| 1/2 @2R | 9 EMA | yes | 30.6 | 4.9 | -2.35 | -0.069 | -0.03 | -0.124 | -0.055 | -21.5 | -91.1 |
| 1/3 @2R + 1/3 @4R | 21 EMA | yes | 30.5 | 5 | -2.4 | -0.069 | 0 | -0.151 | -0.057 | -17.8 | -86.8 |
| 1/3 @2R + 1/3 @4R | 9 EMA | yes | 30.5 | 4.9 | -2.35 | -0.075 | -0.033 | -0.114 | -0.076 | -21.6 | -91.2 |

**Reading (exits).** Better exits do not close the gap. Across the 23 exit schemes, R per trade ranges from -0.075 to -0.004, and none is positive in all three periods.
- **Partial profits at +2R or +3R work against the goal.** Each partial plus the move to break-even turns many trades into small wins. That lifts the win rate to 23-30% but holds the average win at 5-8%.
- **Letting winners run** (no partials, trail on the 50-day EMA) does produce big winners, averaging +39%. But only 6% of trades win, and the result is about break-even: +0.40R in 2017-20, -0.52R in 2021-23, +0.10R in 2024-26. The account makes +2.3% a year with a 66% drawdown.
- **The price paths fix the trade-off.**
  - About half the entries never get 1R ahead before the original stop, and only 14% ever reach +15%.
  - Selling every trade at its exact high (impossible) would give the best 23% of trades an average of +39%.
  - Real exits sit far below that ceiling. A rule either keeps the 23% win rate with small wins, or catches the big winners with a much lower win rate. None here gets both.

Luk's reported combination (23% winners averaging +15%) therefore needs entries with more runners than these mechanical setups find. The likely source is his choice of names and themes. Exit rules alone cannot supply it.

## Stock selection: concentration, CVNA and hot themes

### Concentration (replica, base rules, R summed over all signals)

Luk 2025 as reported: about 10 trades = +220R of about +300R net, from about ten themes.

| year | trades | net R (sum) | top 10 trades R | rest R | top 10 |
|---|---|---|---|---|---|
| 2017 | 769 | -189.4 | 146.9 | -336.2 | ANAB +40R, TREE +24R, CC +14R, UCTT +13R, WTW +11R, UCTT +10R, GBT +10R, TSRO +9R, CAR +9R, PCRX +8R |
| 2018 | 991 | -78 | 244.4 | -322.4 | FMI +52R, WLL +33R, AMD +26R, AMD +23R, MULE +21R, ENDP +21R, CHGG +18R, RGNX +17R, AMD +17R, RUN +15R |
| 2019 | 905 | -201.9 | 140.9 | -342.8 | ARWR +22R, CRSP +21R, ARWR +18R, ENPH +16R, STMP +13R, TGTX +11R, IOVA +11R, TWLO +10R, MDR +10R, TEAM +9R |
| 2020 | 1324 | 512.2 | 355.9 | 156.3 | OSTK +85R, SPCE +45R, LVGO +41R, PACB +36R, RIOT +29R, LVGO +27R, LVGO +25R, LVGO +25R, FSLY +23R, QDEL +20R |
| 2021 | 1526 | -44.6 | 277.4 | -322 | AMC +89R, AMC +33R, SAVA +28R, MRNA +26R, DNMR +21R, OEG +20R, DVAX +19R, MARA +15R, AFRM +14R, MOSY +13R |
| 2022 | 1443 | -347.7 | 131.1 | -478.8 | PTEN +21R, X +18R, TRQ +17R, TELL +14R, ATGE +13R, WTI +11R, ARCH +10R, COWN +9R, HP +9R, RYTM +9R |
| 2023 | 1121 | -189.6 | 165.5 | -355.1 | CVNA +27R, MORF +22R, XP +20R, RYTM +17R, IMGN +14R, USM +14R, RIG +14R, STNE +13R, TGTX +13R, M +12R |
| 2024 | 1393 | -168.6 | 300.3 | -468.9 | ASTS +56R, VKTX +46R, ASTS +41R, RKLB +33R, CVNA +27R, MSTR +23R, IONQ +22R, APP +20R, SOFI +16R, ARQT +15R |
| 2025 | 1535 | 236.6 | 318 | -81.4 | VICR +79R, IREN +47R, HOOD +30R, CDE +29R, PGY +28R, CAR +23R, AEVA +22R, BE +21R, QS +20R, REZI +19R |
| 2026 | 1755 | -207.2 | 245.8 | -453 | VSH +38R, PENG +30R, AAOI +28R, AAOI +23R, WOLF +23R, SNDK +23R, NKTR +22R, DELL +21R, AXGN +21R, BB +18R |

### CVNA in the replica (Luk reported a +80% CVNA trade in 2024)

| y | trades | win % | net R (sum) | best trade % |
|---|---|---|---|---|
| 2018 | 9 | 11 | -7.2 | 2.1 |
| 2019 | 20 | 35 | 4.9 | 10 |
| 2020 | 1 | 100 | 0.9 | 1.9 |
| 2023 | 17 | 41 | 23.8 | 42.2 |
| 2024 | 15 | 33 | 27.6 | 34 |
| 2025 | 3 | 0 | -2.5 | -0.5 |

### Hot-theme filter (SIC coverage of leaders: 52%)

| industry group (3-digit SIC) on t-1 | trades | win % | avg win % | R / trade | 2017-2020 | 2021-2023 | 2024-2026 |
|---|---|---|---|---|---|---|---|
| no SIC code | 6362 | 23.9 | 5.9 | -0.07 | 0.014 | -0.236 | -0.007 |
| 1-2 leaders in industry | 3318 | 23.8 | 8.6 | 0.036 | 0.153 | 0.007 | -0.039 |
| >= 3 leaders (hot theme) | 3082 | 22.6 | 8.6 | -0.115 | -0.162 | -0.122 | -0.069 |
| >= 5 leaders | 2328 | 22.9 | 8 | -0.125 | -0.14 | -0.079 | -0.153 |

Most frequent hot industry groups: SIC 283 (1912 trades: AKRX, LCI, VXRT, BMRA, ARQL, ABEO); SIC 737 (320 trades: RCAT, AIFF, AVID, INOD, DDD, EGHT); SIC 131 (257 trades: SWN, ESTE, CRK, TELL, MXC, PVAC); SIC 367 (179 trades: AMD, MVIS, KOPN, LSCC, MOSY, WOLF); SIC 619 (102 trades: SLNH, CLSK, WULF, BTCS, CYPH, CD); SIC 384 (76 trades: AXGN, ZYXI, AHPI, TRXC, MBOT, APT); SIC 369 (63 trades: SUNW, BLNK, PPSI, POLA, MVST, EOSE); SIC 138 (51 trades: OII, ESV, VAL, ENSV, RES, SPN)


**Reading (stock selection).**
- **The mechanical screen finds the same kind of big winners.**
  - In 2024 its top trades were ASTS, VKTX, RKLB, CVNA, MSTR, IONQ and APP; in 2025, VICR, IREN, HOOD and CDE.
  - Its top 10 trades each year add +130R to +356R, about what Luk reportedly made from his top 10 in 2025 (+220R).
- **CVNA** was traded profitably in 2023 (+24R) and 2024 (+28R). The best single trade was +42% (2023) and +34% (2024), against Luk's reported +80% CVNA trade in 2024. The difference is in holding the move, not in finding the stock.
- **The gap is in all the other trades.** Outside its top 10, the replica loses 320 to 480R a year (except 2020 and 2025). Luk's remaining trades reportedly added about +80R in 2025.
- **2025 across all signals:** the replica summed to +237R, close to his reported +300R. A single account cannot take every signal, though, and which ones it takes decided the year (see the luck table above).
- **SIC-based hot-theme filter:** it did not help (-0.115R a trade). It is dominated by drug makers (SIC 283, -0.19R over 1,919 trades), where many stocks are always momentum leaders for event-driven reasons. Excluding them (exploratory) gives +0.31R in 2024-26 but -0.20R and -0.18R in the earlier periods. That hints that themes mattered in exactly his years, but it is chosen after the fact and SIC codes are a poor measure of themes.

## Stop placement: which initial stop is best?

Same 15k+ entries for every rule (no stop-width filter); only the initial stop changes. Account = $13k cash, 0.5% risk per trade (wider stop = smaller position), 50% cap per position, commission, 0.1% slippage.

| exit | stop | trades | stop % (median) | win % | avg win % | avg loss % | R 2017-21 | R 2022-26 | CAGR 2017-21 % | MaxDD 2017-21 % | CAGR 2022-26 % | MaxDD 2022-26 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A base | LOD | 16227 | 2.39 | 23 | 8 | -2.49 | 0.012 | -0.085 | -8.3 | -53.7 | -26.7 | -80.2 |
| A base | 1% | 16227 | 1 | 24.9 | 3.3 | -1.23 | -0.056 | -0.119 | -27.6 | -81.5 | -28.1 | -84.4 |
| A base | 2% | 16227 | 2 | 23.5 | 6.3 | -2.02 | 0.023 | -0.072 | -11 | -61.8 | -24.2 | -76.1 |
| A base | 3% | 16227 | 3 | 22.4 | 8.7 | -2.53 | 0.042 | -0.039 | -18.9 | -67.6 | -23.3 | -75.8 |
| A base | 5% | 16227 | 5 | 21.7 | 11 | -3.02 | 0.04 | -0.021 | 0.4 | -50 | -17.5 | -63.6 |
| A base | 8% | 16227 | 8 | 21.1 | 12.1 | -3.27 | 0.019 | -0.017 | -9.4 | -43.1 | -9.8 | -42 |
| A base | 10% | 16227 | 10 | 21 | 12.5 | -3.33 | 0.017 | -0.015 | -5.2 | -33.4 | -5.4 | -26.6 |
| A base | 0.25 ADR | 16227 | 1.61 | 23.2 | 6.5 | -2.14 | 0.001 | -0.112 | -4.6 | -60.6 | -36.2 | -89.3 |
| A base | 0.5 ADR | 16214 | 3.22 | 21.5 | 10.7 | -3.01 | 0.037 | -0.046 | -1.7 | -52.4 | -17.6 | -65.8 |
| A base | 0.75 ADR | 16214 | 4.83 | 20.8 | 12 | -3.29 | 0.025 | -0.03 | 2 | -52.5 | -18 | -67.2 |
| A base | 1.0 ADR | 16214 | 6.43 | 20.6 | 12.5 | -3.38 | 0.018 | -0.019 | -1.4 | -48.2 | -11.4 | -52.9 |
| A base | 1.5 ADR | 16205 | 9.65 | 20.8 | 12.7 | -3.4 | 0.013 | -0.008 | -6.2 | -37.7 | -5.7 | -43.4 |
| A base | 2.0 ADR | 16173 | 12.85 | 20.8 | 12.7 | -3.39 | 0.012 | -0.006 | -5.8 | -32 | -2.5 | -27 |
| A base | 3.0 ADR | 16007 | 19.19 | 20.9 | 12.7 | -3.34 | 0.009 | -0.003 | -1 | -9.2 | 1.1 | -6.1 |
| A base | prior-day low | 16227 | 4.49 | 22.1 | 10.8 | -3.06 | 0.034 | -0.043 | 7.5 | -46.6 | -15.7 | -63.6 |
| A base | under 21 EMA | 16227 | 8.57 | 21 | 12.4 | -3.34 | 0.014 | -0.021 | -5.9 | -54 | -11.6 | -55.4 |
| B let it work | LOD | 16227 | 2.39 | 12.5 | 22.8 | -3.26 | 0.097 | -0.11 | -9.3 | -62.3 | -23.2 | -74.5 |
| B let it work | 1% | 16227 | 1 | 5.5 | 21.8 | -1.32 | -0.024 | -0.055 | 5 | -76.2 | -37.2 | -92 |
| B let it work | 2% | 16227 | 2 | 10.4 | 20.2 | -2.37 | 0.124 | -0.104 | -3.1 | -70.2 | -30.4 | -84 |
| B let it work | 3% | 16227 | 3 | 14.7 | 20 | -3.38 | 0.155 | -0.074 | -13.5 | -70.1 | -19.4 | -71.8 |
| B let it work | 5% | 16227 | 5 | 21.3 | 19.5 | -5.11 | 0.13 | -0.051 | 1.9 | -54.9 | -18.5 | -67.1 |
| B let it work | 8% | 16227 | 8 | 26.3 | 19.3 | -6.84 | 0.079 | -0.047 | -9.7 | -58.4 | -9.9 | -46.5 |
| B let it work | 10% | 16227 | 10 | 28 | 19.4 | -7.46 | 0.072 | -0.04 | -5.9 | -48.8 | -5.6 | -32.5 |
| B let it work | 0.25 ADR | 16227 | 1.61 | 9.1 | 24.7 | -2.47 | 0.146 | -0.083 | -12.2 | -75.6 | -29.5 | -83.3 |
| B let it work | 0.5 ADR | 16214 | 3.22 | 16.4 | 22.2 | -4.54 | 0.119 | -0.093 | 7.4 | -60.6 | -21.2 | -74.4 |
| B let it work | 0.75 ADR | 16214 | 4.83 | 21.7 | 21.5 | -6.19 | 0.085 | -0.056 | -1.4 | -56.3 | -13.3 | -62.3 |
| B let it work | 1.0 ADR | 16214 | 6.43 | 25.2 | 21 | -7.34 | 0.07 | -0.05 | 1.2 | -52.1 | -7.6 | -53.6 |
| B let it work | 1.5 ADR | 16205 | 9.65 | 28.6 | 20.5 | -8.41 | 0.061 | -0.035 | 1 | -42.9 | 0.9 | -34.8 |
| B let it work | 2.0 ADR | 16173 | 12.85 | 29.7 | 20.5 | -8.59 | 0.063 | -0.022 | -5 | -38.9 | 1.2 | -36 |
| B let it work | 3.0 ADR | 16007 | 19.19 | 30.1 | 20.4 | -8.37 | 0.046 | -0.011 | -1.6 | -11.5 | 1.4 | -13.4 |
| B let it work | prior-day low | 16227 | 4.49 | 19.5 | 21.3 | -5.18 | 0.098 | -0.051 | 3.7 | -52.2 | -11.4 | -60.6 |
| B let it work | under 21 EMA | 16227 | 8.57 | 27.3 | 20.7 | -7.91 | 0.085 | -0.058 | -10 | -59.3 | 3.3 | -35.5 |

**A base:** best on 2017-21 = prior-day low (+7.5%/yr); in 2022-26 it made -15.7%/yr (rank 8 of 16 stop rules in that period).
**B let it work:** best on 2017-21 = 0.5 ADR (+7.4%/yr); in 2022-26 it made -21.2%/yr (rank 12 of 16 stop rules in that period).

### How far trades went against the entry before their exit (no stop, 21-EMA trail)

A stop at a given distance would have cut off the share of trades shown, including future winners.

| outcome (no stop, 21-EMA trail) | trades | dipped below -1% first | dipped below -2% first | dipped below -3% first | dipped below -5% first | dipped below -8% first | below 1 ADR % | below LOD % | median dip % |
|---|---|---|---|---|---|---|---|---|---|
| all trades | 16227 | 94.3 | 88.6 | 82.2 | 67.9 | 44.3 | 51.7 | 84.6 | -7.2 |
| ended >= +20% | 1422 | 79.9 | 64.8 | 51.2 | 30.5 | 14.1 | 13.6 | 54.4 | -3.08 |
| ended +5% to +20% | 1895 | 80.7 | 64.2 | 49.7 | 28 | 12.2 | 15.2 | 57.9 | -2.97 |
| ended -5% to +5% | 5251 | 94.8 | 87.1 | 76.4 | 45.7 | 11.9 | 31.6 | 81 | -4.78 |
| ended < -5% | 7659 | 100 | 100 | 100 | 100 | 80 | 81.6 | 99.2 | -11.18 |

**Reading (stops).**
- **Big winners dip first.** Of the trades that ended at least +20% (no stop, 21-EMA trail):
  - 54% first traded below the entry day's low.
  - 51% went more than 3% below entry, and 30% more than 5% below.
  - Only 14% went more than 1 ADR below entry (8% gives about the same share), against 52% of all trades.

  A low-of-day stop (median 2.4%) therefore cuts off about half of the eventual big winners. That is the main reason the replica's average winner is small.
- **Wider stops do not fix it.** They let winners through but make every loss bigger. With 0.5% risk per trade they also shrink the position:
  - A 3-ADR stop (median 19%) leaves the account about 97% in T-bills.
  - The "best" 2022-26 rows (+1% to +3% a year) therefore earn less than cash (T-bills: 3.9% a year in 2022-26, 0.9% in 2017-21).
- **Out of sample, nothing works.**
  - **2017-21:** most stops give a positive R per trade. The highest is +0.155R, for a 3% stop with no partials and a 21-EMA trail.
  - **2022-26:** every one of the 32 combinations is negative.
  - **Rules picked on 2017-21:**
    - Prior-day low (base exits): +7.5% a year in 2017-21, then -15.7% a year in 2022-26.
    - 0.5 ADR (let-it-work exits): +7.4% a year in 2017-21, then -21.2% a year in 2022-26.
  - **Conclusion:** no stop placement is reliably best; the in-sample optimum is noise.
