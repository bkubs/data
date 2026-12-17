"""Consistent relative strength in large caps (results/rs_consistent_plan.md).

python -m mdata.studies.rs_consistent              explore + validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.rs_consistent --test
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
H = 21
COST_RT = 0.002


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def per(col):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def build() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "day_idx", "close", "volume", "ret_tr", "type"]) \
        .filter((pl.col("type") == "CS") | (pl.col("ticker") == "SPY")).with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    spy = d.filter(pl.col("ticker") == "SPY").select("date", pl.col("ret_tr").alias("rs"), pl.col("ret_tr").log1p().cum_sum().alias("Ls"))
    d = d.join(spy, on="date", how="left")
    g = "ticker"
    x, y = pl.col("ret_tr"), pl.col("rs")
    W = 60
    d = d.with_columns(
        cov=(x * y).rolling_mean(W, min_samples=W).over(g) - x.rolling_mean(W, min_samples=W).over(g) * y.rolling_mean(W, min_samples=W).over(g),
        var=y.rolling_var(W, min_samples=W, ddof=0).over(g),
        adv60=(pl.col("close") * pl.col("volume")).rolling_mean(W, min_samples=40).over(g),
        L=pl.col("ret_tr").fill_null(0).log1p().cum_sum().over(g),
        win=(x > y).cast(pl.Float64))
    d = d.with_columns(beta=(pl.col("cov") / pl.col("var")).clip(-1, 4))
    d = d.with_columns(e=x - pl.col("beta").shift(1).over(g) * y)
    d = d.with_columns(
        IR60=pl.col("e").rolling_mean(W, min_samples=W).over(g) / pl.col("e").rolling_std(W, min_samples=W).over(g) * math.sqrt(W),
        WIN60=pl.col("win").rolling_mean(W, min_samples=W).over(g),
        RS60=pl.col("ret_tr").log1p().rolling_sum(W, min_samples=W).over(g) - y.log1p().rolling_sum(W, min_samples=W).over(g),
        # forward H-day returns (only if H consecutive trading days exist)
        ok=(pl.col("day_idx").shift(-H).over(g) - pl.col("day_idx")) == H,
        fwdL=pl.col("L").shift(-H).over(g) - pl.col("L"), fwdLs=pl.col("Ls").shift(-H).over(g) - pl.col("Ls"),
        fwd1=pl.when(pl.col("day_idx").shift(-1).over(g) == pl.col("day_idx") + 1).then(x.shift(-1).over(g)),
        fwd1s=y.shift(-1).over(g))
    d = d.with_columns(fwd=pl.when(pl.col("ok")).then(pl.col("fwdL").exp() - 1), fwds=pl.col("fwdLs").exp() - 1)
    d = d.with_columns(fwd_h=pl.col("fwd") - pl.col("beta") * pl.col("fwds"), fwd1_h=pl.col("fwd1") - pl.col("beta") * pl.col("fwd1s"))
    # earnings flag for the next day
    cal = d.select("date", "day_idx").unique().sort("date")
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", pl.col("filing_date").alias("date")).unique().sort("date") \
        .join_asof(cal, on="date", strategy="forward")
    near = pl.concat([e.select("ticker", (pl.col("day_idx") + k).alias("nidx")) for k in (-1, 0, 1)]).unique().with_columns(near=pl.lit(True))
    d = d.with_columns(nidx=pl.col("day_idx") + 1).join(near, on=["ticker", "nidx"], how="left")
    u = d.filter(pl.col("ticker") != "SPY", pl.col("close") >= 10, pl.col("IR60").is_not_null(), pl.col("beta").is_not_null(),
                 pl.col("adv60").is_not_null())
    u = u.with_columns(arank=pl.col("adv60").rank("ordinal", descending=True).over("date")).filter(pl.col("arank") <= 300)
    q = lambda c: ((pl.col(c).rank("ordinal").over("date") - 1) * 5 // pl.len().over("date") + 1).cast(pl.Int8)  # noqa: E731
    w80 = pl.col("WIN60").quantile(0.8).over("date")
    return u.with_columns(qIR=q("IR60"), qWIN=q("WIN60"), cons=(pl.col("RS60") > 0) & (pl.col("WIN60") >= w80),
                          per=per(pl.col("date")))


def test_a(u, periods):
    me = u.select("date").unique().sort("date").with_columns(m=pl.col("date").dt.truncate("1mo")).group_by("m").agg(pl.col("date").max())["date"]
    x = u.filter(pl.col("date").is_in(me), pl.col("per").is_in(periods), pl.col("fwd").is_not_null())
    rows = []
    for sig, grp in (("IR60", "qIR"), ("WIN60", "qWIN"), ("CONS_RS", "cons")):
        m = x.group_by("per", "date").agg(
            pl.col("fwd_h").mean().alias("univ_h"), pl.col("fwd").mean().alias("univ"),
            pl.col("fwd_h").filter(pl.col(grp) == (True if grp == "cons" else 5)).mean().alias("top_h"),
            pl.col("fwd").filter(pl.col(grp) == (True if grp == "cons" else 5)).mean().alias("top"),
            pl.col("fwd_h").filter(pl.col(grp) == (False if grp == "cons" else 1)).mean().alias("bot_h"),
            pl.col("beta").filter(pl.col(grp) == (True if grp == "cons" else 5)).mean().alias("top_beta"),
            pl.col("fwds").first().alias("spy")).with_columns(ex=pl.col("top_h") - pl.col("univ_h") - COST_RT, ls=pl.col("top_h") - pl.col("bot_h"))
        for p, g in m.group_by("per"):
            dn = g.filter(pl.col("spy") < -0.03)
            rows.append({"signal": sig, "period": p[0], "months": g.height, "top_beta": round(g["top_beta"].mean(), 2),
                         "top_hedged_%/mo": round(g["top_h"].mean() * 100, 2), "bottom_hedged_%/mo": round(g["bot_h"].mean() * 100, 2),
                         "top_minus_univ_net_%/mo": round(g["ex"].mean() * 100, 2), "t": tstat(g["ex"]),
                         "top_minus_bottom_%/mo": round(g["ls"].mean() * 100, 2), "t_ls": tstat(g["ls"]),
                         "SPY<-3%_months": dn.height, "top_raw_in_down_months_%": round(dn["top"].mean() * 100, 2) if dn.height else None,
                         "univ_raw_in_down_months_%": round(dn["univ"].mean() * 100, 2) if dn.height else None,
                         "top_minus_univ_hedged_down_%": round((dn["top_h"] - dn["univ_h"]).mean() * 100, 2) if dn.height else None})
    return pl.DataFrame(rows).sort("signal", "period")


def test_b(u, periods):
    x = u.filter(pl.col("per").is_in(periods), pl.col("fwd1").is_not_null(), pl.col("near").is_null()).with_columns(
        mkt=pl.when(pl.col("fwd1s") > 0).then(pl.lit("SPY up")).otherwise(pl.lit("SPY down")))
    dd = x.group_by("per", "mkt", "date").agg(
        pl.col("fwd1_h").filter(pl.col("qIR") == 5).mean().alias("q5"), pl.col("fwd1_h").filter(pl.col("qIR") == 1).mean().alias("q1"),
        pl.col("fwd1_h").mean().alias("all")).with_columns(sp=pl.col("q5") - pl.col("q1"), ex=pl.col("q5") - pl.col("all"))
    rows = []
    for k, g in dd.group_by("per", "mkt"):
        rows.append({"period": k[0], "next_day": k[1], "days": g.height, "Q5_hedged_bp": round(g["q5"].mean() * 1e4, 1),
                     "Q1_hedged_bp": round(g["q1"].mean() * 1e4, 1), "Q5_minus_Q1_bp": round(g["sp"].mean() * 1e4, 1), "t": tstat(g["sp"]),
                     "Q5_minus_all_bp": round(g["ex"].mean() * 1e4, 1), "t_vs_all": tstat(g["ex"])})
    return pl.DataFrame(rows).sort("period", "next_day")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    periods = ["test"] if a.test else ["explore", "validate"]
    if a.test:
        common.confirm_holdout()
    u = build()
    ta, tb = test_a(u, periods), test_b(u, periods)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(280)
    print(ta)
    print(tb)
    (common.RESULTS_DIR / f"rs_consistent_{'test' if a.test else 'results'}.md").write_text(
        "# Consistent relative strength, top-300 large caps\n\n## A. Monthly persistence (beta-hedged, 21-day hold)\n\n" + common.to_markdown(ta)
        + "\n\n## B. Next-day cushion by IR60 quintile\n\n" + common.to_markdown(tb))


if __name__ == "__main__":
    main()
