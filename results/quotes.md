> **INVALID: lookahead bug.** These results used whole-day spread/depth/trade-count normalizers (future information). With causal features the edge disappears. See README, "Retraction".

# Quote/trade features vs. the spread

Generated 2026-12-06 19:39. 2,867,774 10-second samples, 17 tickers, 80 days (explore + validate). Mid moves and spreads in bp. Taker P&L = cross the spread to enter and exit.

## Tickers

| ticker | quoted_spread_bp | roll_bp | samples | effective_spread_bp | med_abs_dmid60 | med_abs_dmid300 |
|---|---|---|---|---|---|---|
| AAPL | 0.96 | 2.27 | 171076 | 0.66 | 3.18 | 7.22 |
| GOOGL | 1.2 | 1.53 | 177829 | 0.77 | 3.65 | 8.29 |
| AMZN | 1.3 | 0.77 | 173327 | 0.85 | 3.65 | 8.27 |
| NFLX | 1.38 | 3.75 | 168825 | 1.51 | 3.48 | 8.34 |
| MSFT | 1.75 | 1.88 | 173327 | 0.96 | 3.05 | 6.84 |
| TSLA | 2.03 | 0.99 | 164323 | 1.15 | 5.99 | 13.6 |
| INTC | 2.9 | 4.21 | 164323 | 2.13 | 7.76 | 16.52 |
| META | 3.68 | 2.45 | 173327 | 1.83 | 3.95 | 9.05 |
| AVGO | 4.02 | 2.4 | 175578 | 2.05 | 5.39 | 12.3 |
| QBTS | 5.54 | 15.39 | 173327 | 4.18 | 15.3 | 33.15 |
| IONQ | 5.99 | 9.17 | 168825 | 3.2 | 12.82 | 29.21 |
| CRWV | 8.6 | 9.16 | 130558 | 4.29 | 11.38 | 26.03 |
| LLY | 8.74 | 4.08 | 171076 | 3.61 | 3.22 | 8.49 |
| OKLO | 13.03 | 13.51 | 177829 | 6.48 | 13.26 | 30.24 |
| GEV | 13.14 | 5.88 | 166574 | 5.5 | 5.46 | 13.74 |
| APP | 14.04 | 5.83 | 164323 | 5.85 | 7.93 | 19.22 |
| MPWR | 25.85 | 12.77 | 173327 | 8.07 | 4.34 | 14.34 |


## Single features: future mid move after the top/bottom decile

`top_minus_bot` should be compared with the spread (a taker pays ~1 spread per round trip). `quoted_spread` = NBBO (round lots only); `eff_spread` = 2 x |trade - mid| of actual trades in the last 60 s (what small orders typically pay, odd lots inside the NBBO included).

| feature | h | period | dmid_top10 | dmid_bot10 | top_minus_bot | quoted_spread | eff_spread |
|---|---|---|---|---|---|---|---|
| imb | 60 | exp | 0.69 | -0.73 | 1.42 | 8.84 | 4.41 |
| imb | 60 | val | 0.25 | -0.4 | 0.65 | 6.12 | 3.16 |
| imb | 300 | exp | 0.62 | -0.92 | 1.54 | 8.84 | 4.41 |
| imb | 300 | val | 0.02 | -0.62 | 0.64 | 6.12 | 3.16 |
| ofi_10 | 60 | exp | 0.58 | -0.54 | 1.12 | 9.07 | 4.53 |
| ofi_10 | 60 | val | 0.36 | -0.37 | 0.73 | 6.51 | 3.33 |
| ofi_10 | 300 | exp | 0.21 | -0.79 | 1.0 | 9.07 | 4.53 |
| ofi_10 | 300 | val | 0.3 | -0.41 | 0.71 | 6.51 | 3.33 |
| ofi_60 | 60 | exp | 0.19 | -0.19 | 0.38 | 8.92 | 4.69 |
| ofi_60 | 60 | val | 0.13 | -0.21 | 0.34 | 6.8 | 3.46 |
| ofi_60 | 300 | exp | -0.31 | -0.63 | 0.32 | 8.92 | 4.69 |
| ofi_60 | 300 | val | 0.05 | -0.27 | 0.32 | 6.8 | 3.46 |
| tsv_10 | 60 | exp | 0.92 | -0.95 | 1.87 | 10.05 | 5.04 |
| tsv_10 | 60 | val | 0.61 | -0.7 | 1.31 | 6.79 | 3.74 |
| tsv_10 | 300 | exp | 1.08 | -1.22 | 2.3 | 10.05 | 5.04 |
| tsv_10 | 300 | val | 0.25 | -1.03 | 1.28 | 6.79 | 3.74 |
| tsv_60 | 60 | exp | 0.71 | -0.63 | 1.34 | 9.39 | 5.84 |
| tsv_60 | 60 | val | 0.26 | -0.36 | 0.62 | 6.12 | 5.01 |
| tsv_60 | 300 | exp | 0.84 | -1.08 | 1.92 | 9.39 | 5.84 |
| tsv_60 | 300 | val | -0.01 | -0.69 | 0.68 | 6.12 | 5.01 |
| ntr_60 | 60 | exp | -0.01 | -0.02 | 0.01 | 9.56 | 4.65 |
| ntr_60 | 60 | val | 0.04 | -0.04 | 0.08 | 6.96 | 3.31 |
| ntr_60 | 300 | exp | -0.43 | -0.08 | -0.35 | 9.56 | 4.65 |
| ntr_60 | 300 | val | 0.68 | -0.48 | 1.16 | 6.96 | 3.31 |
| lt_pos | 60 | exp | 0.45 | -0.61 | 1.06 | 8.13 | 4.46 |
| lt_pos | 60 | val | 0.39 | -0.37 | 0.76 | 5.59 | 3.21 |
| lt_pos | 300 | exp | 0.23 | -0.74 | 0.97 | 8.13 | 4.46 |
| lt_pos | 300 | val | 0.28 | -0.57 | 0.85 | 5.59 | 3.21 |
| r_mid_60 | 60 | exp | 0.01 | -0.12 | 0.13 | 11.0 | 5.63 |
| r_mid_60 | 60 | val | 0.15 | -0.24 | 0.39 | 7.89 | 3.93 |
| r_mid_60 | 300 | exp | -0.37 | -0.28 | -0.09 | 11.0 | 5.63 |
| r_mid_60 | 300 | val | -0.26 | -0.27 | 0.01 | 7.89 | 3.93 |
| r_mid_300 | 60 | exp | 0.08 | 0.0 | 0.08 | 10.96 | 5.61 |
| r_mid_300 | 60 | val | 0.12 | 0.03 | 0.09 | 7.79 | 4.0 |
| r_mid_300 | 300 | exp | -1.01 | 0.34 | -1.35 | 10.96 | 5.61 |
| r_mid_300 | 300 | val | -0.08 | 0.69 | -0.77 | 7.79 | 4.0 |


- h=60s: validate rank corr(pred, mid move) = 0.045; best_iter 907; gain importance {'spr_rel': np.float64(68433.0), 'spread_bp': np.float64(45434.0), 'imb': np.float64(34778.0), 'tsv_10': np.float64(34108.0), 'ntr_60': np.float64(33375.0), 'r_mid_300': np.float64(27486.0), 'lt_pos': np.float64(22219.0), 'tsv_60': np.float64(20001.0), 'r_mid_60': np.float64(19073.0), 'ofi_10': np.float64(17881.0), 'ofi_60': np.float64(16908.0)}


- h=300s: validate rank corr(pred, mid move) = 0.072; best_iter 2000; gain importance {'spr_rel': np.float64(746543.0), 'spread_bp': np.float64(387604.0), 'ntr_60': np.float64(172574.0), 'r_mid_300': np.float64(147982.0), 'tsv_60': np.float64(57103.0), 'r_mid_60': np.float64(44414.0), 'tsv_10': np.float64(35839.0), 'ofi_60': np.float64(33620.0), 'imb': np.float64(27337.0), 'ofi_10': np.float64(21748.0), 'lt_pos': np.float64(19973.0)}


## LightGBM (trained on explore days), validate days: taker P&L when |predicted mid move| >= k spreads

| h | k_spreads | trades | share_of_samples | mid_move_bp | spread_bp | eff_spread_bp | taker_pnl_nbbo_bp | pnl_at_eff_spread_bp | pnl_delay_025s | pnl_delay_1s | pnl_delay_5s | t_daily | tickers |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 60 | 0.25 | 101150 | 0.0791 | 1.48 | 3.05 | 2.6 | -1.78 | -1.12 | -1.96 | -2.09 | -2.22 | -14.69 | 17 |
| 60 | 0.5 | 12957 | 0.0101 | 2.61 | 2.59 | 2.47 | -0.28 | 0.14 | -0.53 | -0.66 | -0.6 | -0.94 | 16 |
| 60 | 0.75 | 1989 | 0.0016 | 1.03 | 1.98 | 2.01 | -1.27 | -0.98 | -1.55 | -1.56 | -1.54 | -1.44 | 14 |
| 60 | 1.0 | 334 | 0.0003 | 1.38 | 1.68 | 1.81 | -0.58 | -0.42 | -0.98 | -1.49 | -1.74 | 1.21 | 12 |
| 60 | 1.5 | 4 | 0.0 | 7.54 | 1.31 | 1.17 | 6.06 | 6.37 | 5.15 | 6.54 | 3.27 | 0.52 | 2 |
| 300 | 0.25 | 581228 | 0.4546 | 3.04 | 3.26 | 2.3 | -0.27 | 0.74 | -0.3 | -0.34 | -0.4 | -1.6 | 17 |
| 300 | 0.5 | 364434 | 0.285 | 3.84 | 2.57 | 2.08 | 1.21 | 1.77 | 1.16 | 1.12 | 1.07 | 5.55 | 17 |
| 300 | 0.75 | 228246 | 0.1785 | 4.63 | 2.4 | 2.04 | 2.15 | 2.59 | 2.1 | 2.05 | 2.0 | 7.68 | 17 |
| 300 | 1.0 | 129537 | 0.1013 | 5.78 | 2.4 | 2.1 | 3.29 | 3.68 | 3.21 | 3.15 | 3.11 | 8.08 | 17 |
| 300 | 1.5 | 46379 | 0.0363 | 8.52 | 2.39 | 2.22 | 5.99 | 6.3 | 5.88 | 5.79 | 5.76 | 8.55 | 17 |
