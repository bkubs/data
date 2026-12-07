# Intraday pivot points vs. placebo levels (5-minute bars)

Generated 2026-12-07 00:24. 1410 securities, 2024-12-02 .. 2026-11-30; held = 30 minutes without a close more than 0.25% through; placebos x(1 +/- 0.5/0.75/1%); t on monthly clusters (24 months).

| level | side | touches | hold_real | hold_placebo | excess | t | excess_h1 | excess_h2 | better_than_random |
|---|---|---|---|---|---|---|---|---|---|
| P | resistance | 223341 | 0.568 | 0.555 | 0.0116 | 4.04 | 0.0145 | 0.0087 | True |
| P | support | 227910 | 0.563 | 0.552 | 0.0093 | 4.57 | 0.0141 | 0.0046 | True |
| R1 | resistance | 178188 | 0.593 | 0.573 | 0.0193 | 8.07 | 0.0181 | 0.0205 | True |
| S1 | support | 180527 | 0.58 | 0.563 | 0.0166 | 6.31 | 0.0149 | 0.0182 | True |

## Robustness: distance-matched placebos (prior close x level/prior-close ratio from 5/10/20 days earlier)

| level | side | touches | hold_real | hold_placebo | excess | t | excess_h1 | excess_h2 | better_than_random |
|---|---|---|---|---|---|---|---|---|---|
| P | resistance | 223329 | 0.568 | 0.565 | 0.0033 | 1.5 | 0.0045 | 0.0022 | False |
| P | support | 227896 | 0.563 | 0.561 | 0.002 | 1.21 | 0.0044 | -0.0004 | False |
| R1 | resistance | 178175 | 0.592 | 0.582 | 0.0101 | 5.01 | 0.0104 | 0.0098 | True |
| S1 | support | 180518 | 0.58 | 0.573 | 0.0051 | 2.21 | 0.0084 | 0.0017 | False |
