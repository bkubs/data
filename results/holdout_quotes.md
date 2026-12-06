> **INVALID: lookahead bug.** These results used whole-day spread/depth/trade-count normalizers (future information). With causal features the edge disappears. See README, "Retraction".

# Holdout result: quote model (2026-09-01 .. 2026-12-04)

Run 2026-12-06 20:12, once, per `holdout_plan_quotes.md`. 66 days, 17 tickers, 2,410,821 snapshots.


## k = 1.0

**k=1.0: 14586 trades (13.0/ticker/day), net/trade 1.27 bp, daily t 3.48, positive days 70% -> PASS**

| ticker | n | net_bp |
|---|---|---|
| MPWR | 70 | -30.04 |
| APP | 137 | -18.77 |
| OKLO | 532 | -9.41 |
| GEV | 125 | -7.65 |
| LLY | 262 | -7.4 |
| META | 678 | -2.51 |
| AVGO | 854 | 0.54 |
| AAPL | 1476 | 1.01 |
| MSFT | 919 | 1.41 |
| AMZN | 1278 | 1.54 |
| TSLA | 971 | 1.55 |
| GOOGL | 1291 | 1.76 |
| NFLX | 1258 | 2.51 |
| IONQ | 1226 | 3.64 |
| CRWV | 1184 | 4.33 |
| INTC | 1653 | 4.68 |
| QBTS | 672 | 4.95 |

| hr | n | net_bp |
|---|---|---|
| 9 | 3150 | 2.86 |
| 10 | 6294 | 1.97 |
| 11 | 5142 | -0.56 |

| side | n | net_bp |
|---|---|---|
| long | 7885 | 1.26 |
| short | 6701 | 1.28 |

| month | n | net_bp |
|---|---|---|
| 2026-09 | 4869 | 0.83 |
| 2026-10 | 4462 | 1.71 |
| 2026-11 | 4286 | 0.98 |
| 2026-12 | 969 | 2.76 |


## k = 1.5

**k=1.5: 7786 trades (6.9/ticker/day), net/trade 3.01 bp, daily t 5.80, positive days 76% -> PASS**

| ticker | n | net_bp |
|---|---|---|
| MPWR | 22 | -27.19 |
| APP | 56 | -18.71 |
| GEV | 52 | -8.44 |
| LLY | 99 | -6.97 |
| META | 290 | -2.88 |
| OKLO | 211 | -0.96 |
| AVGO | 401 | 1.0 |
| AAPL | 916 | 1.35 |
| IONQ | 807 | 2.44 |
| MSFT | 345 | 2.5 |
| TSLA | 501 | 3.1 |
| AMZN | 623 | 3.41 |
| GOOGL | 672 | 4.12 |
| QBTS | 286 | 5.0 |
| NFLX | 588 | 5.31 |
| INTC | 1181 | 6.03 |
| CRWV | 736 | 6.34 |

| hr | n | net_bp |
|---|---|---|
| 9 | 2219 | 5.46 |
| 10 | 3487 | 3.23 |
| 11 | 2080 | 0.03 |

| side | n | net_bp |
|---|---|---|
| short | 3605 | 2.6 |
| long | 4181 | 3.37 |

| month | n | net_bp |
|---|---|---|
| 2026-09 | 2622 | 2.06 |
| 2026-10 | 2271 | 3.45 |
| 2026-11 | 2359 | 3.73 |
| 2026-12 | 534 | 2.63 |
