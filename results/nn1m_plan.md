# Next-minute direction classifier: pre-registered plan

Written before any result is looked at.

## Question
Can a neural net predict whether a US stock's next 1-minute bar closes up or down?
If so, is the edge large enough to trade after costs, and which tickers and features carry it?

## Universe and rows
- Common stocks (type CS) with the prior day's close >= $20 (unadjusted, so no lookahead).
- Regular session only. Days with an earnings release at -1/0/+1 and early-close days are excluded.
- One row per (ticker, minute t) where bar t and bar t+1 both exist, for 09:35 <= t <= 15:58.
- A random sample of rows is kept: 5% of explore rows (training) and 10% of validate and holdout rows.

## Labels
- **Primary, Y_CC:** 1 if close[t+1] > close[t], 0 if lower; ties dropped.
- **Secondary, Y_OC:** sign of close[t+1] - open[t+1], ties dropped. This is the part a trader can capture by entering at the next bar's first print.
  close[t] to close[t+1] includes bid-ask bounce, which is predictable but cannot be traded.

## Features
All features are causal: they use bar t and earlier, plus prior-day daily data.
- Returns over the last 1, 2, 3, 5, 10, 15 and 30 minutes and since the open, each divided by the trailing 30-minute std of 1-minute returns.
- The same returns in raw form.
- Bar shape: close location in the range, body/range, range/close, (close - bar vwap)/close.
- Activity:
  - volume and transactions relative to their trailing 30-minute mean;
  - log dollar volume;
  - minutes since the previous bar (staleness).
- Position:
  - distance to session VWAP, day high and day low;
  - gap from prior close;
  - distance from the day's open.
- Market:
  - SPY and QQQ returns over 1 and 5 minutes;
  - cross-sectional mean and dispersion of 1-minute returns over the sample at minute t;
  - the stock's 1-minute return minus the cross-sectional mean.
- Context:
  - minute of day;
  - day of week;
  - log price, log ADV20 and 20-day volatility.

## Models
- **MLP:** 3 hidden layers (256-128-64), SiLU activation, dropout 0.1, Adam, BCE loss, batch 8192, early stopping on the last 2 months of explore.
- **Baselines:** logistic regression on the same features, and LightGBM.
- **Hyperparameters:** chosen on the late-explore slice only. Validate is scored once per model, and holdout only for models that pass validate.

## Metrics
- AUC and accuracy, with t computed on daily means of (correct - 0.5).
- **Economic check for Y_OC:** the mean next-bar open-to-close return when following the model's sign on its top 10% most confident predictions.
  - Compare this with round-trip costs of 2 bp (very liquid) and 5 bp.
  - Report by liquidity tercile (ADV20).

## Pass
Validate AUC > 0.5 with t >= 3 for the label. For trading relevance, the Y_OC top-decile mean must exceed costs with t >= 2.

## Who and what
- **Per ticker:** validate accuracy for tickers with >= 2,000 rows, with BH-FDR correction at 5%.
- **Features:** permutation importance (AUC drop) on validate for the MLP, plus LightGBM gain.
