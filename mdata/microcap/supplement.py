"""Follow-up tables appended to results/microcap_tables.md."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

from . import portfolio as P
from .analysis import attach_details, cohort_t, mask, md, universes
from .events import K
from .sim import Rule, load, net_returns, simulate

RULES = [Rule(target=1.0), Rule(target=1.0, hold=252), Rule(target=3.0),
         Rule(tiers=[(1, .5), (2, .25), (4, .15), (10, .1)]), Rule(hold=252)]


def main() -> None:
    d = attach_details(load())
    U = universes(d.meta)
    rep = ["\n## Supplement\n"]
    # how many names actually qualify per month (2025-26)
    rec = d.meta.filter(pl.col("date") >= pl.date(2025, 1, 1))
    rows = []
    for nm, e in {
        "sub-$1 biotech, Nasdaq/NYSE Am, ADV>=$100k (any vol)": (pl.col("close") < 1) & pl.col("bio") & pl.col("exch").is_in(["XNAS", "XASE"]),
        "  + vol>=100%": (pl.col("close") < 1) & pl.col("bio") & pl.col("exch").is_in(["XNAS", "XASE"]) & (pl.col("vol30") >= 1),
        "core spec C": U["C microcap spec, biotech"],
        "all-sector spec B": U["B microcap spec, all sectors"],
    }.items():
        c = rec.filter(e.fill_null(False)).group_by("date").len()
        rows.append({"filter (2025-01..2026-11)": nm, "avg qualifying / month": round(float(c["len"].mean()), 1),
                     "min": int(c["len"].min()), "max": int(c["len"].max())})
    rep.append("**How many names qualify each month (recent)**\n\n" + md(pl.DataFrame(rows)))

    # refined universe derived from the predictor tables (IN-SAMPLE: hypothesis only)
    R = (pl.col("bio") & pl.col("exch").is_in(["XNAS", "XASE"]) & pl.col("close").is_between(0.5, 5)
         & pl.col("mcap").is_between(25e6, 300e6) & (pl.col("rs_12m") == 0) & (pl.col("max_spike_12m") < 1.5)
         & pl.col("vol30").is_between(0.6, 1.5) & (pl.col("spread_ar") < 0.04) & (pl.col("adv20") >= 100_000)
         & (pl.col("brk_12m") == 0))
    s = d.subset(mask(d, R))
    rows = []
    for r in RULES:
        g, k, _ = simulate(s, r)
        net = net_returns(s, g)
        yrs = s.meta["year"].to_numpy()
        cm, t, nc = cohort_t(s, net, r.hold)
        rows.append({"rule": r.label(), "n": len(net), "mean net %": round(100 * net.mean(), 1), "cohort t": round(t, 2),
                     "2012-19 %": round(100 * net[yrs <= 2019].mean(), 1), "2020-21 %": round(100 * net[(yrs >= 2020) & (yrs <= 2021)].mean(), 1),
                     "2022-26 %": round(100 * net[yrs >= 2022].mean(), 1), "median %": round(100 * float(np.median(net)), 1)})
    rep.append("\n**'Refined' universe R (IN-SAMPLE; chosen after seeing the predictor tables):** biotech, $0.5-5, mcap $25-300M, "
               "no reverse split or >=50% one-day spike in 12m, vol 60-150%, AR spread < 4%\n\n" + md(pl.DataFrame(rows)))

    # portfolios 2017+ only, sized to the universe so capital is deployed
    rows = []
    for nm, e, mp in (("C biotech", U["C microcap spec, biotech"], 25), ("B all sectors", U["B microcap spec, all sectors"], 100),
                      ("G sub-$1 biotech", U["G sub-$1 biotech, vol>=100% (original idea)"], 25),
                      ("R refined (in-sample)", R, 25)):
        ss = d.subset(mask(d, e))
        for r in RULES:
            sims = simulate(ss, r)
            res = [P.stats(P.run(ss, r, seed=sd, start="2016-12-01", max_pos=mp, sims=sims)) for sd in range(30)]
            df = pl.DataFrame(res)
            rows.append({"universe": nm, "max pos": mp, "rule": r.label(), "CAGR med %": df["CAGR %"].median(),
                         "CAGR 10/90 %": f"{df['CAGR %'].quantile(.1):.1f} / {df['CAGR %'].quantile(.9):.1f}",
                         "MaxDD med %": df["MaxDD %"].median(), "Sharpe": df["Sharpe"].median(),
                         "final x": df["final x"].median(), "invested %": df["avg invested %"].median(),
                         "positions": df["avg positions"].median()})
    bench = pl.read_parquet(Path("data/microcap/bench.parquet"))
    b = bench.filter(pl.col("date") >= pl.date(2016, 12, 1)).group_by("ticker").agg(
        pl.col("tr").last() / pl.col("tr").first()).with_columns(
        (100 * (pl.col("tr") ** (1 / 10.0) - 1)).round(1).alias("CAGR %"))
    rep.append("\n**Portfolios Dec-2016..Nov-2026, $13k, positions sized equity/max_pos, 30 seeds**\n\n" + md(pl.DataFrame(rows))
               + "\n\nBenchmark CAGR same window: " + ", ".join(f"{t} {c}%" for t, c in zip(b["ticker"], b["CAGR %"])))
    with open("results/microcap_tables.md", "a") as f:
        f.write("\n".join(rep) + "\n")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
