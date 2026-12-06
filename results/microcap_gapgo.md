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

## Follow-up: pre-market entries, stop at the prior one-minute bar's low

Rules: docstring of `mdata/microcap/gapgo_pm.py`. Real-time screen on every minute 7:00-9:29 (stock-days that meet it at some minute, float < 20M: 4,930).


### Slippage 0.3% per side + commission

| variant | entry | period | trades | win % | risk % (median) | gross % (mean) | gross R (mean) | net R (mean) |
|---|---|---|---|---|---|---|---|---|
| base | P1 | 2017-2020 | 387 | 42.9 | 6.01 | 1.87 | 0.249 | 0.084 |
| base | P1 | 2021-2023 | 471 | 37.2 | 7.23 | 0.79 | 0.085 | -0.048 |
| base | P1 | 2024-2026 | 1140 | 34.4 | 10 | -0.07 | -0.005 | -0.11 |
| base | P1 | all | 1998 | 36.7 | 9.17 | 0.51 | 0.065 | -0.058 |
| base | P2 | 2017-2020 | 752 | 34.6 | 2.67 | 0.05 | 0.059 | -0.305 |
| base | P2 | 2021-2023 | 987 | 31.4 | 2.62 | -0.24 | -0.07 | -0.427 |
| base | P2 | 2024-2026 | 2152 | 31.3 | 3.88 | -0.4 | -0.079 | -0.353 |
| base | P2 | all | 3891 | 32 | 3.2 | -0.27 | -0.05 | -0.362 |
| up to 3 trades | P1 | 2017-2020 | 685 | 41.9 | 5.97 | 1.43 | 0.202 | 0.041 |
| up to 3 trades | P1 | 2021-2023 | 781 | 37.4 | 6.42 | 0.81 | 0.095 | -0.047 |
| up to 3 trades | P1 | 2024-2026 | 1990 | 32 | 10 | -0.78 | -0.093 | -0.196 |
| up to 3 trades | P1 | all | 3456 | 35.2 | 8.88 | 0.02 | 0.008 | -0.115 |
| up to 3 trades | P2 | 2017-2020 | 1989 | 32.4 | 2.4 | -0.22 | -0.016 | -0.404 |
| up to 3 trades | P2 | 2021-2023 | 2636 | 31.9 | 2.31 | -0.24 | -0.064 | -0.449 |
| up to 3 trades | P2 | 2024-2026 | 5909 | 30.3 | 3.32 | -0.48 | -0.104 | -0.408 |
| up to 3 trades | P2 | all | 10534 | 31.1 | 2.8 | -0.37 | -0.077 | -0.418 |
| 1R target | P1 | 2017-2020 | 387 | 56.3 | 6.01 | 1.14 | 0.149 | -0.015 |
| 1R target | P1 | 2021-2023 | 471 | 53.3 | 7.23 | 0.49 | 0.069 | -0.064 |
| 1R target | P1 | 2024-2026 | 1140 | 47.6 | 10 | -0.48 | -0.052 | -0.156 |
| 1R target | P1 | all | 1998 | 50.7 | 9.17 | 0.06 | 0.016 | -0.107 |
| 1R target | P2 | 2017-2020 | 752 | 47.5 | 2.67 | -0.18 | -0.011 | -0.375 |
| 1R target | P2 | 2021-2023 | 987 | 43.4 | 2.62 | -0.41 | -0.124 | -0.481 |
| 1R target | P2 | 2024-2026 | 2152 | 42.7 | 3.88 | -0.74 | -0.153 | -0.426 |
| 1R target | P2 | all | 3891 | 43.8 | 3.2 | -0.55 | -0.118 | -0.43 |
| hold to 11:00 | P1 | 2017-2020 | 387 | 41.6 | 6.01 | 1.97 | 0.254 | 0.089 |
| hold to 11:00 | P1 | 2021-2023 | 471 | 36.3 | 7.23 | 0.66 | 0.077 | -0.057 |
| hold to 11:00 | P1 | 2024-2026 | 1140 | 34 | 10 | -0.05 | -0.005 | -0.109 |
| hold to 11:00 | P1 | all | 1998 | 36 | 9.17 | 0.51 | 0.065 | -0.059 |
| hold to 11:00 | P2 | 2017-2020 | 752 | 34.6 | 2.67 | 0.09 | 0.054 | -0.31 |
| hold to 11:00 | P2 | 2021-2023 | 987 | 31.2 | 2.62 | -0.23 | -0.07 | -0.427 |
| hold to 11:00 | P2 | 2024-2026 | 2152 | 31.2 | 3.88 | -0.41 | -0.081 | -0.354 |
| hold to 11:00 | P2 | all | 3891 | 31.9 | 3.2 | -0.27 | -0.052 | -0.364 |
| pessimistic entry bar | P1 | 2017-2020 | 387 | 38.2 | 6.01 | 0.73 | 0.106 | -0.058 |
| pessimistic entry bar | P1 | 2021-2023 | 471 | 31.6 | 7.23 | -0.47 | -0.08 | -0.212 |
| pessimistic entry bar | P1 | 2024-2026 | 1140 | 24.5 | 10 | -2.44 | -0.257 | -0.36 |
| pessimistic entry bar | P1 | all | 1998 | 28.8 | 9.17 | -1.36 | -0.145 | -0.267 |
| pessimistic entry bar | P2 | 2017-2020 | 752 | 28.6 | 2.67 | -0.42 | -0.123 | -0.487 |
| pessimistic entry bar | P2 | 2021-2023 | 987 | 24.6 | 2.62 | -0.69 | -0.236 | -0.592 |
| pessimistic entry bar | P2 | 2024-2026 | 2152 | 25 | 3.88 | -1.09 | -0.208 | -0.481 |
| pessimistic entry bar | P2 | all | 3891 | 25.6 | 3.2 | -0.86 | -0.198 | -0.51 |
| no 10% risk cap | P1 | 2017-2020 | 387 | 41.6 | 6.01 | 1.47 | 0.194 | 0.034 |
| no 10% risk cap | P1 | 2021-2023 | 471 | 36.5 | 7.23 | 0.45 | 0.058 | -0.069 |
| no 10% risk cap | P1 | 2024-2026 | 1140 | 32.3 | 11.69 | -1.12 | -0.074 | -0.159 |
| no 10% risk cap | P1 | all | 1998 | 35.1 | 9.17 | -0.25 | 0.009 | -0.101 |
| no 10% risk cap | P2 | 2017-2020 | 752 | 34.4 | 2.67 | 0.02 | 0.056 | -0.308 |
| no 10% risk cap | P2 | 2021-2023 | 987 | 31.3 | 2.62 | -0.28 | -0.073 | -0.429 |
| no 10% risk cap | P2 | 2024-2026 | 2152 | 31.4 | 3.88 | -0.46 | -0.075 | -0.346 |
| no 10% risk cap | P2 | all | 3891 | 32 | 3.2 | -0.32 | -0.049 | -0.36 |

### Slippage 0.6% per side + commission

| variant | entry | period | trades | win % | risk % (median) | gross % (mean) | gross R (mean) | net R (mean) |
|---|---|---|---|---|---|---|---|---|
| base | P1 | 2017-2020 | 387 | 42.4 | 6.01 | 1.87 | 0.249 | -0.043 |
| base | P1 | 2021-2023 | 471 | 36.3 | 7.23 | 0.79 | 0.085 | -0.152 |
| base | P1 | 2024-2026 | 1140 | 33.9 | 10 | -0.07 | -0.005 | -0.191 |
| base | P1 | all | 1998 | 36.1 | 9.17 | 0.51 | 0.065 | -0.153 |
| base | P2 | 2017-2020 | 752 | 34.2 | 2.67 | 0.05 | 0.059 | -0.586 |
| base | P2 | 2021-2023 | 987 | 31.1 | 2.62 | -0.24 | -0.07 | -0.707 |
| base | P2 | 2024-2026 | 2152 | 31.1 | 3.88 | -0.4 | -0.079 | -0.564 |
| base | P2 | all | 3891 | 31.7 | 3.2 | -0.27 | -0.05 | -0.604 |
| up to 3 trades | P1 | 2017-2020 | 685 | 40.9 | 5.97 | 1.43 | 0.202 | -0.084 |
| up to 3 trades | P1 | 2021-2023 | 781 | 36.6 | 6.42 | 0.81 | 0.095 | -0.159 |
| up to 3 trades | P1 | 2024-2026 | 1990 | 31.5 | 10 | -0.78 | -0.093 | -0.276 |
| up to 3 trades | P1 | all | 3456 | 34.5 | 8.88 | 0.02 | 0.008 | -0.212 |
| up to 3 trades | P2 | 2017-2020 | 1989 | 32.1 | 2.4 | -0.22 | -0.016 | -0.703 |
| up to 3 trades | P2 | 2021-2023 | 2636 | 31.6 | 2.31 | -0.24 | -0.064 | -0.751 |
| up to 3 trades | P2 | 2024-2026 | 5909 | 30.2 | 3.32 | -0.48 | -0.104 | -0.643 |
| up to 3 trades | P2 | all | 10534 | 30.9 | 2.8 | -0.37 | -0.077 | -0.681 |
| 1R target | P1 | 2017-2020 | 387 | 56.1 | 6.01 | 1.14 | 0.149 | -0.142 |
| 1R target | P1 | 2021-2023 | 471 | 52.7 | 7.23 | 0.49 | 0.069 | -0.168 |
| 1R target | P1 | 2024-2026 | 1140 | 47.2 | 10 | -0.48 | -0.052 | -0.237 |
| 1R target | P1 | all | 1998 | 50.2 | 9.17 | 0.06 | 0.016 | -0.202 |
| 1R target | P2 | 2017-2020 | 752 | 36.8 | 2.67 | -0.18 | -0.011 | -0.655 |
| 1R target | P2 | 2021-2023 | 987 | 33.6 | 2.62 | -0.41 | -0.124 | -0.761 |
| 1R target | P2 | 2024-2026 | 2152 | 36.4 | 3.88 | -0.74 | -0.153 | -0.637 |
| 1R target | P2 | all | 3891 | 35.8 | 3.2 | -0.55 | -0.118 | -0.672 |
| hold to 11:00 | P1 | 2017-2020 | 387 | 41.6 | 6.01 | 1.97 | 0.254 | -0.038 |
| hold to 11:00 | P1 | 2021-2023 | 471 | 36.3 | 7.23 | 0.66 | 0.077 | -0.161 |
| hold to 11:00 | P1 | 2024-2026 | 1140 | 34 | 10 | -0.05 | -0.005 | -0.19 |
| hold to 11:00 | P1 | all | 1998 | 36 | 9.17 | 0.51 | 0.065 | -0.154 |
| hold to 11:00 | P2 | 2017-2020 | 752 | 34.6 | 2.67 | 0.09 | 0.054 | -0.591 |
| hold to 11:00 | P2 | 2021-2023 | 987 | 31 | 2.62 | -0.23 | -0.07 | -0.707 |
| hold to 11:00 | P2 | 2024-2026 | 2152 | 31.2 | 3.88 | -0.41 | -0.081 | -0.565 |
| hold to 11:00 | P2 | all | 3891 | 31.8 | 3.2 | -0.27 | -0.052 | -0.606 |
| pessimistic entry bar | P1 | 2017-2020 | 387 | 37.7 | 6.01 | 0.73 | 0.106 | -0.185 |
| pessimistic entry bar | P1 | 2021-2023 | 471 | 30.8 | 7.23 | -0.47 | -0.08 | -0.316 |
| pessimistic entry bar | P1 | 2024-2026 | 1140 | 24 | 10 | -2.44 | -0.257 | -0.44 |
| pessimistic entry bar | P1 | all | 1998 | 28.3 | 9.17 | -1.36 | -0.145 | -0.362 |
| pessimistic entry bar | P2 | 2017-2020 | 752 | 28.2 | 2.67 | -0.42 | -0.123 | -0.767 |
| pessimistic entry bar | P2 | 2021-2023 | 987 | 24.4 | 2.62 | -0.69 | -0.236 | -0.872 |
| pessimistic entry bar | P2 | 2024-2026 | 2152 | 24.8 | 3.88 | -1.09 | -0.208 | -0.691 |
| pessimistic entry bar | P2 | all | 3891 | 25.4 | 3.2 | -0.86 | -0.198 | -0.752 |
| no 10% risk cap | P1 | 2017-2020 | 387 | 41.1 | 6.01 | 1.47 | 0.194 | -0.089 |
| no 10% risk cap | P1 | 2021-2023 | 471 | 35.7 | 7.23 | 0.45 | 0.058 | -0.168 |
| no 10% risk cap | P1 | 2024-2026 | 1140 | 31.8 | 11.69 | -1.12 | -0.074 | -0.225 |
| no 10% risk cap | P1 | all | 1998 | 34.5 | 9.17 | -0.25 | 0.009 | -0.185 |
| no 10% risk cap | P2 | 2017-2020 | 752 | 34 | 2.67 | 0.02 | 0.056 | -0.588 |
| no 10% risk cap | P2 | 2021-2023 | 987 | 31 | 2.62 | -0.28 | -0.073 | -0.709 |
| no 10% risk cap | P2 | 2024-2026 | 2152 | 31.2 | 3.88 | -0.46 | -0.075 | -0.555 |
| no 10% risk cap | P2 | all | 3891 | 31.7 | 3.2 | -0.32 | -0.049 | -0.6 |

### Slippage 1.0% per side + commission

| variant | entry | period | trades | win % | risk % (median) | gross % (mean) | gross R (mean) | net R (mean) |
|---|---|---|---|---|---|---|---|---|
| base | P1 | 2017-2020 | 387 | 40.1 | 6.01 | 1.87 | 0.249 | -0.212 |
| base | P1 | 2021-2023 | 471 | 35.5 | 7.23 | 0.79 | 0.085 | -0.291 |
| base | P1 | 2024-2026 | 1140 | 33.6 | 10 | -0.07 | -0.005 | -0.298 |
| base | P1 | all | 1998 | 35.3 | 9.17 | 0.51 | 0.065 | -0.28 |
| base | P2 | 2017-2020 | 752 | 29.1 | 2.67 | 0.05 | 0.059 | -0.959 |
| base | P2 | 2021-2023 | 987 | 26.2 | 2.62 | -0.24 | -0.07 | -1.081 |
| base | P2 | 2024-2026 | 2152 | 27.8 | 3.88 | -0.4 | -0.079 | -0.845 |
| base | P2 | all | 3891 | 27.7 | 3.2 | -0.27 | -0.05 | -0.927 |
| up to 3 trades | P1 | 2017-2020 | 685 | 39.1 | 5.97 | 1.43 | 0.202 | -0.251 |
| up to 3 trades | P1 | 2021-2023 | 781 | 35.7 | 6.42 | 0.81 | 0.095 | -0.308 |
| up to 3 trades | P1 | 2024-2026 | 1990 | 31.1 | 10 | -0.78 | -0.093 | -0.383 |
| up to 3 trades | P1 | all | 3456 | 33.7 | 8.88 | 0.02 | 0.008 | -0.34 |
| up to 3 trades | P2 | 2017-2020 | 1989 | 26.2 | 2.4 | -0.22 | -0.016 | -1.101 |
| up to 3 trades | P2 | 2021-2023 | 2636 | 26.2 | 2.31 | -0.24 | -0.064 | -1.155 |
| up to 3 trades | P2 | 2024-2026 | 5909 | 26.5 | 3.32 | -0.48 | -0.104 | -0.956 |
| up to 3 trades | P2 | all | 10534 | 26.4 | 2.8 | -0.37 | -0.077 | -1.033 |
| 1R target | P1 | 2017-2020 | 387 | 51.9 | 6.01 | 1.14 | 0.149 | -0.31 |
| 1R target | P1 | 2021-2023 | 471 | 51.8 | 7.23 | 0.49 | 0.069 | -0.307 |
| 1R target | P1 | 2024-2026 | 1140 | 46.9 | 10 | -0.48 | -0.052 | -0.344 |
| 1R target | P1 | all | 1998 | 49 | 9.17 | 0.06 | 0.016 | -0.329 |
| 1R target | P2 | 2017-2020 | 752 | 28.7 | 2.67 | -0.18 | -0.011 | -1.029 |
| 1R target | P2 | 2021-2023 | 987 | 25.5 | 2.62 | -0.41 | -0.124 | -1.134 |
| 1R target | P2 | 2024-2026 | 2152 | 30.9 | 3.88 | -0.74 | -0.153 | -0.918 |
| 1R target | P2 | all | 3891 | 29.1 | 3.2 | -0.55 | -0.118 | -0.994 |
| hold to 11:00 | P1 | 2017-2020 | 387 | 41.6 | 6.01 | 1.97 | 0.254 | -0.207 |
| hold to 11:00 | P1 | 2021-2023 | 471 | 36.1 | 7.23 | 0.66 | 0.077 | -0.299 |
| hold to 11:00 | P1 | 2024-2026 | 1140 | 33.9 | 10 | -0.05 | -0.005 | -0.298 |
| hold to 11:00 | P1 | all | 1998 | 35.9 | 9.17 | 0.51 | 0.065 | -0.281 |
| hold to 11:00 | P2 | 2017-2020 | 752 | 29.8 | 2.67 | 0.09 | 0.054 | -0.965 |
| hold to 11:00 | P2 | 2021-2023 | 987 | 26.4 | 2.62 | -0.23 | -0.07 | -1.081 |
| hold to 11:00 | P2 | 2024-2026 | 2152 | 28 | 3.88 | -0.41 | -0.081 | -0.846 |
| hold to 11:00 | P2 | all | 3891 | 27.9 | 3.2 | -0.27 | -0.052 | -0.929 |
| pessimistic entry bar | P1 | 2017-2020 | 387 | 35.4 | 6.01 | 0.73 | 0.106 | -0.353 |
| pessimistic entry bar | P1 | 2021-2023 | 471 | 29.9 | 7.23 | -0.47 | -0.08 | -0.454 |
| pessimistic entry bar | P1 | 2024-2026 | 1140 | 23.8 | 10 | -2.44 | -0.257 | -0.547 |
| pessimistic entry bar | P1 | all | 1998 | 27.5 | 9.17 | -1.36 | -0.145 | -0.488 |
| pessimistic entry bar | P2 | 2017-2020 | 752 | 24.5 | 2.67 | -0.42 | -0.123 | -1.14 |
| pessimistic entry bar | P2 | 2021-2023 | 987 | 21.4 | 2.62 | -0.69 | -0.236 | -1.245 |
| pessimistic entry bar | P2 | 2024-2026 | 2152 | 22.6 | 3.88 | -1.09 | -0.208 | -0.972 |
| pessimistic entry bar | P2 | all | 3891 | 22.7 | 3.2 | -0.86 | -0.198 | -1.074 |
| no 10% risk cap | P1 | 2017-2020 | 387 | 38.8 | 6.01 | 1.47 | 0.194 | -0.253 |
| no 10% risk cap | P1 | 2021-2023 | 471 | 34.8 | 7.23 | 0.45 | 0.058 | -0.3 |
| no 10% risk cap | P1 | 2024-2026 | 1140 | 31.5 | 11.69 | -1.12 | -0.074 | -0.313 |
| no 10% risk cap | P1 | all | 1998 | 33.7 | 9.17 | -0.25 | 0.009 | -0.298 |
| no 10% risk cap | P2 | 2017-2020 | 752 | 29 | 2.67 | 0.02 | 0.056 | -0.962 |
| no 10% risk cap | P2 | 2021-2023 | 987 | 26.1 | 2.62 | -0.28 | -0.073 | -1.082 |
| no 10% risk cap | P2 | 2024-2026 | 2152 | 27.9 | 3.88 | -0.46 | -0.075 | -0.833 |
| no 10% risk cap | P2 | all | 3891 | 27.7 | 3.2 | -0.32 | -0.049 | -0.921 |

Exit reasons (P1 base): stop 1120, target 670, time 145, gap stop 63


$13k account, 1% risk, base rules, 2017-2026:

| entry | slip % | trades | end $ | CAGR % | MaxDD % |
|---|---|---|---|---|---|
| P1 | 0.3 | 1998 | 4015 | -11.2 | -85.2 |
| P1 | 0.6 | 1998 | 649 | -26.1 | -95.6 |
| P2 | 0.3 | 3891 | 98 | -38.9 | -99.2 |
| P2 | 0.6 | 3891 | 99 | -38.9 | -99.2 |

**Reading (pre-market follow-up).** Moving the trade into the pre-market and stopping on the prior one-minute bar's low does not make it work.
- **New-high breakout (P1).**
  - **Gross edge:** +0.25R a trade in 2017-20, +0.09R in 2021-23 and about 0 in 2024-26, before costs. The edge has disappeared as the style became popular.
  - **Net of 0.3% slippage:** +0.08R, then -0.05R, then -0.11R.
  - **Account:** the 2017-26 account lost 11% a year.
- **Micro pullback (P2)** has the tightest stops: about a 3% median, as intended. Its gross edge is about zero, and with risk that small even a 0.3% spread costs about 0.3R per trade, so it loses 0.3-0.4R per trade.
- **Other variants:**
  - **Removing the 10% stop cap** leaves the true prior-bar low as the stop; the cap was binding on 45% of breakouts. It is slightly worse.
  - **Taking up to 3 trades per stock-day, a 1R target, or holding to 11:00** does not change the result.

**Caveats.**
- **Candidate days come from the daily bars.** A stock that spiked pre-market but never got 20% above the prior close in the regular session (or opened less than 10% up) may be missing. Those are mostly faders, so the gap likely flatters these results.
- **Order types.** Pre-market stop orders are not accepted at many brokers. In practice the stop is a manual exit into a wide spread.
