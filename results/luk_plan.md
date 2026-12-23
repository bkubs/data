# Martin Luk-style EMA swing strategy: pre-registered plan

Written before any result is looked at.

**Source of the rules:** secondary descriptions of his method, found by web search. The original articles could not be opened from this environment. They describe:
- 9/21/50 EMAs, with EMA convergence;
- tight inside days and pullbacks to the EMAs;
- entries on an opening-range-high (ORH) or prior-day-high break;
- small stops;
- trailing with the 9 EMA, or the 21/50 in strong trends.

This plan is an approximation of that method, not his exact rules.

## Universe and leader filter (daily, at the prior close)
- Common stock, close >= $10, prior 20-day ADV >= $20M.
- Momentum leader:
  - 63-day return in the top 10% of the universe;
  - EMA9 > EMA21 > EMA50 (on split-adjusted closes);
  - EMA50 above its value 10 days earlier;
  - close > EMA21.

## Setups (on the prior day)
- **S1 PULLBACK:** the day's low is at or below EMA9 x 1.01 (a tag of the 9, or deeper toward the 21), and the close is >= EMA21.
- **S2 INSIDE_CONVERGENCE:** an inside day (high < previous high and low > previous low) with the EMAs converged: (EMA9 - EMA50) / close <= 6%.

## A. Intraday version (primary; minute bars)
- **Data:** entries 2024-12-02 to 2026-12-11.
- **Entry:** buy when price trades 0.1% above the 5-minute opening-range high (09:30-09:34), at any time 09:35-10:59. Fill at max(that minute's open, the trigger price). No trigger, no trade.
- **Initial stop:** the low of the day up to and including the entry minute. It is fixed for the life of the trade.
- **Entry day:** the stop is checked minute by minute after the entry.
- **Later days:**
  - stop on daily bars: fills at the stop, or at the open if the stock gaps below it;
  - trailing exit on the daily close.
- **Exits:**
  - X9 (primary): close below EMA9;
  - X21: close below EMA21;
  - XP: sell 1/3 at the close of the 3rd trading day after entry, and trail the rest on EMA21;
  - all exits have a 60-day maximum.
- **Costs:** 10 bp per side.
- **Control (RANDOM):** the same leader stocks on random days, entering at the 10:00 price with the stop at the low of 09:30-10:00, and the same exits.
- **Periods:** explore 2024-12-02 to 2026-02-27, validate 2026-03-02 to 2026-08-31, holdout 2026-09-01 to 2026-12-11 (run once, only if it passes).
- **Primary:** S1 with X9.

## B. Daily version (secondary; long history 2017-2026)
- **Entry:** a buy stop at the prior day's high x 1.001, filled at max(open, stop).
- **Stop:** the setup day's low.
- **Entry-day ordering:** daily bars cannot say whether the low came before or after the breakout, so two bounds are reported:
  - conservative: stopped whenever the entry day's low reaches the stop;
  - optimistic: never stopped on the entry day.
- **Exits and costs:** as in A.
- **Control (RANDOM):** buy leader stocks at the open on random days, with the stop at the prior day's low.
- **Periods:** explore 2017-12 to 2021-12, validate 2022-2023, test 2024-01 to 2026-11 (once, only if it passes).

## Metrics and pass
- **Metrics:** net return per trade, win rate, average win/loss, R multiple, hold days, and excess over the equal-weight universe for the same days. t is computed on monthly clusters of entry dates.
- **Pass (A, primary):**
  - excess > 0 with t >= 2 in explore and > 0 with t >= 1.5 in validate (validate is only 6 months);
  - and above the RANDOM control.
