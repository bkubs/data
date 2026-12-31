# Qullamaggie-style replication

## A. Daily

| version | setup | bound | exit | period | market | trades | net_% | excess_% | t | win | avg_win_% | avg_loss_% | profit_factor | avg_R | pct_5R | pct_10R | top1pct_share_of_pnl | median_hold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| daily | BO | conservative | M10 | explore | all | 2148 | -0.7 | -1.54 | -5.57 | 0.351 | 8.9 | -5.9 | 0.82 | -0.07 | 1.3 | 0.2 |  | 4 |
| daily | BO | conservative | M10 | validate | all | 1262 | -1.86 | -1.92 | -7.9 | 0.316 | 6.5 | -5.7 | 0.52 | -0.25 | 0.7 | 0.0 |  | 3 |
| daily | BO | conservative | M10 | explore | switch on | 1364 | -0.34 | -1.12 | -4.02 | 0.369 | 9.3 | -6.0 | 0.91 | -0.02 | 1.5 | 0.3 |  | 4 |
| daily | BO | conservative | M10 | validate | switch on | 545 | -1.67 | -1.81 | -5.83 | 0.29 | 8.3 | -5.7 | 0.59 | -0.24 | 1.1 | 0.0 |  | 3 |
| daily | BO | conservative | M20 | explore | all | 2063 | -0.7 | -1.68 | -5.36 | 0.346 | 9.1 | -5.9 | 0.82 | -0.07 | 2.1 | 0.4 |  | 4 |
| daily | BO | conservative | M20 | validate | all | 1219 | -2.0 | -2.01 | -6.61 | 0.315 | 6.0 | -5.7 | 0.49 | -0.28 | 0.6 | 0.1 |  | 4 |
| daily | BO | conservative | M20 | explore | switch on | 1300 | -0.25 | -1.21 | -4.1 | 0.364 | 9.8 | -6.0 | 0.93 | -0.0 | 2.4 | 0.6 |  | 4 |
| daily | BO | conservative | M20 | validate | switch on | 525 | -1.83 | -1.9 | -5.37 | 0.288 | 7.7 | -5.7 | 0.55 | -0.27 | 1.0 | 0.2 |  | 3 |
| daily | BO | optimistic | M10 | explore | all | 2022 | -0.09 | -0.97 | -3.5 | 0.392 | 8.9 | -5.9 | 0.97 | 0.02 | 1.5 | 0.1 |  | 4 |
| daily | BO | optimistic | M10 | validate | all | 1177 | -1.34 | -1.37 | -4.79 | 0.358 | 6.5 | -5.7 | 0.63 | -0.16 | 0.9 | 0.0 |  | 4 |
| daily | BO | optimistic | M10 | explore | switch on | 1289 | 0.23 | -0.55 | -2.97 | 0.409 | 9.3 | -6.0 | 1.07 | 0.07 | 1.8 | 0.2 | 3.16 | 4 |
| daily | BO | optimistic | M10 | validate | switch on | 509 | -1.21 | -1.39 | -3.09 | 0.322 | 8.3 | -5.7 | 0.69 | -0.16 | 1.2 | 0.0 |  | 4 |
| daily | BO | optimistic | M20 | explore | all | 1940 | -0.14 | -1.16 | -3.64 | 0.387 | 8.9 | -5.8 | 0.96 | 0.01 | 2.4 | 0.4 |  | 4 |
| daily | BO | optimistic | M20 | validate | all | 1135 | -1.51 | -1.49 | -4.25 | 0.357 | 6.0 | -5.6 | 0.59 | -0.19 | 0.6 | 0.1 |  | 4 |
| daily | BO | optimistic | M20 | explore | switch on | 1225 | 0.26 | -0.7 | -3.22 | 0.405 | 9.5 | -6.0 | 1.07 | 0.07 | 2.5 | 0.7 | 3.47 | 4 |
| daily | BO | optimistic | M20 | validate | switch on | 489 | -1.4 | -1.5 | -2.97 | 0.321 | 7.6 | -5.7 | 0.64 | -0.19 | 1.0 | 0.2 |  | 4 |
| daily | EP | exact | M10 | explore | all | 240 | -0.11 | -1.2 | -1.08 | 0.417 | 7.5 | -5.5 | 0.97 | 0.19 | 2.1 | 0.4 |  | 4 |
| daily | EP | exact | M10 | validate | all | 308 | -0.08 | -0.32 | -2.09 | 0.468 | 5.6 | -5.0 | 0.97 | 0.04 | 1.6 | 0.0 |  | 4 |
| daily | EP | exact | M10 | explore | switch on | 150 | 0.14 | -0.75 | -0.68 | 0.46 | 5.9 | -4.7 | 1.06 | 0.12 | 1.3 | 0.0 | 1.34 | 4 |
| daily | EP | exact | M10 | validate | switch on | 101 | -0.63 | -1.17 | -2.68 | 0.446 | 4.8 | -5.0 | 0.77 | 0.02 | 2.0 | 0.0 |  | 4 |
| daily | EP | exact | M20 | explore | all | 240 | 0.01 | -1.45 | -1.01 | 0.412 | 7.8 | -5.5 | 1.0 | 0.15 | 2.5 | 0.8 | 77.99 | 4 |
| daily | EP | exact | M20 | validate | all | 308 | -0.16 | -0.47 | -2.09 | 0.461 | 5.5 | -5.0 | 0.94 | 0.03 | 1.0 | 0.0 |  | 4 |
| daily | EP | exact | M20 | explore | switch on | 150 | 0.35 | -0.65 | -0.65 | 0.453 | 6.4 | -4.7 | 1.14 | 0.11 | 2.0 | 0.7 | 1.75 | 4 |
| daily | EP | exact | M20 | validate | switch on | 101 | -1.17 | -1.26 | -2.66 | 0.446 | 3.6 | -5.0 | 0.58 | -0.04 | 1.0 | 0.0 |  | 4 |
| daily | PS | conservative | COVER | explore | all | 327 | 2.42 | 1.63 | 1.43 | 0.59 | 16.9 | -18.4 | 1.32 | 0.09 | 0.0 | 0.0 | 0.23 | 4 |
| daily | PS | conservative | COVER | validate | all | 107 | 0.98 | 1.03 | 0.65 | 0.523 | 19.0 | -18.8 | 1.11 | -0.01 | 0.9 | 0.0 | 0.74 | 4 |
| daily | PS | conservative | COVER | explore | switch on | 199 | 1.01 | 0.94 | 0.39 | 0.553 | 15.6 | -17.0 | 1.13 | 0.01 | 0.0 | 0.0 | 0.27 | 6 |
| daily | PS | conservative | COVER | validate | switch on | 52 | -1.19 | -1.55 | -1.27 | 0.481 | 17.7 | -18.7 | 0.88 | -0.11 | 0.0 | 0.0 |  | 5 |
| daily | PS | optimistic | COVER | explore | all | 318 | 3.46 | 2.9 | 1.81 | 0.623 | 16.6 | -18.2 | 1.5 | 0.14 | 0.0 | 0.0 | 0.17 | 5 |
| daily | PS | optimistic | COVER | validate | all | 106 | 1.01 | 1.2 | 0.59 | 0.538 | 19.0 | -19.9 | 1.11 | 0.0 | 0.9 | 0.0 | 0.73 | 5 |
| daily | PS | optimistic | COVER | explore | switch on | 196 | 2.31 | 2.39 | 0.55 | 0.592 | 15.6 | -16.9 | 1.33 | 0.09 | 0.0 | 0.0 | 0.12 | 6 |
| daily | PS | optimistic | COVER | validate | switch on | 52 | -1.42 | -1.67 | -1.4 | 0.481 | 17.7 | -19.2 | 0.86 | -0.14 | 0.0 | 0.0 |  | 5 |
| daily | RANDOM | exact | M10 | explore | all | 5944 | -0.5 | -0.87 | -5.53 | 0.267 | 8.9 | -3.9 | 0.83 | 0.06 | 3.6 | 1.3 |  | 1 |
| daily | RANDOM | exact | M10 | validate | all | 3094 | -0.89 | -0.86 | -4.5 | 0.258 | 6.9 | -3.6 | 0.66 | -0.17 | 2.6 | 0.8 |  | 1 |
| daily | RANDOM | exact | M10 | explore | switch on | 3388 | -0.55 | -0.93 | -5.27 | 0.265 | 8.9 | -4.0 | 0.81 | 0.06 | 3.4 | 1.4 |  | 1 |
| daily | RANDOM | exact | M10 | validate | switch on | 1335 | -0.74 | -0.99 | -4.18 | 0.239 | 8.2 | -3.6 | 0.73 | -0.15 | 2.4 | 1.0 |  | 1 |
| daily | RANDOM | exact | M20 | explore | all | 5405 | -0.51 | -1.0 | -5.52 | 0.262 | 9.2 | -4.0 | 0.83 | 0.05 | 3.8 | 1.3 |  | 1 |
| daily | RANDOM | exact | M20 | validate | all | 2886 | -1.0 | -0.95 | -4.68 | 0.255 | 6.7 | -3.6 | 0.63 | -0.17 | 2.8 | 1.0 |  | 1 |
| daily | RANDOM | exact | M20 | explore | switch on | 3051 | -0.59 | -1.07 | -4.84 | 0.258 | 9.1 | -4.0 | 0.8 | 0.05 | 3.8 | 1.3 |  | 1 |
| daily | RANDOM | exact | M20 | validate | switch on | 1248 | -0.87 | -1.1 | -4.49 | 0.24 | 7.8 | -3.6 | 0.68 | -0.16 | 3.0 | 1.0 |  | 1 |


## B. Intraday

| version | setup | bound | exit | period | market | trades | net_% | excess_% | t | win | avg_win_% | avg_loss_% | profit_factor | avg_R | pct_5R | pct_10R | top1pct_share_of_pnl | median_hold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| intraday | BO | exact | M10 | explore | all | 670 | 2.55 | 2.16 | 0.73 | 0.257 | 23.7 | -4.7 | 1.72 | 0.4 | 5.8 | 1.9 | 1.18 | 1 |
| intraday | BO | exact | M10 | validate | all | 357 | -1.68 | -1.97 | -2.31 | 0.232 | 8.6 | -4.8 | 0.54 | -0.3 | 3.1 | 0.8 |  | 1 |
| intraday | BO | exact | M10 | explore | switch on | 358 | 0.7 | 0.54 | -0.81 | 0.251 | 17.9 | -5.1 | 1.19 | 0.23 | 6.7 | 2.0 | 1.02 | 1 |
| intraday | BO | exact | M10 | validate | switch on | 135 | -1.0 | -1.01 | -1.06 | 0.252 | 12.3 | -5.5 | 0.76 | -0.03 | 5.9 | 1.5 |  | 1 |
| intraday | BO | exact | M20 | explore | all | 645 | 3.49 | 2.96 | 0.85 | 0.254 | 27.8 | -4.8 | 1.98 | 0.57 | 7.0 | 2.6 | 1.14 | 1 |
| intraday | BO | exact | M20 | validate | all | 352 | -1.9 | -2.28 | -2.71 | 0.227 | 7.9 | -4.8 | 0.49 | -0.29 | 2.0 | 1.1 |  | 1 |
| intraday | BO | exact | M20 | explore | switch on | 341 | 1.59 | 1.23 | 0.04 | 0.246 | 22.1 | -5.1 | 1.41 | 0.49 | 9.1 | 2.9 | 0.83 | 1 |
| intraday | BO | exact | M20 | validate | switch on | 133 | -1.22 | -1.39 | -1.91 | 0.241 | 12.2 | -5.5 | 0.71 | 0.11 | 3.0 | 2.3 |  | 1 |
| intraday | EP | exact | M10 | explore | all | 417 | -0.01 | -0.22 | -1.37 | 0.376 | 8.9 | -5.4 | 1.0 | 0.03 | 2.2 | 0.2 |  | 3 |
| intraday | EP | exact | M10 | validate | all | 192 | -0.68 | -1.06 | -1.91 | 0.292 | 9.9 | -5.1 | 0.81 | -0.04 | 2.6 | 1.0 |  | 4 |
| intraday | EP | exact | M10 | explore | switch on | 214 | 0.43 | -0.06 | -1.06 | 0.402 | 8.9 | -5.3 | 1.14 | 0.13 | 2.3 | 0.5 | 1.7 | 4 |
| intraday | EP | exact | M10 | validate | switch on | 99 | -0.24 | -0.15 | -0.72 | 0.303 | 11.0 | -5.1 | 0.93 | -0.01 | 3.0 | 1.0 |  | 4 |
| intraday | EP | exact | M20 | explore | all | 417 | 0.41 | -0.06 | -1.53 | 0.374 | 10.0 | -5.4 | 1.12 | 0.13 | 3.4 | 1.0 | 1.74 | 3 |
| intraday | EP | exact | M20 | validate | all | 192 | -0.73 | -1.08 | -2.07 | 0.292 | 9.8 | -5.1 | 0.8 | -0.08 | 2.6 | 0.5 |  | 4 |
| intraday | EP | exact | M20 | explore | switch on | 214 | 1.17 | 0.37 | -0.84 | 0.397 | 10.9 | -5.3 | 1.37 | 0.27 | 4.2 | 1.4 | 0.73 | 4 |
| intraday | EP | exact | M20 | validate | switch on | 99 | -0.08 | -0.1 | -0.75 | 0.303 | 11.6 | -5.1 | 0.98 | -0.01 | 4.0 | 1.0 |  | 4 |
| intraday | PS | exact | COVER | explore | all | 362 | 3.45 | 3.7 | 3.13 | 0.307 | 27.8 | -7.3 | 1.68 | 0.53 | 7.7 | 0.8 | 0.15 | 1 |
| intraday | PS | exact | COVER | validate | all | 193 | 3.11 | 3.2 | 3.83 | 0.352 | 26.5 | -9.6 | 1.5 | 0.37 | 5.7 | 0.5 | 0.13 | 1 |
| intraday | PS | exact | COVER | explore | switch on | 183 | 3.59 | 3.72 | 2.05 | 0.322 | 25.7 | -6.9 | 1.77 | 0.71 | 8.2 | 1.1 | 0.11 | 1 |
| intraday | PS | exact | COVER | validate | switch on | 108 | 2.76 | 2.65 | 1.58 | 0.324 | 26.1 | -8.4 | 1.48 | 0.25 | 5.6 | 0.0 | 0.25 | 1 |
| intraday | RANDOM | exact | M10 | explore | all | 2810 | 0.4 | 0.33 | 0.58 | 0.16 | 16.4 | -2.7 | 1.18 | 0.08 | 4.9 | 2.7 | 3.29 | 0 |
| intraday | RANDOM | exact | M10 | validate | all | 1470 | -0.97 | -1.12 | -3.25 | 0.144 | 9.7 | -2.8 | 0.59 | -0.25 | 3.9 | 1.6 |  | 0 |
| intraday | RANDOM | exact | M10 | explore | switch on | 1465 | 0.87 | 0.89 | 0.54 | 0.158 | 19.4 | -2.6 | 1.4 | 0.26 | 5.2 | 2.7 | 1.84 | 0 |
| intraday | RANDOM | exact | M10 | validate | switch on | 637 | -1.36 | -1.22 | -3.69 | 0.126 | 8.6 | -2.8 | 0.44 | -0.55 | 3.3 | 1.4 |  | 0 |
| intraday | RANDOM | exact | M20 | explore | all | 2620 | 0.63 | 0.52 | 0.61 | 0.158 | 18.3 | -2.7 | 1.28 | 0.22 | 4.6 | 2.7 | 2.67 | 0 |
| intraday | RANDOM | exact | M20 | validate | all | 1398 | -1.09 | -1.24 | -3.6 | 0.134 | 9.8 | -2.8 | 0.55 | -0.38 | 3.3 | 1.7 |  | 0 |
| intraday | RANDOM | exact | M20 | explore | switch on | 1342 | 1.3 | 1.24 | 0.59 | 0.156 | 22.6 | -2.7 | 1.58 | 0.53 | 5.0 | 3.1 | 1.67 | 0 |
| intraday | RANDOM | exact | M20 | validate | switch on | 610 | -1.37 | -1.24 | -3.6 | 0.118 | 9.7 | -2.8 | 0.46 | -0.61 | 2.6 | 1.3 |  | 0 |


## Portfolio (daily, M10)

| setup | bound | switch | period | risk_per_trade_% | trades_taken | CAGR_% | maxDD_realized_% | QQQ_CAGR_% | QQQ_maxDD_% | SPY_CAGR_% |
|---|---|---|---|---|---|---|---|---|---|---|
| BO | conservative | True | explore | 0.5 | 1007 | -15.1 | -49.8 | 26.9 | -28.6 | 17.5 |
| BO | conservative | True | validate | 0.5 | 399 | -28.6 | -53.4 | 2.2 | -34.8 | 1.6 |
| BO | conservative | True | explore | 1.0 | 1007 | -27.1 | -73.7 | 26.9 | -28.6 | 17.5 |
| BO | conservative | True | validate | 1.0 | 399 | -47.4 | -76.9 | 2.2 | -34.8 | 1.6 |
| BO | conservative | False | explore | 0.5 | 1547 | -31.7 | -79.0 | 26.9 | -28.6 | 17.5 |
| BO | conservative | False | validate | 0.5 | 856 | -52.3 | -79.7 | 2.2 | -34.8 | 1.6 |
| BO | conservative | False | explore | 1.0 | 1547 | -52.1 | -95.1 | 26.9 | -28.6 | 17.5 |
| BO | conservative | False | validate | 1.0 | 856 | -76.0 | -95.4 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | True | explore | 0.5 | 924 | -7.9 | -35.9 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | True | validate | 0.5 | 364 | -21.9 | -44.5 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | True | explore | 1.0 | 924 | -15.2 | -58.4 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | True | validate | 1.0 | 364 | -38.4 | -68.4 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | False | explore | 0.5 | 1401 | -17.8 | -58.0 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | False | validate | 0.5 | 753 | -37.4 | -65.0 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | False | explore | 1.0 | 1401 | -31.9 | -81.3 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | False | validate | 1.0 | 753 | -59.8 | -87.0 | 2.2 | -34.8 | 1.6 |
| EP | exact | True | explore | 0.5 | 130 | 2.0 | -7.1 | 26.9 | -28.6 | 17.5 |
| EP | exact | True | validate | 0.5 | 97 | -1.6 | -6.0 | 2.2 | -34.8 | 1.6 |
| EP | exact | True | explore | 1.0 | 130 | 2.7 | -12.0 | 26.9 | -28.6 | 17.5 |
| EP | exact | True | validate | 1.0 | 97 | -2.8 | -10.7 | 2.2 | -34.8 | 1.6 |
| EP | exact | False | explore | 0.5 | 207 | 4.2 | -10.4 | 26.9 | -28.6 | 17.5 |
| EP | exact | False | validate | 0.5 | 257 | -6.1 | -16.8 | 2.2 | -34.8 | 1.6 |
| EP | exact | False | explore | 1.0 | 207 | 5.6 | -18.1 | 26.9 | -28.6 | 17.5 |
| EP | exact | False | validate | 1.0 | 257 | -10.8 | -29.3 | 2.2 | -34.8 | 1.6 |
