# Consistent relative strength, top-300 large caps

## A. Monthly persistence (beta-hedged, 21-day hold)

| signal | period | months | top_beta | top_hedged_%/mo | bottom_hedged_%/mo | top_minus_univ_net_%/mo | t | top_minus_bottom_%/mo | t_ls | SPY<-3%_months | top_raw_in_down_months_% | univ_raw_in_down_months_% | top_minus_univ_hedged_down_% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CONS_RS | explore | 49 | 1.03 | -0.13 | -0.07 | -0.23 | -0.74 | -0.06 | -0.15 | 9 | -6.92 | -7.28 | -0.07 |
| CONS_RS | validate | 24 | 0.99 | -0.5 | -0.16 | -0.49 | -1.14 | -0.34 | -0.62 | 5 | -6.27 | -8.25 | -0.48 |
| IR60 | explore | 49 | 0.95 | 0.01 | 0.04 | -0.09 | -0.25 | -0.04 | -0.05 | 9 | -6.46 | -7.28 | -0.43 |
| IR60 | validate | 24 | 1.03 | -0.83 | 0.54 | -0.83 | -1.83 | -1.37 | -1.8 | 5 | -6.28 | -8.25 | 0.11 |
| WIN60 | explore | 49 | 1.04 | -0.12 | 0.01 | -0.23 | -0.77 | -0.13 | -0.24 | 9 | -6.72 | -7.28 | 0.23 |
| WIN60 | validate | 24 | 0.99 | -0.66 | -0.09 | -0.65 | -1.55 | -0.57 | -0.69 | 5 | -6.44 | -8.25 | -0.55 |


## B. Next-day cushion by IR60 quintile

| period | next_day | days | Q5_hedged_bp | Q1_hedged_bp | Q5_minus_Q1_bp | t | Q5_minus_all_bp | t_vs_all |
|---|---|---|---|---|---|---|---|---|
| explore | SPY down | 442 | -0.3 | -3.5 | 3.2 | 0.5 | 1.9 | 0.56 |
| explore | SPY up | 586 | -2.1 | 4.5 | -6.5 | -1.03 | -3.1 | -0.95 |
| validate | SPY down | 253 | 0.5 | -9.8 | 10.3 | 1.36 | 4.1 | 0.95 |
| validate | SPY up | 248 | -8.2 | 14.7 | -22.8 | -2.74 | -10.5 | -2.53 |
