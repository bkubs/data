"""Can a point-in-time filter make the strategy profitable?  -> results/microcap_filters.md

Protocol (fixed before looking at any result of this script):
  * Base universe S0: Nasdaq/NYSE American, price $0.20-5, ADV >= $100k, 30-day vol >= 80%,
    known point-in-time market cap, no data break in 12m. Entry next open; costs/fills as in sim.py.
  * Target: net return of "+100% target, 1-year cap" (fully resolved, little overlap).
  * Periods by formation date: TRAIN 2012-01..2019-06, VALIDATE 2019-07..2021-12,
    HOLDOUT 2022-01..2025-10 (looked at once, after the filters below were frozen).
  * Three filters compared:
      H  pre-registered economic filter (written before running): biotech; current assets
         exceed total liabilities; cash runway >= 4 quarters; no reverse split in 12m;
         largest 1-day spike in 12m < 2x; price >= $0.35.
      GR greedy search on TRAIN only (up to 4 threshold rules; each step must raise the
         train t-stat of the excess return over S0; >= 8 names/month left).
      LS linear score fitted on TRAIN (month-demeaned OLS on standardized features); each
         month buy the top 20% of S0.
  * Reported: mean net per position, cohort-level mean and Newey-West t, excess over S0
    in the same months, and an XBI-hedged return (position return minus XBI over the
    same holding window).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

from . import portfolio as P
from .analysis import attach_details, md, mask, nw_t
from .panel import MC
from .sim import Rule, load, net_returns, simulate

RULE = Rule(target=1.0, hold=252)
PERIODS = {"train": (pl.date(2012, 1, 1), pl.date(2019, 6, 30)),
           "validate": (pl.date(2019, 7, 1), pl.date(2021, 12, 31)),
           "holdout": (pl.date(2022, 1, 1), pl.date(2025, 10, 31))}


def price_feats() -> pl.DataFrame:
    p = pl.read_parquet(MC / "panel.parquet", columns=["key", "date", "close", "prev_close", "share_mult"]).sort("key", "date")
    p = p.with_columns((pl.col("close") * pl.col("share_mult") / pl.col("prev_close")).log().fill_null(0).alias("lr"))
    p = p.with_columns(pl.col("lr").cum_sum().over("key").alias("alp"))
    return p.with_columns(
        (pl.col("alp") - pl.col("alp").rolling_max(252, min_samples=60).over("key")).exp().alias("dd52"),
        (pl.col("alp") - pl.col("alp").shift(21).over("key")).exp().sub(1).alias("ret_1m"),
    ).select("key", "date", "dd52", "ret_1m")


def fund_feats(meta: pl.DataFrame) -> pl.DataFrame:
    bs = pl.read_parquet(MC / "fund_bs.parquet")
    cf = pl.read_parquet(MC / "fund_cf.parquet").sort("cik", "period_end")
    cf = cf.with_columns(
        pl.col("net_cash_from_operating_activities").rolling_mean(2, min_samples=1).over("cik").alias("ocf2"),
        pl.col("net_cash_from_financing_activities").rolling_sum(4, min_samples=1).over("cik").alias("fin4"),
    )
    m = meta.select("key", "date").with_columns(
        pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik"),
        (pl.col("date") - pl.duration(days=1)).alias("asof")).sort("asof")
    m = m.join_asof(bs.sort("filing_date").select("cik", "filing_date", pl.col("period_end").alias("bs_pe"), *[c for c in bs.columns if c not in ("cik", "filing_date", "period_end")]),
                    left_on="asof", right_on="filing_date", by="cik", strategy="backward")
    m = m.join_asof(cf.sort("filing_date").select("cik", pl.col("filing_date").alias("cf_fd"), "ocf2", "fin4"),
                    left_on="asof", right_on="cf_fd", by="cik", strategy="backward")
    stale = (pl.col("date") - pl.col("bs_pe")).dt.total_days() > 270
    return m.with_columns(
        pl.when(stale).then(None).otherwise(pl.col("total_current_assets")).alias("ca"),
        pl.when(stale).then(None).otherwise(pl.col("total_liabilities")).alias("tl"),
        pl.when(stale).then(None).otherwise(pl.col("cash_and_equivalents")).alias("cash"),
    ).select("key", "date", "ca", "tl", "cash", "ocf2", "fin4")


def edgar_feats(meta: pl.DataFrame) -> pl.DataFrame | None:
    """Same balance-sheet features from SEC XBRL facts (survivorship-free), using
    only facts with filed < formation date and period end within 270 days."""
    path = MC / "edgar_facts.parquet"
    if not path.exists():
        return None
    f = pl.read_parquet(path).drop_nulls(["end", "filed"])
    m = meta.select("key", "date").with_columns(
        pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik"),
        (pl.col("date") - pl.duration(days=1)).alias("asof")).sort("asof")

    def latest_instant(concepts: list[str], name: str) -> pl.DataFrame:
        # first concept (in priority order) available; keep the latest period end filed by asof
        x = f.filter(pl.col("concept").is_in(concepts) & pl.col("start").is_null()).with_columns(
            pl.col("concept").replace_strict({c: i for i, c in enumerate(concepts)}, return_dtype=pl.Int32).alias("pri"))
        x = x.sort("filed", "end", "pri").select("cik", "filed", "end", "val", "pri")
        return x.rename({"val": name, "end": f"{name}_end", "filed": f"{name}_filed"})

    out = m
    for concepts, name in ((["AssetsCurrent"], "e_ca"), (["Liabilities"], "e_tl"),
                           (["LiabilitiesAndStockholdersEquity"], "e_tle"), (["StockholdersEquity"], "e_eq")):
        x = latest_instant(concepts, name).drop("pri")
        # value for the most recent period end among facts filed before asof
        x = x.sort(f"{name}_filed").with_columns(pl.col(f"{name}_end").cum_max().over("cik").alias("_mx"))
        x = x.filter(pl.col(f"{name}_end") == pl.col("_mx")).drop("_mx")
        out = out.sort("asof").join_asof(x.sort(f"{name}_filed"), left_on="asof", right_on=f"{name}_filed",
                                         by="cik", strategy="backward")
    ocf = f.filter((pl.col("concept") == "NetCashProvidedByUsedInOperatingActivities") & pl.col("start").is_not_null())
    ocf = ocf.with_columns(((pl.col("end") - pl.col("start")).dt.total_days() / 30.44).alias("months")).filter(
        pl.col("months").is_between(2.5, 12.5)).with_columns((pl.col("val") / pl.col("months")).alias("e_ocf_m"))
    # keep only facts that were the most recent period end at the time they were filed
    # (later filings restate old quarters as comparatives; those must not replace newer data)
    ocf = ocf.sort("filed", "end").with_columns(pl.col("end").cum_max().over("cik").alias("_mx")).filter(
        pl.col("end") == pl.col("_mx"))
    ocf = ocf.select("cik", pl.col("filed").alias("ocf_filed"), pl.col("end").alias("ocf_end"), "e_ocf_m")
    out = out.sort("asof").join_asof(ocf, left_on="asof", right_on="ocf_filed", by="cik", strategy="backward")
    fresh = lambda c: (pl.col("date") - pl.col(c)).dt.total_days() <= 270
    tl = pl.coalesce(pl.col("e_tl"), pl.col("e_tle") - pl.col("e_eq"))
    return out.with_columns(
        pl.when(fresh("e_ca_end")).then(pl.col("e_ca")).alias("e_ca"),
        pl.when(fresh("e_ca_end")).then(tl).alias("e_tl"),
        pl.when(fresh("ocf_end")).then(pl.col("e_ocf_m")).alias("e_ocf_m"),
    ).select("key", "date", "e_ca", "e_tl", "e_ocf_m")


def build() -> tuple:
    d = attach_details(load())
    m = d.meta.with_row_index("_i")
    m = m.join(price_feats(), on=["key", "date"], how="left")
    m = m.join(fund_feats(d.meta), on=["key", "date"], how="left").sort("_i")
    burn = (-pl.col("ocf2")).clip(lower_bound=1.0)
    m = m.with_columns(
        (pl.col("ca") / burn).alias("runway_q"),
        ((pl.col("ca") - pl.col("tl")) / pl.col("mcap")).alias("ncav_mcap"),
        (pl.col("cash") / pl.col("mcap")).alias("cash_mcap"),
        (pl.col("fin4") / pl.col("mcap")).alias("raised_mcap"),
        (pl.col("ocf2") >= 0).alias("cf_positive"),
    )
    ef = edgar_feats(d.meta)
    if ef is not None:
        m = m.join(ef, on=["key", "date"], how="left").sort("_i").with_columns(
            (pl.col("e_ca") / (-3 * pl.col("e_ocf_m")).clip(lower_bound=1.0)).alias("runway_q_e"),
            ((pl.col("e_ca") - pl.col("e_tl")) / pl.col("mcap")).alias("ncav_mcap_e"))
    assert m.height == d.meta.height
    d.meta = m.drop("_i")
    s0 = ((pl.col("exch").is_in(["XNAS", "XASE"])) & pl.col("close").is_between(0.20, 5) & (pl.col("adv20") >= 1e5)
          & (pl.col("vol30") >= 0.8) & pl.col("mcap").is_not_null() & (pl.col("brk_12m") == 0))
    d = d.subset(mask(d, s0))
    g, k, _ = simulate(d, RULE)
    net = net_returns(d, g)
    # XBI over the actual holding window
    cal = pl.read_parquet(MC / "calendar.parquet")
    x = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "XBI").join(cal, on="date")
    xtr = np.full(int(cal["g"].max()) + 1, np.nan)
    xtr[x["g"].to_numpy()] = x["tr"].to_numpy()
    xtr = pl.Series(xtr).fill_null(strategy="forward").to_numpy()
    eg = d.meta["entry_g"].to_numpy()
    xg = d.gidx[np.arange(len(k)), k]
    hedge = net - (xtr[xg] / xtr[eg] - 1)
    d.meta = d.meta.with_columns(pl.Series("net", net), pl.Series("hedged", hedge),
                                 pl.Series("bh", net_returns(d, simulate(d, Rule(hold=252))[0])))
    return d


FEATURES = ["close", "mcap", "vol30", "adv20", "spread_ar", "ret_6m", "ret_1m", "dd52", "max_spike_12m",
            "rs_12m", "runway_q", "ncav_mcap", "cash_mcap", "raised_mcap", "shares"]


def period_of(m: pl.DataFrame) -> np.ndarray:
    out = np.full(m.height, "", dtype=object)
    for nm, (a, b) in PERIODS.items():
        sel = m.select(pl.col("date").is_between(a, b))["date"].to_numpy()
        out[sel] = nm
    return out


def evaluate(m: pl.DataFrame, sel: np.ndarray, per: np.ndarray, which: str, col="net") -> dict:
    x = m.with_columns(pl.Series("sel", sel), pl.Series("per", per)).filter(pl.col("per") == which)
    base = x.group_by("date").agg(pl.col(col).mean().alias("b"))
    f = x.filter(pl.col("sel")).group_by("date").agg(pl.col(col).mean().alias("f"), pl.len().alias("n"))
    j = f.join(base, on="date").sort("date")
    if j.height < 6:
        return {"n": 0}
    fv, ex = j["f"].to_numpy(), (j["f"] - j["b"]).to_numpy()
    return {"positions": int(j["n"].sum()), "names/mo": round(float(j["n"].mean()), 1),
            "mean net %": round(100 * float(x.filter(pl.col("sel"))[col].mean()), 1),
            "cohort mean %": round(100 * fv.mean(), 1), "t": round(nw_t(fv, 12), 2),
            "excess vs S0 %": round(100 * ex.mean(), 1), "excess t": round(nw_t(ex, 12), 2)}


def greedy(m: pl.DataFrame, per: np.ndarray) -> tuple[list, np.ndarray]:
    tr = m.filter(pl.Series(per == "train"))
    sel = np.ones(m.height, bool)
    chosen, best_t = [], -np.inf
    for step in range(4):
        cands = []
        for f in FEATURES:
            v = tr[f].drop_nulls().to_numpy()
            if len(v) < 500:
                continue
            for q in (0.2, 0.33, 0.5, 0.67, 0.8):
                thr = float(np.quantile(v, q))
                for op in (">=", "<"):
                    s = m.select((pl.col(f) >= thr) if op == ">=" else (pl.col(f) < thr)).to_series().fill_null(False).to_numpy()
                    ns = sel & s
                    r = evaluate(m, ns, per, "train")
                    if r.get("names/mo", 0) < 8:
                        continue
                    cands.append((r["excess t"], f, op, thr, ns, r))
        if not cands:
            break
        cands.sort(key=lambda c: -c[0])
        t, f, op, thr, ns, r = cands[0]
        if t <= best_t + 0.25:
            break
        best_t, sel = t, ns
        chosen.append(f"{f} {op} {thr:.4g}")
    return chosen, sel


def linear_score(m: pl.DataFrame, per: np.ndarray) -> np.ndarray:
    X = m.select([pl.col(f).cast(pl.Float64) for f in FEATURES]).to_numpy()
    X = np.column_stack([X, m["bio"].cast(pl.Float64).to_numpy()])
    trm = per == "train"
    for j in range(X.shape[1]):
        col = X[:, j]
        lo, hi = np.nanquantile(col[trm], [0.02, 0.98])
        col = np.clip(col, lo, hi)
        mu, sd = np.nanmean(col[trm]), np.nanstd(col[trm])
        X[:, j] = np.nan_to_num((col - mu) / (sd if sd > 0 else 1))  # missing -> mean
    y = m["net"].to_numpy()
    dates = m["date"].to_numpy()
    yd = y.copy(); Xd = X.copy()
    for dt in np.unique(dates[trm]):
        i = trm & (dates == dt)
        yd[i] -= yd[i].mean(); Xd[i] -= Xd[i].mean(0)
    beta = np.linalg.lstsq(Xd[trm], yd[trm], rcond=None)[0]
    score = X @ beta
    sel = np.zeros(len(y), bool)
    for dt in np.unique(dates):
        i = np.nonzero(dates == dt)[0]
        cut = np.quantile(score[i], 0.8)
        sel[i[score[i] >= cut]] = True
    return sel, dict(zip(FEATURES + ["bio"], np.round(beta * 100, 2)))


def bias_section(d, per) -> str:
    """Massive's financial statements exist for far more survivors than for issuers that
    later delisted, so requiring fundamentals selects survivors. Quantify, and compare
    only within issuers that Massive covers (both arms carry the same membership bias)."""
    m = d.meta.with_columns(pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik"))
    covered = set(pl.read_parquet(MC / "fund_bs.parquet")["cik"].unique().to_list())
    iss = m.group_by("cik").agg((pl.col("end_type") == 1).any().alias("later_delisted")).filter(
        ~pl.col("cik").str.starts_with("T:")).with_columns(pl.col("cik").is_in(list(covered)).alias("cov"))
    cov_tab = iss.group_by("later_delisted").agg(pl.len().alias("issuers"),
                                                 (100 * pl.col("cov").mean()).round(0).alias("% with Massive financials"))
    incov = m.select(pl.col("cik").is_in(list(covered))).to_series().to_numpy()
    comps = {"bio": pl.col("bio"), "ncav>=0": pl.col("ncav_mcap") >= 0, "runway>=4q": pl.col("runway_q") >= 4,
             "no RS 12m": pl.col("rs_12m") == 0, "spike<2x": pl.col("max_spike_12m") < 2, "price>=0.35": pl.col("close") >= 0.35}
    allc = pl.lit(True)
    for e in comps.values():
        allc = allc & e
    price_only = comps["bio"] & comps["no RS 12m"] & comps["spike<2x"] & comps["price>=0.35"]
    tests = {"H (needs fundamentals: survivorship-biased)": allc,
             "H price-only part (bio, no RS, spike<2x, >=$0.35): bias-free": price_only,
             "biotech in S0: bias-free reference": comps["bio"]}
    rows = []
    for nm, e in tests.items():
        sel = m.select(e.fill_null(False)).to_series().to_numpy()
        for p in PERIODS:
            r = evaluate(m, sel, per, p)
            rows.append({"filter": nm, "period": p, **{k: r.get(k) for k in ["names/mo", "mean net %", "cohort mean %", "t", "excess vs S0 %", "excess t"]}})
    if "runway_q_e" in m.columns:
        he = price_only & (pl.col("ncav_mcap_e") >= 0) & (pl.col("runway_q_e") >= 4)
        tests_e = {"H with SEC EDGAR fundamentals (survivorship-free)": he}
        iss_e = m.group_by("cik").agg((pl.col("end_type") == 1).any().alias("later_delisted"),
                                      pl.col("e_ca").is_not_null().any().alias("has"))
        rows.append({"filter": "EDGAR coverage: later-delisted / survivors %", "period": "",
                     "names/mo": None, "mean net %": round(100 * float(iss_e.filter(pl.col("later_delisted"))["has"].mean()), 0),
                     "cohort mean %": round(100 * float(iss_e.filter(~pl.col("later_delisted"))["has"].mean()), 0)})
        sel = m.select(he.fill_null(False)).to_series().to_numpy()
        for p in PERIODS:
            r = evaluate(m, sel, per, p)
            rows.append({"filter": "H with SEC EDGAR fundamentals (survivorship-free)", "period": p,
                         **{k: r.get(k) for k in ["names/mo", "mean net %", "cohort mean %", "t", "excess vs S0 %", "excess t"]}})
        sse = d.subset(sel)
        rese = pl.DataFrame([P.stats(P.run(sse, RULE, capital=13_000, max_pos=25, seed=sd, start="2021-12-01",
                                           end="2025-10-31", sims=simulate(sse, RULE))) for sd in range(20)])
        edgar_line = (f"\n\nEDGAR-based H holdout portfolio: CAGR {rese['CAGR %'].median()}%, "
                      f"MaxDD {rese['MaxDD %'].median()}%, Sharpe {round(rese['Sharpe'].median(), 2)}, "
                      f"invested {rese['avg invested %'].median()}%."
                      "\n\n**Reading (2026-12 run):** EDGAR covers later-delisted and surviving issuers about equally, so "
                      "this version of H is not selected on survival. H then has no edge in TRAIN (excess about -2%), "
                      "none in VALIDATE (about +1%), and a large excess only in HOLDOUT. Even there, the $13k portfolio loses "
                      "money: a few very large winners lift the mean per position, while most positions lose. The +6.3%/yr "
                      "for Massive-based H came mostly from survivorship bias. No tested filter is a deployable edge.")
    else:
        edgar_line = "\n\n(SEC EDGAR facts not downloaded: run `python -m mdata.microcap.edgar` to add the survivorship-free version of H.)"
    # within Massive-covered issuers only
    mc = m.filter(pl.Series(incov))
    perc = per[incov]
    rows2 = []
    for nm, e in {"covered biotech, any fundamentals": comps["bio"] & pl.col("runway_q").is_not_null(),
                  "covered: H": allc, "covered: H price-only part": price_only & pl.col("runway_q").is_not_null()}.items():
        sel = mc.select(e.fill_null(False)).to_series().to_numpy()
        for p in PERIODS:
            r = evaluate(mc, sel, perc, p)
            rows2.append({"filter": nm, "period": p, **{k: r.get(k) for k in ["names/mo", "mean net %", "cohort mean %", "t", "excess vs S0 %", "excess t"]}})
    # bias-free portfolio in holdout
    ss = d.subset(m.select(price_only.fill_null(False)).to_series().to_numpy())
    sims = simulate(ss, RULE)
    res = pl.DataFrame([P.stats(P.run(ss, RULE, capital=13_000, max_pos=25, seed=sd, start="2021-12-01",
                                      end="2025-10-31", sims=sims)) for sd in range(20)])
    return ("\n## Survivorship check on fundamentals\n\n" + md(cov_tab)
            + "\n\nMassive covers most survivors but a minority of issuers that later delisted, so any filter that "
            "REQUIRES Massive fundamentals partly selects on future survival. Bias-free comparisons:\n\n" + md(pl.DataFrame(rows))
            + "\n\nWithin Massive-covered issuers only (excess is vs. covered S0; absolute levels still inflated):\n\n"
            + md(pl.DataFrame(rows2))
            + f"\n\nBias-free holdout portfolio, H price-only part ($13k, 25 slots, 20 seeds): CAGR {res['CAGR %'].median()}%, "
            f"MaxDD {res['MaxDD %'].median()}%, Sharpe {round(res['Sharpe'].median(), 2)}, invested {res['avg invested %'].median()}%." + edgar_line + "\n")


def main() -> None:
    d = build()
    m = d.meta
    per = period_of(m)
    H = (pl.col("bio") & (pl.col("ncav_mcap") >= 0) & (pl.col("runway_q") >= 4) & (pl.col("rs_12m") == 0)
         & (pl.col("max_spike_12m") < 2) & (pl.col("close") >= 0.35))
    sel_H = m.select(H.fill_null(False)).to_series().to_numpy()
    rules, sel_G = greedy(m, per)
    sel_L, beta = linear_score(m, per)
    cov = m.select([pl.col(c).is_not_null().mean().round(2).alias(c) for c in ["runway_q", "ncav_mcap", "cash_mcap", "dd52"]])
    rep = ["# Searching for a filter that makes it profitable\n", "Generated by `python -m mdata.microcap.filters`. "
           "Protocol in the module docstring. Primary rule: +100% target, 1-year cap, net of costs.\n",
           f"Fundamental coverage in S0 (share of positions with the field): {cov.to_dicts()[0]}\n",
           f"**GR rules chosen on TRAIN:** {' AND '.join(rules) if rules else '(none improved)'}\n",
           f"**LS coefficients (pp of 1y net per 1 sd, TRAIN):** {beta}\n"]
    sel_all = np.ones(m.height, bool)
    for col, title in (("net", "Net return per position"), ("hedged", "XBI-hedged (position minus XBI over the same window)"),
                       ("bh", "Buy & hold 1 year (no target), same selections")):
        rows = []
        for nm, s in (("S0 base", sel_all), ("H pre-registered", sel_H), ("GR greedy", sel_G), ("LS top 20%", sel_L)):
            for p in PERIODS:
                r = evaluate(m, s, per, p, col)
                rows.append({"filter": nm, "period": p, **r})
        rep.append(f"\n## {title}\n\n" + md(pl.DataFrame(rows)))
    # holdout portfolio: $13k, 25 slots, monthly random fills
    rows = []
    for nm, s in (("S0 base", sel_all), ("H pre-registered", sel_H), ("GR greedy", sel_G), ("LS top 20%", sel_L)):
        ss = d.subset(s)
        sims = simulate(ss, RULE)
        res = pl.DataFrame([P.stats(P.run(ss, RULE, capital=13_000, max_pos=25, seed=sd, start="2021-12-01",
                                          end="2025-10-31", sims=sims)) for sd in range(20)])
        rows.append({"filter": nm, "CAGR %": res["CAGR %"].median(), "MaxDD %": res["MaxDD %"].median(),
                     "Sharpe": res["Sharpe"].median(), "invested %": res["avg invested %"].median(),
                     "positions": res["avg positions"].median()})
    bench = pl.read_parquet(MC / "bench.parquet").filter(pl.col("date").is_between(pl.date(2021, 12, 1), pl.date(2026, 10, 31)))
    b = bench.group_by("ticker").agg((pl.col("tr").last() / pl.col("tr").first()).alias("x"))
    yrs = (bench["date"].max() - bench["date"].min()).days / 365.25
    rep.append("\n## Holdout portfolios (formations Dec-2021..Oct-2025, marked to Nov-2026; $13k, 25 slots, 20 seeds)\n\n"
               + md(pl.DataFrame(rows)) + "\n\nBenchmarks same window (CAGR): "
               + ", ".join(f"{t} {100 * (x ** (1 / yrs) - 1):.1f}%" for t, x in zip(b["ticker"], b["x"])))
    rep.append(bias_section(d, per))
    Path("results/microcap_filters.md").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
