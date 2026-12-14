# Low-float premarket runners: pre-registered plan

Written before any result is looked at.

**Question:** when a scanner like "Running Up" fires on a low-float stock in the premarket, what typically happens next, and can either buying or fading it be traded after real spreads?

## Events
- **Universe:** common stock with a prior-day close (unadjusted, as of today) between $1 and $20.
- **Trigger:** the first premarket minute (04:00-09:25 ET) where all of these hold:
  - last price >= 1.20 x the prior close;
  - cumulative premarket volume >= 500k shares;
  - cumulative premarket volume >= the 20-day average daily volume (prior days only).
- **Float:** shares outstanding as of the event date (Massive /v3/reference/tickers?date=, weighted shares). This is the float proxy.
- **Primary group:** float <= 20M. Also reported for <= 5M and > 20M.
- One event per ticker per day. Earnings days are not excluded (runners are usually news-driven) but are flagged.

## Trades
| Code | Action | Entry | Exit |
|---|---|---|---|
| L_TRIG | buy | minute after the trigger (premarket) | 09:30 open |
| L_OPEN_45 / L_OPEN_1030 / L_OPEN_CLOSE | buy | 09:30 open | 09:45 / 10:30 / 15:55 |
| S_OPEN_1030 / S_OPEN_CLOSE | short | 09:30 open | 10:30 / 15:55 |

## Fills and costs
- **Fills:** NBBO from Massive quotes at the entry and exit time. Buy at the ask, sell at the bid. Mid-price results are reported alongside.
- **Halts:** if the target minute has no trade, fill at the first quote or trade after it, within 30 minutes; otherwise the event is dropped and counted.
- **Short borrow:** shorts are reported without borrow fees. Many of these stocks are hard or impossible to borrow, which the write-up flags.

## Periods
- explore 2024-12-02 to 2026-02-27;
- validate 2026-03-02 to 2026-08-31;
- holdout 2026-09-01 to 2026-12-11, run once, only for trades that pass.

## Metrics and pass
- **Metrics:** mean return net of spread, median, win rate, worst 1%, and t on daily means (pooling events on the same day).
- **Descriptive:**
  - the share of runners closing below the open;
  - the time of the high of day;
  - the open-to-close return by float bucket.
- **Pass:** net mean > 0 with t >= 2.5 in explore, and > 0 with t >= 2 in validate, for the float <= 20M group.
- **Primary trades:** L_OPEN_1030 and S_OPEN_CLOSE.
