# Qullamaggie-style replication

## A. Daily

| version | setup | bound | exit | period | market | trades | net_% | excess_% | t | win | avg_win_% | avg_loss_% | profit_factor | avg_R | pct_5R | pct_10R | top1pct_share_of_pnl | median_hold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| daily | BO | conservative | M10 | explore | all | 3619 | -0.65 | -1.42 | -5.4 | 0.353 | 8.7 | -5.7 | 0.83 | -0.05 | 1.5 | 0.3 |  | 4 |
| daily | BO | conservative | M10 | validate | all | 2068 | -1.89 | -1.85 | -6.97 | 0.306 | 6.4 | -5.5 | 0.51 | -0.26 | 0.6 | 0.0 |  | 3 |
| daily | BO | conservative | M10 | explore | switch on | 2417 | -0.45 | -1.12 | -4.26 | 0.361 | 9.0 | -5.8 | 0.88 | -0.03 | 1.6 | 0.3 |  | 4 |
| daily | BO | conservative | M10 | validate | switch on | 959 | -1.55 | -1.72 | -5.58 | 0.284 | 8.4 | -5.5 | 0.61 | -0.23 | 1.0 | 0.0 |  | 3 |
| daily | BO | conservative | M20 | explore | all | 3619 | -0.69 | -1.58 | -5.37 | 0.35 | 8.6 | -5.7 | 0.81 | -0.06 | 2.0 | 0.4 |  | 4 |
| daily | BO | conservative | M20 | validate | all | 2068 | -2.0 | -1.89 | -6.36 | 0.301 | 6.1 | -5.5 | 0.48 | -0.29 | 0.7 | 0.0 |  | 3 |
| daily | BO | conservative | M20 | explore | switch on | 2417 | -0.49 | -1.31 | -4.61 | 0.358 | 8.9 | -5.7 | 0.87 | -0.04 | 2.1 | 0.5 |  | 4 |
| daily | BO | conservative | M20 | validate | switch on | 959 | -1.65 | -1.71 | -5.49 | 0.278 | 8.2 | -5.5 | 0.58 | -0.26 | 1.0 | 0.1 |  | 3 |
| daily | BO | optimistic | M10 | explore | all | 3619 | -0.13 | -0.93 | -3.49 | 0.39 | 8.7 | -5.8 | 0.96 | 0.03 | 1.8 | 0.3 |  | 4 |
| daily | BO | optimistic | M10 | validate | all | 2068 | -1.44 | -1.34 | -4.66 | 0.349 | 6.4 | -5.6 | 0.61 | -0.18 | 0.8 | 0.0 |  | 4 |
| daily | BO | optimistic | M10 | explore | switch on | 2417 | 0.1 | -0.6 | -2.37 | 0.399 | 9.0 | -5.8 | 1.03 | 0.06 | 1.9 | 0.3 | 7.26 | 4 |
| daily | BO | optimistic | M10 | validate | switch on | 959 | -1.05 | -1.24 | -3.36 | 0.32 | 8.6 | -5.6 | 0.72 | -0.15 | 1.1 | 0.0 |  | 4 |
| daily | BO | optimistic | M20 | explore | all | 3619 | -0.23 | -1.14 | -3.8 | 0.387 | 8.5 | -5.7 | 0.93 | 0.01 | 2.3 | 0.4 |  | 4 |
| daily | BO | optimistic | M20 | validate | all | 2068 | -1.59 | -1.4 | -4.49 | 0.342 | 6.1 | -5.6 | 0.57 | -0.22 | 0.8 | 0.0 |  | 4 |
| daily | BO | optimistic | M20 | explore | switch on | 2417 | -0.03 | -0.85 | -3.15 | 0.396 | 8.7 | -5.8 | 0.99 | 0.04 | 2.3 | 0.5 |  | 4 |
| daily | BO | optimistic | M20 | validate | switch on | 959 | -1.18 | -1.23 | -3.33 | 0.314 | 8.3 | -5.5 | 0.69 | -0.19 | 1.1 | 0.1 |  | 4 |
| daily | EP | exact | M10 | explore | all | 240 | -0.11 | -1.2 | -1.08 | 0.417 | 7.5 | -5.5 | 0.97 | 0.19 | 2.1 | 0.4 |  | 4 |
| daily | EP | exact | M10 | validate | all | 308 | -0.08 | -0.32 | -2.09 | 0.468 | 5.6 | -5.0 | 0.97 | 0.04 | 1.6 | 0.0 |  | 4 |
| daily | EP | exact | M10 | explore | switch on | 150 | 0.14 | -0.75 | -0.68 | 0.46 | 5.9 | -4.7 | 1.06 | 0.12 | 1.3 | 0.0 | 1.34 | 4 |
| daily | EP | exact | M10 | validate | switch on | 101 | -0.63 | -1.17 | -2.68 | 0.446 | 4.8 | -5.0 | 0.77 | 0.02 | 2.0 | 0.0 |  | 4 |
| daily | EP | exact | M20 | explore | all | 240 | 0.01 | -1.45 | -1.01 | 0.412 | 7.8 | -5.5 | 1.0 | 0.15 | 2.5 | 0.8 | 77.99 | 4 |
| daily | EP | exact | M20 | validate | all | 308 | -0.16 | -0.47 | -2.09 | 0.461 | 5.5 | -5.0 | 0.94 | 0.03 | 1.0 | 0.0 |  | 4 |
| daily | EP | exact | M20 | explore | switch on | 150 | 0.35 | -0.65 | -0.65 | 0.453 | 6.4 | -4.7 | 1.14 | 0.11 | 2.0 | 0.7 | 1.75 | 4 |
| daily | EP | exact | M20 | validate | switch on | 101 | -1.17 | -1.26 | -2.66 | 0.446 | 3.6 | -5.0 | 0.58 | -0.04 | 1.0 | 0.0 |  | 4 |
| daily | PS | conservative | COVER | explore | all | 390 | 2.8 | 2.1 | 1.59 | 0.592 | 16.7 | -17.5 | 1.39 | 0.09 | 0.0 | 0.0 | 0.17 | 4 |
| daily | PS | conservative | COVER | validate | all | 129 | 0.36 | 0.28 | 0.42 | 0.512 | 18.6 | -18.7 | 1.04 | -0.04 | 0.8 | 0.0 | 1.67 | 4 |
| daily | PS | conservative | COVER | explore | switch on | 245 | 1.57 | 1.51 | 0.2 | 0.559 | 15.3 | -15.8 | 1.23 | 0.02 | 0.0 | 0.0 | 0.27 | 5 |
| daily | PS | conservative | COVER | validate | switch on | 60 | -0.84 | -1.0 | -1.08 | 0.483 | 17.1 | -17.6 | 0.91 | -0.13 | 0.0 | 0.0 |  | 4 |
| daily | PS | optimistic | COVER | explore | all | 390 | 3.97 | 3.3 | 2.01 | 0.623 | 16.7 | -17.0 | 1.62 | 0.15 | 0.0 | 0.0 | 0.12 | 5 |
| daily | PS | optimistic | COVER | validate | all | 129 | 1.52 | 1.58 | 0.74 | 0.543 | 19.3 | -19.5 | 1.17 | 0.01 | 0.8 | 0.0 | 0.4 | 4 |
| daily | PS | optimistic | COVER | explore | switch on | 245 | 2.66 | 2.68 | 0.35 | 0.592 | 15.3 | -15.6 | 1.42 | 0.08 | 0.0 | 0.0 | 0.16 | 6 |
| daily | PS | optimistic | COVER | validate | switch on | 60 | -1.04 | -1.1 | -1.23 | 0.483 | 17.1 | -18.0 | 0.89 | -0.16 | 0.0 | 0.0 |  | 4 |
| daily | RANDOM | exact | M10 | explore | all | 9022 | -0.56 | -0.9 | -5.83 | 0.26 | 8.8 | -3.9 | 0.8 | 0.07 | 3.5 | 1.3 |  | 1 |
| daily | RANDOM | exact | M10 | validate | all | 4622 | -0.94 | -0.86 | -4.88 | 0.249 | 6.8 | -3.5 | 0.64 | -0.17 | 2.6 | 0.8 |  | 1 |
| daily | RANDOM | exact | M10 | explore | switch on | 5419 | -0.62 | -0.93 | -5.59 | 0.258 | 8.8 | -3.9 | 0.78 | 0.06 | 3.4 | 1.3 |  | 1 |
| daily | RANDOM | exact | M10 | validate | switch on | 2109 | -0.8 | -0.97 | -4.87 | 0.238 | 7.7 | -3.5 | 0.7 | -0.13 | 2.6 | 1.0 |  | 1 |
| daily | RANDOM | exact | M20 | explore | all | 9022 | -0.56 | -1.01 | -5.99 | 0.256 | 9.0 | -3.8 | 0.81 | 0.06 | 3.6 | 1.4 |  | 1 |
| daily | RANDOM | exact | M20 | validate | all | 4622 | -1.05 | -0.95 | -5.07 | 0.244 | 6.5 | -3.5 | 0.6 | -0.21 | 2.8 | 0.9 |  | 1 |
| daily | RANDOM | exact | M20 | explore | switch on | 5419 | -0.64 | -1.05 | -5.41 | 0.253 | 8.9 | -3.9 | 0.78 | 0.03 | 3.5 | 1.3 |  | 1 |
| daily | RANDOM | exact | M20 | validate | switch on | 2109 | -0.94 | -1.06 | -4.96 | 0.235 | 7.3 | -3.5 | 0.64 | -0.17 | 2.9 | 1.1 |  | 1 |


## B. Intraday

| version | setup | bound | exit | period | market | trades | net_% | excess_% | t | win | avg_win_% | avg_loss_% | profit_factor | avg_R | pct_5R | pct_10R | top1pct_share_of_pnl | median_hold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| intraday | BO | exact | M10 | explore | all | 968 | 3.78 | 3.33 | 0.74 | 0.26 | 27.7 | -4.6 | 2.1 | 0.57 | 6.1 | 2.2 | 1.13 | 1 |
| intraday | BO | exact | M10 | validate | all | 459 | -1.91 | -2.13 | -2.98 | 0.211 | 8.4 | -4.7 | 0.48 | -0.37 | 2.8 | 0.7 |  | 1 |
| intraday | BO | exact | M10 | explore | switch on | 545 | 0.47 | 0.23 | -1.19 | 0.257 | 15.7 | -4.8 | 1.13 | 0.26 | 7.0 | 2.2 | 1.56 | 1 |
| intraday | BO | exact | M10 | validate | switch on | 176 | -1.42 | -1.4 | -1.9 | 0.227 | 11.9 | -5.3 | 0.66 | -0.16 | 5.1 | 1.1 |  | 1 |
| intraday | BO | exact | M20 | explore | all | 968 | 5.07 | 4.48 | 0.81 | 0.257 | 33.1 | -4.6 | 2.47 | 0.8 | 6.3 | 2.6 | 1.11 | 1 |
| intraday | BO | exact | M20 | validate | all | 459 | -2.12 | -2.42 | -3.49 | 0.211 | 7.5 | -4.7 | 0.43 | -0.36 | 2.0 | 0.9 |  | 1 |
| intraday | BO | exact | M20 | explore | switch on | 545 | 1.22 | 0.81 | -0.55 | 0.253 | 18.9 | -4.8 | 1.34 | 0.55 | 7.7 | 2.9 | 1.09 | 1 |
| intraday | BO | exact | M20 | validate | switch on | 176 | -1.61 | -1.72 | -2.71 | 0.227 | 11.1 | -5.3 | 0.61 | -0.05 | 2.8 | 1.7 |  | 1 |
| intraday | EP | exact | M10 | explore | all | 417 | -0.01 | -0.22 | -1.37 | 0.376 | 8.9 | -5.4 | 1.0 | 0.03 | 2.2 | 0.2 |  | 3 |
| intraday | EP | exact | M10 | validate | all | 192 | -0.68 | -1.06 | -1.91 | 0.292 | 9.9 | -5.1 | 0.81 | -0.04 | 2.6 | 1.0 |  | 4 |
| intraday | EP | exact | M10 | explore | switch on | 214 | 0.43 | -0.06 | -1.06 | 0.402 | 8.9 | -5.3 | 1.14 | 0.13 | 2.3 | 0.5 | 1.7 | 4 |
| intraday | EP | exact | M10 | validate | switch on | 99 | -0.24 | -0.15 | -0.72 | 0.303 | 11.0 | -5.1 | 0.93 | -0.01 | 3.0 | 1.0 |  | 4 |
| intraday | EP | exact | M20 | explore | all | 417 | 0.41 | -0.06 | -1.53 | 0.374 | 10.0 | -5.4 | 1.12 | 0.13 | 3.4 | 1.0 | 1.74 | 3 |
| intraday | EP | exact | M20 | validate | all | 192 | -0.73 | -1.08 | -2.07 | 0.292 | 9.8 | -5.1 | 0.8 | -0.08 | 2.6 | 0.5 |  | 4 |
| intraday | EP | exact | M20 | explore | switch on | 214 | 1.17 | 0.37 | -0.84 | 0.397 | 10.9 | -5.3 | 1.37 | 0.27 | 4.2 | 1.4 | 0.73 | 4 |
| intraday | EP | exact | M20 | validate | switch on | 99 | -0.08 | -0.1 | -0.75 | 0.303 | 11.6 | -5.1 | 0.98 | -0.01 | 4.0 | 1.0 |  | 4 |
| intraday | PS | exact | COVER | explore | all | 612 | 2.74 | 2.96 | 2.84 | 0.317 | 24.8 | -7.5 | 1.54 | 0.61 | 8.2 | 2.0 | 0.21 | 1 |
| intraday | PS | exact | COVER | validate | all | 320 | 4.01 | 4.15 | 4.56 | 0.381 | 24.9 | -8.9 | 1.73 | 0.5 | 5.9 | 1.2 | 0.17 | 1 |
| intraday | PS | exact | COVER | explore | switch on | 329 | 2.66 | 2.72 | 1.21 | 0.319 | 22.9 | -6.8 | 1.57 | 0.82 | 8.5 | 3.0 | 0.19 | 1 |
| intraday | PS | exact | COVER | validate | switch on | 179 | 2.1 | 2.15 | 1.98 | 0.335 | 22.4 | -8.1 | 1.39 | 0.18 | 4.5 | 0.0 | 0.2 | 1 |
| intraday | RANDOM | exact | M10 | explore | all | 3774 | 0.19 | 0.11 | 0.04 | 0.159 | 14.9 | -2.6 | 1.09 | 0.13 | 4.9 | 2.8 | 5.82 | 0 |
| intraday | RANDOM | exact | M10 | validate | all | 1965 | -0.95 | -1.07 | -3.46 | 0.148 | 9.1 | -2.7 | 0.59 | -0.24 | 3.9 | 1.7 |  | 0 |
| intraday | RANDOM | exact | M10 | explore | switch on | 1991 | 0.65 | 0.71 | 0.39 | 0.157 | 17.8 | -2.5 | 1.31 | 0.34 | 5.3 | 3.0 | 2.01 | 0 |
| intraday | RANDOM | exact | M10 | validate | switch on | 867 | -1.35 | -1.21 | -3.75 | 0.134 | 7.7 | -2.7 | 0.43 | -0.45 | 3.7 | 1.5 |  | 0 |
| intraday | RANDOM | exact | M20 | explore | all | 3774 | 0.31 | 0.2 | 0.14 | 0.157 | 16.0 | -2.6 | 1.14 | 0.19 | 4.5 | 2.6 | 4.22 | 0 |
| intraday | RANDOM | exact | M20 | validate | all | 1965 | -1.06 | -1.2 | -3.87 | 0.145 | 8.7 | -2.7 | 0.54 | -0.31 | 3.5 | 1.8 |  | 0 |
| intraday | RANDOM | exact | M20 | explore | switch on | 1991 | 0.9 | 0.89 | 0.44 | 0.156 | 19.5 | -2.5 | 1.42 | 0.48 | 4.9 | 3.1 | 1.83 | 0 |
| intraday | RANDOM | exact | M20 | validate | switch on | 867 | -1.33 | -1.21 | -3.74 | 0.13 | 8.3 | -2.8 | 0.45 | -0.5 | 3.0 | 1.5 |  | 0 |


## Portfolio (daily, M10)

| setup | bound | switch | period | risk_per_trade_% | trades_taken | CAGR_% | maxDD_realized_% | QQQ_CAGR_% | QQQ_maxDD_% | SPY_CAGR_% |
|---|---|---|---|---|---|---|---|---|---|---|
| BO | conservative | True | explore | 0.5 | 1218 | -20.3 | -64.8 | 26.9 | -28.6 | 17.5 |
| BO | conservative | True | validate | 0.5 | 463 | -28.7 | -55.3 | 2.2 | -34.8 | 1.6 |
| BO | conservative | True | explore | 1.0 | 1218 | -35.9 | -86.9 | 26.9 | -28.6 | 17.5 |
| BO | conservative | True | validate | 1.0 | 463 | -48.2 | -79.0 | 2.2 | -34.8 | 1.6 |
| BO | conservative | False | explore | 0.5 | 1821 | -40.6 | -88.1 | 26.9 | -28.6 | 17.5 |
| BO | conservative | False | validate | 0.5 | 1007 | -61.9 | -87.2 | 2.2 | -34.8 | 1.6 |
| BO | conservative | False | explore | 1.0 | 1821 | -63.8 | -98.4 | 26.9 | -28.6 | 17.5 |
| BO | conservative | False | validate | 1.0 | 1007 | -84.6 | -98.1 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | True | explore | 0.5 | 1109 | -3.6 | -38.9 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | True | validate | 0.5 | 421 | -22.3 | -46.1 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | True | explore | 1.0 | 1109 | -10.1 | -61.6 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | True | validate | 1.0 | 421 | -40.2 | -71.0 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | False | explore | 0.5 | 1645 | -24.3 | -73.4 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | False | validate | 0.5 | 893 | -47.8 | -75.4 | 2.2 | -34.8 | 1.6 |
| BO | optimistic | False | explore | 1.0 | 1645 | -43.8 | -92.8 | 26.9 | -28.6 | 17.5 |
| BO | optimistic | False | validate | 1.0 | 893 | -72.4 | -93.7 | 2.2 | -34.8 | 1.6 |
| EP | exact | True | explore | 0.5 | 130 | 2.0 | -7.1 | 26.9 | -28.6 | 17.5 |
| EP | exact | True | validate | 0.5 | 97 | -1.6 | -6.0 | 2.2 | -34.8 | 1.6 |
| EP | exact | True | explore | 1.0 | 130 | 2.7 | -12.0 | 26.9 | -28.6 | 17.5 |
| EP | exact | True | validate | 1.0 | 97 | -2.8 | -10.7 | 2.2 | -34.8 | 1.6 |
| EP | exact | False | explore | 0.5 | 207 | 4.2 | -10.4 | 26.9 | -28.6 | 17.5 |
| EP | exact | False | validate | 0.5 | 257 | -6.1 | -16.8 | 2.2 | -34.8 | 1.6 |
| EP | exact | False | explore | 1.0 | 207 | 5.6 | -18.1 | 26.9 | -28.6 | 17.5 |
| EP | exact | False | validate | 1.0 | 257 | -10.8 | -29.3 | 2.2 | -34.8 | 1.6 |
