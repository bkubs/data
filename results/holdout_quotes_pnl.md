> **INVALID: lookahead bug.** These results used whole-day spread/depth/trade-count normalizers (future information). With causal features the edge disappears. See README, "Retraction".

# Daily dollar P&L, frozen quote model, holdout period

Holdout trades (2026-09-01 .. 2026-12-31), entries 09:35-12:00, 1 s delay, NBBO both ways, 0.3c/share/side. Each trade's size = min(size per trade, median displayed touch depth for that ticker). `capital_max` = one max-size position in every ticker at once.

## Displayed touch depth (median min(bid size, ask size) x price, 09:35-12:00)

| ticker | touch_depth_usd |
|---|---|
| OKLO | 3056.0 |
| IONQ | 3719.0 |
| CRWV | 6787.0 |
| QBTS | 11396.0 |
| INTC | 12530.0 |
| MPWR | 12690.2 |
| APP | 13172.0 |
| AAPL | 13834.8 |
| GOOGL | 13845.599999999999 |
| AVGO | 14045.2 |
| TSLA | 14725.599999999999 |
| NFLX | 15506.0 |
| MSFT | 20932.0 |
| AMZN | 24772.0 |
| META | 27205.2 |
| GEV | 36865.8 |
| LLY | 45750.8 |

## Daily P&L

| k | tickers | size_per_trade | avg_size | trades_per_day | mean_day | median_day | stdev_day | worst_day | best_day | pct_up_days | per_year_252d | sharpe_ann | capital_max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1.0 | all 17 | 5000 | 4821 | 221 | 146 | 170 | 302 | -763 | 886 | 0.71 | 36918 | 7.7 | 85000 |
| 1.0 | all 17 | 10000 | 8958 | 221 | 266 | 285 | 506 | -1184 | 1427 | 0.71 | 67038 | 8.3 | 170000 |
| 1.0 | all 17 | 25000 | 14185 | 221 | 305 | 288 | 705 | -1215 | 2212 | 0.7 | 76812 | 6.9 | 425000 |
| 1.0 | all 17 | 50000 | 14762 | 221 | 221 | 187 | 753 | -1380 | 2434 | 0.64 | 55685 | 4.7 | 777764 |
| 1.0 | excl. high-priced 5 (post hoc) | 5000 | 4804 | 202 | 217 | 211 | 305 | -746 | 1055 | 0.8 | 54620 | 11.3 | 60000 |
| 1.0 | excl. high-priced 5 (post hoc) | 10000 | 8858 | 202 | 407 | 413 | 509 | -1150 | 1800 | 0.79 | 102443 | 12.7 | 120000 |
| 1.0 | excl. high-priced 5 (post hoc) | 25000 | 13338 | 202 | 571 | 537 | 683 | -1195 | 2277 | 0.82 | 143826 | 13.3 | 297264 |
| 1.0 | excl. high-priced 5 (post hoc) | 50000 | 13338 | 202 | 571 | 537 | 683 | -1195 | 2277 | 0.82 | 143826 | 13.3 | 297264 |
| 1.5 | all 17 | 5000 | 4815 | 118 | 174 | 172 | 228 | -422 | 677 | 0.77 | 43943 | 12.1 | 85000 |
| 1.5 | all 17 | 10000 | 8857 | 118 | 316 | 293 | 384 | -635 | 1299 | 0.8 | 79606 | 13.1 | 170000 |
| 1.5 | all 17 | 25000 | 13550 | 118 | 419 | 436 | 557 | -887 | 1775 | 0.77 | 105557 | 11.9 | 425000 |
| 1.5 | all 17 | 50000 | 13975 | 118 | 387 | 388 | 595 | -952 | 1879 | 0.74 | 97398 | 10.3 | 777764 |
| 1.5 | excl. high-priced 5 (post hoc) | 5000 | 4801 | 110 | 202 | 216 | 225 | -362 | 873 | 0.83 | 50832 | 14.2 | 60000 |
| 1.5 | excl. high-priced 5 (post hoc) | 10000 | 8775 | 110 | 371 | 381 | 378 | -514 | 1501 | 0.83 | 93385 | 15.6 | 120000 |
| 1.5 | excl. high-priced 5 (post hoc) | 25000 | 12860 | 110 | 526 | 519 | 510 | -635 | 1997 | 0.85 | 132462 | 16.4 | 297264 |
| 1.5 | excl. high-priced 5 (post hoc) | 50000 | 12860 | 110 | 526 | 519 | 510 | -635 | 1997 | 0.85 | 132462 | 16.4 | 297264 |
