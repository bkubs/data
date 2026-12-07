# Level trades: explore (2017-12-01 .. 2021-12-31)

Generated 2026-12-07 00:39. Net of 10 bp per side; market-neutral = minus the equal-weight universe over the same window; t on monthly clusters.

| rule | trades | net_bp | net_mkt_neutral_bp | median_bp | win | t_mn | t_raw | stopped | target_hit | pass_this_period |
|---|---|---|---|---|---|---|---|---|---|---|
| H52_LIMIT | 19090 | -31.1 | -3.8 | -121.5 | 0.354 | 0.02 | -0.23 | 0.538 |  | False |
| H52_CONFIRM | 13296 | -46.8 | -20.9 | -114.7 | 0.372 | -1.15 | -0.86 | 0.42 |  | False |
| L52_LIMIT | 4400 | -68.7 | 47.4 | -166.3 | 0.308 | 1.48 | 1.74 | 0.691 |  | False |
| L52_CONFIRM | 3156 | -125.9 | -40.0 | -228.3 | 0.341 | -0.42 | 1.03 | 0.557 |  | False |
| GAPDN_TARGET | 49835 | -26.9 | -22.1 | 103.3 | 0.739 | -4.81 | -0.22 |  | 0.698 | False |
| GAPDN_BRACKET | 49840 | -29.2 | -31.8 | -122.5 | 0.471 | -8.6 | -3.08 |  | 0.448 | False |


## Gap-down trades by gap size (information only)

| rule | size | trades | net_bp | net_mkt_neutral_bp | median_bp | win | t_mn | t_raw |
|---|---|---|---|---|---|---|---|---|
| GAPDN_BRACKET | 1-2% | 34913 | -27.4 | -44.1 | -122.7 | 0.467 | -11.78 | -5.85 |
| GAPDN_BRACKET | 2-4% | 11618 | -31.4 | -0.7 | -121.3 | 0.48 | -2.29 | 0.37 |
| GAPDN_BRACKET | >=4% | 3309 | -41.0 | -11.6 | -57.2 | 0.483 | 1.04 | 1.42 |
| GAPDN_TARGET | 1-2% | 34908 | 0.0 | -28.2 | 99.5 | 0.785 | -6.13 | -0.29 |
| GAPDN_TARGET | 2-4% | 11618 | -97.8 | -7.0 | 197.5 | 0.648 | -0.87 | 0.45 |
| GAPDN_TARGET | >=4% | 3309 | -62.5 | -12.1 | 178.9 | 0.562 | 1.32 | 1.59 |
