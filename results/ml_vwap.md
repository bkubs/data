# Is VWAP predictive in 1m/5m direction models?

Generated 2026-12-06 17:08. Train: explore period; test: validate period (out of sample). AUC on the test period; `d_X` = AUC(full) - AUC(without X), with 95% day-block bootstrap CI.

- MPWR 1m h=5 y_close: permutation importance (AUC drop x1e4): bar_vw_dev 341, vol_30 9, vwap_slope_15 6, tod 5, ret_15 3, gap 2, cumvol_rel 2, ret_1 1

- MPWR 1m h=5 y_vwap: permutation importance (AUC drop x1e4): bar_vw_dev 645, ret_1 171, vrel_1 145, spy_ret_5 80, cumvol_rel 12, tod 11, ret_5 10, spy_vwap_dev 9


## 1m bars, horizon 5 bar(s)

| ticker | target | n_test | auc_full | auc_no_vwap | auc_no_barvw | auc_base_only | auc_vwap_only | auc_full+LEAK | d_no_vwap | ci_no_vwap | d_no_barvw | ci_no_barvw | d_base_only | ci_base_only |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MPWR | y_close | 46483 | 0.5309 | 0.5335 | 0.514 | 0.5186 | 0.5298 | 0.615 | -0.0026 | [-0.0049, -0.0004] | 0.0169 | [+0.0110, +0.0231] | 0.0123 | [+0.0062, +0.0180] |
| MPWR | y_vwap | 46535 | 0.6056 | 0.6121 | 0.5853 | 0.5889 | 0.6097 | 0.6454 | -0.0066 | [-0.0094, -0.0036] | 0.0202 | [+0.0175, +0.0229] | 0.0167 | [+0.0130, +0.0202] |

- MPWR 1m h=15 y_close: permutation importance (AUC drop x1e4): bar_vw_dev 148, cumvol_rel 27, ret_15 18, range_pos 12, vwap_slope_15 12, vwap_dev 9, frac_above 8, gap 8

- MPWR 1m h=15 y_vwap: permutation importance (AUC drop x1e4): bar_vw_dev 295, ret_1 116, vrel_1 58, spy_ret_5 20, cumvol_rel 18, vol_30 16, gap 14, ret_5 3


## 1m bars, horizon 15 bar(s)

| ticker | target | n_test | auc_full | auc_no_vwap | auc_no_barvw | auc_base_only | auc_vwap_only | auc_full+LEAK | d_no_vwap | ci_no_vwap | d_no_barvw | ci_no_barvw | d_base_only | ci_base_only |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MPWR | y_close | 45243 | 0.5149 | 0.52 | 0.5072 | 0.5122 | 0.5186 | 0.6852 | -0.0051 | [-0.0153, +0.0049] | 0.0077 | [-0.0041, +0.0191] | 0.0027 | [-0.0095, +0.0136] |
| MPWR | y_vwap | 45265 | 0.5498 | 0.5554 | 0.5347 | 0.5402 | 0.5519 | 0.6689 | -0.0057 | [-0.0115, +0.0001] | 0.0151 | [+0.0105, +0.0198] | 0.0096 | [+0.0030, +0.0167] |

- MPWR 5m h=1 y_close: permutation importance (AUC drop x1e4): bar_vw_dev 351, spy_ret_5 30, ret_1 28, vwap_dev_z 7, vwap_slope_15 6, frac_above 1, vrel_1 1, vwap_dev 0

- MPWR 5m h=1 y_vwap: permutation importance (AUC drop x1e4): bar_vw_dev 2379, spy_ret_5 123, tod 20, ret_1 17, ret_30 13, frac_above 11, vrel_1 8, gap 8


## 5m bars, horizon 1 bar(s)

| ticker | target | n_test | auc_full | auc_no_vwap | auc_no_barvw | auc_base_only | auc_vwap_only | auc_full+LEAK | d_no_vwap | ci_no_vwap | d_no_barvw | ci_no_barvw | d_base_only | ci_base_only |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MPWR | y_close | 9768 | 0.5301 | 0.5316 | 0.5165 | 0.518 | 0.5289 | 0.5997 | -0.0015 | [-0.0044, +0.0020] | 0.0136 | [+0.0049, +0.0220] | 0.012 | [+0.0020, +0.0213] |
| MPWR | y_vwap | 9777 | 0.7808 | 0.7817 | 0.7323 | 0.7318 | 0.7765 | 0.7908 | -0.0009 | [-0.0023, +0.0005] | 0.0485 | [+0.0433, +0.0545] | 0.049 | [+0.0435, +0.0551] |

- MPWR 5m h=3 y_close: permutation importance (AUC drop x1e4): bar_vw_dev 93, gap 37, cumvol_rel 12, ret_15 12, ret_30 11, vwap_slope_15 7, vwap_dev_z 4, ret_5 -1

- MPWR 5m h=3 y_vwap: permutation importance (AUC drop x1e4): bar_vw_dev 1539, spy_ret_5 102, gap 30, ret_1 20, tod 16, ret_15 15, frac_above 12, vol_30 12


## 5m bars, horizon 3 bar(s)

| ticker | target | n_test | auc_full | auc_no_vwap | auc_no_barvw | auc_base_only | auc_vwap_only | auc_full+LEAK | d_no_vwap | ci_no_vwap | d_no_barvw | ci_no_barvw | d_base_only | ci_base_only |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MPWR | y_close | 9520 | 0.5086 | 0.5193 | 0.5107 | 0.5164 | 0.5079 | 0.672 | -0.0107 | [-0.0185, -0.0014] | -0.002 | [-0.0113, +0.0064] | -0.0077 | [-0.0181, +0.0022] |
| MPWR | y_vwap | 9523 | 0.6885 | 0.6923 | 0.6539 | 0.6607 | 0.6896 | 0.7353 | -0.0038 | [-0.0070, -0.0005] | 0.0347 | [+0.0291, +0.0406] | 0.0278 | [+0.0216, +0.0343] |
