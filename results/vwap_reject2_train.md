# VWAP rejection refinement: TRAIN (explore 2024-12 .. 2026-02)

Generated 2026-12-12 22:29. Market-neutral net per trade (bp); t on daily clusters.

Qualifying variants (>= 1,000 trades, positive in both train halves): 0 of 108.


**Candidate A:** None

**Candidate B:** {'exit': 'EOD', 'threshold': 0.0002769924570344912, 'trades': 1733, 'net_mn_bp': 0.5, 'win': 0.497, 't': -0.14}


## All variants, sorted by t

| rule | exit | trades | net_mn_bp | win | t | net_h1 | net_h2 |
|---|---|---|---|---|---|---|---|
| F1_MKT_WEAK & F8_WICK | EOD | 8568 | -3.8 | 0.485 | 1.1 | -8.9 | 2.5 |
| F1_MKT_WEAK | EOD | 13091 | -5.4 | 0.484 | 1.09 | -10.3 | 0.7 |
| F1_MKT_WEAK & F2_RED_DAY | SL1%/TP2% | 8794 | -4.1 | 0.433 | 1.02 | -6.9 | -0.6 |
| F1_MKT_WEAK & F4_DEEP | EOD | 6700 | -9.6 | 0.473 | 0.74 | -16.3 | 0.0 |
| F1_MKT_WEAK & F2_RED_DAY | EOD | 8794 | -7.8 | 0.484 | 0.55 | -16.2 | 2.1 |
| F4_DEEP & F6_AFTERNOON | EOD | 3594 | -6.2 | 0.468 | 0.35 | -4.9 | -8.0 |
| F1_MKT_WEAK & F3_LOW_RALLY_VOL | EOD | 9217 | -4.0 | 0.486 | 0.21 | -7.0 | -0.2 |
| F1_MKT_WEAK | SL1%/TP2% | 13091 | -4.1 | 0.434 | -0.09 | -5.5 | -2.4 |
| F1_MKT_WEAK & F3_LOW_RALLY_VOL | SL1%/TP2% | 9217 | -3.6 | 0.436 | -0.16 | -4.3 | -2.7 |
| F1_MKT_WEAK & F6_AFTERNOON | EOD | 3326 | -4.2 | 0.467 | -0.29 | -2.4 | -6.7 |
| F1_MKT_WEAK & F5_LONG_BELOW | EOD | 6795 | -4.6 | 0.481 | -0.32 | -7.9 | -0.7 |
| F4_DEEP & F5_LONG_BELOW | EOD | 8445 | -10.7 | 0.468 | -0.36 | -17.5 | -1.8 |
| F1_MKT_WEAK & F8_WICK | SL1%/TP2% | 8568 | -3.7 | 0.435 | -0.47 | -5.1 | -2.1 |
| F6_AFTERNOON & F7_DOWNTREND | EOD | 3384 | -6.5 | 0.466 | -0.57 | -7.4 | -5.3 |
| F4_DEEP & F8_WICK | EOD | 9002 | -11.1 | 0.472 | -0.64 | -18.8 | -0.4 |
| F1_MKT_WEAK & F7_DOWNTREND | EOD | 6159 | -9.8 | 0.475 | -0.83 | -20.0 | 3.8 |
| F4_DEEP | EOD | 14109 | -13.0 | 0.468 | -0.89 | -20.6 | -2.2 |
| F1_MKT_WEAK & F5_LONG_BELOW | SL1%/TP2% | 6795 | -5.1 | 0.439 | -0.89 | -5.7 | -4.4 |
| F1_MKT_WEAK & F4_DEEP | SL1%/TP2% | 6700 | -5.0 | 0.408 | -0.96 | -6.4 | -3.0 |
| F3_LOW_RALLY_VOL & F4_DEEP | EOD | 10105 | -11.9 | 0.47 | -0.98 | -17.2 | -4.3 |
| F4_DEEP & F6_AFTERNOON | SL1%/TP2% | 3594 | -6.3 | 0.432 | -1.17 | -4.1 | -9.5 |
| F4_DEEP & F7_DOWNTREND | EOD | 7599 | -22.1 | 0.455 | -1.19 | -34.0 | -3.9 |
| F6_AFTERNOON & F7_DOWNTREND | SL1%/TP2% | 3384 | -6.3 | 0.437 | -1.22 | -5.7 | -7.0 |
| F6_AFTERNOON & F8_WICK | EOD | 4830 | -6.4 | 0.465 | -1.45 | -6.4 | -6.3 |
| F5_LONG_BELOW & F6_AFTERNOON | EOD | 6178 | -5.5 | 0.466 | -1.48 | -4.3 | -6.9 |
| F2_RED_DAY & F4_DEEP | EOD | 10215 | -16.2 | 0.46 | -1.57 | -27.5 | -1.0 |
| F1_MKT_WEAK & F6_AFTERNOON | SL1%/TP2% | 3326 | -5.5 | 0.445 | -1.65 | -4.6 | -6.7 |
| F3_LOW_RALLY_VOL & F5_LONG_BELOW | EOD | 11020 | -7.1 | 0.472 | -1.73 | -10.7 | -2.8 |
| F7_DOWNTREND & F8_WICK | EOD | 8679 | -13.2 | 0.462 | -1.84 | -22.3 | -0.9 |
| F5_LONG_BELOW & F7_DOWNTREND | EOD | 6875 | -13.8 | 0.457 | -1.88 | -23.2 | -1.6 |
| F2_RED_DAY & F6_AFTERNOON | EOD | 4250 | -6.2 | 0.467 | -1.95 | -6.5 | -6.0 |
| F6_AFTERNOON | EOD | 7372 | -5.8 | 0.467 | -2.02 | -5.4 | -6.2 |
| F3_LOW_RALLY_VOL & F7_DOWNTREND | EOD | 9658 | -14.7 | 0.463 | -2.09 | -22.5 | -4.1 |
| F1_MKT_WEAK & F7_DOWNTREND | SL1%/TP2% | 6159 | -4.6 | 0.421 | -2.1 | -7.8 | -0.2 |
| F3_LOW_RALLY_VOL & F6_AFTERNOON | EOD | 5059 | -6.0 | 0.465 | -2.15 | -4.4 | -8.2 |
| F7_DOWNTREND | EOD | 13507 | -15.0 | 0.462 | -2.21 | -24.4 | -2.3 |
| F3_LOW_RALLY_VOL & F8_WICK | EOD | 13381 | -7.3 | 0.473 | -2.36 | -11.2 | -2.3 |
| F3_LOW_RALLY_VOL | EOD | 20711 | -8.1 | 0.473 | -2.39 | -11.6 | -3.6 |
| F2_RED_DAY & F7_DOWNTREND | EOD | 8748 | -18.9 | 0.455 | -2.46 | -33.6 | 0.1 |
| F5_LONG_BELOW | EOD | 15141 | -8.0 | 0.47 | -2.47 | -12.7 | -2.4 |
| BASE (no filter) | EOD | 28914 | -8.8 | 0.472 | -2.48 |  |  |
| F8_WICK | EOD | 18734 | -8.1 | 0.471 | -2.51 | -13.0 | -1.9 |
| F2_RED_DAY & F8_WICK | EOD | 12458 | -9.1 | 0.468 | -2.53 | -16.1 | -0.6 |
| F2_RED_DAY & F3_LOW_RALLY_VOL | EOD | 13248 | -9.5 | 0.468 | -2.63 | -15.4 | -2.1 |
| F5_LONG_BELOW & F8_WICK | EOD | 9684 | -7.4 | 0.469 | -2.69 | -12.1 | -1.9 |
| F5_LONG_BELOW & F6_AFTERNOON | SL1%/TP2% | 6178 | -6.6 | 0.441 | -2.75 | -4.7 | -8.9 |
| F4_DEEP & F5_LONG_BELOW | SL1%/TP2% | 8445 | -7.0 | 0.414 | -2.8 | -7.0 | -6.9 |
| F2_RED_DAY | EOD | 19135 | -11.0 | 0.466 | -2.83 | -18.4 | -2.0 |
| F2_RED_DAY & F5_LONG_BELOW | EOD | 10383 | -9.9 | 0.466 | -2.88 | -17.0 | -1.8 |
| F3_LOW_RALLY_VOL & F6_AFTERNOON | SL1%/TP2% | 5059 | -6.7 | 0.437 | -3.11 | -4.7 | -9.4 |
| F3_LOW_RALLY_VOL & F5_LONG_BELOW | SL1%/TP2% | 11020 | -5.8 | 0.432 | -3.39 | -5.6 | -6.2 |
| F5_LONG_BELOW & F7_DOWNTREND | SL1%/TP2% | 6875 | -7.8 | 0.415 | -3.39 | -9.4 | -5.7 |
| F3_LOW_RALLY_VOL & F4_DEEP | SL1%/TP2% | 10105 | -5.6 | 0.411 | -3.43 | -5.2 | -6.3 |
| F3_LOW_RALLY_VOL & F7_DOWNTREND | SL1%/TP2% | 9658 | -6.5 | 0.414 | -3.48 | -7.7 | -4.9 |
| F4_DEEP & F8_WICK | SL1%/TP2% | 9002 | -5.9 | 0.412 | -3.51 | -6.8 | -4.6 |
| F7_DOWNTREND & F8_WICK | SL1%/TP2% | 8679 | -6.6 | 0.414 | -3.58 | -8.4 | -4.1 |
| F6_AFTERNOON | SL1%/TP2% | 7372 | -6.5 | 0.44 | -3.59 | -5.5 | -7.8 |
| F4_DEEP | SL1%/TP2% | 14109 | -6.0 | 0.409 | -3.6 | -6.7 | -4.9 |
| F6_AFTERNOON & F8_WICK | SL1%/TP2% | 4830 | -7.4 | 0.437 | -3.65 | -7.4 | -7.5 |
| F7_DOWNTREND | SL1%/TP2% | 13507 | -6.5 | 0.414 | -3.66 | -8.4 | -4.0 |
| F4_DEEP & F7_DOWNTREND | SL1%/TP2% | 7599 | -7.2 | 0.4 | -3.75 | -8.0 | -5.8 |
| F2_RED_DAY & F7_DOWNTREND | SL1%/TP2% | 8748 | -7.6 | 0.407 | -3.88 | -10.6 | -3.6 |
| F2_RED_DAY & F4_DEEP | SL1%/TP2% | 10215 | -7.0 | 0.402 | -3.96 | -9.2 | -4.0 |
| F2_RED_DAY & F8_WICK | SL1%/TP2% | 12458 | -5.6 | 0.424 | -4.09 | -7.3 | -3.6 |
| F2_RED_DAY & F6_AFTERNOON | SL1%/TP2% | 4250 | -8.0 | 0.438 | -4.19 | -7.1 | -9.0 |
| F2_RED_DAY & F3_LOW_RALLY_VOL | SL1%/TP2% | 13248 | -5.5 | 0.423 | -4.28 | -6.6 | -4.1 |
| F5_LONG_BELOW | SL1%/TP2% | 15141 | -6.2 | 0.433 | -4.32 | -6.6 | -5.8 |
| F3_LOW_RALLY_VOL & F8_WICK | SL1%/TP2% | 13381 | -5.3 | 0.428 | -4.32 | -5.8 | -4.6 |
| F3_LOW_RALLY_VOL | SL1%/TP2% | 20711 | -5.4 | 0.427 | -4.34 | -5.6 | -5.1 |
| BASE (no filter) | SL1%/TP2% | 28914 | -5.6 | 0.427 | -4.35 |  |  |
| F8_WICK | SL1%/TP2% | 18734 | -5.7 | 0.427 | -4.45 | -6.7 | -4.4 |
| F5_LONG_BELOW & F8_WICK | SL1%/TP2% | 9684 | -6.3 | 0.431 | -4.45 | -7.0 | -5.5 |
| F2_RED_DAY | SL1%/TP2% | 19135 | -6.2 | 0.421 | -4.59 | -7.9 | -4.1 |
| F2_RED_DAY & F5_LONG_BELOW | SL1%/TP2% | 10383 | -6.9 | 0.428 | -4.81 | -8.3 | -5.2 |
| F1_MKT_WEAK & F4_DEEP | BAR_HIGH/2R | 6700 | -6.3 | 0.346 | -5.76 | -6.3 | -6.2 |
| F4_DEEP & F6_AFTERNOON | BAR_HIGH/2R | 3594 | -7.4 | 0.329 | -6.13 | -6.9 | -8.1 |
| F1_MKT_WEAK & F3_LOW_RALLY_VOL | BAR_HIGH/2R | 9217 | -6.3 | 0.336 | -6.28 | -6.3 | -6.2 |
| F1_MKT_WEAK & F2_RED_DAY | BAR_HIGH/2R | 8794 | -6.3 | 0.338 | -6.99 | -6.6 | -5.9 |
| F1_MKT_WEAK & F8_WICK | BAR_HIGH/2R | 8568 | -6.4 | 0.339 | -7.19 | -6.5 | -6.2 |
| F1_MKT_WEAK & F6_AFTERNOON | BAR_HIGH/2R | 3326 | -6.0 | 0.335 | -7.36 | -5.7 | -6.3 |
| F1_MKT_WEAK & F7_DOWNTREND | BAR_HIGH/2R | 6159 | -6.0 | 0.345 | -8.58 | -6.1 | -5.8 |
| F6_AFTERNOON & F7_DOWNTREND | BAR_HIGH/2R | 3384 | -6.2 | 0.324 | -8.96 | -5.8 | -6.7 |
| F1_MKT_WEAK | BAR_HIGH/2R | 13091 | -6.3 | 0.338 | -8.98 | -6.2 | -6.4 |
| F1_MKT_WEAK & F5_LONG_BELOW | BAR_HIGH/2R | 6795 | -6.6 | 0.334 | -9.06 | -6.4 | -6.8 |
| F2_RED_DAY & F4_DEEP | BAR_HIGH/2R | 10215 | -6.6 | 0.341 | -10.66 | -6.7 | -6.6 |
| F6_AFTERNOON & F8_WICK | BAR_HIGH/2R | 4830 | -7.5 | 0.324 | -10.94 | -7.3 | -7.7 |
| F4_DEEP & F8_WICK | BAR_HIGH/2R | 9002 | -7.0 | 0.338 | -11.18 | -6.9 | -7.1 |
| F4_DEEP & F7_DOWNTREND | BAR_HIGH/2R | 7599 | -6.4 | 0.344 | -11.3 | -5.9 | -7.1 |
| F3_LOW_RALLY_VOL & F6_AFTERNOON | BAR_HIGH/2R | 5059 | -6.8 | 0.325 | -11.67 | -6.5 | -7.3 |
| F2_RED_DAY & F6_AFTERNOON | BAR_HIGH/2R | 4250 | -7.6 | 0.312 | -12.22 | -7.7 | -7.6 |
| F4_DEEP & F5_LONG_BELOW | BAR_HIGH/2R | 8445 | -7.3 | 0.333 | -12.24 | -7.0 | -7.7 |
| F4_DEEP | BAR_HIGH/2R | 14109 | -6.7 | 0.338 | -13.49 | -6.5 | -7.1 |
| F3_LOW_RALLY_VOL & F4_DEEP | BAR_HIGH/2R | 10105 | -6.7 | 0.337 | -14.12 | -6.4 | -7.1 |
| F5_LONG_BELOW & F6_AFTERNOON | BAR_HIGH/2R | 6178 | -7.3 | 0.32 | -14.38 | -6.6 | -8.1 |
| F7_DOWNTREND & F8_WICK | BAR_HIGH/2R | 8679 | -6.8 | 0.335 | -14.63 | -6.9 | -6.6 |
| F2_RED_DAY & F7_DOWNTREND | BAR_HIGH/2R | 8748 | -6.3 | 0.339 | -14.75 | -6.3 | -6.4 |
| F5_LONG_BELOW & F7_DOWNTREND | BAR_HIGH/2R | 6875 | -6.9 | 0.332 | -15.27 | -6.4 | -7.5 |
| F6_AFTERNOON | BAR_HIGH/2R | 7372 | -7.1 | 0.32 | -15.43 | -6.8 | -7.5 |
| F2_RED_DAY & F8_WICK | BAR_HIGH/2R | 12458 | -6.9 | 0.33 | -15.8 | -7.0 | -6.8 |
| F3_LOW_RALLY_VOL & F7_DOWNTREND | BAR_HIGH/2R | 9658 | -6.3 | 0.339 | -16.7 | -6.3 | -6.4 |
| F2_RED_DAY & F5_LONG_BELOW | BAR_HIGH/2R | 10383 | -7.1 | 0.327 | -17.45 | -7.1 | -7.2 |
| F2_RED_DAY & F3_LOW_RALLY_VOL | BAR_HIGH/2R | 13248 | -6.6 | 0.331 | -18.72 | -6.7 | -6.4 |
| F2_RED_DAY | BAR_HIGH/2R | 19135 | -6.7 | 0.331 | -19.45 | -6.8 | -6.6 |
| F5_LONG_BELOW & F8_WICK | BAR_HIGH/2R | 9684 | -7.5 | 0.323 | -19.45 | -7.3 | -7.7 |
| F7_DOWNTREND | BAR_HIGH/2R | 13507 | -6.5 | 0.337 | -19.89 | -6.4 | -6.6 |
| F3_LOW_RALLY_VOL & F8_WICK | BAR_HIGH/2R | 13381 | -6.8 | 0.33 | -20.27 | -7.0 | -6.6 |
| F3_LOW_RALLY_VOL & F5_LONG_BELOW | BAR_HIGH/2R | 11020 | -7.1 | 0.326 | -20.42 | -6.8 | -7.4 |
| F8_WICK | BAR_HIGH/2R | 18734 | -7.0 | 0.329 | -22.78 | -7.0 | -6.9 |
| F5_LONG_BELOW | BAR_HIGH/2R | 15141 | -7.1 | 0.326 | -23.75 | -6.8 | -7.4 |
| F3_LOW_RALLY_VOL | BAR_HIGH/2R | 20711 | -6.6 | 0.331 | -25.69 | -6.6 | -6.7 |
| BASE (no filter) | BAR_HIGH/2R | 28914 | -6.7 | 0.33 | -28.95 |  |  |
