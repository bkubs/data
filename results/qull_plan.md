# Qullamaggie-style system, full replication: pre-registered plan

Written before any result is looked at.

**Source of the rules:** his widely described public method. This is an approximation, and his discretion cannot be coded.

## Universe and common features (daily, at the prior close, split-adjusted)
- Common stock, prior close >= $5, prior 20-day ADV >= $10M.
- **ADR20:** the mean of (high/low - 1) over 20 days.
- **Momentum:** percentile ranks of the 21-, 63- and 126-day returns across the universe. LEADER = top 2% on any of the three.
- **Market switch:** QQQ close > SMA10 and SMA10 > SMA20 at the prior close.
- **Costs:** 10 bp per side if price >= $10 and ADV >= $20M, else 25 bp. Short borrow costs are not included; the write-up flags this.

## Setups
- **BO (breakout):**
  - LEADER, ADR20 >= 4%, close >= SMA20 and SMA10 >= SMA20;
  - tight base: the high-low range of the last 10 days <= 3 x ADR20 x close;
  - higher lows: the lowest low of the last 5 days >= the lowest low of the 5 days before.
  - Pivot = the 10-day high.
- **EP (episodic pivot):** an 8-K Item 2.02 earnings filing (day 0, or day +1 if day 0 did not qualify) with an open >= 10% above the prior close, plus the universe filter.
- **PS (parabolic short):**
  - 5-day return >= +100%, or >= +50% if ADV20 >= $500M;
  - at least 3 up closes in those 5 days;
  - armed for the next 3 trading days.

## Management (all long setups)
- **Initial stop:** see each version below.
- **Partial:** at the close of the 3rd trading day after entry, sell 1/3. From the next day the stop on the rest moves to the entry price (breakeven).
- **Trail:** exit the rest at the first close below SMA10 (M10, primary) or SMA20 (M20).
- **Limits:** maximum 120 days. Stops fill at the stop price, or at the open if the stock gaps through.

## Management (PS)
- Stop at the entry-day high (intraday version: the high of day at entry).
- Cover 1/2 at the first close <= SMA10 (then breakeven on the rest), and the rest at the first close <= SMA20.
- Maximum 20 days.

## A. Daily version
- **Periods:** explore 2017-12 to 2021-12 (includes the 2020-21 momentum boom), validate 2022-2023, test 2024-01 to 2026-11 (opened once, only if it passes).
- **BO entry:**
  - buy stop at the pivot x 1.001 the day after the setup, filled at max(open, trigger);
  - stop = the setup day's low, capped at entry x (1 - ADR20);
  - daily bars cannot order the entry against the day's low, so two bounds are reported: conservative (stopped on day 0 whenever the low reaches the stop; primary) and optimistic (not stopped on day 0).
- **EP entry:** at the gap day's close if close >= open; stop = the gap-day low.
- **PS entry:**
  - short stop at the prior day's low x 0.999, filled at min(open, trigger);
  - stop = the prior day's high;
  - conservative and optimistic bounds as for BO.
- **RANDOM control:** leader stocks that meet the BO trend and ADR conditions (no base, no trigger), bought at the open on random days. Stop = max(prior day's low, entry x (1 - ADR20)), same management.

## B. Intraday version (minute bars)
- **Periods:** explore 2024-12-02 to 2026-02-27, validate 2026-03-02 to 2026-08-31, holdout 2026-09-01 to 2026-12-11.
- **BO:** buy when price exceeds max(pivot, the 5-minute opening-range high) x 1.001 during 09:35-11:59. Stop = the low of day at entry; skip the trade if the risk > ADR20.
- **EP:** the 09:30 open >= 10% above the prior close on an earnings day 0/+1. Buy on a break of the 5-minute ORH during 09:35-11:59; stop = the low of day at entry.
- **PS:** short on a break below the 5-minute opening-range low during 09:35-11:59 on an armed day. Stop = the high of day at entry.
- **Entry day:** the stop is checked minute by minute after the entry. Management from day 1 uses daily bars, as in A.
- **RANDOM control:** leader trend stocks bought at the 10:00 price with the stop at the 09:30-10:00 low (skipped if the risk > ADR20), same management.

## Metrics
- **Per trade:** net %, R multiple, win rate, average win/loss, profit factor, the share of trades >= 5R and >= 10R, and the share of total P&L from the top 1% of trades.
- **Excess:** against the equal-weight universe over the same days (for shorts, the market-neutral short). t on monthly clusters of entry dates.
- Every setup is reported with and without the market switch.
- **Portfolio (daily BO and EP, primary bound):**
  - $100k, risk 0.5% of equity per trade (also 1%), a maximum of 25% of equity per position and at most 10 open positions;
  - signals taken in momentum-rank order;
  - realized-P&L equity curve, compared with QQQ and SPY.

## Pass
- **Primary:** BO, daily, conservative bound, M10, with the market switch.
- **Bar:** per-trade excess > 0 with t >= 2 in explore and validate, and above the RANDOM control.
- The intraday BO is reported as confirmation. EP and PS are secondary.

## Correction after the first run (bug fix, not tuning)
- The simulator allowed a new entry in a ticker while an earlier trade in the same ticker and setup was still open. A stock that set up on consecutive days (QMMM, Sept 2025) was counted three times, each at +900% to +1,600%.
- Fixed: one open trade per ticker per setup, version, bound and exit, as in the earlier swing plan. The entry minute is now recorded for the intraday spread check.

## Holdout evaluation for the parabolic short (added before running it, after explore/validate)
- **Scope:** PS, intraday version only, holdout 2026-09-01 to 2026-12-11. Trades still open on 2026-12-11 are closed at that day's close. Only PS candidates are computed; no other setup's holdout is looked at.
- **Costs:**
  - the real NBBO relative spread at the entry minute (+30 s), charged once per round trip in place of the modelled cost;
  - borrow of 0%, 100% or 300% a year, times (hold days + 1) / 252.
- **Primary:** excess vs the universe with real spreads and 100%/yr borrow, all trades.
- **Pass:** mean > 0 with t >= 1.5 on monthly clusters. The window is short (about 3.5 months), so t is also reported on daily clusters.
- **Also reported:** 0% and 300% borrow, and trades without the short-sale restriction at entry.
- This is run once.
