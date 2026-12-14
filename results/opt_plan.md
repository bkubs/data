# Option strategies: pre-registered plan (5 studies)

Written before any result is looked at.

## Common
- **Data:** Massive option bars from 2024-12-13 to 2026-12-04 (the plan's rolling 2-year history).
  - Daily bars are used for multi-week trades, minute bars for earnings and same-day (0DTE) trades.
  - There are no option quotes on this plan.
- **Price at time t:** the close of the last minute bar in [t-20min, t]. The underlying is taken at the same minute.
- **Fills:**
  - Sell at price x (1 - slip), buy at price x (1 + slip).
  - Primary slip is 3%, with a minimum tick of $0.02 ($0.01 for SPY/QQQ 0DTE). Sensitivity runs at 0% and 6%.
  - Commission $0.65 per contract per leg.
- **Halves:** H1 = 2024-12-13 to 2025-11-30, H2 = 2025-12-01 to 2026-12-04. Every rule is reported for each half separately.
- **Greeks:** Black-Scholes, with IV solved from the option's own price and the 3-month T-bill as the rate.

## 1. Earnings IV crush (opt_earnings.py)
- **Events:** 8-K Item 2.02 filings in the window, with timing from the SEC acceptance time (data.sec.gov submissions).
  - Accepted before 09:30 ET: the reaction day is the same day.
  - Accepted after 16:00: the reaction day is the next trading day.
  - Accepted during market hours: skipped.
- **Universe:** common stock, prior close >= $20, ADV20 >= $100M.
- **Entry:** 15:45 on the trading day before the reaction day, using the nearest expiry on or after the reaction day (at most 10 days later).
- **Structures:**
  - E1 short ATM straddle.
  - E2 short strangle at strikes nearest S +/- the implied move (straddle price).
  - E3 iron condor: E2 plus long wings at S +/- 2x the implied move.
- **Exits:** X1 reaction day 10:00 (primary); X2 reaction day 15:45.
- **Metrics:**
  - P&L as % of underlying price for E1 and E2, and as % of max risk for E3.
  - Mean, median, win rate, worst 1% of trades.
  - t on weekly clusters.
- **Pass:** mean > 0 in both halves and pooled t >= 2.5 at 3% slip. Primary is E3 with X1.

## 2. Credit structures, 30-60 DTE (opt_credit.py)
- **Underlyings:** SPY primary; QQQ and IWM as robustness checks.
- **Entry:** a new position on the first trading day of every week, at the expiry nearest 45 DTE (within 30-60).
- **Structures:**
  - S1 bull put spread: short 0.20 delta, long 3% of S lower.
  - S2 short strangle at 0.16 delta.
  - S3 iron condor: 0.16 delta shorts, wings 3% of S beyond.
  - S4 cash-secured short put at 0.20 delta.
- **Management:**
  - M0 hold to expiry, settled at intrinsic value.
  - M1 close at 50% of credit or 21 DTE.
  - M2 M1 plus a stop when the loss reaches 2x the credit.
- **Portfolio:**
  - $100k, each weekly trade allocated $12.5k of risk capital.
  - Risk capital is: max loss for S1/S3; 20% of notional (a Reg-T proxy) for S2; strike x 100 for S4.
  - Idle cash earns T-bills.
  - Marked daily at the options' closes.
- **Benchmarks:** T-bills and SPY buy-and-hold.
- **Pass:** excess return over T-bills > 0 in both halves, with Sharpe >= SPY buy-and-hold over the full window. Primary is SPY S3 with M1.

## 3. SPY 0DTE (opt_0dte.py)
- **Underlyings:** SPY primary, QQQ as robustness. Every trading day uses the same-day expiry.
- **Entry:** 10:00 (primary) or 14:00.
- **Structures:**
  - Z1 iron condor, 0.10 delta shorts, $5 wings.
  - Z2 iron condor, 0.20 delta shorts, $5 wings.
- **Exits:**
  - H hold to the close, settled at intrinsic value against the 15:59 underlying price.
  - S stop when the cost to close reaches 2x the credit.
  - T take profit at 50%.
- **Metrics:** P&L as % of max risk; t on daily observations.
- **Pass:** mean > 0 in both halves and pooled t >= 2.5. Primary is SPY Z1 at 10:00 held to the close.

## 4. Hedges (opt_hedge.py)
- **Underlyings:** SPY and QQQ, holding 100 shares per contract and rolling monthly at the expiry nearest 30 DTE, held to expiry.
- **Structures:**
  - P1 long put at 0.95 S.
  - P2 long put at 0.90 S.
  - C1 collar: put 0.95 S, call 1.05 S.
  - C2 collar: put 0.95 S, 0.25 delta call.
- **Reported:** CAGR, vol, Sharpe, maxDD, the Feb-Apr 2025 drawdown, and the annual cost against buy-and-hold. This study is descriptive and has no pass rule.

## 5. Volatility risk premium filter (inside opt_credit.py)
- **Signal:** at each study-2 entry, ATM IV (the average IV of the ATM call and put at the chosen expiry) divided by realised vol over the last 20 days.
- **Rule:** trade only when IV/RV >= 1.1.
- **Reported:**
  - the filtered portfolio;
  - per-trade means for trades with IV/RV >= 1.1 versus < 1.1.
- **Pass:** the filtered version beats the unfiltered one on Sharpe in both halves.
