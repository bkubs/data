# Bar-based features for next-30-minute returns (500 liquid names)

Generated 2026-12-06 18:35. 2,591,622 ticker-slot rows. Target: next 30-min return minus SPY. IC = daily mean cross-sectional Spearman; t on days; q5q1 = top-minus-bottom quintile (bp per 30 min); net = |q5q1| minus round trip on both legs (Roll spread). `exp` = explore (in-sample), `val` = validate (out of sample).

| feature | IC_exp | t_exp | q5q1_bp_exp | net_bp_exp | cost_bp | IC_val | t_val | q5q1_bp_val | net_bp_val |
|---|---|---|---|---|---|---|---|---|---|
| seas_20 | 0.0063 | 2.85 | 0.86 | -8.87 | 9.73 | 0.0135 | 3.21 | 2.0 | -7.55 |
| seas_1 | 0.0075 | 3.29 | 0.97 | -8.7 | 9.67 | 0.0142 | 3.23 | 2.09 | -7.44 |
| ind_r30 | -0.0055 | -1.86 | 0.24 | -8.54 | 8.78 | -0.0068 | -1.35 | -0.31 | -8.47 |
| rel_r30 | -0.0143 | -6.41 | -0.81 | -9.03 | 9.84 | -0.015 | -4.93 | -1.38 | -8.37 |
| rel_r60 | -0.0093 | -3.96 | -0.55 | -9.27 | 9.82 | -0.0089 | -2.72 | -0.67 | -9.07 |
| r30 | -0.0167 | -5.14 | -0.69 | -8.98 | 9.67 | -0.0158 | -3.23 | -1.03 | -8.49 |
| r60 | -0.0097 | -2.83 | -0.44 | -9.2 | 9.64 | -0.0087 | -1.69 | -0.32 | -9.2 |
| bvc_30 | -0.0095 | -4.8 | -0.03 | -9.26 | 9.29 | -0.0083 | -2.4 | -0.5 | -8.48 |
| clv_30 | -0.0071 | -4.44 | -0.15 | -9.2 | 9.35 | -0.0079 | -2.71 | -0.8 | -8.17 |
| vsurp | 0.002 | 1.58 | -0.05 | -9.25 | 9.3 | 0.0047 | 2.26 | 0.61 | -8.37 |
| rv_ratio | 0.0017 | 1.12 | -0.29 | -8.63 | 8.92 | 0.0003 | 0.14 | 0.11 | -8.48 |
| r_open | -0.0035 | -1.34 | 0.21 | -9.39 | 9.59 | -0.0056 | -1.39 | -0.65 | -8.98 |
| gap | -0.0003 | -0.08 | -0.28 | -8.92 | 9.2 | 0.0045 | 0.83 | 0.42 | -8.8 |
| r_prev_day | 0.001 | 0.36 | -0.95 | -8.49 | 9.45 | -0.0023 | -0.47 | -1.37 | -8.13 |
| vwap_dev | -0.0104 | -3.55 | -0.65 | -8.94 | 9.59 | -0.012 | -2.73 | -1.01 | -8.5 |


## LightGBM on all features (trained on explore, scored on validate)

{'IC_val': 0.0168, 't_val': 3.89, 'q5q1_bp_val': 1.32, 'net_bp_val': -8.04}


Permutation importance (drop in validate IC): {'r30': 0.0074, 'seas_20': 0.0023, 'r_prev_day': 0.0011, 'spy_r30': 0.0011, 'seas_1': 0.0009, 'vwap_dev': 0.0009, 'rel_r30': 0.0008, 'rv_ratio': 0.0005, 'ind_r30': 0.0002, 'rel_r60': 0.0002, 'gap': 0.0002, 'r60': 0.0, 'bvc_30': -0.0, 'clv_30': -0.0, 'vsurp': -0.0, 'slot': -0.0, 'r_open': -0.0009}
