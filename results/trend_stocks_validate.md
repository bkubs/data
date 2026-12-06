# Stock trend rules: validate (2022-01-01 .. 2023-12-31)

Generated 2026-12-06 23:56. Universe: common/ADR, >= $5, ADV >= $20M; total returns; 10 bp per side.

## B1: stocks above their 200-day average (weekly, equal weight) vs. all universe stocks

| weeks | avg_names | turnover_wk | port_CAGR_% | bench_CAGR_% | port_maxDD_% | bench_maxDD_% | port_vol_% | bench_vol_% | excess_bp_wk | t_excess |
|---|---|---|---|---|---|---|---|---|---|---|
| 104 | 46 | 0.13 | -3.4 | 0.4 | -21.2 | -21.1 | 18.3 | 22.6 | -9.1 | -0.81 |


By year (net of costs):

| year | port_% | bench_% |
|---|---|---|
| 2022 | -15.6 | -12.3 |
| 2023 | 10.5 | 14.8 |


## B2: first close at a 52-week high, vs. same-day same-liquidity peers

| h | events | raw_bp | peers_bp | excess_bp | median_excess_bp | net_bp | t_net |
|---|---|---|---|---|---|---|---|
| 20 | 1822 | 19 | -25 | 44 | 38 | 24 | 0.7 |
| 60 | 1822 | 65 | -23 | 88 | 55 | 68 | 0.29 |
