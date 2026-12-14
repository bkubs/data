# Credit structures (30-60 DTE weekly ladder) + VRP filter

Portfolio on realized basis (P&L booked at exit).

| und | struct | mgmt | slip | vrp_filter | trades | CAGR_% | vol_% | sharpe | maxDD_% | H1_excess_%/yr | H1_sharpe | H2_excess_%/yr | H2_sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SPY | S1_put_spread | M0_expiry | 0.03 | False | 99 | 6.4 | 30.3 | 0.24 | -48.1 | -1.6 | -0.05 | 6.1 | 0.23 |
| SPY | S1_put_spread | M1_50pct_21dte | 0.03 | False | 99 | -2.4 | 17.1 | -0.29 | -22.5 | -1.5 | -0.08 | -11.3 | -1.01 |
| SPY | S1_put_spread | M2_M1_plus_stop | 0.03 | False | 99 | -14.5 | 16.5 | -1.11 | -28.8 | -17.8 | -1.27 | -17.5 | -1.25 |
| SPY | S2_strangle | M0_expiry | 0.03 | False | 100 | 10.1 | 11.2 | 0.55 | -14.9 | 5.0 | 0.34 | 7.6 | 0.82 |
| SPY | S2_strangle | M1_50pct_21dte | 0.03 | False | 100 | 7.4 | 4.1 | 0.78 | -5.4 | 5.8 | 1.47 | 1.3 | 0.27 |
| SPY | S2_strangle | M2_M1_plus_stop | 0.03 | False | 100 | 5.4 | 4.4 | 0.31 | -5.7 | 3.1 | 0.73 | -0.3 | -0.06 |
| SPY | S3_iron_condor | M0_expiry | 0.03 | False | 97 | 7.6 | 34.2 | 0.28 | -48.1 | 11.7 | 0.35 | -4.0 | -0.1 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.03 | False | 97 | -10.1 | 20.0 | -0.63 | -40.4 | -14.2 | -1.13 | -13.5 | -0.65 |
| SPY | S3_iron_condor | M2_M1_plus_stop | 0.03 | False | 97 | -19.8 | 29.1 | -0.74 | -56.1 | -35.5 | -1.36 | -9.4 | -0.51 |
| SPY | S4_short_put | M0_expiry | 0.03 | False | 100 | 5.9 | 2.4 | 0.73 | -3.6 | 0.4 | 0.13 | 3.3 | 2.52 |
| SPY | S4_short_put | M1_50pct_21dte | 0.03 | False | 100 | 5.0 | 0.8 | 0.97 | -0.8 | 0.8 | 0.77 | 1.0 | 1.42 |
| SPY | S4_short_put | M2_M1_plus_stop | 0.03 | False | 100 | 4.3 | 1.0 | 0.15 | -1.1 | 0.1 | 0.11 | 0.2 | 0.2 |
| QQQ | S1_put_spread | M0_expiry | 0.03 | False | 98 | 2.0 | 30.1 | 0.1 | -46.9 | 5.4 | 0.16 | -9.4 | -0.31 |
| QQQ | S1_put_spread | M1_50pct_21dte | 0.03 | False | 98 | -10.6 | 17.6 | -0.77 | -23.2 | -7.3 | -0.4 | -20.7 | -1.31 |
| QQQ | S1_put_spread | M2_M1_plus_stop | 0.03 | False | 98 | -29.4 | 21.8 | -1.67 | -49.7 | -17.9 | -1.18 | -40.3 | -2.13 |
| QQQ | S2_strangle | M0_expiry | 0.03 | False | 100 | -0.8 | 17.4 | -0.19 | -28.2 | 8.3 | 0.5 | -17.7 | -0.86 |
| QQQ | S2_strangle | M1_50pct_21dte | 0.03 | False | 100 | 1.1 | 7.8 | -0.34 | -16.7 | 7.7 | 1.79 | -13.2 | -1.19 |
| QQQ | S2_strangle | M2_M1_plus_stop | 0.03 | False | 100 | 0.1 | 7.8 | -0.47 | -11.2 | 0.6 | 0.08 | -8.6 | -1.03 |
| QQQ | S3_iron_condor | M0_expiry | 0.03 | False | 94 | -12.1 | 40.5 | -0.2 | -57.3 | 18.8 | 0.5 | -47.9 | -0.97 |
| QQQ | S3_iron_condor | M1_50pct_21dte | 0.03 | False | 94 | -37.6 | 30.3 | -1.52 | -66.8 | -6.9 | -0.55 | -61.3 | -1.89 |
| QQQ | S3_iron_condor | M2_M1_plus_stop | 0.03 | False | 94 | -36.8 | 28.1 | -1.62 | -64.0 | -13.4 | -0.81 | -54.2 | -2.08 |
| QQQ | S4_short_put | M0_expiry | 0.03 | False | 100 | 5.8 | 3.1 | 0.54 | -4.2 | 0.8 | 0.21 | 2.6 | 1.16 |
| QQQ | S4_short_put | M1_50pct_21dte | 0.03 | False | 100 | 4.8 | 1.2 | 0.49 | -1.2 | 0.7 | 0.46 | 0.6 | 0.58 |
| QQQ | S4_short_put | M2_M1_plus_stop | 0.03 | False | 100 | 4.1 | 1.3 | -0.05 | -1.7 | 0.0 | 0.03 | -0.2 | -0.14 |
| IWM | S1_put_spread | M0_expiry | 0.03 | False | 97 | 2.6 | 45.4 | 0.24 | -72.7 | -25.9 | -0.67 | 21.3 | 0.77 |
| IWM | S1_put_spread | M1_50pct_21dte | 0.03 | False | 97 | -9.3 | 20.0 | -0.58 | -35.3 | -26.4 | -1.18 | -0.5 | -0.05 |
| IWM | S1_put_spread | M2_M1_plus_stop | 0.03 | False | 97 | -16.1 | 26.5 | -0.66 | -48.5 | -39.0 | -1.38 | -0.2 | -0.02 |
| IWM | S2_strangle | M0_expiry | 0.03 | False | 100 | 22.6 | 10.6 | 1.6 | -14.2 | 15.3 | 1.04 | 26.0 | 3.55 |
| IWM | S2_strangle | M1_50pct_21dte | 0.03 | False | 100 | 8.6 | 5.9 | 0.74 | -8.8 | 1.9 | 0.25 | 7.3 | 1.74 |
| IWM | S2_strangle | M2_M1_plus_stop | 0.03 | False | 100 | 7.6 | 5.8 | 0.6 | -10.5 | -0.2 | -0.03 | 7.4 | 1.78 |
| IWM | S3_iron_condor | M0_expiry | 0.03 | False | 92 | 16.1 | 35.2 | 0.5 | -46.4 | 6.1 | 0.17 | 19.6 | 0.49 |
| IWM | S3_iron_condor | M1_50pct_21dte | 0.03 | False | 92 | -19.3 | 26.8 | -0.81 | -58.1 | -37.3 | -1.47 | -7.1 | -0.47 |
| IWM | S3_iron_condor | M2_M1_plus_stop | 0.03 | False | 92 | -18.5 | 23.8 | -0.9 | -56.8 | -35.8 | -1.86 | -7.1 | -0.47 |
| IWM | S4_short_put | M0_expiry | 0.03 | False | 100 | 6.8 | 2.6 | 1.0 | -4.2 | 0.4 | 0.12 | 5.1 | 3.98 |
| IWM | S4_short_put | M1_50pct_21dte | 0.03 | False | 100 | 5.1 | 1.2 | 0.73 | -1.5 | 0.3 | 0.18 | 1.6 | 2.14 |
| IWM | S4_short_put | M2_M1_plus_stop | 0.03 | False | 100 | 5.2 | 1.1 | 0.9 | -1.2 | 0.5 | 0.33 | 1.6 | 2.14 |
| SPY | S1_put_spread | M0_expiry | 0.03 | True | 64 | -7.1 | 28.9 | -0.23 | -39.1 | -11.7 | -0.39 | -10.3 | -0.4 |
| SPY | S1_put_spread | M1_50pct_21dte | 0.03 | True | 64 | -10.2 | 14.6 | -0.93 | -19.3 | -11.3 | -0.7 | -16.3 | -1.48 |
| SPY | S1_put_spread | M2_M1_plus_stop | 0.03 | True | 64 | -12.3 | 13.4 | -1.21 | -23.5 | -8.5 | -0.85 | -22.5 | -1.62 |
| SPY | S2_strangle | M0_expiry | 0.03 | True | 65 | 4.8 | 11.3 | 0.11 | -14.4 | -1.7 | -0.12 | 2.9 | 0.32 |
| SPY | S2_strangle | M1_50pct_21dte | 0.03 | True | 65 | 5.3 | 3.8 | 0.32 | -4.9 | 3.3 | 1.0 | -0.8 | -0.16 |
| SPY | S2_strangle | M2_M1_plus_stop | 0.03 | True | 65 | 4.5 | 3.6 | 0.12 | -4.3 | 3.3 | 1.22 | -2.3 | -0.49 |
| SPY | S3_iron_condor | M0_expiry | 0.03 | True | 63 | -0.9 | 33.1 | 0.03 | -41.7 | 2.0 | 0.06 | -11.8 | -0.33 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.03 | True | 63 | -9.3 | 16.8 | -0.74 | -31.9 | -9.3 | -0.88 | -16.7 | -0.88 |
| SPY | S3_iron_condor | M2_M1_plus_stop | 0.03 | True | 63 | -11.2 | 17.9 | -0.8 | -32.1 | -16.3 | -1.17 | -13.4 | -0.78 |
| SPY | S4_short_put | M0_expiry | 0.03 | True | 65 | 4.6 | 2.3 | 0.22 | -3.3 | -1.0 | -0.31 | 1.9 | 1.56 |
| SPY | S4_short_put | M1_50pct_21dte | 0.03 | True | 65 | 4.6 | 0.7 | 0.61 | -0.7 | 0.6 | 0.71 | 0.4 | 0.57 |
| SPY | S4_short_put | M2_M1_plus_stop | 0.03 | True | 65 | 4.2 | 0.8 | 0.09 | -0.8 | 0.6 | 0.87 | -0.4 | -0.43 |
| QQQ | S1_put_spread | M0_expiry | 0.03 | True | 57 | -10.9 | 23.6 | -0.54 | -42.4 | 8.0 | 0.39 | -35.8 | -1.23 |
| QQQ | S1_put_spread | M1_50pct_21dte | 0.03 | True | 57 | -10.5 | 13.0 | -1.1 | -24.5 | -1.2 | -0.14 | -26.3 | -1.69 |
| QQQ | S1_put_spread | M2_M1_plus_stop | 0.03 | True | 57 | -19.6 | 15.9 | -1.54 | -39.8 | 0.3 | 0.03 | -42.9 | -2.34 |
| QQQ | S2_strangle | M0_expiry | 0.03 | True | 58 | -2.0 | 12.3 | -0.44 | -23.4 | 7.8 | 0.99 | -19.4 | -1.16 |
| QQQ | S2_strangle | M1_50pct_21dte | 0.03 | True | 58 | 1.6 | 5.5 | -0.42 | -12.2 | 7.3 | 3.07 | -12.0 | -1.45 |
| QQQ | S2_strangle | M2_M1_plus_stop | 0.03 | True | 58 | 1.6 | 5.4 | -0.43 | -11.2 | 6.1 | 2.16 | -10.8 | -1.4 |
| QQQ | S3_iron_condor | M0_expiry | 0.03 | True | 55 | -26.9 | 36.8 | -0.76 | -66.1 | 8.6 | 0.35 | -61.7 | -1.5 |
| QQQ | S3_iron_condor | M1_50pct_21dte | 0.03 | True | 55 | -29.1 | 20.9 | -1.73 | -56.9 | -3.2 | -0.36 | -53.6 | -2.18 |
| QQQ | S3_iron_condor | M2_M1_plus_stop | 0.03 | True | 55 | -30.2 | 21.5 | -1.74 | -58.2 | -3.2 | -0.36 | -55.2 | -2.28 |
| QQQ | S4_short_put | M0_expiry | 0.03 | True | 58 | 4.8 | 1.9 | 0.34 | -2.8 | 1.3 | 0.7 | 0.1 | 0.05 |
| QQQ | S4_short_put | M1_50pct_21dte | 0.03 | True | 58 | 4.5 | 0.8 | 0.45 | -1.1 | 1.3 | 2.05 | -0.4 | -0.42 |
| QQQ | S4_short_put | M2_M1_plus_stop | 0.03 | True | 58 | 4.1 | 1.0 | -0.01 | -1.7 | 1.3 | 2.25 | -1.3 | -0.91 |
| IWM | S1_put_spread | M0_expiry | 0.03 | True | 64 | -21.5 | 50.3 | -0.26 | -76.3 | -54.5 | -1.43 | 5.7 | 0.23 |
| IWM | S1_put_spread | M1_50pct_21dte | 0.03 | True | 64 | -8.5 | 17.2 | -0.66 | -29.6 | -22.4 | -1.12 | -2.9 | -0.35 |
| IWM | S1_put_spread | M2_M1_plus_stop | 0.03 | True | 64 | -7.9 | 13.7 | -0.82 | -27.7 | -21.5 | -1.45 | -2.6 | -0.32 |
| IWM | S2_strangle | M0_expiry | 0.03 | True | 67 | 12.4 | 10.5 | 0.78 | -14.4 | 2.1 | 0.15 | 15.3 | 2.32 |
| IWM | S2_strangle | M1_50pct_21dte | 0.03 | True | 67 | 8.2 | 3.9 | 0.98 | -4.4 | 3.4 | 0.82 | 5.0 | 1.23 |
| IWM | S2_strangle | M2_M1_plus_stop | 0.03 | True | 67 | 6.8 | 4.1 | 0.65 | -5.5 | 0.4 | 0.1 | 5.1 | 1.26 |
| IWM | S3_iron_condor | M0_expiry | 0.03 | True | 62 | -9.9 | 43.7 | -0.09 | -49.0 | -22.3 | -0.64 | -5.4 | -0.14 |
| IWM | S3_iron_condor | M1_50pct_21dte | 0.03 | True | 62 | -5.6 | 16.3 | -0.52 | -28.7 | -12.7 | -0.78 | -6.7 | -0.5 |
| IWM | S3_iron_condor | M2_M1_plus_stop | 0.03 | True | 62 | -7.2 | 16.1 | -0.63 | -31.6 | -15.9 | -1.08 | -6.7 | -0.5 |
| IWM | S4_short_put | M0_expiry | 0.03 | True | 67 | 4.9 | 2.5 | 0.29 | -4.3 | -1.9 | -0.56 | 3.3 | 2.95 |
| IWM | S4_short_put | M1_50pct_21dte | 0.03 | True | 67 | 4.9 | 0.9 | 0.75 | -1.3 | 0.2 | 0.16 | 1.3 | 2.09 |
| IWM | S4_short_put | M2_M1_plus_stop | 0.03 | True | 67 | 4.7 | 0.9 | 0.57 | -0.8 | -0.2 | -0.15 | 1.3 | 2.09 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.0 | False | 97 | 11.7 | 14.3 | 0.56 | -24.4 | 5.5 | 0.47 | 10.6 | 0.57 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.06 | False | 97 | -36.4 | 32.1 | -1.36 | -69.7 | -32.0 | -2.26 | -36.2 | -1.55 |
| SPY | BUY & HOLD |  | 0.0 | False | 0 | 11.3 | 17.6 | 0.46 | -18.8 | 12.0 | 0.6 | 5.1 | 0.34 |
| QQQ | BUY & HOLD |  | 0.0 | False | 0 | 11.9 | 23.9 | 0.42 | -22.8 | 15.5 | 0.64 | 5.2 | 0.22 |
| IWM | BUY & HOLD |  | 0.0 | False | 0 | 10.1 | 21.2 | 0.37 | -25.0 | 6.5 | 0.28 | 10.4 | 0.55 |


## Per trade (return on risk capital)

| und | struct | mgmt | slip | n | mean_ret_on_risk_% | win | worst_% | t_monthly | H1_mean_% | H1_t | H2_mean_% | H2_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IWM | S1_put_spread | M0_expiry | 0.03 | 97 | -0.26 | 0.856 | -102.8 | 0.07 | -2.65 | -0.23 | 2.09 | 0.59 |
| IWM | S1_put_spread | M1_50pct_21dte | 0.03 | 97 | -2.12 | 0.722 | -83.6 | -0.76 | -4.2 | -0.87 | -0.08 | 0.12 |
| IWM | S1_put_spread | M2_M1_plus_stop | 0.03 | 97 | -3.08 | 0.722 | -111.4 | -0.97 | -6.19 | -1.1 | -0.03 | 0.14 |
| IWM | S2_strangle | M0_expiry | 0.03 | 100 | 3.26 | 0.84 | -62.0 | 2.14 | 2.94 | 0.93 | 3.61 | 3.52 |
| IWM | S2_strangle | M1_50pct_21dte | 0.03 | 100 | 0.74 | 0.79 | -31.7 | 1.32 | 0.23 | 0.27 | 1.27 | 2.11 |
| IWM | S2_strangle | M2_M1_plus_stop | 0.03 | 100 | 0.58 | 0.78 | -25.2 | 0.99 | -0.09 | 0.03 | 1.28 | 2.14 |
| IWM | S3_iron_condor | M0_expiry | 0.03 | 92 | 2.23 | 0.761 | -104.9 | 0.62 | 3.19 | 0.46 | 1.23 | 0.39 |
| IWM | S3_iron_condor | M1_50pct_21dte | 0.03 | 92 | -3.71 | 0.62 | -113.9 | -1.27 | -6.9 | -1.66 | -0.38 | 0.03 |
| IWM | S3_iron_condor | M2_M1_plus_stop | 0.03 | 92 | -3.59 | 0.62 | -85.3 | -1.21 | -6.66 | -1.56 | -0.37 | 0.03 |
| IWM | S4_short_put | M0_expiry | 0.03 | 100 | 0.45 | 0.87 | -14.8 | 1.13 | 0.18 | 0.17 | 0.73 | 4.18 |
| IWM | S4_short_put | M1_50pct_21dte | 0.03 | 100 | 0.15 | 0.8 | -8.0 | 1.03 | 0.04 | 0.16 | 0.27 | 2.11 |
| IWM | S4_short_put | M2_M1_plus_stop | 0.03 | 100 | 0.17 | 0.8 | -5.1 | 1.3 | 0.07 | 0.31 | 0.27 | 2.11 |
| QQQ | S1_put_spread | M0_expiry | 0.03 | 98 | -0.36 | 0.857 | -102.2 | -0.07 | 1.9 | 0.25 | -2.71 | -0.32 |
| QQQ | S1_put_spread | M1_50pct_21dte | 0.03 | 98 | -2.28 | 0.724 | -86.7 | -1.02 | -0.94 | -0.32 | -3.67 | -1.01 |
| QQQ | S1_put_spread | M2_M1_plus_stop | 0.03 | 98 | -4.71 | 0.704 | -51.8 | -1.94 | -2.55 | -0.85 | -6.97 | -1.77 |
| QQQ | S2_strangle | M0_expiry | 0.03 | 100 | -0.79 | 0.83 | -81.2 | -0.23 | 1.88 | 0.52 | -3.57 | -0.66 |
| QQQ | S2_strangle | M1_50pct_21dte | 0.03 | 100 | -0.49 | 0.76 | -45.0 | -0.35 | 1.2 | 1.38 | -2.24 | -0.88 |
| QQQ | S2_strangle | M2_M1_plus_stop | 0.03 | 100 | -0.65 | 0.75 | -29.2 | -0.48 | 0.14 | 0.24 | -1.48 | -0.74 |
| QQQ | S3_iron_condor | M0_expiry | 0.03 | 94 | -2.6 | 0.723 | -105.9 | -0.35 | 5.19 | 0.41 | -10.39 | -0.75 |
| QQQ | S3_iron_condor | M1_50pct_21dte | 0.03 | 94 | -5.84 | 0.617 | -119.5 | -1.27 | -0.85 | 0.07 | -10.83 | -1.42 |
| QQQ | S3_iron_condor | M2_M1_plus_stop | 0.03 | 94 | -5.76 | 0.617 | -119.5 | -1.44 | -1.91 | -0.21 | -9.6 | -1.54 |
| QQQ | S4_short_put | M0_expiry | 0.03 | 100 | 0.28 | 0.88 | -16.2 | 0.53 | 0.23 | 0.23 | 0.33 | 0.56 |
| QQQ | S4_short_put | M1_50pct_21dte | 0.03 | 100 | 0.1 | 0.8 | -6.1 | 0.4 | 0.11 | 0.4 | 0.09 | 0.15 |
| QQQ | S4_short_put | M2_M1_plus_stop | 0.03 | 100 | -0.01 | 0.78 | -5.3 | -0.58 | 0.02 | 0.1 | -0.04 | -0.7 |
| SPY | S1_put_spread | M0_expiry | 0.03 | 99 | 0.38 | 0.879 | -101.9 | 0.03 | 0.76 | 0.1 | -0.01 | -0.07 |
| SPY | S1_put_spread | M1_50pct_21dte | 0.03 | 99 | -1.05 | 0.707 | -76.5 | -0.83 | -0.08 | -0.1 | -2.03 | -1.29 |
| SPY | S1_put_spread | M2_M1_plus_stop | 0.03 | 99 | -2.81 | 0.697 | -47.1 | -1.56 | -2.57 | -0.74 | -3.05 | -1.45 |
| SPY | S2_strangle | M0_expiry | 0.03 | 100 | 0.99 | 0.84 | -59.4 | 0.72 | 1.23 | 0.42 | 0.75 | 0.62 |
| SPY | S2_strangle | M1_50pct_21dte | 0.03 | 100 | 0.54 | 0.79 | -25.8 | 1.01 | 0.96 | 1.39 | 0.1 | 0.13 |
| SPY | S2_strangle | M2_M1_plus_stop | 0.03 | 100 | 0.21 | 0.77 | -23.9 | -0.33 | 0.57 | 0.77 | -0.16 | -0.77 |
| SPY | S3_iron_condor | M0_expiry | 0.03 | 97 | 0.58 | 0.784 | -103.2 | 0.27 | 3.64 | 0.56 | -2.41 | -0.09 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.0 | 97 | 1.32 | 0.753 | -82.9 | 0.65 | 1.24 | 0.57 | 1.39 | 0.39 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.03 | 97 | -2.24 | 0.67 | -94.9 | -0.86 | -1.99 | -0.64 | -2.49 | -0.59 |
| SPY | S3_iron_condor | M1_50pct_21dte | 0.06 | 97 | -5.53 | 0.577 | -114.2 | -2.02 | -4.91 | -1.58 | -6.14 | -1.34 |
| SPY | S3_iron_condor | M2_M1_plus_stop | 0.03 | 97 | -3.57 | 0.66 | -94.9 | -1.18 | -5.37 | -1.11 | -1.82 | -0.49 |
| SPY | S4_short_put | M0_expiry | 0.03 | 100 | 0.3 | 0.89 | -13.2 | 0.82 | 0.15 | 0.19 | 0.45 | 1.51 |
| SPY | S4_short_put | M1_50pct_21dte | 0.03 | 100 | 0.14 | 0.81 | -4.0 | 0.97 | 0.13 | 0.63 | 0.15 | 0.78 |
| SPY | S4_short_put | M2_M1_plus_stop | 0.03 | 100 | 0.03 | 0.8 | -5.2 | -0.53 | 0.03 | 0.17 | 0.02 | -0.67 |


## Per-trade by IV/RV cohort

| und | struct | mgmt | hi | n | mean_ret_on_risk_% | win |
|---|---|---|---|---|---|---|
| IWM | S1_put_spread | M0_expiry | False | 33 | 10.42 | 0.97 |
| IWM | S1_put_spread | M0_expiry | True | 64 | -5.76 | 0.797 |
| IWM | S1_put_spread | M1_50pct_21dte | False | 33 | -0.35 | 0.758 |
| IWM | S1_put_spread | M1_50pct_21dte | True | 64 | -3.03 | 0.703 |
| IWM | S1_put_spread | M2_M1_plus_stop | False | 33 | -3.45 | 0.758 |
| IWM | S1_put_spread | M2_M1_plus_stop | True | 64 | -2.89 | 0.703 |
| IWM | S2_strangle | M0_expiry | False | 33 | 5.65 | 0.97 |
| IWM | S2_strangle | M0_expiry | True | 67 | 2.09 | 0.776 |
| IWM | S2_strangle | M1_50pct_21dte | False | 33 | 0.22 | 0.758 |
| IWM | S2_strangle | M1_50pct_21dte | True | 67 | 1.0 | 0.806 |
| IWM | S2_strangle | M2_M1_plus_stop | False | 33 | 0.41 | 0.758 |
| IWM | S2_strangle | M2_M1_plus_stop | True | 67 | 0.67 | 0.791 |
| IWM | S3_iron_condor | M0_expiry | False | 30 | 13.97 | 0.9 |
| IWM | S3_iron_condor | M0_expiry | True | 62 | -3.45 | 0.694 |
| IWM | S3_iron_condor | M1_50pct_21dte | False | 30 | -6.32 | 0.567 |
| IWM | S3_iron_condor | M1_50pct_21dte | True | 62 | -2.45 | 0.645 |
| IWM | S3_iron_condor | M2_M1_plus_stop | False | 30 | -5.14 | 0.567 |
| IWM | S3_iron_condor | M2_M1_plus_stop | True | 62 | -2.83 | 0.645 |
| IWM | S4_short_put | M0_expiry | False | 33 | 0.98 | 0.97 |
| IWM | S4_short_put | M0_expiry | True | 67 | 0.18 | 0.821 |
| IWM | S4_short_put | M1_50pct_21dte | False | 33 | 0.11 | 0.848 |
| IWM | S4_short_put | M1_50pct_21dte | True | 67 | 0.18 | 0.776 |
| IWM | S4_short_put | M2_M1_plus_stop | False | 33 | 0.23 | 0.848 |
| IWM | S4_short_put | M2_M1_plus_stop | True | 67 | 0.13 | 0.776 |
| QQQ | S1_put_spread | M0_expiry | False | 41 | 4.72 | 0.927 |
| QQQ | S1_put_spread | M0_expiry | True | 57 | -4.01 | 0.807 |
| QQQ | S1_put_spread | M1_50pct_21dte | False | 41 | -0.03 | 0.78 |
| QQQ | S1_put_spread | M1_50pct_21dte | True | 57 | -3.9 | 0.684 |
| QQQ | S1_put_spread | M2_M1_plus_stop | False | 41 | -2.85 | 0.756 |
| QQQ | S1_put_spread | M2_M1_plus_stop | True | 57 | -6.05 | 0.667 |
| QQQ | S2_strangle | M0_expiry | False | 42 | 0.44 | 0.905 |
| QQQ | S2_strangle | M0_expiry | True | 58 | -1.69 | 0.776 |
| QQQ | S2_strangle | M1_50pct_21dte | False | 42 | -0.17 | 0.833 |
| QQQ | S2_strangle | M1_50pct_21dte | True | 58 | -0.71 | 0.707 |
| QQQ | S2_strangle | M2_M1_plus_stop | False | 42 | -0.58 | 0.81 |
| QQQ | S2_strangle | M2_M1_plus_stop | True | 58 | -0.7 | 0.707 |
| QQQ | S3_iron_condor | M0_expiry | False | 39 | 4.84 | 0.846 |
| QQQ | S3_iron_condor | M0_expiry | True | 55 | -7.88 | 0.636 |
| QQQ | S3_iron_condor | M1_50pct_21dte | False | 39 | -2.31 | 0.769 |
| QQQ | S3_iron_condor | M1_50pct_21dte | True | 55 | -8.34 | 0.509 |
| QQQ | S3_iron_condor | M2_M1_plus_stop | False | 39 | -1.8 | 0.769 |
| QQQ | S3_iron_condor | M2_M1_plus_stop | True | 55 | -8.56 | 0.509 |
| QQQ | S4_short_put | M0_expiry | False | 42 | 0.4 | 0.952 |
| QQQ | S4_short_put | M0_expiry | True | 58 | 0.19 | 0.828 |
| QQQ | S4_short_put | M1_50pct_21dte | False | 42 | 0.1 | 0.857 |
| QQQ | S4_short_put | M1_50pct_21dte | True | 58 | 0.1 | 0.759 |
| QQQ | S4_short_put | M2_M1_plus_stop | False | 42 | -0.02 | 0.81 |
| QQQ | S4_short_put | M2_M1_plus_stop | True | 58 | -0.01 | 0.759 |
| SPY | S1_put_spread | M0_expiry | False | 35 | 6.01 | 0.971 |
| SPY | S1_put_spread | M0_expiry | True | 64 | -2.71 | 0.828 |
| SPY | S1_put_spread | M1_50pct_21dte | False | 35 | 3.28 | 0.829 |
| SPY | S1_put_spread | M1_50pct_21dte | True | 64 | -3.41 | 0.641 |
| SPY | S1_put_spread | M2_M1_plus_stop | False | 35 | -0.88 | 0.8 |
| SPY | S1_put_spread | M2_M1_plus_stop | True | 64 | -3.86 | 0.641 |
| SPY | S2_strangle | M0_expiry | False | 35 | 2.54 | 0.886 |
| SPY | S2_strangle | M0_expiry | True | 65 | 0.16 | 0.815 |
| SPY | S2_strangle | M1_50pct_21dte | False | 35 | 1.0 | 0.886 |
| SPY | S2_strangle | M1_50pct_21dte | True | 65 | 0.3 | 0.738 |
| SPY | S2_strangle | M2_M1_plus_stop | False | 35 | 0.43 | 0.857 |
| SPY | S2_strangle | M2_M1_plus_stop | True | 65 | 0.1 | 0.723 |
| SPY | S3_iron_condor | M0_expiry | False | 34 | 4.01 | 0.824 |
| SPY | S3_iron_condor | M0_expiry | True | 63 | -1.27 | 0.762 |
| SPY | S3_iron_condor | M1_50pct_21dte | False | 34 | -0.34 | 0.706 |
| SPY | S3_iron_condor | M1_50pct_21dte | True | 63 | -3.27 | 0.651 |
| SPY | S3_iron_condor | M2_M1_plus_stop | False | 34 | -3.35 | 0.676 |
| SPY | S3_iron_condor | M2_M1_plus_stop | True | 63 | -3.7 | 0.651 |
| SPY | S4_short_put | M0_expiry | False | 35 | 0.61 | 0.971 |
| SPY | S4_short_put | M0_expiry | True | 65 | 0.13 | 0.846 |
| SPY | S4_short_put | M1_50pct_21dte | False | 35 | 0.18 | 0.886 |
| SPY | S4_short_put | M1_50pct_21dte | True | 65 | 0.12 | 0.769 |
| SPY | S4_short_put | M2_M1_plus_stop | False | 35 | 0.04 | 0.857 |
| SPY | S4_short_put | M2_M1_plus_stop | True | 65 | 0.02 | 0.769 |
