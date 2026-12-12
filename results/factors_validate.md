# Quant equity factors: validate (formation months 2021-12-01 .. 2023-11-30)

Generated 2026-12-12 22:56. Equal-weight quintiles, monthly, net of costs and 1%/yr borrow on shorts. `long_vs_univ` = long leg net of its costs minus the equal-weight universe.

## Average monthly coverage (share of universe with the factor)

| date | stocks | MOM12_1 | MOM_IND | REV1M | REV1M_IND | LOWVOL | LOWBETA | EP | BP | CFP | GP_A | ROE | ACCRUALS | INVEST | SHORT | COMBO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2022-12-14 17:00:00 | 2221.125 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.9998399273249139 | 0.9998581207781645 | 0.999839803742003 | 1.0 | 1.0 | 1.0 | 1.0 | 0.9998424830559158 | 1.0 |

## Long-short results

| factor | months | ls_net_bp_mo | t | sharpe_ann | maxDD_% | hit | long_vs_univ_bp | t_long | names_per_leg | turnover_L | pass_this_period |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MOM12_1 | 24 | 67.3 | 0.65 | 0.46 | -18.1 | 0.71 | 12.6 | 0.27 | 444 | 0.3 | False |
| MOM_IND | 24 | 24.7 | 0.32 | 0.23 | -12.5 | 0.67 | -17.3 | -0.47 | 336 | 0.3 | False |
| REV1M | 24 | -46.0 | -0.55 | -0.39 | -12.2 | 0.46 | -49.1 | -0.87 | 444 | 0.78 | False |
| REV1M_IND | 24 | -35.8 | -0.57 | -0.4 | -8.8 | 0.38 | -36.2 | -0.72 | 336 | 0.77 | False |
| LOWVOL | 24 | 65.9 | 0.45 | 0.32 | -21.5 | 0.62 | -7.3 | -0.11 | 444 | 0.23 | False |
| LOWBETA | 24 | 38.9 | 0.24 | 0.17 | -29.0 | 0.62 | -6.6 | -0.09 | 444 | 0.16 | False |
| EP | 24 | 86.1 | 0.81 | 0.57 | -11.6 | 0.5 | 39.7 | 0.77 | 360 | 0.15 | False |
| BP | 24 | 39.4 | 0.44 | 0.31 | -19.7 | 0.46 | 16.4 | 0.35 | 350 | 0.18 | False |
| CFP | 24 | 128.4 | 1.16 | 0.82 | -13.5 | 0.54 | 56.7 | 1.08 | 360 | 0.15 | False |
| GP_A | 24 | -9.1 | -0.15 | -0.1 | -9.1 | 0.5 | -11.6 | -0.41 | 354 | 0.1 | False |
| ROE | 24 | 82.0 | 0.81 | 0.57 | -12.8 | 0.54 | 27.4 | 0.77 | 342 | 0.11 | False |
| ACCRUALS | 24 | -40.1 | -0.65 | -0.46 | -18.2 | 0.5 | -16.1 | -0.38 | 358 | 0.16 | False |
| INVEST | 24 | 84.5 | 1.37 | 0.97 | -8.0 | 0.58 | 27.4 | 1.02 | 351 | 0.19 | False |
| SHORT | 24 | 128.7 | 1.28 | 0.91 | -12.5 | 0.62 | 39.1 | 0.86 | 369 | 0.19 | False |
| COMBO | 24 | 35.0 | 0.33 | 0.23 | -20.2 | 0.62 | -2.9 | -0.07 | 367 | 0.5 | False |

## Net long-short return by calendar year (%)

| year | MOM12_1 | MOM_IND | REV1M | REV1M_IND | LOWVOL | LOWBETA | EP | BP | CFP | GP_A | ROE | ACCRUALS | INVEST | SHORT | COMBO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021 | 0.9 | -2.6 | -5.7 | -4.2 | 11.5 | 8.5 | 7.5 | 11.3 | 13.8 | -4.5 | 4.0 | -1.2 | 8.5 | 5.4 | 3.3 |
| 2022 | 13.7 | 4.2 | 1.9 | -1.2 | 6.8 | 12.4 | 9.4 | 7.7 | 16.7 | -4.2 | 8.3 | -6.4 | 17.3 | 16.3 | 10.1 |
| 2023 | -0.7 | 2.8 | -8.6 | -4.1 | -7.5 | -16.2 | 1.3 | -10.3 | -1.1 | 5.9 | 5.0 | -2.8 | -4.9 | 7.9 | -7.3 |
