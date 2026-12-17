"""Stocks that hold up while SPY falls (results/rs_divergence_plan.md).

python -m mdata.studies.rs_divergence             explore + validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.rs_divergence --test
"""
from __future__ import annotations

import argparse
import math
from datetime import date

import polars as pl

from .. import config as C
from . import common

P = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
     "test": (date(2024, 1, 1), date(2026, 12, 11))}
HS = (5, 21, 63)
COST = 0.002


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def per(col):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def build() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "day_idx", "close", "volume", "ret_tr", "adv20", "type"]) \
        .filter((pl.col("type") == "CS") | (pl.col("ticker") == "SPY")).with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    spy = d.filter(pl.col("ticker") == "SPY").select("date", pl.col("ret_tr").alias("rs"),
                                                     pl.col("ret_tr").fill_null(0).log1p().cum_sum().alias("Ls"))
    d = d.join(spy, on="date", how="left")
    g, x, y, W = "ticker", pl.col("ret_tr"), pl.col("rs"), 60
    d = d.with_columns(
        cov=(x * y).rolling_mean(W, min_samples=W).over(g) - x.rolling_mean(W, min_samples=W).over(g) * y.rolling_mean(W, min_samples=W).over(g),
        var=y.rolling_var(W, min_samples=W, ddof=0).over(g),
        adv60=(pl.col("close") * pl.col("volume")).rolling_mean(W, min_samples=40).over(g),
        L=x.fill_null(0).log1p().cum_sum().over(g))
    d = d.with_columns(beta=(pl.col("cov") / pl.col("var")).clip(-1, 4),
                       r10=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(10).over(g) == 10).then((pl.col("L") - pl.col("L").shift(10).over(g)).exp() - 1),
                       spy10=(pl.col("Ls") - pl.col("Ls").shift(10).over(g)).exp() - 1)
    for h in HS:
        ok = pl.col("day_idx").shift(-h).over(g) - pl.col("day_idx") == h
        d = d.with_columns(pl.when(ok).then((pl.col("L").shift(-h).over(g) - pl.col("L")).exp() - 1).alias(f"f{h}"),
                           ((pl.col("Ls").shift(-h).over(g) - pl.col("Ls")).exp() - 1).alias(f"s{h}"))
        d = d.with_columns((pl.col(f"f{h}") - pl.col("beta") * pl.col(f"s{h}")).alias(f"h{h}"))
    spyrows = d.filter(pl.col("ticker") == "SPY").select("date", "spy10")
    u = d.filter(pl.col("ticker") != "SPY", pl.col("close") >= 10, pl.col("adv20") >= 2e7, pl.col("beta").is_not_null(), pl.col("r10").is_not_null()) \
        .drop("spy10").join(spyrows, on="date")
    # weekly formation on pullback days
    wk = u.select("date").unique().with_columns(w=pl.col("date").dt.truncate("1w")).group_by("w").agg(pl.col("date").max())["date"]
    u = u.filter(pl.col("date").is_in(wk.implode()), pl.col("spy10") <= -0.03)
    u = u.with_columns(arank=pl.col("adv60").rank("ordinal", descending=True).over("date"),
                       bq=((pl.col("beta").rank("ordinal").over("date") - 1) * 5 // pl.len().over("date")).cast(pl.Int8),
                       per=per(pl.col("date")))
    for h in HS:
        u = u.with_columns((pl.col(f"h{h}") - pl.col(f"h{h}").mean().over("date", "bq")).alias(f"bm{h}"),
                           (pl.col(f"f{h}") - pl.col(f"f{h}").mean().over("date")).alias(f"xu{h}"))
    # episodes: pullback weeks separated by > 14 days start a new episode
    dates = u.select("date").unique().sort("date").with_columns(
        ep=(pl.col("date").diff().dt.total_days().fill_null(999) > 14).cum_sum())
    return u.join(dates, on="date")


def summarize(u: pl.DataFrame, periods) -> pl.DataFrame:
    groups = {"HELD (>=0%)": pl.col("r10") >= 0, "ROSE (>=+3%)": pl.col("r10") >= 0.03,
              "FELL (worse than SPY)": pl.col("r10") <= pl.col("spy10"), "ALL": pl.lit(True)}
    rows = []
    for scope, uu in (("liquid universe", u), ("top-300 large caps", u.filter(pl.col("arank") <= 300))):
        for gname, cond in groups.items():
            x = uu.filter(cond, pl.col("per").is_in(periods))
            for h in HS:
                e = x.filter(pl.col(f"f{h}").is_not_null()).group_by("per", "ep").agg(
                    pl.col(f"f{h}").mean().alias("raw"), pl.col(f"xu{h}").mean().alias("vs_univ"), pl.col(f"bm{h}").mean().alias("beta_matched"),
                    pl.col("beta").mean().alias("beta"), pl.len().alias("n"), pl.col("date").n_unique().alias("weeks"))
                for p, g in e.group_by("per"):
                    net = g["beta_matched"] - (COST if gname != "ALL" else 0)
                    rows.append({"scope": scope, "group": gname, "period": p[0], "horizon_d": h, "episodes": g.height,
                                 "weeks": int(g["weeks"].sum()), "avg_stocks": round((g["n"] / g["weeks"]).mean(), 0),
                                 "beta": round(g["beta"].mean(), 2), "raw_%": round(g["raw"].mean() * 100, 2),
                                 "vs_universe_%": round(g["vs_univ"].mean() * 100, 2), "beta_matched_net_%": round(net.mean() * 100, 2),
                                 "t_episodes": tstat(net), "episodes_positive": round((net > 0).mean(), 2)})
    return pl.DataFrame(rows).sort("scope", "group", "period", "horizon_d")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        common.confirm_holdout()
    u = build()
    s = summarize(u, ["test"] if a.test else ["explore", "validate"])
    pl.Config.set_tbl_rows(120)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    print(s)
    (common.RESULTS_DIR / f"rs_divergence_{'test' if a.test else 'results'}.md").write_text(
        "# Stocks holding up while SPY falls\n\n" + common.to_markdown(s))


if __name__ == "__main__":
    main()
