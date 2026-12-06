"""All tables for results/microcap_report.md.  python -m mdata.microcap.analysis"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from .events import K
from .panel import MC
from .sim import Data, Rule, load, net_returns, simulate, cost_per_side

BIO_SIC = {"2833", "2834", "2835", "2836", "8731"}
HORIZONS = {"30d": 21, "90d": 63, "180d": 126, "365d": 252, "730d": 504}
THRESH = [0.25, 0.5, 1, 2, 3, 5, 10]
OUT = Path("results/microcap")


def attach_details(d: Data, extra: bool = False) -> Data:
    det = pl.read_parquet(MC / "details.parquet")
    if extra and (MC / "details_extra.parquet").exists():
        det = pl.concat([det, pl.read_parquet(MC / "details_extra.parquet")]).unique(["ticker", "date"])
    det = det.select(
        "ticker", "date", "sic_code", pl.col("share_class_shares_outstanding").alias("shares"),
        pl.col("primary_exchange").alias("exch_pit"))
    m = d.meta.join(det, on=["ticker", "date"], how="left")
    # share index per issue: cumulative product of split multipliers
    pan = pl.read_parquet(MC / "panel.parquet", columns=["key", "date", "share_mult"]).sort("key", "date") \
        .with_columns(pl.col("share_mult").cum_prod().over("key").alias("sidx")).drop("share_mult")
    m = m.join(pan, on=["key", "date"], how="left").sort("key", "date").with_columns(
        pl.col("shares").is_not_null().alias("shares_direct"),
        # SIC: any observation of the same issue (sector is effectively static)
        pl.col("sic_code").fill_null(strategy="forward").fill_null(strategy="backward").over("key"),
        # shares: only carry FORWARD from earlier observations (<= 6 months), split adjusted
        (pl.col("shares") / pl.col("sidx")).alias("_sa"),
        pl.when(pl.col("shares").is_not_null()).then(pl.col("date")).alias("_sd"),
    ).with_columns(
        pl.col("_sa").fill_null(strategy="forward").over("key"),
        pl.col("_sd").fill_null(strategy="forward").over("key"),
    ).with_columns(
        pl.when(pl.col("shares").is_null() & ((pl.col("date") - pl.col("_sd")).dt.total_days() <= 183))
        .then(pl.col("_sa") * pl.col("sidx")).otherwise(pl.col("shares")).alias("shares")
    ).drop("_sa", "_sd", "sidx")
    m = m.with_columns(
        (pl.col("close") * pl.col("shares")).alias("mcap"),
        pl.col("sic_code").is_in(list(BIO_SIC)).fill_null(False).alias("bio"),
        pl.coalesce("exch_pit", "primary_exchange").alias("exch"),
        pl.col("date").dt.year().alias("year"),
    )
    assert m.height == d.meta.height
    # restore original event order (paths are aligned to it)
    d.meta = d.meta.with_row_index("_i").select("_i", "key", "date").join(
        m, on=["key", "date"], how="left").sort("_i").drop("_i")
    return d


def universes(m: pl.DataFrame) -> dict[str, pl.Expr]:
    base = (pl.col("vol30") >= 1.0) & (pl.col("adv20") >= 100_000) & (pl.col("brk_12m") == 0)
    nas = pl.col("exch").is_in(["XNAS", "XASE"])
    px = pl.col("close").is_between(0.20, 3.00)
    cap = pl.col("mcap").is_between(5e6, 150e6)
    spike = pl.col("max_spike_12m") >= 1.5
    norsplit = pl.col("rs_12m") == 0
    return {
        "A all <=$5, ADV>=100k (no vol filter)": pl.lit(True),
        "B microcap spec, all sectors": base & nas & px & cap & spike,
        "C microcap spec, biotech": base & nas & px & cap & spike & pl.col("bio"),
        "D = C + no reverse split 12m": base & nas & px & cap & spike & pl.col("bio") & norsplit,
        "E = C + shares out <= 20M (float proxy)": base & nas & px & cap & spike & pl.col("bio") & (pl.col("shares") <= 20e6),
        "F = C + shares out <= 5M": base & nas & px & cap & spike & pl.col("bio") & (pl.col("shares") <= 5e6),
        "G sub-$1 biotech, vol>=100% (original idea)": (pl.col("close") < 1) & pl.col("bio") & nas & (pl.col("vol30") >= 1.0) & (pl.col("adv20") >= 100_000),
    }


def mask(d: Data, expr: pl.Expr) -> np.ndarray:
    m = d.meta.with_columns(expr.fill_null(False).alias("_m"))["_m"].to_numpy()
    return m.astype(bool)


def gmax() -> int:
    return int(pl.read_parquet(MC / "calendar.parquet")["g"].max())


def spike_matrix(d: Data, conservative: bool) -> pl.DataFrame:
    """% of positions whose split-adjusted price reaches +X% of the ORIGINAL entry
    within each horizon. Only events with the full horizon observable (or that
    ended by delisting/break inside it) are counted: censored events are excluded."""
    G = gmax()
    eg = d.meta["entry_g"].to_numpy()
    et = d.meta["end_type"].to_numpy()
    rows = []
    for hn, H in HORIZONS.items():
        obs = (eg + int(H * 1.0) <= G) | (et == 1) | (et == 2)
        # crude: censored events (type 3) whose data ends inside H are dropped
        obs &= ~((et == 3) & (d.meta["end_k"].to_numpy() < H - 1))
        if conservative:
            hi = np.nanmax(np.fmax(d.o[:, :H], d.h[:, :H] / 1.02), axis=1)
        else:
            hi = np.nanmax(d.h[:, :H], axis=1)
        cl = d.c[:, :H]
        lastc = np.array([row[~np.isnan(row)][-1] if (~np.isnan(row)).any() else np.nan for row in cl])
        r = {"horizon": hn, "n": int(obs.sum())}
        for t in THRESH:
            r[f"+{int(t*100)}%"] = round(100 * float(np.mean(hi[obs] >= 1 + t)), 1)
        mn = np.nanmin(np.where(np.isnan(cl), np.inf, cl), axis=1)
        r["close<=-50% at some point"] = round(100 * float(np.mean(mn[obs] <= 0.5)), 1)
        r["end value <=-50%"] = round(100 * float(np.mean(lastc[obs] <= 0.5)), 1)
        r["end <=-75%"] = round(100 * float(np.mean(lastc[obs] <= 0.25)), 1)
        r["end <=-90%"] = round(100 * float(np.mean(lastc[obs] <= 0.10)), 1)
        r["delisted"] = round(100 * float(np.mean((et[obs] == 1) & (d.meta["end_k"].to_numpy()[obs] < H))), 1)
        rows.append(r)
    return pl.DataFrame(rows)


def rule_stats(d: Data, r: Rule, cost_scale: float = 1.0, weights: np.ndarray | None = None) -> dict:
    gross, k, reason = simulate(d, r)
    net = net_returns(d, gross, cost_scale)
    w = np.ones(len(net)) if weights is None else weights
    days = np.maximum(k + 1, 1)
    srt = np.sort(net)[::-1]
    tot = net.sum()
    n = len(net)
    top = lambda q: srt[: max(1, int(n * q))].sum()
    return {
        "rule": r.label(), "n": n,
        "mean net %": round(100 * np.average(net, weights=w), 1),
        "median net %": round(100 * float(np.median(net)), 1),
        "win %": round(100 * float(np.mean(net > 0)), 1),
        "target hit %": round(100 * float(np.mean(reason == 1)), 1),
        "avg sessions held": round(float(days.mean()), 0),
        # capital-time efficiency: sum of P&L per dollar-year deployed
        "net per $-year %": round(100 * float(net.sum() / (days.sum() / 252)), 1),
        "mean ex top1% %": round(100 * (tot - top(0.01)) / n, 1),
        "mean ex top5% %": round(100 * (tot - top(0.05)) / n, 1),
        "loss>50% %": round(100 * float(np.mean(net <= -0.5)), 1),
        "loss>90% %": round(100 * float(np.mean(net <= -0.9)), 1),
    }


def md(df: pl.DataFrame) -> str:
    cols = df.columns
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.iter_rows():
        out.append("| " + " | ".join("" if v is None else (f"{v:,.4g}" if isinstance(v, float) else str(v)) for v in row) + " |")
    return "\n".join(out)


def nw_t(x: np.ndarray, lags: int) -> float:
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 5:
        return np.nan
    e = x - x.mean()
    s = (e @ e) / n
    for L in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - L / (lags + 1)) * (e[L:] @ e[:-L]) / n
    return float(x.mean() / np.sqrt(s / n))


def cohort_t(d: Data, net: np.ndarray, hold: int) -> tuple[float, float, int]:
    c = pl.DataFrame({"date": d.meta["date"], "net": net}).group_by("date").agg(
        pl.col("net").mean()).sort("date")["net"].to_numpy()
    return float(c.mean()), nw_t(c, max(1, int(np.ceil(min(hold, 756) / 21)))), len(c)


def grid(d: Data, cost_scale=1.0) -> pl.DataFrame:
    rows = []
    for tgt in [0.25, 0.5, 1, 2, 3, 5, 10, None]:
        for stop in [None, 0.3, 0.5, 0.75]:
            for hold in [21, 63, 126, 252, 504, K]:
                r = Rule(target=tgt, stop=stop, hold=hold)
                g, k, _ = simulate(d, r)
                net = net_returns(d, g, cost_scale)
                cm, t, nc = cohort_t(d, net, hold)
                days = np.maximum(k + 1, 1)
                rows.append({"target": "none" if tgt is None else f"+{int(tgt*100)}%",
                             "stop": "none" if stop is None else f"-{int(stop*100)}%",
                             "hold": "3y cap" if hold == K else str(hold),
                             "mean net %": round(100 * net.mean(), 1),
                             "cohort t": round(t, 2),
                             "median %": round(100 * float(np.median(net)), 1),
                             "win %": round(100 * float((net > 0).mean()), 1),
                             "net per $-yr %": round(100 * float(net.sum() / (days.sum() / 252)), 1)})
    return pl.DataFrame(rows)


def exit_methods(d: Data) -> list[Rule]:
    return [
        Rule(hold=252), Rule(hold=K),
        Rule(target=0.5), Rule(target=1.0), Rule(target=2.0), Rule(target=3.0), Rule(target=5.0), Rule(target=10.0),
        Rule(target=1.0, hold=126), Rule(target=1.0, hold=252),
        Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)]),
        Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)], hold=252),
        Rule(tiers=[(0.5, .5), (1, .25), (3, .25)], hold=252),
        Rule(trail=0.3, trail_arm=0.5), Rule(trail=0.5, trail_arm=1.0),
        Rule(trail=0.3, trail_arm=0.5, stop=0.5, hold=252),
        Rule(target=1.0, stop=0.5, hold=252),
        Rule(target=0.5, stop=0.3, hold=63),
    ]


FEATS = {
    "price": ("close", [0.2, 0.5, 1, 2, 3, 5]),
    "mkt cap $M": ("mcap_m", [10, 25, 50, 100, 150, 300]),
    "shares out M": ("shares_m", [5, 10, 20, 50, 100]),
    "30d vol": ("vol30", [0.6, 0.8, 1.0, 1.5, 2.0]),
    "spread (AR)": ("spread_ar", [0.01, 0.02, 0.04]),
    "6m return": ("ret_6m", [-0.75, -0.5, -0.25, 0, 0.5]),
    "max 1d spike 12m": ("max_spike_12m", [1.2, 1.5, 2.0, 3.0]),
    "rev. splits 12m": ("rs_12m", [0.5]),
    "ADV $k": ("adv_k", [250, 1000, 5000]),
}


def feature_table(d: Data, net_bh: np.ndarray, net_t: np.ndarray, hit: np.ndarray,
                  crash: np.ndarray) -> str:
    m = d.meta.with_columns((pl.col("mcap") / 1e6).alias("mcap_m"),
                            (pl.col("shares") / 1e6).alias("shares_m"),
                            (pl.col("adv20") / 1e3).alias("adv_k"),
                            pl.Series("bh", net_bh), pl.Series("tg", net_t),
                            pl.Series("hit", hit), pl.Series("crash", crash))
    out = []
    for name, (col, br) in FEATS.items():
        t = m.filter(pl.col(col).is_not_null()).with_columns(
            pl.col(col).cut(br).alias("bucket")).group_by("bucket").agg(
            pl.len().alias("n"),
            (100 * pl.col("hit").mean()).round(1).alias("P(+100% in 1y) %"),
            (100 * pl.col("crash").mean()).round(1).alias("P(<=-75% at 1y) %"),
            (100 * pl.col("bh").mean()).round(1).alias("buy&hold 1y net %"),
            (100 * pl.col("bh").median()).round(1).alias("B&H median %"),
            (100 * pl.col("tg").mean()).round(1).alias("+100% tgt/1y net %"),
        ).sort("bucket").with_columns(pl.col("bucket").cast(pl.Utf8))
        out.append(f"\n**{name}**\n\n" + md(t))
    t = m.group_by("bio").agg(pl.len().alias("n"), (100 * pl.col("hit").mean()).round(1).alias("P(+100%)"),
                              (100 * pl.col("crash").mean()).round(1).alias("P(<=-75%)"),
                              (100 * pl.col("bh").mean()).round(1).alias("B&H net %"),
                              (100 * pl.col("tg").mean()).round(1).alias("tgt net %")).sort("bio")
    out.append("\n**biotech (SIC 2833-2836, 8731)**\n\n" + md(t))
    return "\n".join(out)


def regression(d: Data, y: np.ndarray, label: str) -> str:
    """Pooled cross-sectional OLS with month fixed effects (demeaned by cohort),
    t-stats clustered by issue, to separate price from size/vol/float."""
    m = d.meta.with_columns(pl.Series("y", y)).filter(
        pl.col("mcap").is_not_null() & pl.col("ret_6m").is_not_null() & pl.col("spread_ar").is_not_null())
    X = m.select(
        pl.col("close").log().alias("log price"), (pl.col("mcap")).log().alias("log mcap"),
        pl.col("vol30").log().alias("log vol30"), pl.col("adv20").log().alias("log ADV"),
        pl.col("spread_ar").alias("spread"), pl.col("ret_6m").clip(-1, 3).alias("6m ret"),
        (pl.col("rs_12m") > 0).cast(pl.Float64).alias("rev split 12m"),
        pl.col("max_spike_12m").clip(1, 5).alias("max spike 12m"),
        pl.col("bio").cast(pl.Float64).alias("biotech"))
    names = X.columns
    Xd = X.with_columns(m["date"]).with_columns([(pl.col(c) - pl.col(c).mean().over("date")) for c in names])
    yd = m.select((pl.col("y") - pl.col("y").mean().over("date")).alias("y"))["y"].to_numpy()
    Xm = Xd.select(names).to_numpy()
    Xm = (Xm - Xm.mean(0)) / Xm.std(0)
    beta, *_ = np.linalg.lstsq(Xm, yd, rcond=None)
    resid = yd - Xm @ beta
    cl = m["key"].to_numpy()
    _, inv = np.unique(cl, return_inverse=True)
    sc = np.zeros((inv.max() + 1, Xm.shape[1]))
    np.add.at(sc, inv, Xm * resid[:, None])
    XtX_inv = np.linalg.inv(Xm.T @ Xm)
    V = XtX_inv @ (sc.T @ sc) @ XtX_inv
    se = np.sqrt(np.diag(V))
    t = pl.DataFrame({"feature (standardized)": names,
                      "coef (pp per 1 sd)": np.round(100 * beta, 2),
                      "t (issue-clustered)": np.round(beta / se, 2)})
    return f"\n**{label}** (n={len(yd):,}, month fixed effects)\n\n" + md(t)


def main() -> None:
    from . import portfolio as P
    OUT.mkdir(parents=True, exist_ok=True)
    d = attach_details(load())
    U = universes(d.meta)
    rep: list[str] = []
    log = {}

    # ---------- universe sizes
    rows = []
    for name, e in U.items():
        m = mask(d, e)
        mm = d.meta.filter(pl.Series(m))
        per = mm.group_by("date").len()
        rows.append({"universe": name, "position-months": int(m.sum()),
                     "issues": mm["key"].n_unique(),
                     "avg names / month": round(float(per["len"].mean()), 1) if per.height else 0,
                     "min": int(per["len"].min()) if per.height else 0,
                     "max": int(per["len"].max()) if per.height else 0})
    rep.append("## Universe sizes (month-end formations 2012-03 .. 2026-11)\n\n" + md(pl.DataFrame(rows)))
    per_year = d.meta.filter(pl.Series(mask(d, U["C microcap spec, biotech"]))).group_by("year").agg(
        pl.len().alias("position-months"), pl.col("key").n_unique().alias("issues")).sort("year")
    rep.append("\nCore universe C by year:\n\n" + md(per_year))

    # ---------- spike matrices
    for name in ["C microcap spec, biotech", "B microcap spec, all sectors",
                 "G sub-$1 biotech, vol>=100% (original idea)", "E = C + shares out <= 20M (float proxy)"]:
        s = d.subset(mask(d, U[name]))
        if len(s.meta) < 50:
            continue
        for cons in (False, True):
            sm = spike_matrix(s, cons)
            sm.write_csv(OUT / f"spike_{name[0]}_{'cons' if cons else 'touch'}.csv")
            rep.append(f"\n## Spike probability matrix: {name} "
                       f"({'conservative fill: open, or high/1.02' if cons else 'any touch of split-adjusted high'})\n\n" + md(sm))

    # ---------- exit methods across universes
    for name in ["C microcap spec, biotech", "B microcap spec, all sectors", "D = C + no reverse split 12m",
                 "E = C + shares out <= 20M (float proxy)", "F = C + shares out <= 5M",
                 "G sub-$1 biotech, vol>=100% (original idea)", "A all <=$5, ADV>=100k (no vol filter)"]:
        s = d.subset(mask(d, U[name]))
        if len(s.meta) < 50:
            continue
        rows = []
        for r in exit_methods(s):
            st = rule_stats(s, r)
            g, k, _ = simulate(s, r)
            cm, t, nc = cohort_t(s, net_returns(s, g), r.hold)
            st["cohort t"] = round(t, 2)
            rows.append(st)
        rep.append(f"\n## Exit methods, {name} (per-position, net of base costs, delisting haircut 30%)\n\n"
                   + md(pl.DataFrame(rows)))

    # ---------- grid on core
    core = d.subset(mask(d, U["C microcap spec, biotech"]))
    allm = d.subset(mask(d, U["B microcap spec, all sectors"]))
    for nm, s in (("C", core), ("B", allm)):
        gdf = grid(s)
        gdf.write_csv(OUT / f"grid_{nm}.csv")
        best = gdf.sort("net per $-yr %", descending=True)
        rep.append(f"\n## Parameter grid ({len(gdf)} rules) on universe {nm}: 10 best and 5 worst by net per $-year\n\n"
                   + md(pl.concat([best.head(10), best.tail(5)]))
                   + f"\n\nRules with positive mean net: {int((gdf['mean net %'] > 0).sum())} / {gdf.height}; "
                   f"with cohort t > 2: {int((gdf['cohort t'] > 2).sum())}.")

    # ---------- entry price / float grid (max entry price x max shares)
    rows = []
    for mp in [0.5, 1, 2, 3, 5]:
        for mf in [5e6, 10e6, 20e6, 50e6, None]:
            e = (pl.col("vol30") >= 1.0) & (pl.col("adv20") >= 100_000) & (pl.col("brk_12m") == 0) \
                & pl.col("exch").is_in(["XNAS", "XASE"]) & (pl.col("close") <= mp) & (pl.col("close") >= 0.1)
            if mf is not None:
                e = e & (pl.col("shares") <= mf)
            for sect in ("biotech", "all"):
                ee = e & pl.col("bio") if sect == "biotech" else e
                s = d.subset(mask(d, ee))
                if len(s.meta) < 100:
                    continue
                for r in (Rule(target=1.0, hold=252), Rule(hold=252)):
                    g, k, _ = simulate(s, r)
                    net = net_returns(s, g)
                    cm, t, nc = cohort_t(s, net, r.hold)
                    rows.append({"max price": mp, "max shares out": "any" if mf is None else f"{int(mf/1e6)}M",
                                 "sector": sect, "rule": r.label(), "n": len(net),
                                 "mean net %": round(100 * net.mean(), 1), "cohort t": round(t, 2),
                                 "median %": round(100 * float(np.median(net)), 1)})
    pf = pl.DataFrame(rows)
    pf.write_csv(OUT / "price_float_grid.csv")
    rep.append("\n## Max entry price x max shares outstanding (float proxy), vol>=100%, ADV>=$100k\n\n" + md(pf))

    # ---------- sensitivities on core
    rows = []
    for r in (Rule(target=1.0), Rule(target=3.0), Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)]), Rule(hold=252)):
        for cs in (0.0, 0.5, 1.0, 2.0):
            for hc in (0.0, 0.3, 1.0):
                for buf in (0.0, 0.02, 0.05):
                    if (cs != 1.0) + (hc != 0.3) + (buf != 0.02) > 1:
                        continue
                    rr = Rule(**{**r.__dict__, "delist_haircut": hc, "buf": buf})
                    g, k, _ = simulate(core, rr)
                    net = net_returns(core, g, cs)
                    rows.append({"rule": r.label(), "cost x": cs, "delist haircut": hc, "fill buffer": buf,
                                 "mean net %": round(100 * net.mean(), 1)})
    rep.append("\n## Sensitivity (core universe C): costs, delisting haircut, fill buffer (one at a time)\n\n"
               + md(pl.DataFrame(rows)))

    # ---------- equal shares vs equal dollars
    rows = []
    for nm, s in (("C", core), ("B", allm)):
        w = s.meta["entry_open"].to_numpy()
        for r in (Rule(target=1.0), Rule(hold=252), Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)])):
            g, k, _ = simulate(s, r)
            net = net_returns(s, g)
            rows.append({"universe": nm, "rule": r.label(), "equal-dollar mean %": round(100 * net.mean(), 1),
                         "equal-share (100 sh) mean %": round(100 * np.average(net, weights=w), 1)})
    rep.append("\n## Equal-dollar vs equal-share weighting (per-position averages)\n\n" + md(pl.DataFrame(rows)))

    # ---------- walk-forward: pick rule on 2012-2018, test 2019-2026 ; yearly expanding re-selection
    for nm, s in (("C", core), ("B", allm)):
        yrs = s.meta["year"].to_numpy()
        rules = [Rule(target=t, stop=st, hold=h) for t in [0.5, 1, 2, 3, 5, None]
                 for st in [None, 0.5] for h in [63, 252, K]]
        sims = [(r, net_returns(s, simulate(s, r)[0])) for r in rules]
        rows = []
        for test_year in range(2017, 2026):
            # avoid overlap: training cohorts must have finished their max hold
            best = max(sims, key=lambda x: x[1][(yrs <= test_year - 4) if x[0].hold == K else
                                               (yrs <= test_year - 2)].mean())
            oos = best[1][yrs == test_year]
            bh = net_returns(s, simulate(s, Rule(hold=252))[0])[yrs == test_year]
            rows.append({"test cohort year": test_year, "rule chosen in-sample": best[0].label(),
                         "OOS mean net %": round(100 * oos.mean(), 1), "OOS n": len(oos),
                         "buy&hold 1y same cohort %": round(100 * bh.mean(), 1)})
        wf = pl.DataFrame(rows)
        rep.append(f"\n## Walk-forward on universe {nm} (rule re-chosen each year using only fully-resolved earlier cohorts)\n\n"
                   + md(wf) + f"\n\nAverage OOS mean net: {wf['OOS mean net %'].mean():.1f}%")

    # ---------- by year (regime)
    rows = []
    for r in (Rule(target=1.0), Rule(hold=252), Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)])):
        g, k, _ = simulate(core, r)
        net = net_returns(core, g)
        t = pl.DataFrame({"year": core.meta["year"], "net": net}).group_by("year").agg(
            (100 * pl.col("net").mean()).round(1).alias(r.label())).sort("year")
        rows.append(t)
    yt = rows[0]
    for t in rows[1:]:
        yt = yt.join(t, on="year")
    xbi = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "XBI").with_columns(
        pl.col("date").dt.year().alias("year")).group_by("year").agg(
        (100 * (pl.col("tr").last() / pl.col("tr").first() - 1)).round(1).alias("XBI calendar-year TR %"))
    yt = yt.join(xbi, on="year", how="left")
    rep.append("\n## By formation year, core universe C (mean net per position) vs XBI\n\n" + md(yt))

    # ---------- predictors (broad high-vol set so buckets are populated)
    broad = d.subset(mask(d, (pl.col("vol30") >= 0.6) & (pl.col("brk_12m") == 0)
                          & pl.col("exch").is_in(["XNAS", "XASE"])))
    G = gmax()
    full = (broad.meta["entry_g"].to_numpy() + 252 <= G)
    broad = broad.subset(full)
    g_bh, _, _ = simulate(broad, Rule(hold=252))
    g_t, _, _ = simulate(broad, Rule(target=1.0, hold=252))
    hi = np.nanmax(broad.h[:, :252], axis=1)
    hit = hi >= 2.0
    crash = g_bh <= 0.25
    nb, nt = net_returns(broad, g_bh), net_returns(broad, g_t)
    rep.append("\n## What predicts spikes vs. what predicts returns (Nasdaq/NYSE American, vol>=60%, cohorts with a full year of data)\n"
               + feature_table(broad, nb, nt, hit, crash))
    rep.append(regression(broad, hit.astype(float), "P(touch +100% within 1y), linear probability"))
    rep.append(regression(broad, nb, "1y buy-and-hold net return"))
    rep.append(regression(broad, nt, "1y net return with +100% target"))

    # ---------- portfolio Monte Carlo
    bench = pl.read_parquet(MC / "bench.parquet")
    rows, curves = [], {}
    for nm, s in (("C biotech", core), ("B all sectors", allm)):
        for r in (Rule(target=1.0), Rule(target=3.0), Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)]),
                  Rule(hold=252), Rule(target=1.0, hold=252), Rule(target=1.0, stop=0.5, hold=252)):
            sims = simulate(s, r)
            for wt in ("dollar", "share"):
                if wt == "share" and r.target != 1.0:
                    continue
                res = []
                for seed in range(40):
                    eq = P.run(s, r, weighting=wt, seed=seed, sims=sims)
                    res.append(P.stats(eq))
                    if seed == 0:
                        curves[f"{nm} | {r.label()} | {wt}"] = eq
                df = pl.DataFrame(res)
                rows.append({"universe": nm, "rule": r.label(), "weighting": wt,
                             "CAGR med %": df["CAGR %"].median(), "CAGR 10-90 %": f"{df['CAGR %'].quantile(.1):.1f} / {df['CAGR %'].quantile(.9):.1f}",
                             "MaxDD med %": df["MaxDD %"].median(), "Sharpe med": df["Sharpe"].median(),
                             "Sortino med": df["Sortino"].median(), "Calmar med": df["Calmar"].median(),
                             "final x med": df["final x"].median(),
                             "invested %": df["avg invested %"].median(), "positions": df["avg positions"].median()})
    pt = pl.DataFrame(rows)
    pt.write_csv(OUT / "portfolio_mc.csv")
    e0 = next(iter(curves.values()))
    d0, d1 = e0["date"][0], e0["date"][-1]
    brows = []
    for t in ["SPY", "IWM", "IWC", "XBI", "IBB", "BIL"]:
        b = bench.filter((pl.col("ticker") == t) & pl.col("date").is_between(d0, d1))
        mo = b.group_by_dynamic("date", every="1mo").agg(pl.col("tr").last())
        eq = pl.DataFrame({"date": mo["date"], "equity": mo["tr"], "n_open": [0] * mo.height,
                           "invested_frac": [1.0] * mo.height})
        st = P.stats(eq)
        brows.append({"benchmark": t, **{k: st[k] for k in ["CAGR %", "final x", "MaxDD %", "Sharpe", "Sortino", "Calmar"]}})
    rep.append(f"\n## Portfolio simulation: $13,000, max 100 positions, monthly random fills, 40 seeds, {d0}..{d1}\n\n"
               + md(pt) + "\n\nBenchmarks, same period (total return, month-end marks):\n\n" + md(pl.DataFrame(brows)))
    # rolling 3-year windows: probability of losses
    rows = []
    for nm, s in (("C biotech", core), ("B all sectors", allm)):
        for r in (Rule(target=1.0), Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)]), Rule(hold=252)):
            sims = simulate(s, r)
            outs = []
            for y0 in range(2013, 2024):
                for seed in range(10):
                    eq = P.run(s, r, seed=seed, start=f"{y0}-01-01", end=f"{y0+3}-01-31", sims=sims)
                    v = eq["equity"].to_numpy()
                    outs.append(v[-1] / v[0] - 1)
            o = np.array(outs)
            rows.append({"universe": nm, "rule": r.label(), "windows x seeds": len(o),
                         "median 3y return %": round(100 * float(np.median(o)), 1),
                         "P(>0) %": round(100 * float((o > 0).mean()), 0),
                         "P(loss>25%) %": round(100 * float((o < -0.25).mean()), 0),
                         "P(loss>50%) %": round(100 * float((o < -0.5).mean()), 0),
                         "P(loss>75%) %": round(100 * float((o < -0.75).mean()), 0)})
    rep.append("\n## Rolling 3-year portfolios (start each January 2013..2023, 10 seeds each)\n\n" + md(pl.DataFrame(rows)))
    pl.concat([eq.with_columns(pl.lit(k).alias("strategy")) for k, eq in curves.items()]
              ).write_csv(OUT / "curves_seed0.csv")

    # ---------- winner concentration / capital trapping on core
    r = Rule(target=1.0)
    g, k, reason = simulate(core, r)
    net = net_returns(core, g)
    pnl = np.sort(net)[::-1]
    rows = []
    for q in (0.01, 0.05, 0.10):
        n = max(1, int(len(pnl) * q))
        rows.append({"rule": r.label(), "top winners removed": f"{int(q*100)}%",
                     "share of gross gains from them %": round(100 * pnl[:n].sum() / pnl[pnl > 0].sum(), 1),
                     "mean net without them %": round(100 * pnl[n:].mean(), 1)})
    rb = Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)])
    gb, kb, _ = simulate(core, rb)
    nb2 = np.sort(net_returns(core, gb))[::-1]
    for q in (0.01, 0.05, 0.10):
        n = max(1, int(len(nb2) * q))
        rows.append({"rule": rb.label(), "top winners removed": f"{int(q*100)}%",
                     "share of gross gains from them %": round(100 * nb2[:n].sum() / nb2[nb2 > 0].sum(), 1),
                     "mean net without them %": round(100 * nb2[n:].mean(), 1)})
    rep.append("\n## Dependence on the largest winners (core universe C)\n\n" + md(pl.DataFrame(rows)))
    # capital trapping: of positions still open after 1y under +100% target, value distribution
    still = (k >= 252) | (reason == 0)
    days = np.maximum(k + 1, 1)
    trapped = days[(net < 0)].sum() / days.sum()
    rep.append(f"\nUnder '{r.label()}': {100*float((reason==1).mean()):.1f}% of positions hit the target "
               f"(median {int(np.median(k[reason==1])+1)} sessions); losing positions account for "
               f"{100*trapped:.0f}% of all dollar-days deployed; {100*float((reason==4).mean()):.1f}% end in delisting.")
    Path("results/microcap_tables.md").write_text("# Microcap volatility-harvesting: generated tables\n\n"
                                                  "Generated by `python -m mdata.microcap.analysis`. See microcap_report.md for interpretation.\n\n"
                                                  + "\n".join(rep) + "\n")
    print("done")


if __name__ == "__main__":
    main()
