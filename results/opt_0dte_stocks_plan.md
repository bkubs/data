# 0DTE iron condors on single stocks: pre-registered plan

Written before any result is looked at.

**Question:** does the SPY/QQQ 0DTE iron-condor result carry over to liquid single stocks?

## Universe
- The 40 most-traded common stocks by ADV20 on 2024-12-12, skipping GOOG (duplicate of GOOGL), BRK.A (no listed options) and TTAN (new listing). Same list as the wheel study.
- Every day from 2024-12-13 to 2026-12-04 on which a contract expiring that day exists.
- Excluded: earnings days (-1/0/+1) and split execution days.

## Rules
These are the same as the SPY test, except the wings scale with the stock price.
- **Entry:** 10:00 (the SPY primary) or 14:00 (the SPY lead).
- **Short strikes:** Z1 at 0.10 delta or Z2 at 0.20 delta. Delta comes from Black-Scholes, with IV solved from the ATM call's price.
- **Long wings:** the strike nearest 0.8% of the stock price beyond each short strike (SPY's $5 is about 0.8% of its price), and at least one strike away.
- **Hold to the close,** settled at intrinsic against the 15:59 stock price.
- **Fills:** last print within 5 minutes, slip 3% / 6% / 10% (stock options have wider spreads), commission $0.65 per leg.

## Metric and pass
- Return on max risk per trade, with t on daily means pooled across stocks.
- **Pass:** 14:00 Z2 (the configuration carried over from SPY) has mean > 0 in both halves and pooled t >= 2.5 at 6% slip. The 6% level is used because single-stock option spreads are wider than SPY's.
- **Reported:** per-stock results and the share of stocks with a positive mean.
