# Low-float microcap "volatility harvesting": does it have an edge?

Research only, not financial advice. Every number below comes from
`results/microcap_tables.md`, which `python -m mdata.microcap.analysis` and
`python -m mdata.microcap.supplement` regenerate from Massive data (see
"Reproduce" at the end).

## Verdict

**No repeatable positive expected return after realistic costs, in any of the
~600 rule/universe combinations tested.** The spikes are real and frequent: 37%
of qualifying biotech positions double from cost within a year. But the
positions that don't spike lose about 76% on average, not the 60% the original
break-even table assumed. Round-trip costs on $100-$130 tickets run about 4%.
Together, these offset the spikes almost exactly. The strategy's performance
was then decided by regime: strongly positive for the 2018-2020 cohorts and
negative in every year from 2021 to 2025.

| Core universe C (biotech, $0.20-3, mcap $5-150M, vol>=100%, ADV>=$100k, prior 50% spike) | Result |
|---|---|
| Positions touching +100% within 365 days (conservative fill) | **37.1%** |
| Positions touching +300% / +1,000% within 365 days | 12.9% / 1.9% |
| Positions worth <=-50% / <=-75% / <=-90% of cost after 365 days | 47.7% / 29.7% / 14.1% |
| Delisted within 730 days | 25.2% |
| Best per-position mean net return over 192 target/stop/hold rules | +1.5% (t = 0.18) |
| Rules with positive mean / with t > 2 | 6 of 192 / **0** |
| Original idea (+100% target, hold indefinitely), mean net per position | -2.1% (median -42.7%) |
| Same, 2017-2026 portfolio of $13k, 25 slots, 30 random seeds | CAGR **-2.4%** (10th-90th pct -6.2% / +4.6%), median max drawdown **-74%** |
| Buy-and-hold the same names for 1 year (portfolio) | CAGR -24%, drawdown -97% |
| Benchmarks, Dec-2016 to Nov-2026 CAGR | SPY 14.5%, XBI 10.6%, IWC 8.8%, T-bills (BIL) 2.3% |

The break-even arithmetic explains the result. Under the "+100% target, hold
indefinitely" rule, 41.2% of positions hit the target and returned +102.9% net.
The other 58.8% returned -75.6% on average (net, including delistings):
`0.412 x 1.029 - 0.588 x 0.756 = -2.1%`. With losers at -76%, break-even needs a
42.4% hit rate. The strategy sits right on that line, which is why costs,
delisting assumptions and regime decide the sign.

The question is not whether these stocks spike. It is whether the market pays
enough for holding the ones that don't, and the data says it doesn't.

## 1. Data and methodology

### Data built (all from Massive REST; `mdata/microcap/`)

| Step | Source | Notes |
|---|---|---|
| Daily OHLCV, **unadjusted**, every U.S. listed stock, 2012-01-03 .. 2026-12-04 | `/v2/aggs/grouped/...` (1 call per day, ~95 s for 15 years) | Delisted names are present on the days they traded, so prices have no survivorship bias |
| Splits | `/v3/reference/splits` (29,080 records) | Applied manually, then **audited against price moves** |
| Ticker reference, active + inactive | `/v3/reference/tickers` (37,007 rows) | Type, exchange, CIK, delisting date, matched point-in-time |
| Point-in-time shares outstanding, SIC | `/v3/reference/tickers/{t}?date=D`, 50,590 ticker-months | Share counts move with dilution and reverse splits (verified on OCGN, GMBL, SINT, NBY) |
| Benchmarks | SPY, IWM, IWC, XBI, IBB, BIL with dividends reinvested | |

The panel has 17.8M issue-days and 12,382 issue series. Series are linked
across ticker changes by SEC CIK and broken at any gap of more than 30 days
without a trade.

### Data-quality problems found and how they're handled

These matter because each one creates fake "spikes".

1. **Recycled tickers.** A 2015 delisted issuer and the 2021 company that reused
   its symbol got glued into one series. That produced fake moves of x600
   (APP, COCO, AXON). Fix: series end after 30 days without a print.
2. **Misdated or phantom splits.** Of the 3,687 split records on traded issues,
   202 had no matching price move on their date. 11 were moved to the session
   within ±3 days where the move did happen. 191 were dropped.
3. **Unrecorded reverse splits and post-bankruptcy relistings.** For example,
   BCEI and BAS: old equity at $0.50 was cancelled and new shares listed at
   $40. 347 unexplained overnight jumps (at least 20x, or at least 4.5x and
   within 4% of a whole-number ratio) are treated as **data breaks**. The
   position is frozen at the prior close and never credited as a gain.
   Without this fix, those events alone would add several points to the
   +500% and +1,000% columns.
4. **Delisting values.** The grouped bars used here exclude OTC trading, so what a
   holder recovers after delisting is not observed. Base case: last close
   minus 30%. Sensitivity: 0% and 100%. Shumway & Warther (1999) measured
   Nasdaq performance-delisting returns of about -55%, so the 30% base case is
   probably *optimistic*.

### Protocol

- **Formation and entry:** formation at each month-end close, entry at the
  next session's **open**. Every filter uses data through the formation close
  only, so there is no look-ahead.
- **Position value:** price x cumulative split share-multiplier ÷ entry open.
  Profit targets are measured against the **original split-adjusted cost**.
  This handles the reverse-split trap in your example.
- **Fill rules:**
  - Targets fill at the open if the stock gaps through. Otherwise they fill
    only if the high exceeds the target by 2% (queue priority, one-print
    wicks).
  - Stops fill at the open on gap-downs. If a stop and a target are both
    touched on the same day, the stop is assumed to fill first.
- **Costs per side:**
  - half the Abdi-Ranaldo (2017) effective spread from the prior 20 sessions,
    with a 0.5% floor;
  - IBKR tiered commission on a $130 ticket ($0.0035 per share, $0.35
    minimum, capped at 1% of trade value);
  - 0.5% slippage.
  - The median comes to **2.0% per side**. Estimated full spreads for these
    names are 1.4-1.9% (median).
- **Inference:** positions overlap heavily (the same stock qualifies month
  after month, and all names share the biotech funding cycle). t-statistics
  therefore use **monthly-cohort averages with Newey-West errors**, never the
  pooled position count. A pooled "mean of 2,654 positions" overstates
  significance by roughly 10x.
- **Portfolio simulation:**
  - $13,000, equal-dollar sizing at equity ÷ slots;
  - free slots filled each month by random draw (the strategy has no
    stock-picking signal), repeated over 30-40 seeds;
  - idle cash earns BIL; month-end marks.

### Universes (all on Nasdaq or NYSE American, 20-day median dollar volume >= $100k, no data break in the prior 12 months)

| | Definition | Position-months | Names per month, 2025-26 |
|---|---|---|---|
| B | Your spec, all sectors: $0.20-3, mcap $5-150M, 30-day vol >= 100%, a >= 50% one-day spike in the prior 12 months | 9,333 | 122 |
| **C** | **B, biotech only (SIC 2833-2836, 8731). This is your core proposal.** | 2,654 | 29 |
| D | C, no reverse split in the prior 12 months | 2,161 | |
| E / F | C, shares outstanding <= 20M / <= 5M (float proxy, see limitations) | 926 / 155 | |
| G | The literal original idea: biotech under $1 with vol >= 100% | 2,691 | 29 |
| A | Everything <= $5 with ADV >= $100k (no volatility filter) | 119,651 | ~700 |

**Practical point:** a "basket of 100-150 qualifying biotechs" does not exist
under these filters. Only about 29 qualify in a typical recent month, and 61
even if you drop the volatility filter. Filling 100 slots means relaxing to
all sectors (universe B), which performs worse.

## 2. Spike probability matrix (the requested deliverable)

Universe C. The table shows the share of positions whose split-adjusted price
reached each gain over the **original cost** within each holding period. A
gain counts only on an opening gap through the level, or a high at least 2%
beyond it. Positions censored at the end of the data are excluded. Other
universes are in the tables file and the CSVs in `results/microcap/`.

| Holding period | n | +25% | +50% | +100% | +200% | +300% | +500% | +1,000% | Worth <= -50% at end | Worth <= -90% at end | Delisted |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 days | 2,638 | 38.4 | 19.9 | 7.9 | 2.5 | 1.1 | 0.5 | 0.2 | 4.5 | 0.0 | 1.3 |
| 90 days | 2,610 | 54.9 | 36.8 | 19.2 | 7.9 | 4.2 | 2.0 | 0.5 | 18.2 | 0.6 | 4.0 |
| 180 days | 2,555 | 63.7 | 47.3 | 28.7 | 13.7 | 7.9 | 3.7 | 1.0 | 33.8 | 4.3 | 7.1 |
| 365 days | 2,426 | 69.7 | 54.7 | 37.1 | 20.2 | 12.9 | 6.3 | 1.9 | 47.7 | 14.1 | 13.2 |
| 730 days | 2,033 | 71.2 | 57.6 | 40.9 | 25.5 | 16.7 | 8.3 | 3.1 | 61.5 | 28.2 | 25.2 |

Two features of the matrix drive everything else:

- **Spike probability flattens after about one year** (+100%: 37% at one year,
  41% at two years). Losses keep compounding: ending worth -90% or less rises
  from 14% to 28%, and delisting from 13% to 25%. Time works for the losers,
  not the winners, which is the mechanical reason indefinite holding fails.
- Sector choice barely changes the matrix. B (all sectors) and G (sub-$1) are
  within about 3 percentage points of C. Spike frequency is a property of
  being a small, volatile, distressed stock, not of biotech. Where biotech
  differs is in the losers (Q4).

## 3. Answers to the 12 questions

### Q1. Plausible statistical edge, or overpriced lottery tickets?

The evidence points to **lottery tickets priced at or slightly above fair
value, with no exploitable edge.**

- Buy-and-hold of the core universe loses -5.3% per position over one year
  and -28% over up to three years (t = -2.4).
- Profit targets do turn a clearly negative buy-and-hold into a roughly
  break-even trade. That is a real effect: selling into spikes harvests the
  short-term overreaction that later reverses. But no combination is
  significantly positive after costs.
- The broadest universe (A) is the only one with consistently positive point
  estimates (+3% to +5% per position for +200% to +1,000% targets held up to
  three years). Its t-statistics are 0.5-0.65.

### Q2. Has this been studied?

Not as this exact trading rule, but every component has been, and the
literature predicts what we found.

- **Lottery stocks underperform.** Kumar (2009) shows lottery-type stocks
  (low price, high idiosyncratic volatility and skew) underperform; Barberis &
  Huang (2008) give the probability-weighting theory. Related evidence:
  Boyer, Mitton & Vorkink (2010) on expected idiosyncratic skewness, and Ang
  et al. (2006) on idiosyncratic volatility.
- **Recent extreme daily moves predict lower returns** (Bali, Cakici &
  Whitelaw 2011, the "MAX" effect). We reproduce this strongly (Q3).
- **Most stocks lose to T-bills** (Bessembinder 2018). Over 1926-2016, about
  4% of stocks account for all net wealth creation, and most individual
  stocks underperform T-bills. A diversified basket of extreme-skew stocks
  gets the median outcome, not the average.
- **Distress, dilution and reverse splits.** Campbell, Hilscher & Szilagyi
  (2008) show distressed stocks underperform. Loughran & Ritter (1995) show
  equity issuers underperform. Desai & Jain (1997) show negative drift after
  reverse splits.
- **Delisting returns.** Shumway (1997) and Shumway & Warther (1999) show that
  ignoring delisting returns inflates small-stock returns.
- **The closest analogue to this strategy:** Eraker & Ready (2015) find that
  OTC stocks, the extreme of lottery-like payoffs, have deeply negative
  average returns.
- **Microcap anomalies rarely survive** realistic trading costs and
  value-weighting (Hou, Xue & Zhang 2020; Novy-Marx & Velikov 2016).

### Q3. What predicts spikes relative to cost, and what predicts returns? (They're different.)

Pooled regressions with month fixed effects and issue-clustered t-statistics
(46k positions, 60%+ volatility, Nasdaq/NYSE American):

| Characteristic | Effect on P(+100% within 1y) | Effect on 1-year buy-and-hold return | Effect on return with +100% target |
|---|---|---|---|
| Lower price (at fixed market cap) | **more spikes** (t 4.5) | none (t 1.3) | none |
| Smaller market cap | more spikes (t 2.9) | **worse** (t 2.1) | none |
| Large one-day spike in the prior 12 months (your "spike history" filter) | none (t -1.6) | **much worse: -10.7 pp per sd, t -5.8** | worse (t -3.5) |
| Reverse split in the prior 12 months | fewer spikes (t -3.1) | worse (t -2.6) | worse (t -4.7) |
| Wider spread | none | worse (t -2.0) | **worse (t -6.0)** |
| Higher 30-day volatility | none (t -0.2) | worse (t -1.9) | worse (t -3.5) |
| Biotech (SIC) | more spikes (t 3.5) | none (t 0.3) | **better (t 3.3)** |

Selected bucket results (one-year buy-and-hold net):

| Bucket | 1-year buy-and-hold net | Worth <= -75% after one year |
|---|---|---|
| Price under $0.20 | -41% | 52.5% |
| Market cap under $10M | -41.5% | 49.6% |
| Shares outstanding under 5M | -45% | 45% |
| Shares outstanding 5-10M | -21% | not shown |
| Reverse split in prior 12 months | -34% | 44.8% |
| No reverse split in prior 12 months | +1.7% | 20.4% |
| Prior one-day spike of 3x or more | -32% | not shown |
| Prior one-day spike under 1.5x | +5% to +10% | not shown |

Takeaways:

- **Volatility, low price and low float predict spikes, not profits.** They
  are partly *the same* stocks that crash.
- **Your proposed "at least one 50% intraday rally in 12 months" filter selects
  for worse future returns.** The spike usually came with an offering into
  strength.
- **Low float is negative.** Tiny share counts usually mean a post-reverse-split
  shell, not a squeeze candidate.

### Q4. Biotech vs. all microcaps?

**Stay in biotech.** Biotech positions do better than other sectors at the
same filters:

- 1-year buy-and-hold: +3.3% vs. -5.2%;
- with a +100% target: +3.7% vs. -4.8%;
- t = 3.3 after controls.

The likely mechanism is genuine binary catalysts and an M&A bid, versus
pure-dilution stories in other sectors. Expanding to all sectors adds
diversification only on paper: universe B is worse on every rule (for
example -5.8% vs. -2.1% per position, and 3-year rolling portfolios lose
money 70% of the time).

### Q5. Entry criteria that maximize expected return rather than spike frequency

These criteria **avoid** the lottery tail rather than seek it:

- price at least $0.50;
- market cap at least $25M;
- no reverse split in the prior 12 months;
- no 50%+ one-day spike in the prior 12 months;
- 30-day volatility of 60-150% rather than above 200%;
- spread under 4%.

A "refined" biotech universe built this way (R, in the supplement) earns
+7% to +13% per position on average, and a 2017-2026 portfolio CAGR of +7% to
+10% with profit targets. **This is in-sample:** the filters were chosen after seeing the
predictor tables. Even so, it:

- still trails XBI (10.6%) and SPY (14.5%) over the same window;
- carries a roughly 60% maximum drawdown;
- has a *negative* average across monthly cohorts (the pooled gain comes from
  a few months with many qualifying names).

Treat R as a hypothesis for a locked forward test, not a result. In your own
variants, dropping recent reverse splits (universe D) is the single most
useful filter: it moves several exit rules from -2% to between +1% and +3%,
though still at t < 0.3.

### Q6. Equal-dollar or equal-share?

**Equal-dollar.** Per position, equal-share weighting is worse in every case
tested: for example, 1-year buy-and-hold in C returns -11.6% equal-share vs.
-5.3% equal-dollar. It overweights the higher-priced names, which are not
better. Equal-dollar also keeps risk per name constant. In the capital-limited
portfolio the two are within noise of each other, because of how cash runs
out.

### Q7. Which profit-taking rule best preserves tail exposure?

None makes money. Ranked by mean net per position in C:

| Rule | Mean net per position (t) |
|---|---|
| Tiered (50/25/15/10% at +100/200/400/1,000%), 1-year cap | -1.8% (-0.08) |
| Single +200% target | -1.8% |
| Single +100% target | -2.1% |
| +1,000% target | -15% |
| Trailing stops: 30% after a +50% gain | -8% |
| Trailing stops: 50% after a +100% gain | -16% |
| Tight scalps (+25% within 21 days, or +50% target with a 30% stop) | -5%, t down to -5.7 |

Why the tail-preserving pieces don't pay:

- Keeping shares for +1,000% is negative: only 3.4% of positions ever get
  there, and the rest give back the gain.
- Trailing stops on daily data get shaken out by these names' normal
  volatility.
- Tight scalps are the worst, because costs dominate.
- The tiered exit costs little compared with a single +100% target, but it
  doesn't help either. It also raises dependence on rare winners: the top 10%
  of positions supply 55% of gross gains under tiers, vs. 34% under the
  single +100% target.

### Q8. Hold decliners indefinitely, replace them, or sell on triggers?

- **Not indefinitely.** Losing positions take up **82% of all dollar-days
  deployed**, and 17% end in delisting. Extending the cap from 1 to 3 years
  turns buy-and-hold from -5% into -28%.
- **Stop-losses don't fix it.** These names gap through stops, and a -50%
  stop converts temporary drawdowns, which sometimes recover into spikes, into
  realized losses. It doesn't improve the mean; it shortens holding periods
  and so worsens return per dollar-year.
- **A 1-2 year time limit** is the only cap that helps consistently. Better
  still are the *entry-time* filters on financial deterioration (reverse
  split, recent spike, tiny market cap) from Q5.

### Q9. How much do dilution, reverse splits and delistings matter?

They are the whole story of the losing side:

- A recent reverse split doubles the chance of a -75% outcome (45% vs. 20%).
- One-quarter of core positions delist within two years.
- The share-count tables show the dilution directly. For example, OCGN's
  share count went from 53M (2019) to 257M (2024), and SINT from 25M to 0.75M
  after reverse splits.

Sensitivity of the +100% target rule (mean net per position):

| Assumption change | Mean net per position |
|---|---|
| Base case | -2.1% |
| Delisting recovery 100% (no haircut) | -0.6% |
| Delisting recovery 0% (total loss) | -5.4% |
| Zero costs | +3.2% |
| Half costs | +0.5% |
| Double costs | -7.0% |
| No fill buffer | -1.0% |
| 5% fill buffer | -3.7% |

The strategy is positive only with zero or half costs.

### Q10. The most efficient rigorous backtest with Massive

The pipeline in this repo is the answer. Grouped daily bars take one call per
day: 15 years of every U.S. stock in under 2 minutes. Add the splits and
reference endpoints, then a point-in-time ticker-details call for each
candidate ticker-month (~50k calls). The whole study re-runs in about 5
minutes from cached data. Massive's limitations, and what to use instead:

| Gap | Effect here | Alternative |
|---|---|---|
| **No point-in-time free float.** The float endpoint returns the latest value only | Shares outstanding used as an upper-bound proxy | Bloomberg/FactSet float history; SEC 10-K/10-Q cover-page share counts minus insiders (EDGAR XBRL `dei:EntityCommonStockSharesOutstanding`, free; now downloaded by `mdata.microcap.edgar`) |
| Shares outstanding missing for ~60% of 2012-2015 ticker-months | Universes C-F are effectively 2016-2026 (~10 years); G and A cover the full 2012-2026 | CRSP monthly shares (WRDS), Sharadar SF1 |
| **No OTC prices after delisting; no delisting reason or recovery value** | Delisting value is an assumption (sensitivity above) | CRSP delisting returns (`DLRET`); OTC Markets data |
| Split records: ~5% misdated or phantom; ~350 reverse splits/relistings missing | Audited and repaired (section 1) | Norgate Data or CRSP for adjustment factors |
| No explicit ticker-change history in bulk; recycled symbols | Linked by CIK, broken at 30-day gaps | CRSP PERMNO, Norgate, Sharadar |
| SIC missing for ~15% of candidates | Filled within an issue; the rest are unclassified | EDGAR company submissions (SIC by CIK) |
| Fundamentals | `/stocks/financials/v1/balance-sheets` (with `filing_date`, usable point-in-time) exists, but covers 92% of survivors and only 35% of later-delisted issuers (survivorship-biased) | SEC EDGAR XBRL company facts (80% vs 86% coverage); runway/NCAV filter tested in `results/microcap_filters.md` |

A budget-friendly upgrade with clean, survivorship-free daily data and
delisted stocks is Norgate Data or Sharadar. The gold standard is CRSP
through an academic WRDS account.

### Q11. Alternatives that capture similar tails with less damage

- **Equal-weight biotech ETF (XBI).** It holds the same M&A and FDA tail
  across well over 100 small and mid-cap names, avoids most of the distress tail,
  and returned 10.6% a year from 2017 to 2026 vs. -2.4% for the strategy.
- **Long calls or LEAPS on biotech names.** These are the literal "options
  without expiry" analogue. But options with lottery payoffs are overpriced
  too (Boyer & Vorkink 2014, "Stock Options as Lotteries"), and options on
  sub-$3 names are illiquid with very high implied volatility. Not
  recommended without its own backtest.
- **The opposite side (fading lottery demand).** The repo's own intraday
  study (`results/README.md`) finds that gap-ups over 10% fade by more than
  100 bp intraday. Shorting sub-$3 names, however, runs into borrow
  availability and fees, plus squeeze risk. Unsuitable for $13k.
- **Catalyst-calendar strategies.** One example is entering a few weeks
  before a known PDUFA date and exiting before the decision. These are
  documented by practitioners and are a testable hypothesis, but they need a
  catalyst dataset Massive doesn't have (for example a PDUFA calendar
  vendor).

### Q12. When would deploying $13,000 be justified?

Only as a **forward test of a rule fixed in advance**, sized as money you
expect to lose, and only if all of these hold:

1. **One rule frozen in writing now.** For example, the R filters with a
   +100% target and a 2-year cap. No further tuning.
2. **A walk-forward record that beats XBI after costs.** Ours does not:
   - The annually re-selected walk-forward averaged +4.1% per position on C,
     but entirely from the 2018-2020 cohorts.
   - Every out-of-sample cohort year from 2021 to 2025 lost money (-56%,
     -42%, -21%, -27%, -10%).
3. **6-12 months of paper or small-size live trading on IBKR** to measure real
   fills on sub-$3 names. Use GTC limit orders with outside-RTH enabled, and
   check how IBKR handles open orders through reverse splits; they can be
   cancelled or adjusted, so re-enter targets after any corporate action.
4. **Acceptance of a 60-75% portfolio drawdown** as a normal event, not a tail
   event. The median maximum drawdown across the simulated portfolios was -60%
   to -74%.

**On current evidence the expected return is below T-bills, with equity-crash
drawdowns.** If you want speculative biotech exposure, a small XBI position
plus a separately tracked forward test of the refined rule is the defensible
version.

## 4. Robustness and caveats

- **Regime dependence.** Per-position results by formation year, C universe,
  +100% target rule:

  | Cohort year | Mean net per position |
  |---|---|
  | 2015 | -46% |
  | 2018 | +37% |
  | 2019 | +47% |
  | 2020 | +52% |
  | 2021 | -58% |
  | 2022-2024 | -20% to -23% each year |

  The 2012-2014 cohorts were strongly positive but had only 3-10 position-months a year.
  The edge, where it exists, is the biotech and retail-speculation cycle, and
  it is shared by all 100 names. **Diversifying across issuers does not
  diversify this.**
- **Volatility drag.** Per-position averages near zero become -10% to -24% a
  year in a compounding portfolio, because cohorts swing from +128% to -69%.
  This is why the portfolio CAGRs are far worse than the per-position means.
- **Multiple testing.** About 600 rule/universe combinations were examined.
  Under Harvey, Liu & Zhu (2016), a credible new result should have t > 3.
  No positive result here has a t-statistic above 1.1.
- **Things not modelled:**
  - intraday path order beyond the "stop first" rule;
  - halts;
  - IBKR restrictions on specific sub-$1 names;
  - taxes: short-term gains on winners and possibly wash sales on recycled
    names.
- **Things that would make results worse:** the delisting haircut probably
  understates losses (see Shumway & Warther), and the 2% fill buffer may be
  generous on halted spikes.
- **Things that would make results better:**
  - a cash-runway filter. Tested in `results/microcap_filters.md`: with
    survivorship-free EDGAR data it shows no edge in train or validation,
    and its holdout portfolio returns -7.5%/yr;
  - limit entries below the open (untested);
  - smaller costs if you trade larger tickets. Commissions are 0.3-1% of a
    $130 ticket, but spreads don't shrink with size.

## Reproduce

```bash
pip install -r requirements.txt
python -m mdata.microcap.fetch tickers && python -m mdata.microcap.fetch splits
python -m mdata.microcap.fetch grouped --start 2012-01-01 --end 2026-12-04
python -m mdata.microcap.panel        # point-in-time panel + split audit
python -m mdata.microcap.universe     # month-end features (no look-ahead)
python -m mdata.microcap.details      # ~50k point-in-time reference calls (~40 min)
python -m mdata.microcap.events       # forward value paths per position
python -m mdata.microcap.bench        # benchmark total returns
python -m mdata.microcap.analysis && python -m mdata.microcap.supplement
```

Key modules:
- `sim.py` holds the fill and cost model and the exit rules (target, stop,
  time, trailing, tiered).
- `portfolio.py` holds the capital-constrained Monte Carlo.
- `analysis.py` builds every table.

## References

- Abdi, F. & Ranaldo, A. (2017). A simple estimation of bid-ask spreads from daily close, high, and low prices. *Review of Financial Studies* 30(12).
- Ang, A., Hodrick, R., Xing, Y. & Zhang, X. (2006). The cross-section of volatility and expected returns. *Journal of Finance* 61(1).
- Bali, T., Cakici, N. & Whitelaw, R. (2011). Maxing out: Stocks as lotteries and the cross-section of expected returns. *Journal of Financial Economics* 99(2).
- Barberis, N. & Huang, M. (2008). Stocks as lotteries: The implications of probability weighting for security prices. *American Economic Review* 98(5).
- Bessembinder, H. (2018). Do stocks outperform Treasury bills? *Journal of Financial Economics* 129(3).
- Boyer, B., Mitton, T. & Vorkink, K. (2010). Expected idiosyncratic skewness. *Review of Financial Studies* 23(1).
- Boyer, B. & Vorkink, K. (2014). Stock options as lotteries. *Journal of Finance* 69(4).
- Campbell, J., Hilscher, J. & Szilagyi, J. (2008). In search of distress risk. *Journal of Finance* 63(6).
- Desai, H. & Jain, P. (1997). Long-run common stock returns following stock splits and reverse splits. *Journal of Business* 70(3).
- Eraker, B. & Ready, M. (2015). Do investors overpay for stocks with lottery-like payoffs? An examination of the returns of OTC stocks. *Journal of Financial Economics* 115(3).
- Harvey, C., Liu, Y. & Zhu, H. (2016). ... and the cross-section of expected returns. *Review of Financial Studies* 29(1).
- Hou, K., Xue, C. & Zhang, L. (2020). Replicating anomalies. *Review of Financial Studies* 33(5).
- Kumar, A. (2009). Who gambles in the stock market? *Journal of Finance* 64(4).
- Loughran, T. & Ritter, J. (1995). The new issues puzzle. *Journal of Finance* 50(1).
- Novy-Marx, R. & Velikov, M. (2016). A taxonomy of anomalies and their trading costs. *Review of Financial Studies* 29(1).
- Shumway, T. (1997). The delisting bias in CRSP data. *Journal of Finance* 52(1).
- Shumway, T. & Warther, V. (1999). The delisting bias in CRSP's Nasdaq data and its implications for the size effect. *Journal of Finance* 54(6).
