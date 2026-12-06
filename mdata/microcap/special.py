"""Two event/valuation ideas for low-priced stocks  ->  results/microcap_special.md

  python -m mdata.microcap.special

Protocol (written before any result of this script was seen):

PART 1. Net-cash stocks (market value below cash minus all liabilities).
  * Universe: month-end formations of the long study (Nasdaq/NYSE American, price $0.20-5,
    20-day median dollar volume >= $100k, known point-in-time market cap, no data break in 12m).
    No volatility filter.
  * Fundamentals from SEC EDGAR XBRL (survivorship-free), only facts FILED before the
    formation date, period end within 270 days.
      cash   = cash & equivalents (incl. restricted where that is the reported line)
               + the largest of short-term investments / current marketable securities
      net cash = cash - total liabilities;   burn = -12 x monthly operating cash flow (if < 0)
  * Screens:
      N1 (primary) biotech, net cash >= market cap
      N2           any sector, net cash >= market cap
      N3           biotech, net cash minus one year of burn >= market cap
      N4 (control) biotech, net cash 50-100% of market cap
      REF          all biotech with EDGAR cash data
  * Trade: buy at the next open, hold 1 year (also 2 years), costs as in sim.py,
    delisting = last close - 30%.
  * Portfolio: $13k, up to 15 equal-dollar names, random among the screen each month-end.

PART 2. Share offerings (SEC 424B1/424B4/424B5 prospectuses).
  * Event = first such filing by an issuer after 30 calendar days without one.
    Timing from the EDGAR acceptance time (UTC in the feed, converted to New York time): accepted before 16:00 on a trading day ->
    reaction day t0 = that day, pre-event close = the session before; otherwise t0 = the next
    session. The trade is entered at the OPEN of the session after t0 (so the information
    and the first-day reaction are known).
  * Universe at the pre-event close: price $0.20-5, 20-day median dollar volume >= $100k.
  * reaction = close(t0) / close(pre-event) - 1, split adjusted.
  * Trades: LONG (bet on recovery) and SHORT (bet on continued weakness; 30%/yr borrow fee,
    buy-stop at +50%), exit at the close 5, 20 or 60 sessions after entry.
    Costs: half the Abdi-Ranaldo spread (floor 0.5%) + IBKR commission on a $520 ticket + 0.5%.
  * Primary (fixed now): LONG after a reaction of -15% or worse, hold 20 sessions;
    SHORT after a reaction better than -15%, hold 60 sessions.
  * Also reported net of the microcap ETF (IWC) over the same window.

Periods as elsewhere: TRAIN 2012-01..2019-06, VALIDATE 2019-07..2021-12, HOLDOUT 2022-01..2025-10.
"""
from __future__ import annotations

from datetime import time, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from . import portfolio as P
from .analysis import attach_details, md, nw_t
from .filters import PERIODS, edgar_feats
from .panel import MC
from .sim import Rule, load, net_returns, simulate
from .split_audit import apply_to_paths, extra_breaks

OUT = Path(__file__).resolve().parents[2] / "results" / "microcap_special.md"
CASH = ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "CashAndCashEquivalentsAtCarryingValue", "Cash"]
INV = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"]


def per_label(dates) -> np.ndarray:
    dates = np.asarray(dates, dtype="datetime64[D]")
    out = np.full(len(dates), "", dtype=object)
    for nm, (a, b) in {"train": ("2012-01-01", "2019-06-30"), "validate": ("2019-07-01", "2021-12-31"),
                       "holdout": ("2022-01-01", "2025-10-31")}.items():
        out[(dates >= np.datetime64(a)) & (dates <= np.datetime64(b))] = nm
    return out


def bench_tr(ticker: str) -> np.ndarray:
    cal = pl.read_parquet(MC / "calendar.parquet")
    x = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == ticker).join(cal, on="date")
    a = np.full(int(cal["g"].max()) + 1, np.nan)
    a[x["g"].to_numpy()] = x["tr"].to_numpy()
    return pl.Series(a).fill_null(strategy="forward").fill_null(strategy="backward").to_numpy()


def summarize(dates, net, per, extra: dict | None = None) -> list[dict]:
    rows = []
    for p in ("train", "validate", "holdout"):
        q = per == p
        if q.sum() < 20:
            rows.append({"period": p, "positions": int(q.sum())})
            continue
        coh = pl.DataFrame({"m": np.asarray(dates)[q].astype("datetime64[M]").astype("datetime64[D]"), "x": net[q]}).group_by("m") \
            .agg(pl.col("x").mean()).sort("m")["x"].to_numpy()
        r = {"period": p, "positions": int(q.sum()), "per month": round(q.sum() / len(np.unique(np.asarray(dates)[q].astype("datetime64[M]"))), 1),
             "mean net %": round(100 * float(net[q].mean()), 1), "median %": round(100 * float(np.median(net[q])), 1),
             "win %": round(100 * float((net[q] > 0).mean()), 0), "t (NW, monthly cohorts)": round(nw_t(coh, 12), 2)}
        for k, v in (extra or {}).items():
            r[k] = round(100 * float(np.nanmean(v[q])), 1)
        rows.append(r)
    return rows


# ======================================================================== PART 1
def edgar_cash(meta: pl.DataFrame) -> pl.DataFrame:
    f = pl.read_parquet(MC / "edgar_facts.parquet").drop_nulls(["end", "filed"]).filter(pl.col("start").is_null())
    f = f.filter(pl.col("concept").is_in(CASH + INV)).sort("filed").unique(["cik", "concept", "end"], keep="first")
    w = f.pivot(on="concept", index=["cik", "end"], values="val", aggregate_function="first")
    filed = f.group_by("cik", "end").agg(pl.col("filed").min())
    w = w.join(filed, on=["cik", "end"])
    for c in CASH + INV:
        if c not in w.columns:
            w = w.with_columns(pl.lit(None, pl.Float64).alias(c))
    w = w.with_columns((pl.coalesce(*CASH) + pl.max_horizontal(*INV).fill_null(0)).alias("e_cash")).drop_nulls("e_cash")
    w = w.sort("filed", "end").with_columns(pl.col("end").cum_max().over("cik").alias("_mx")) \
        .filter(pl.col("end") == pl.col("_mx")).select("cik", "filed", pl.col("end").alias("cash_end"), "e_cash")
    m = meta.select("key", "date").with_columns(
        pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik"),
        (pl.col("date") - pl.duration(days=1)).alias("asof")).sort("asof")
    m = m.join_asof(w.sort("filed"), left_on="asof", right_on="filed", by="cik", strategy="backward")
    return m.with_columns(pl.when((pl.col("date") - pl.col("cash_end")).dt.total_days() <= 270)
                          .then(pl.col("e_cash")).alias("e_cash")).select("key", "date", "e_cash")


def part1(out: list[str]) -> None:
    d = attach_details(load())
    d, n_fixed = apply_to_paths(d)
    m = d.meta.with_row_index("_i")
    m = m.join(edgar_cash(d.meta), on=["key", "date"], how="left") \
         .join(edgar_feats(d.meta), on=["key", "date"], how="left").sort("_i")
    assert m.height == d.meta.height
    burn = (-12 * pl.col("e_ocf_m")).clip(lower_bound=0).fill_null(0)
    m = m.with_columns(
        ((pl.col("e_cash") - pl.col("e_tl")) / pl.col("mcap")).alias("nc_mcap"),
        ((pl.col("e_cash") - pl.col("e_tl") - burn) / pl.col("mcap")).alias("ncb_mcap"))
    d.meta = m.drop("_i")
    base = (pl.col("exch").is_in(["XNAS", "XASE"]) & pl.col("close").is_between(0.20, 5)
            & pl.col("mcap").is_not_null() & (pl.col("brk_12m") == 0))
    d = d.subset(d.meta.select(base.fill_null(False).alias("_b"))["_b"].to_numpy())
    m = d.meta
    # survivorship check: EDGAR cash coverage among biotech formations, by later delisting
    cov = m.filter(pl.col("bio")).group_by(pl.col("end_type") == 1).agg(
        pl.col("e_cash").is_not_null().mean().mul(100).round(0).alias("% with EDGAR cash"), pl.len().alias("formations")) \
        .rename({"end_type": "later delisted"})
    out.append("# Net-cash stocks and share offerings\n\nGenerated by `python -m mdata.microcap.special`. "
               "Protocol in the module docstring.\n\n" + VERDICT +
               "\n## Part 1. Stocks priced below their net cash\n\nEDGAR coverage (biotech formations): "
               + md(cov) + "\n")
    ok = pl.col("e_cash").is_not_null() & pl.col("e_tl").is_not_null()
    screens = {
        "N1 biotech, net cash >= mkt cap (primary)": ok & pl.col("bio") & (pl.col("nc_mcap") >= 1),
        "N2 any sector, net cash >= mkt cap": ok & (pl.col("nc_mcap") >= 1),
        "N3 biotech, net cash - 1y burn >= mkt cap": ok & pl.col("bio") & (pl.col("ncb_mcap") >= 1),
        "N4 biotech, net cash 50-100% of mkt cap (control)": ok & pl.col("bio") & pl.col("nc_mcap").is_between(0.5, 1, closed="left"),
        "REF all biotech with EDGAR cash": ok & pl.col("bio"),
    }
    per = per_label(m["date"].to_numpy())
    xbi = bench_tr("XBI")
    g1, k1, _ = simulate(d, Rule(hold=252))
    g2, k2, _ = simulate(d, Rule(hold=504))
    n1 = net_returns(d, g1, position_usd=860)
    n2 = net_returns(d, g2, position_usd=860)
    eg = d.meta["entry_g"].to_numpy()
    xr1 = xbi[d.gidx[np.arange(len(k1)), k1]] / xbi[eg] - 1
    jump = np.nanmax(d.c[:, 1:252] / d.c[:, :251], axis=1)
    n1x = np.where(jump < 2, n1, np.nan)   # lower bound: drop every position with any 1-day doubling
    rows = []
    for nm, e in screens.items():
        s = m.select(e.fill_null(False).alias("s"))["s"].to_numpy()
        for r in summarize(m["date"].to_numpy()[s], n1[s], per[s],
                           {"2-year hold mean %": n2[s], "minus XBI (1y) %": n1[s] - xr1[s],
                            "mean excl. any 1-day doubling %": n1x[s]}):
            rows.append({"screen": nm, **r})
    out.append(f"\nUnrecorded reverse splits (split_audit.py) truncated {n_fixed} formation paths.\n")
    out.append("\n### Per position: buy at next open, hold 1 year, net of costs\n\n" + md(pl.DataFrame(rows, infer_schema_length=None)))
    # by formation year (is it one episode?)
    yr = m["date"].dt.year().to_numpy()
    yrows = []
    for nm in ("N1 biotech, net cash >= mkt cap (primary)", "N3 biotech, net cash - 1y burn >= mkt cap"):
        s = m.select(screens[nm].fill_null(False).alias("s"))["s"].to_numpy()
        for y in range(2012, 2026):
            q = s & (yr == y)
            if q.sum():
                yrows.append({"screen": nm[:2], "year": y, "positions": int(q.sum()),
                              "mean net %": round(100 * float(n1[q].mean()), 1),
                              "median %": round(100 * float(np.median(n1[q])), 1),
                              "XBI same windows %": round(100 * float(xr1[q].mean()), 1)})
    out.append("\n\n### By formation year (1-year hold)\n\n" + md(pl.DataFrame(yrows)))
    # how many such names exist in recent months
    recent = m.filter(pl.col("date") >= pl.date(2025, 1, 1))
    cnt = []
    for nm, e in list(screens.items())[:3]:
        c = recent.filter(e.fill_null(False)).group_by("date").len()
        cnt.append({"screen": nm, "names per month 2025-26 (median)": float(c["len"].median()) if c.height else 0})
    out.append("\n\n" + md(pl.DataFrame(cnt)))
    # portfolios
    prow = []
    for nm in ("N1 biotech, net cash >= mkt cap (primary)", "N2 any sector, net cash >= mkt cap",
               "N3 biotech, net cash - 1y burn >= mkt cap", "REF all biotech with EDGAR cash"):
        s = m.select(screens[nm].fill_null(False).alias("s"))["s"].to_numpy()
        ds = d.subset(s)
        sims = simulate(ds, Rule(hold=252))
        for wnd, (a, b) in {"2012-2025": ("2012-01-01", "2025-10-31"), "holdout 2022-25": ("2021-12-01", "2025-10-31")}.items():
            res = pl.DataFrame([P.stats(P.run(ds, Rule(hold=252), capital=13_000, max_pos=15, seed=sd,
                                              start=a, end=b, sims=sims)) for sd in range(20)])
            prow.append({"screen": nm, "window": wnd, "CAGR % (median)": res["CAGR %"].median(),
                         "CAGR % (10th pct)": round(float(res["CAGR %"].quantile(0.1)), 1),
                         "MaxDD % (median)": res["MaxDD %"].median(), "Sharpe": res["Sharpe"].median(),
                         "avg positions": res["avg positions"].median(), "invested %": res["avg invested %"].median()})
    out.append("\n\n### $13k portfolio (up to 15 names, 1-year holds, idle cash in T-bills, 20 seeds)\n\n" + md(pl.DataFrame(prow)))


# ======================================================================== PART 2
def offering_events() -> pl.DataFrame:
    f = pl.read_parquet(MC / "edgar_filings.parquet").filter(
        pl.col("form").is_in(["424B1", "424B4", "424B5"]) & pl.col("accepted").is_not_null()).with_columns(
        # EDGAR acceptance times are UTC; convert to New York time
        pl.col("accepted").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York")
        .dt.replace_time_zone(None)).sort("cik", "accepted")
    f = f.with_columns(pl.col("accepted").shift(1).over("cik").alias("prev"))
    # first filing after 30 days without one (prospectus pairs / ATM refreshes collapse to one event)
    f = f.filter(pl.col("prev").is_null() | ((pl.col("accepted") - pl.col("prev")).dt.total_days() > 30))
    return f.with_columns(
        pl.when(pl.col("accepted").dt.time() < time(16, 0)).then(pl.col("accepted").dt.date())
        .otherwise(pl.col("accepted").dt.date() + pl.duration(days=1)).alias("cut"))


def part2(out: list[str]) -> None:
    ev = offering_events()
    ciks = ev["cik"].unique().to_list()
    p = pl.read_parquet(MC / "panel.parquet", columns=["key", "cik", "date", "open", "high", "low", "close", "volume",
                                                       "share_mult", "data_break", "last_day"]) \
        .filter(pl.col("cik").is_in(ciks)).sort("key", "date")
    cal = pl.read_parquet(MC / "calendar.parquet")
    p = p.join(cal, on="date").sort("key", "date")
    xb = extra_breaks().select("key", "date", pl.lit(True).alias("_xb"))
    p = p.join(xb, on=["key", "date"], how="left").with_columns(
        (pl.col("data_break").fill_null(False) | pl.col("_xb").fill_null(False)).alias("data_break")).drop("_xb")
    eta = (pl.col("high").log() + pl.col("low").log()) / 2
    p = p.with_columns(
        (pl.col("close") * pl.col("volume")).rolling_median(20).over("key").alias("adv20"),
        ((pl.col("close").log() - eta) * (pl.col("close").log() - (eta.shift(-1) + pl.col("share_mult").shift(-1).log()).over("key")))
        .shift(1).over("key").alias("_ar"),
    ).with_columns((4 * pl.col("_ar").rolling_mean(20, min_samples=10).over("key")).clip(lower_bound=0).sqrt().alias("spread"))
    p = p.with_row_index("row")
    # pre-event row: last row of the issue with date < cut; pick the most liquid key of the CIK
    prim = p.select("cik", "key", "date", "row", "close", "adv20", "spread").sort("adv20", descending=True, nulls_last=True) \
        .unique(["cik", "date"], keep="first").sort("date")   # most liquid share class per CIK-day
    pre = ev.sort("cut").join_asof(prim, left_on="cut", right_on="date", by="cik", strategy="backward",
                                   allow_exact_matches=False, tolerance=timedelta(days=10))
    pre = pre.drop_nulls("row")
    pre = pre.filter(pl.col("close").is_between(0.20, 5) & (pl.col("adv20") >= 1e5))
    n = p.height
    keyc = p["key"].cast(pl.Categorical).to_physical().to_numpy()
    o, h, l, c = (p[x].to_numpy() for x in ("open", "high", "low", "close"))
    sm = p["share_mult"].fill_null(1.0).to_numpy()
    brk = p["data_break"].fill_null(False).to_numpy()
    gg = p["g"].to_numpy().astype(np.int64)
    r_pre = pre["row"].to_numpy()
    t0 = r_pre + 1
    st = r_pre + 2  # entry row
    okk = (st < n)
    okk[okk] &= (keyc[st[okk]] == keyc[r_pre[okk]]) & (keyc[t0[okk]] == keyc[r_pre[okk]])
    pre = pre.filter(pl.Series(okk))
    r_pre, t0, st = r_pre[okk], t0[okk], st[okk]
    react = c[t0] * sm[t0] / c[r_pre] - 1
    # drop stale pre rows (no trading for > 10 days before event) is handled by tolerance
    H = 61
    idx = st[:, None] + np.arange(H)[None, :]
    idxc = np.minimum(idx, n - 1)
    valid = (idx < n) & (keyc[idxc] == keyc[st][:, None])
    b = brk[idxc] & valid
    b[:, 0] = False
    first_b = np.where(b.any(1), b.argmax(1), H)
    valid &= np.arange(H)[None, :] < first_b[:, None]
    mult = np.where(valid, sm[idxc], 1.0)
    mult[:, 0] = 1.0
    sh = np.cumprod(mult, axis=1)
    e_open = o[st]
    V = {nm: np.where(valid, arr[idxc] * sh / e_open[:, None], np.nan) for nm, arr in (("o", o), ("h", h), ("c", c))}
    G = np.where(valid, gg[idxc], -1)
    nvalid = valid.sum(1)
    good = (e_open > 0) & (nvalid > 0) & ~brk[t0]
    spread = np.nan_to_num(pre["spread"].to_numpy(), nan=0.03)
    cps = np.array([P._cost(s_, px, 520.0) for s_, px in zip(spread, e_open)])
    iwc = bench_tr("IWC")
    dates = pre["cut"].to_numpy()
    per = per_label(dates)
    bio_ciks = set(attach_details(load()).meta.filter(pl.col("bio"))["key"].str.split("#").list.first()
                   .str.split("|").list.first().unique().to_list())
    bio = pre["cik"].is_in(list(bio_ciks)).to_numpy()
    form = pre["form"].to_numpy()

    def trade(hold, side, stop=0.5, fee=0.30):
        k_end = np.minimum(nvalid - 1, hold - 1)
        vend = V["c"][np.arange(len(k_end)), k_end]
        if side == "long":
            net = vend * (1 - cps) / (1 + cps) - 1
        else:
            vx = vend.copy()
            hit_k = np.full(len(vx), -1)
            hh = np.nan_to_num(V["h"][:, :hold], nan=0)
            lvl = 1 + stop
            hit = hh >= lvl
            anyhit = hit.any(1)
            hk = np.where(anyhit, hit.argmax(1), -1)
            op = V["o"][np.arange(len(vx)), hk.clip(min=0)]
            # gap above the stop -> filled at the open; otherwise stop x 1.05
            vx[anyhit] = np.where((op[anyhit] >= lvl) & (hk[anyhit] > 0), op[anyhit], lvl * 1.05)
            # trades whose window ends earlier than the stop day keep their time exit
            late = anyhit & (hk > np.minimum(nvalid - 1, hold - 1))
            vx[late] = vend[late]
            anyhit &= ~late
            k_end = np.where(anyhit, hk, k_end)
            fees = fee / 252 * np.array([np.nansum(V["c"][i, : k_end[i] + 1]) for i in range(len(vx))])
            net = (1 - cps) - vx * (1 + cps) - fees
        ge = G[np.arange(len(k_end)), k_end]
        bench = iwc[ge] / iwc[gg[st]] - 1
        adj = net - bench if side == "long" else net + bench
        return net, adj

    keep = good
    desc = pl.DataFrame({"period": per[keep], "react": react[keep], "bio": bio[keep], "form": form[keep]})
    tab = desc.group_by("period").agg(pl.len().alias("offerings"), pl.col("bio").mean().mul(100).round(0).alias("biotech %"),
                                      pl.col("react").median().mul(100).round(1).alias("median reaction %"),
                                      (pl.col("react") <= -0.15).mean().mul(100).round(0).alias("reaction <= -15%, %"),
                                      (pl.col("form") == "424B5").mean().mul(100).round(0).alias("424B5 %")).sort("period")
    out.append("\n## Part 2. Share offerings (424B prospectuses)\n\nEvents in the universe:\n\n" + md(tab))
    rows = []
    buckets = {"reaction <= -15%": react <= -0.15, "reaction -15% to 0": (react > -0.15) & (react <= 0),
               "reaction > 0": react > 0, "all": np.ones(len(react), bool)}
    for side in ("long", "short"):
        for hold in (5, 20, 60):
            net, adj = trade(hold, side)
            for bn, bm in buckets.items():
                s = keep & bm
                for r in summarize(dates[s], net[s], per[s], {"net of IWC %": adj[s]}):
                    rows.append({"side": side, "hold (sessions)": hold, "bucket": bn, **r})
    out.append("\n\n### Per trade, net of costs (short: 30%/yr fee, buy-stop +50%)\n\n" + md(pl.DataFrame(rows, infer_schema_length=None)))
    # primaries split by biotech
    rows = []
    for nm, side, hold, bm in (("PRIMARY long after reaction <= -15%, 20 sessions", "long", 20, react <= -0.15),
                               ("PRIMARY short after reaction > -15%, 60 sessions", "short", 60, react > -0.15)):
        net, adj = trade(hold, side)
        for sub, sm_ in (("biotech", bio), ("other", ~bio)):
            s = keep & bm & sm_
            for r in summarize(dates[s], net[s], per[s], {"net of IWC %": adj[s]}):
                rows.append({"trade": nm, "issuers": sub, **r})
    out.append("\n\n### Primary specifications by sector\n\n" + md(pl.DataFrame(rows, infer_schema_length=None)))
    pl.DataFrame({"cik": pre["cik"], "date": pre["cut"], "form": pre["form"], "react": react, "bio": bio,
                  "good": good}).write_parquet(MC / "offering_events.parquet")


VERDICT = """## Verdict (2026-12 run)

**Net cash: the pre-registered screen (N1) does not work; the strictest one (N3) is the
first idea in this project with positive results in every period. It is still not proven.**
* N1 (biotech, net cash >= market value): positive mean per position, but never significant
  (t 0.5-0.8). The $13k portfolio returned +4.2% a year over 2012-25 (80% drawdown) and -13.9%
  a year in 2022-25. Before the reverse-split audit it looked much better: reverse mergers of
  cash shells (e.g. TALS into Tourmaline, ITEK into Rocket) carried 1:4 to 1:10 splits missing
  from the split feed, which showed up as fake 20x gains.
* N3 (biotech, net cash minus a year of cash burn >= market value): mean per position +27%,
  +36% and +49% in train, validate and holdout (t 1.5, 0.4, 3.3). The result survives dropping
  every position with a one-day doubling. The $13k portfolio returned +6.4% a year over 2012-25
  (57% drawdown; SPY and XBI 14.7%) and +11.2% a year in 2022-25 (42% drawdown; XBI 6.6%,
  SPY 11.4%; the worst 10% of random runs about +2%).
* Reasons for caution: N3 was one of four screens (multiple testing). Most of its positions and
  profit come from the 2022 biotech crash and the 2025 rebound, and it lost in 2018 and 2021. The
  median position still loses, and only about 4 names a month qualify now, so a portfolio is
  concentrated. Cash returned to holders (special dividends, liquidations) is not in the price
  data, so returns may be understated.

**Offerings: no tradable edge.** After a 424B offering, low-priced stocks keep falling: longs
lost 5-15% over the next 5-60 sessions in almost every bucket and period (t down to -13). Shorting
that drift does not pay after spreads, a 30% borrow fee and stops: negative in train and validate
and about zero in 2022-25. The useful lesson is defensive: don't buy right after an offering.
"""


def main() -> None:
    out: list[str] = []
    part1(out)
    part2(out)
    OUT.write_text("\n".join(out) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
