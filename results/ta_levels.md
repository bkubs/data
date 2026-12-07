# Support/resistance levels vs. placebo levels (daily)

Generated 2026-12-07 00:15. 1410 securities (> $50, ADV >= $5M), 2017-12-01 .. 2026-11-30. Hold rate = share of touches where the level held for 5 days; excess = real - placebo, t on monthly clusters. Gap fill: fill rate vs. reaching an equally distant level on no-gap days.

| indicator | side | variant | touches | hold_real | hold_placebo | excess | t | excess_h1 | excess_h2 | better_than_random |
|---|---|---|---|---|---|---|---|---|---|---|
| ROUND | resistance | real | 67002 | 0.444 | 0.446 | -0.0022 | -1.09 | 0.0014 | -0.0057 | False |
| ROUND | support | real | 65979 | 0.478 | 0.476 | 0.0019 | 0.97 | -0.0002 | 0.0041 | False |
| HIGH52_LOW52 | resistance | real | 26820 | 0.521 | 0.479 | 0.0404 | 5.38 | 0.0372 | 0.0436 | True |
| HIGH52_LOW52 | support | real | 10864 | 0.413 | 0.405 | 0.0172 | 1.26 | 0.0076 | 0.0264 | False |
| SWING20 | resistance | real | 66114 | 0.477 | 0.435 | 0.0449 | 7.2 | 0.0392 | 0.0506 | True |
| SWING20 | support | real | 60103 | 0.463 | 0.469 | -0.0015 | -0.27 | -0.0118 | 0.0088 | False |
| PRIORDAY | resistance | real | 24589 | 0.542 | 0.438 | 0.084 | 8.91 | 0.0675 | 0.1004 | True |
| PRIORDAY | support | real | 25964 | 0.561 | 0.488 | 0.0619 | 7.17 | 0.0494 | 0.0745 | True |
| FIB | resistance | r0.382 | 30693 | 0.416 | 0.419 | -0.003 | -0.64 | -0.0087 | 0.0027 | False |
| FIB | support | r0.382 | 36587 | 0.457 | 0.456 | -0.0016 | -0.42 | -0.0041 | 0.0009 | False |
| FIB | resistance | r0.5 | 26793 | 0.426 | 0.419 | 0.0078 | 1.9 | 0.0089 | 0.0067 | False |
| FIB | support | r0.5 | 29697 | 0.447 | 0.456 | -0.0091 | -2.35 | -0.0121 | -0.006 | False |
| FIB | resistance | r0.618 | 22705 | 0.424 | 0.419 | 0.0154 | 3.15 | 0.024 | 0.0069 | True |
| FIB | support | r0.618 | 24342 | 0.443 | 0.456 | -0.0118 | -2.23 | -0.009 | -0.0145 | False |
| GAPFILL | gap up | prior close | 308789 | 0.682 | 0.642 | 0.0366 | 4.8 | 0.0251 | 0.0481 | True |
| GAPFILL | gap down | prior close | 280359 | 0.711 | 0.646 | 0.0733 | 8.27 | 0.0866 | 0.06 | True |


## Per-security screen

| indicator | tests | nominal_p05 | expected_by_chance | fdr_q05 | persistence_corr |
|---|---|---|---|---|---|
| ROUND | 2520 | 127 | 126 | 0 | 0.003 |
| HIGH52_LOW52 | 698 | 107 | 35 | 2 | 0.156 |
| SWING20 | 2559 | 206 | 128 | 7 | 0.16 |
| PRIORDAY | 834 | 156 | 42 | 20 | -0.002 |
| FIB r0.382 | 1968 | 59 | 98 | 0 | 0.02 |
| FIB r0.5 | 1691 | 38 | 85 | 0 | 0.023 |
| FIB r0.618 | 1230 | 28 | 62 | 0 | -0.024 |

## Robustness: distance-matched placebos and gap-fill mirror test

| indicator | check | side | touches | hold_real | hold_placebo | excess | t | excess_h1 | excess_h2 | better_than_random |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIORDAY | distance-matched placebo | support | 25964 | 0.561 | 0.548 | 0.0214 | 2.59 | 0.0178 | 0.0251 | False |
| PRIORDAY | distance-matched placebo | resistance | 24589 | 0.542 | 0.518 | 0.0184 | 1.88 | 0.0008 | 0.0359 | False |
| SWING20 | distance-matched placebo | support | 60103 | 0.463 | 0.488 | -0.0013 | -0.15 | 0.0004 | -0.003 | False |
| SWING20 | distance-matched placebo | resistance | 66114 | 0.477 | 0.468 | 0.0302 | 3.45 | 0.0284 | 0.0321 | True |
| HIGH52_LOW52 | distance-matched placebo | support | 10864 | 0.413 | 0.444 | 0.0201 | 1.29 | 0.0261 | 0.0143 | False |
| HIGH52_LOW52 | distance-matched placebo | resistance | 26820 | 0.521 | 0.496 | 0.0483 | 4.93 | 0.057 | 0.0395 | True |
| GAPFILL | vs. mirror level, same gap day | gap up | 309696 | 0.683 | 0.693 | -0.0058 | -0.37 | -0.0134 | 0.0018 | False |
| GAPFILL | vs. mirror level, same gap day | gap down | 281117 | 0.711 | 0.666 | 0.0852 | 5.08 | 0.0978 | 0.0727 | True |
