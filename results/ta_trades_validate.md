# Level trades: validate (2022-01-01 .. 2023-12-31)

Generated 2026-12-07 00:40. Net of 10 bp per side; market-neutral = minus the equal-weight universe over the same window; t on monthly clusters.

| rule | trades | net_bp | net_mkt_neutral_bp | median_bp | win | t_mn | t_raw | stopped | target_hit | pass_this_period |
|---|---|---|---|---|---|---|---|---|---|---|
| H52_LIMIT | 4501 | -2.3 | 11.5 | -122.1 | 0.391 | 1.12 | 1.41 | 0.533 |  | False |
| H52_CONFIRM | 3181 | -11.1 | -18.5 | -77.1 | 0.427 | -1.75 | 0.88 | 0.402 |  | False |
| L52_LIMIT | 5032 | 16.9 | 37.7 | -140.4 | 0.362 | 2.35 | 1.88 | 0.609 |  | True |
| L52_CONFIRM | 3629 | 41.9 | -11.2 | -74.9 | 0.451 | 0.83 | 2.27 | 0.427 |  | False |
| GAPDN_TARGET | 28595 | -19.3 | -25.3 | 99.3 | 0.722 | -6.6 | -0.6 |  | 0.692 | False |
| GAPDN_BRACKET | 28597 | -27.3 | -36.1 | -123.4 | 0.466 | -7.22 | -2.74 |  | 0.45 | False |


## Gap-down trades by gap size (information only)

| rule | size | trades | net_bp | net_mkt_neutral_bp | median_bp | win | t_mn | t_raw |
|---|---|---|---|---|---|---|---|---|
| GAPDN_BRACKET | 1-2% | 22366 | -30.7 | -33.7 | -123.9 | 0.457 | -6.66 | -4.51 |
| GAPDN_BRACKET | 2-4% | 5158 | -21.0 | -48.7 | -61.5 | 0.493 | -4.93 | -1.3 |
| GAPDN_BRACKET | >=4% | 1073 | 13.4 | -25.3 | 41.1 | 0.515 | -1.37 | -0.23 |
| GAPDN_TARGET | 1-2% | 22365 | -23.9 | -22.7 | 96.5 | 0.74 | -6.19 | -0.97 |
| GAPDN_TARGET | 2-4% | 5157 | -7.7 | -36.6 | 199.3 | 0.671 | -2.36 | 0.06 |
| GAPDN_TARGET | >=4% | 1073 | 20.0 | -25.0 | 156.0 | 0.573 | -1.2 | 0.0 |
