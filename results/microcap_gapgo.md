# Mechanical small-cap gap-and-go day trading (2017-01-04 to 2026-12-04)

## Verdict

**The mechanical version loses money.** It lost in every period (2017-20, 2021-23, 2024-26), in every universe (shares under 5M, 10M, 20M or 50M, any float, top gapper only, overnight news) and with both entries. That holds at every cost level, including an optimistic 0.1% slippage per side.
- **Main rule set** (float under 20M, pre-market-high break, 2:1 target, out by 11:00, 0.3% slippage): -0.15R per trade (t = -3.6) over 1,083 trades.
- **$13k account risking 1% a trade:** about -16% a year, with an 83% drawdown.

**Why.** On average, low-float stocks that gap up 20% or more on heavy pre-market volume **fade after the open**:
- The median move from 9:30 to 11:00 is -6% to -11% in every year.
- Only 15-33% of them close above the opening price.

A breakout entry with a tight stop does not overcome that. Most breakouts run 1R, then fall back (stopped out 60% of the time, target reached about 28%). The few big runners do not pay for the stops, plus spread and commission. Before any costs, the average trade is about -0.5%. There is no edge for costs to eat.

**Is something missing?** The exploratory grid moved the target (1R/2R/3R/none), stop band, entry deadline, minimum gap and maximum price:
- 0 of 64 variants are positive in all three periods.
- The best gross edge is about +0.2% a trade, below a realistic spread on these stocks.
- The best 2024-26 variants were losers in 2017-23.

Shares-outstanding limits of 5M or 10M also lose. So do a news requirement and trading only the day's top gapper.

**What this test cannot capture.** The test cannot reproduce these parts of a discretionary trader's approach:
- **Reading the tape.** Level 2, time and sales, and halt dynamics.
- **Trade management.** Adding to winners, selling into spikes, and skipping trades that "feel" wrong.
- **Size management.** Stopping after a red day, trading larger on hot days.

The test also has limits of its own:
- **Shares outstanding** is an upper bound on float.
- **News coverage** in Massive starts in 2021.
- **Fills.** Minute bars show trades, not quotes. Real fills at a breakout on a halting $3 stock are usually worse than "trigger + 0.1%", which flatters the results above.

The test shows that the *observable rules* (gap, low float, volume, breakout, tight stop, 2:1) are not an edge by themselves. If he has an edge, it lies in the discretionary parts or in execution, which cannot be checked from outside. The base rates suggest the edge would have to overcome a strong average fade.

**About the "1000%+ a year" claim:**
- It comes from his own broker statements. They are not audited and do not account for his total capital, account resets, or other income.
- His company's main revenue is selling education and subscriptions. In 2022 the FTC fined Warrior Trading about $3M for deceptive earnings claims made to customers.
- Large studies of day traders show the base rate for people copying the style:
  - Brazil, futures day traders: about 97% of those who persisted lost money.
  - Taiwan, all day traders: fewer than 1% were predictably profitable net of fees.

One very visible winner is what survivorship looks like.

Rules: see the docstring of `mdata/microcap/gapgo.py` (fixed before results were seen). Minute bars include pre-market; screen uses only data before 9:30.

Screened stock-days (price $2-20, gap >= 20%, pre-market volume >= 200k and >= 0.5x ADV): 5,052; with float < 20M: 3,080; shares unknown: 7.

## Base rate (float < 20M): average move after the 9:30 open

| year | days | open vs last pre-mkt % | 9:30->11:00 % | median | 9:30->close % | up at close % |
|---|---|---|---|---|---|---|
| 2017 | 83 | -0.4 | -4.97 | -8.44 | -10.28 | 21.7 |
| 2018 | 121 | -0.5 | -4.95 | -11.45 | -9.66 | 14.9 |
| 2019 | 136 | -0.5 | -4.9 | -10.23 | -10.74 | 19.9 |
| 2020 | 354 | -0.4 | -2.7 | -8.14 | -7.86 | 20.3 |
| 2021 | 284 | -0.1 | -1.13 | -7.12 | -2.1 | 25.7 |
| 2022 | 191 | 0 | -1.97 | -6.93 | -2.56 | 30.9 |
| 2023 | 249 | 0 | -2.96 | -8.72 | -6.15 | 24.9 |
| 2024 | 482 | -0.1 | -1.48 | -8.88 | -2.71 | 28.8 |
| 2025 | 615 | 0 | -2.5 | -6.65 | -3.08 | 32.7 |
| 2026 | 563 | -0.1 | -1.65 | -5.8 | -2.81 | 32.3 |

## Per trade, slippage 0.1% per side + commission (exit 11:00)

| universe | entry | period | trades | days | win % | target % | gross % (mean) | net R (mean) | net R (median) | net % (mean) | t (days) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| float<20M | E1 | 2017-2020 | 280 | 245 | 30.4 | 27.5 | -0.82 | -0.145 | -1.03 | -1.18 | -1.99 |
| float<20M | E1 | 2021-2023 | 277 | 241 | 27.4 | 22.4 | -1.37 | -0.212 | -1.028 | -1.72 | -2.57 |
| float<20M | E1 | 2024-2026 | 526 | 393 | 35 | 32.1 | 0.23 | -0.015 | -1.025 | -0.11 | -0.2 |
| float<20M | E2 | 2017-2020 | 340 | 270 | 29.1 | 23.8 | -1.42 | -0.185 | -1.026 | -1.78 | -2.76 |
| float<20M | E2 | 2021-2023 | 413 | 316 | 27.8 | 24.9 | -1.42 | -0.181 | -1.027 | -1.77 | -3.09 |
| float<20M | E2 | 2024-2026 | 959 | 549 | 34.4 | 27.3 | -0.26 | -0.056 | -1.024 | -0.63 | -0.96 |
| float<50M | E1 | 2017-2020 | 384 | 322 | 29.4 | 25 | -1.16 | -0.187 | -1.031 | -1.52 | -3.18 |
| float<50M | E1 | 2021-2023 | 395 | 325 | 28.4 | 22.5 | -1.13 | -0.2 | -1.029 | -1.47 | -3.08 |
| float<50M | E1 | 2024-2026 | 640 | 454 | 34.2 | 30.3 | -0.08 | -0.051 | -1.026 | -0.43 | -1.11 |
| float<50M | E2 | 2017-2020 | 475 | 357 | 29.9 | 22.3 | -1.18 | -0.173 | -1.025 | -1.54 | -2.83 |
| float<50M | E2 | 2021-2023 | 624 | 419 | 29.8 | 23.4 | -1.14 | -0.165 | -1.026 | -1.49 | -3.53 |
| float<50M | E2 | 2024-2026 | 1140 | 598 | 34.2 | 25.5 | -0.35 | -0.073 | -1.023 | -0.71 | -1.43 |
| any float | E1 | 2017-2020 | 451 | 367 | 30.2 | 24.6 | -0.96 | -0.164 | -1.029 | -1.31 | -3.01 |
| any float | E1 | 2021-2023 | 509 | 388 | 31.2 | 25.3 | -0.5 | -0.108 | -1.026 | -0.85 | -1.74 |
| any float | E1 | 2024-2026 | 801 | 513 | 34.7 | 29 | -0.03 | -0.045 | -1.025 | -0.37 | -1.56 |
| any float | E2 | 2017-2020 | 582 | 406 | 29.6 | 20.8 | -1.21 | -0.178 | -1.023 | -1.57 | -2.98 |
| any float | E2 | 2021-2023 | 830 | 494 | 31.4 | 23 | -0.72 | -0.126 | -1.024 | -1.08 | -2.88 |
| any float | E2 | 2024-2026 | 1373 | 635 | 34.7 | 23 | -0.36 | -0.076 | -1.019 | -0.72 | -1.79 |
| float<20M + news | E1 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E1 | 2021-2023 | 114 | 108 | 32.5 | 25.4 | 0.43 | -0.05 | -1.031 | 0.06 | -0.05 |
| float<20M + news | E1 | 2024-2026 | 82 | 76 | 28 | 26.8 | -1.13 | -0.172 | -1.028 | -1.48 | -1.29 |
| float<20M + news | E2 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E2 | 2021-2023 | 167 | 150 | 28.7 | 26.3 | -0.58 | -0.112 | -1.027 | -0.94 | -1.17 |
| float<20M + news | E2 | 2024-2026 | 154 | 139 | 29.2 | 22.1 | -1.78 | -0.222 | -1.026 | -2.14 | -2.28 |
| float<20M, top gapper | E1 | 2017-2020 | 220 | 220 | 29.5 | 26.8 | -0.87 | -0.161 | -1.031 | -1.24 | -1.8 |
| float<20M, top gapper | E1 | 2021-2023 | 205 | 205 | 27.8 | 22.9 | -1.33 | -0.202 | -1.028 | -1.67 | -2.17 |
| float<20M, top gapper | E1 | 2024-2026 | 273 | 273 | 35.2 | 33.3 | 0.34 | 0 | -1.025 | -0 | 0 |
| float<20M, top gapper | E2 | 2017-2020 | 232 | 232 | 27.2 | 20.3 | -2.17 | -0.264 | -1.025 | -2.52 | -3.37 |
| float<20M, top gapper | E2 | 2021-2023 | 260 | 260 | 27.7 | 24.2 | -1.59 | -0.201 | -1.027 | -1.94 | -2.52 |
| float<20M, top gapper | E2 | 2024-2026 | 365 | 365 | 31.5 | 27.1 | -0.85 | -0.122 | -1.025 | -1.2 | -1.76 |

## Per trade, slippage 0.3% per side + commission (exit 11:00)

| universe | entry | period | trades | days | win % | target % | gross % (mean) | net R (mean) | net R (median) | net % (mean) | t (days) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| float<20M | E1 | 2017-2020 | 280 | 245 | 30.4 | 27.5 | -0.82 | -0.198 | -1.069 | -1.57 | -2.66 |
| float<20M | E1 | 2021-2023 | 277 | 241 | 27.4 | 22.4 | -1.37 | -0.262 | -1.067 | -2.11 | -3.2 |
| float<20M | E1 | 2024-2026 | 526 | 393 | 34.8 | 32.1 | 0.23 | -0.059 | -1.063 | -0.51 | -0.89 |
| float<20M | E2 | 2017-2020 | 340 | 270 | 28.5 | 23.8 | -1.42 | -0.232 | -1.064 | -2.17 | -3.44 |
| float<20M | E2 | 2021-2023 | 413 | 316 | 27.8 | 24.9 | -1.42 | -0.229 | -1.066 | -2.16 | -3.81 |
| float<20M | E2 | 2024-2026 | 959 | 549 | 34.2 | 27.3 | -0.26 | -0.102 | -1.062 | -1.02 | -1.94 |
| float<50M | E1 | 2017-2020 | 384 | 322 | 29.4 | 25 | -1.16 | -0.242 | -1.071 | -1.92 | -4.02 |
| float<50M | E1 | 2021-2023 | 395 | 325 | 28.4 | 22.5 | -1.13 | -0.254 | -1.068 | -1.87 | -3.9 |
| float<50M | E1 | 2024-2026 | 640 | 454 | 33.9 | 30.3 | -0.08 | -0.099 | -1.064 | -0.82 | -1.93 |
| float<50M | E2 | 2017-2020 | 475 | 357 | 29.5 | 22.3 | -1.18 | -0.224 | -1.063 | -1.93 | -3.71 |
| float<50M | E2 | 2021-2023 | 624 | 419 | 29 | 23.4 | -1.14 | -0.22 | -1.064 | -1.89 | -4.58 |
| float<50M | E2 | 2024-2026 | 1140 | 598 | 33.9 | 25.5 | -0.35 | -0.12 | -1.061 | -1.11 | -2.55 |
| any float | E1 | 2017-2020 | 451 | 367 | 30.2 | 24.6 | -0.96 | -0.225 | -1.069 | -1.71 | -4.03 |
| any float | E1 | 2021-2023 | 509 | 388 | 31.2 | 25.3 | -0.5 | -0.167 | -1.064 | -1.24 | -2.69 |
| any float | E1 | 2024-2026 | 801 | 513 | 34.2 | 29 | -0.03 | -0.098 | -1.063 | -0.77 | -2.6 |
| any float | E2 | 2017-2020 | 582 | 406 | 29 | 20.8 | -1.21 | -0.235 | -1.061 | -1.96 | -4.07 |
| any float | E2 | 2021-2023 | 830 | 494 | 30.6 | 23 | -0.72 | -0.185 | -1.062 | -1.47 | -4.16 |
| any float | E2 | 2024-2026 | 1373 | 635 | 34.2 | 23 | -0.36 | -0.128 | -1.058 | -1.12 | -3.11 |
| float<20M + news | E1 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E1 | 2021-2023 | 114 | 108 | 32.5 | 25.4 | 0.43 | -0.103 | -1.07 | -0.33 | -0.42 |
| float<20M + news | E1 | 2024-2026 | 82 | 76 | 28 | 26.8 | -1.13 | -0.219 | -1.066 | -1.87 | -1.6 |
| float<20M + news | E2 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E2 | 2021-2023 | 167 | 150 | 28.7 | 26.3 | -0.58 | -0.158 | -1.066 | -1.34 | -1.62 |
| float<20M + news | E2 | 2024-2026 | 154 | 139 | 28.6 | 22.1 | -1.78 | -0.267 | -1.063 | -2.53 | -2.74 |
| float<20M, top gapper | E1 | 2017-2020 | 220 | 220 | 29.5 | 26.8 | -0.87 | -0.215 | -1.07 | -1.63 | -2.4 |
| float<20M, top gapper | E1 | 2021-2023 | 205 | 205 | 27.8 | 22.9 | -1.33 | -0.251 | -1.067 | -2.07 | -2.71 |
| float<20M, top gapper | E1 | 2024-2026 | 273 | 273 | 35.2 | 33.3 | 0.34 | -0.044 | -1.063 | -0.4 | -0.51 |
| float<20M, top gapper | E2 | 2017-2020 | 232 | 232 | 26.7 | 20.3 | -2.17 | -0.311 | -1.064 | -2.91 | -3.98 |
| float<20M, top gapper | E2 | 2021-2023 | 260 | 260 | 27.7 | 24.2 | -1.59 | -0.249 | -1.065 | -2.33 | -3.12 |
| float<20M, top gapper | E2 | 2024-2026 | 365 | 365 | 31.5 | 27.1 | -0.85 | -0.167 | -1.063 | -1.6 | -2.42 |

## Per trade, slippage 0.6% per side + commission (exit 11:00)

| universe | entry | period | trades | days | win % | target % | gross % (mean) | net R (mean) | net R (median) | net % (mean) | t (days) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| float<20M | E1 | 2017-2020 | 280 | 245 | 30.4 | 27.5 | -0.82 | -0.276 | -1.126 | -2.16 | -3.65 |
| float<20M | E1 | 2021-2023 | 277 | 241 | 26.4 | 22.4 | -1.37 | -0.338 | -1.124 | -2.7 | -4.15 |
| float<20M | E1 | 2024-2026 | 526 | 393 | 34.8 | 32.1 | 0.23 | -0.126 | -1.12 | -1.11 | -1.91 |
| float<20M | E2 | 2017-2020 | 340 | 270 | 28.2 | 23.8 | -1.42 | -0.302 | -1.121 | -2.76 | -4.47 |
| float<20M | E2 | 2021-2023 | 413 | 316 | 27.8 | 24.9 | -1.42 | -0.302 | -1.123 | -2.75 | -4.89 |
| float<20M | E2 | 2024-2026 | 959 | 549 | 33.2 | 27.3 | -0.26 | -0.171 | -1.119 | -1.62 | -3.41 |
| float<50M | E1 | 2017-2020 | 384 | 322 | 29.4 | 25 | -1.16 | -0.326 | -1.128 | -2.5 | -5.29 |
| float<50M | E1 | 2021-2023 | 395 | 325 | 27.3 | 22.5 | -1.13 | -0.336 | -1.125 | -2.45 | -5.13 |
| float<50M | E1 | 2024-2026 | 640 | 454 | 33.8 | 30.3 | -0.08 | -0.17 | -1.121 | -1.42 | -3.18 |
| float<50M | E2 | 2017-2020 | 475 | 357 | 28.8 | 22.3 | -1.18 | -0.301 | -1.12 | -2.52 | -5.02 |
| float<50M | E2 | 2021-2023 | 624 | 419 | 28.4 | 23.4 | -1.14 | -0.302 | -1.122 | -2.47 | -6.15 |
| float<50M | E2 | 2024-2026 | 1140 | 598 | 32.7 | 25.5 | -0.35 | -0.192 | -1.118 | -1.7 | -4.23 |
| any float | E1 | 2017-2020 | 451 | 367 | 29.9 | 24.6 | -0.96 | -0.316 | -1.126 | -2.3 | -5.54 |
| any float | E1 | 2021-2023 | 509 | 388 | 30.3 | 25.3 | -0.5 | -0.254 | -1.122 | -1.83 | -4.11 |
| any float | E1 | 2024-2026 | 801 | 513 | 34 | 29 | -0.03 | -0.178 | -1.12 | -1.36 | -4.15 |
| any float | E2 | 2017-2020 | 582 | 406 | 28.2 | 20.8 | -1.21 | -0.319 | -1.118 | -2.55 | -5.68 |
| any float | E2 | 2021-2023 | 830 | 494 | 29.2 | 23 | -0.72 | -0.273 | -1.119 | -2.06 | -6.06 |
| any float | E2 | 2024-2026 | 1373 | 635 | 33.1 | 23 | -0.36 | -0.205 | -1.114 | -1.71 | -5.09 |
| float<20M + news | E1 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E1 | 2021-2023 | 114 | 108 | 31.6 | 25.4 | 0.43 | -0.182 | -1.127 | -0.93 | -0.99 |
| float<20M + news | E1 | 2024-2026 | 82 | 76 | 28 | 26.8 | -1.13 | -0.289 | -1.123 | -2.46 | -2.07 |
| float<20M + news | E2 | 2017-2020 | 0 |  |  |  |  |  |  |  |  |
| float<20M + news | E2 | 2021-2023 | 167 | 150 | 28.7 | 26.3 | -0.58 | -0.228 | -1.123 | -1.93 | -2.3 |
| float<20M + news | E2 | 2024-2026 | 154 | 139 | 27.3 | 22.1 | -1.78 | -0.335 | -1.12 | -3.11 | -3.42 |
| float<20M, top gapper | E1 | 2017-2020 | 220 | 220 | 29.5 | 26.8 | -0.87 | -0.295 | -1.128 | -2.22 | -3.3 |
| float<20M, top gapper | E1 | 2021-2023 | 205 | 205 | 26.3 | 22.9 | -1.33 | -0.326 | -1.124 | -2.65 | -3.52 |
| float<20M, top gapper | E1 | 2024-2026 | 273 | 273 | 35.2 | 33.3 | 0.34 | -0.11 | -1.12 | -1 | -1.3 |
| float<20M, top gapper | E2 | 2017-2020 | 232 | 232 | 26.3 | 20.3 | -2.17 | -0.381 | -1.121 | -3.5 | -4.89 |
| float<20M, top gapper | E2 | 2021-2023 | 260 | 260 | 27.7 | 24.2 | -1.59 | -0.319 | -1.123 | -2.91 | -4.02 |
| float<20M, top gapper | E2 | 2024-2026 | 365 | 365 | 30.7 | 27.1 | -0.85 | -0.234 | -1.12 | -2.19 | -3.4 |

## Robustness (float < 20M, slippage 0.3%)

| variant | entry | trades | days | win % | target % | gross % (mean) | net R (mean) | net R (median) | net % (mean) | t (days) |
|---|---|---|---|---|---|---|---|---|---|---|
| base: exit 11:00 | E1 | 1083 | 879 | 31.8 | 28.4 | -0.45 | -0.147 | -1.065 | -1.19 | -3.63 |
| base: exit 11:00 | E2 | 1712 | 1135 | 31.5 | 26.1 | -0.77 | -0.158 | -1.063 | -1.53 | -5.09 |
| hold to 15:55 | E1 | 1083 | 879 | 31.1 | 30.5 | -0.53 | -0.154 | -1.067 | -1.27 | -3.72 |
| hold to 15:55 | E2 | 1712 | 1135 | 30.6 | 29.3 | -0.82 | -0.163 | -1.067 | -1.57 | -5.32 |
| pessimistic entry bar | E1 | 1083 | 879 | 25.6 | 22.4 | -2.16 | -0.332 | -1.067 | -2.89 | -8.53 |
| pessimistic entry bar | E2 | 1712 | 1135 | 29 | 23.8 | -1.47 | -0.231 | -1.064 | -2.22 | -7.01 |

Exit reasons (float < 20M, E1, base): stop 649, target 308, time 90, gap stop 36


## $13k account, 1% risk per trade, max 3 trades a day, cash account (exit 11:00)

| universe | entry | slip % | period | trades | end $ | CAGR % | MaxDD % |
|---|---|---|---|---|---|---|---|
| float<20M | E1 | 0.1 | 2017-2026 | 1083 | 4148 | -10.9 | -76 |
| float<20M | E1 | 0.1 | 2017-2020 | 280 | 8520 | -10 | -42.3 |
| float<20M | E1 | 0.1 | 2021-2023 | 277 | 7052 | -18.4 | -46.9 |
| float<20M | E1 | 0.1 | 2024-2026 | 526 | 11947 | -2.9 | -25.1 |
| float<20M | E1 | 0.3 | 2017-2026 | 1083 | 2373 | -15.8 | -83.3 |
| float<20M | E1 | 0.3 | 2017-2020 | 280 | 7353 | -13.3 | -49.4 |
| float<20M | E1 | 0.3 | 2021-2023 | 277 | 6126 | -22.2 | -53.3 |
| float<20M | E1 | 0.3 | 2024-2026 | 526 | 9465 | -10.3 | -30.6 |
| float<20M | E1 | 0.6 | 2017-2026 | 1083 | 953 | -23.2 | -93.2 |
| float<20M | E1 | 0.6 | 2017-2020 | 280 | 5892 | -17.9 | -58.4 |
| float<20M | E1 | 0.6 | 2021-2023 | 277 | 4958 | -27.5 | -61.9 |
| float<20M | E1 | 0.6 | 2024-2026 | 526 | 6667 | -20.5 | -48.8 |
| float<20M | E2 | 0.1 | 2017-2026 | 1712 | 1549 | -19.3 | -90.7 |
| float<20M | E2 | 0.1 | 2017-2020 | 340 | 6590 | -15.6 | -50.8 |
| float<20M | E2 | 0.1 | 2021-2023 | 413 | 5987 | -22.8 | -58.2 |
| float<20M | E2 | 0.1 | 2024-2026 | 959 | 7887 | -15.7 | -61 |
| float<20M | E2 | 0.3 | 2017-2026 | 1712 | 975 | -23 | -93.5 |
| float<20M | E2 | 0.3 | 2017-2020 | 340 | 5619 | -18.9 | -57.8 |
| float<20M | E2 | 0.3 | 2021-2023 | 413 | 4899 | -27.8 | -64 |
| float<20M | E2 | 0.3 | 2024-2026 | 959 | 5169 | -27.1 | -70.1 |
| float<20M | E2 | 0.6 | 2017-2026 | 1712 | 767 | -24.8 | -94.5 |
| float<20M | E2 | 0.6 | 2017-2020 | 340 | 4421 | -23.6 | -66.5 |
| float<20M | E2 | 0.6 | 2021-2023 | 413 | 3622 | -34.7 | -73.2 |
| float<20M | E2 | 0.6 | 2024-2026 | 959 | 2702 | -41.6 | -81.2 |
| float<20M, top gapper | E1 | 0.1 | 2017-2026 | 698 | 5607 | -8.1 | -65.1 |
| float<20M, top gapper | E1 | 0.1 | 2017-2020 | 220 | 8930 | -9 | -38 |
| float<20M, top gapper | E1 | 0.1 | 2021-2023 | 205 | 8429 | -13.4 | -36.3 |
| float<20M, top gapper | E1 | 0.1 | 2024-2026 | 273 | 12673 | -0.9 | -21.2 |
| float<20M, top gapper | E1 | 0.3 | 2017-2026 | 698 | 3952 | -11.3 | -73.8 |
| float<20M, top gapper | E1 | 0.3 | 2017-2020 | 220 | 7933 | -11.6 | -44.3 |
| float<20M, top gapper | E1 | 0.3 | 2021-2023 | 205 | 7604 | -16.4 | -41.5 |
| float<20M, top gapper | E1 | 0.3 | 2024-2026 | 273 | 11226 | -4.9 | -25.1 |
| float<20M, top gapper | E1 | 0.6 | 2017-2026 | 698 | 2312 | -16 | -84.1 |
| float<20M, top gapper | E1 | 0.6 | 2017-2020 | 220 | 6641 | -15.5 | -52.7 |
| float<20M, top gapper | E1 | 0.6 | 2021-2023 | 205 | 6515 | -20.6 | -49.9 |
| float<20M, top gapper | E1 | 0.6 | 2024-2026 | 273 | 9358 | -10.7 | -35 |
| float<20M, top gapper | E2 | 0.1 | 2017-2026 | 857 | 2397 | -15.7 | -83.4 |
| float<20M, top gapper | E2 | 0.1 | 2017-2020 | 232 | 6911 | -14.6 | -47.9 |
| float<20M, top gapper | E2 | 0.1 | 2021-2023 | 260 | 7523 | -16.7 | -42.1 |
| float<20M, top gapper | E2 | 0.1 | 2024-2026 | 365 | 8060 | -15.1 | -47.5 |
| float<20M, top gapper | E2 | 0.3 | 2017-2026 | 857 | 1562 | -19.2 | -89 |
| float<20M, top gapper | E2 | 0.3 | 2017-2020 | 232 | 6197 | -16.9 | -53.2 |
| float<20M, top gapper | E2 | 0.3 | 2021-2023 | 260 | 6650 | -20 | -48.8 |
| float<20M, top gapper | E2 | 0.3 | 2024-2026 | 365 | 6837 | -19.8 | -54.2 |
| float<20M, top gapper | E2 | 0.6 | 2017-2026 | 857 | 905 | -23.6 | -93 |
| float<20M, top gapper | E2 | 0.6 | 2017-2020 | 232 | 5261 | -20.2 | -60.3 |
| float<20M, top gapper | E2 | 0.6 | 2021-2023 | 260 | 5525 | -24.8 | -57.5 |
| float<20M, top gapper | E2 | 0.6 | 2024-2026 | 365 | 5339 | -26.3 | -62.8 |
| float<20M + news | E1 | 0.1 | 2017-2026 | 196 | 10463 | -2.2 | -32.7 |
| float<20M + news | E1 | 0.1 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E1 | 0.1 | 2021-2023 | 114 | 12131 | -2.3 | -23.3 |
| float<20M + news | E1 | 0.1 | 2024-2026 | 82 | 11213 | -4.9 | -14.3 |
| float<20M + news | E1 | 0.3 | 2017-2026 | 196 | 9478 | -3.1 | -38.1 |
| float<20M + news | E1 | 0.3 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E1 | 0.3 | 2021-2023 | 114 | 11422 | -4.2 | -26.6 |
| float<20M + news | E1 | 0.3 | 2024-2026 | 82 | 10789 | -6.2 | -17.1 |
| float<20M + news | E1 | 0.6 | 2017-2026 | 196 | 8171 | -4.6 | -45.5 |
| float<20M + news | E1 | 0.6 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E1 | 0.6 | 2021-2023 | 114 | 10435 | -7.1 | -31.4 |
| float<20M + news | E1 | 0.6 | 2024-2026 | 82 | 10181 | -8 | -21.7 |
| float<20M + news | E2 | 0.1 | 2017-2026 | 321 | 7446 | -5.5 | -54.7 |
| float<20M + news | E2 | 0.1 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E2 | 0.1 | 2021-2023 | 167 | 10625 | -6.5 | -32.7 |
| float<20M + news | E2 | 0.1 | 2024-2026 | 154 | 9112 | -11.5 | -37.8 |
| float<20M + news | E2 | 0.3 | 2017-2026 | 321 | 6423 | -6.9 | -59.1 |
| float<20M + news | E2 | 0.3 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E2 | 0.3 | 2021-2023 | 167 | 9829 | -8.9 | -35 |
| float<20M + news | E2 | 0.3 | 2024-2026 | 154 | 8499 | -13.6 | -41.5 |
| float<20M + news | E2 | 0.6 | 2017-2026 | 321 | 5143 | -8.9 | -65.1 |
| float<20M + news | E2 | 0.6 | 2017-2020 | 0 | 13000 | 0 | 0 |
| float<20M + news | E2 | 0.6 | 2021-2023 | 167 | 8745 | -12.4 | -38.8 |
| float<20M + news | E2 | 0.6 | 2024-2026 | 154 | 7654 | -16.6 | -46.7 |

## Exploratory grid (data-mined; float < 20M, E1, slippage 0.1% + commission)

64 variants: target 1R/2R/3R/none (hold to 15:55), stop band 2-10% or 5-15%, entry by 10:00 or 11:00, gap >= 20% or 40%, price <= $10 or $20. tgt 99 = no target.

Variants with positive net R in all three periods: **0 of 64**. Variants with positive gross mean return: 9 of 64. The best variant picked on 2017-20 (1R, 2%-10%, entry by 10:00, gap >= 0.4, price <= 10): R 0.007 -> -0.175 -> 0.003.

Top 10 by 2017-20 R and the 5 best by 2024-26 R:

| tgt | stop band | entry by | gap>= | price<= | trades | gross % | R 2017-20 | R 2021-23 | R 2024-26 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2%-10% | 10:00 | 0.4 | 10 | 576 | 0.07 | 0.007 | -0.175 | 0.003 |
| 1 | 5%-15% | 10:00 | 0.4 | 10 | 576 | 0.03 | -0.005 | -0.188 | -0.001 |
| 1 | 2%-10% | 11:00 | 0.4 | 10 | 663 | 0.12 | -0.015 | -0.137 | 0.005 |
| 1 | 5%-15% | 11:00 | 0.4 | 10 | 663 | 0.16 | -0.018 | -0.158 | 0.01 |
| 1 | 2%-10% | 11:00 | 0.2 | 10 | 951 | 0.2 | -0.027 | -0.069 | -0.001 |
| 1 | 2%-10% | 10:00 | 0.4 | 20 | 656 | -0.18 | -0.032 | -0.176 | -0.029 |
| 1 | 5%-15% | 11:00 | 0.2 | 10 | 951 | 0.23 | -0.034 | -0.102 | 0.02 |
| 1 | 2%-10% | 10:00 | 0.2 | 10 | 803 | 0.14 | -0.038 | -0.092 | -0.002 |
| 1 | 2%-10% | 11:00 | 0.4 | 20 | 762 | -0.1 | -0.047 | -0.147 | -0.015 |
| 1 | 2%-10% | 11:00 | 0.2 | 20 | 1084 | 0.05 | -0.048 | -0.096 | -0.014 |

| tgt | stop band | entry by | gap>= | price<= | trades | gross % | R 2017-20 | R 2021-23 | R 2024-26 |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 2%-10% | 10:00 | 0.4 | 10 | 576 | -0.55 | -0.312 | -0.342 | 0.12 |
| 2 | 5%-15% | 10:00 | 0.4 | 10 | 576 | -0.33 | -0.18 | -0.341 | 0.101 |
| 2 | 2%-10% | 10:00 | 0.4 | 10 | 576 | -0.25 | -0.136 | -0.287 | 0.08 |
| 2 | 5%-15% | 11:00 | 0.4 | 10 | 663 | -0.37 | -0.183 | -0.323 | 0.074 |
| 3 | 2%-10% | 10:00 | 0.2 | 10 | 803 | -0.5 | -0.308 | -0.241 | 0.072 |
