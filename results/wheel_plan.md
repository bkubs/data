# Wheel strategy backtest: pre-registered plan

Written before any result is looked at.

## Data
- Massive option daily bars (trade prints). History is a rolling two years, so the window is **2024-12-13 to 2026-12-04**, the last daily bar on disk.
- There are no option quotes on this plan, so fills are modelled from bar prices with a spread haircut.

## Underlyings
- SPY, QQQ and IWM.
- The 40 most-traded common stocks by ADV20 on 2024-12-12 (fixed at the start, so the list has no survivorship bias), skipping:
  - GOOG (duplicate of GOOGL), BRK.A (no listed options), TTAN (new listing);
  - PANW, NFLX, NOW and CRWD, which split inside the window.

## Rules (primary = W1)
1. **Put leg.** Sell a cash-secured put.
   - Expiry nearest 35 days out, within 25-50.
   - Strike with |delta| closest to 0.30. Delta comes from Black-Scholes, with IV solved from that contract's close and the 3-month T-bill as the rate.
   - Hold to expiry. If the underlying closes below the strike on expiry, take assignment at the strike.
2. **Call leg.** When holding stock, sell a covered call with the same expiry rule and delta 0.30. Hold to expiry; if the underlying closes above the strike, the shares are called away.
3. **Re-entry.** The next leg opens at the close of the first trading day after the prior leg ends.
4. **Sizing.** Each underlying is a separate sleeve of $100k, fully cash-secured, with fractional contracts so results do not depend on share price.
   - Idle cash, including put collateral, earns the 3-month T-bill rate.
   - The stock collects its dividends.
5. **Fills and costs.**
   - Sell at the option's daily close minus 3% (minimum $0.02/share), standing in for half the bid-ask spread.
   - Commission $0.65 per contract.
   - No cost on assignment.
   - Early assignment is ignored.

## Variants (sensitivity, reported alongside W1, not selected among)
- **W2:** same rules, but buy back either leg once its close is at or below 50% of the premium received (at close +3%). Re-enter the next day.
- **W3:** delta 0.20 instead of 0.30.
- **W4:** calls never struck below the stock's assignment price, choosing the nearest-0.30-delta strike at or above it.
- **Slippage:** 0% and 6% for W1.

## Benchmarks and metrics
- **Benchmark:** buy and hold the underlying with dividends reinvested, plus an equal-weight portfolio across sleeves.
- **Metrics:** CAGR, annualised volatility, Sharpe (excess over T-bills), maximum drawdown, upside capture, time spent holding stock, and the number of assignments.
- **Caveat:** two years is a short sample. The window contains the April 2025 tariff crash and a strong rebound, so the results describe this path and should not be read as a long-run estimate.
