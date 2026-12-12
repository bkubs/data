"""Quant equity factors, monthly long/short (results/factors_plan.md).

Usage:
  python -m mdata.studies.factors --period explore
  python -m mdata.studies.factors --period validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.factors --period test
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime, timedelta

import polars as pl

from .. import config as C
from . import common

PERIODS = {"explore": (date(2017, 12, 1), date(2021, 11, 30)),
           "validate": (date(2021, 12, 1), date(2023, 11, 30)),
           "test": (date(2023, 12, 1), date(2026, 10, 31))}
FACTORS = ["MOM12_1", "MOM_IND", "REV1M", "REV1M_IND", "LOWVOL", "LOWBETA", "EP", "BP", "CFP", "GP_A", "ROE",
           "ACCRUALS", "INVEST", "SHORT"]
ALL = FACTORS + ["COMBO"]
BORROW = 0.01 / 12


def daily() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "close", "close_adj", "ret_tr", "adv20", "type",
                                 "split_factor"]).filter((pl.col("type") == "CS") | (pl.col("ticker") == "SPY"))
    d = d.sort("ticker", "date")
    spy = d.filter(pl.col("ticker") == "SPY").select("date", pl.col("ret_tr").alias("m"))
    d = d.join(spy, on="date", how="left")
    g = "ticker"
    r, m = pl.col("ret_tr").fill_null(0), pl.col("m").fill_null(0)
    d = d.with_columns(tri=(1 + r).cum_prod().over(g), n=pl.int_range(1, pl.len() + 1).over(g))
    rm = lambda e: e.rolling_mean(252, min_samples=200).over(g)  # noqa: E731
    return d.with_columns(
        MOM12_1=pl.col("tri").shift(21).over(g) / pl.col("tri").shift(252).over(g) - 1,
        REV1M=-(pl.col("tri") / pl.col("tri").shift(21).over(g) - 1),
        LOWVOL=-r.rolling_std(63, min_samples=50).over(g),
        LOWBETA=-((rm(r * m) - rm(r) * rm(m)) / (rm(m * m) - rm(m) ** 2)),
    )


def fundamentals() -> dict[str, pl.DataFrame]:
    def prep(name, cols):
        f = pl.read_parquet(C.REF_DIR / f"fund_{name}.parquet").sort("ticker", "period_end")
        dl = pl.when(pl.col("fiscal_quarter") == 4).then(100).otherwise(75)
        f = f.with_columns(avail=pl.min_horizontal("filing_date", pl.col("period_end") + pl.duration(days=dl)))
        return f.select("ticker", "period_end", "avail", *cols)
    inc = prep("income", ["consolidated_net_income_loss", "gross_profit", "basic_shares_outstanding"])
    span = (pl.col("period_end") - pl.col("period_end").shift(3).over("ticker")).dt.total_days()
    ok4 = span.is_between(250, 300)
    inc = inc.with_columns(
        ttm_ni=pl.when(ok4).then(pl.col("consolidated_net_income_loss").rolling_sum(4).over("ticker")),
        ttm_gp=pl.when(ok4).then(pl.col("gross_profit").rolling_sum(4).over("ticker")),
        shares=pl.col("basic_shares_outstanding"))
    bal = prep("balance", ["total_assets", "total_equity", "total_equity_attributable_to_parent"])
    span4 = (pl.col("period_end") - pl.col("period_end").shift(4).over("ticker")).dt.total_days()
    bal = bal.with_columns(equity=pl.coalesce("total_equity_attributable_to_parent", "total_equity"),
                           assets_lag4=pl.when(span4.is_between(330, 400)).then(pl.col("total_assets").shift(4).over("ticker")))
    cf = prep("cashflow", ["net_cash_from_operating_activities"])
    cf = cf.with_columns(ttm_cfo=pl.when(ok4).then(pl.col("net_cash_from_operating_activities").rolling_sum(4).over("ticker")))
    return {"inc": inc.select("ticker", "period_end", "avail", "ttm_ni", "ttm_gp", "shares"),
            "bal": bal.select("ticker", "avail", "total_assets", "equity", "assets_lag4"),
            "cf": cf.select("ticker", "avail", "ttm_cfo")}


def panel() -> pl.DataFrame:
    d = daily()
    cal = d.filter(pl.col("ticker") == "SPY").select("date").sort("date")
    fdates = cal.with_columns(mo=pl.col("date").dt.truncate("1mo")).group_by("mo").agg(pl.col("date").max()) \
        .sort("date")["date"].to_list()
    snap = d.filter(pl.col("date").is_in(fdates), pl.col("type") == "CS", pl.col("close") >= 5,
                    pl.col("adv20") >= 5e6, pl.col("n") >= 252)
    # next-month total return (last available close if the stock stops trading)
    nxt = dict(zip(fdates[:-1], fdates[1:]))
    snap = snap.with_columns(nd=pl.col("date").replace_strict(nxt, default=None)).drop_nulls("nd")
    tri = d.select("ticker", "date", pl.col("tri").alias("tri1")).sort("date")
    fwd = snap.select("ticker", "date", "nd").sort("nd").join_asof(tri.rename({"date": "nd"}), on="nd", by="ticker",
                                                                   strategy="backward")
    snap = snap.join(fwd.select("ticker", "date", "tri1"), on=["ticker", "date"]).with_columns(
        fret=(pl.col("tri1") / pl.col("tri") - 1).clip(-1, 3))
    # fundamentals as of F
    f = fundamentals()
    sfx = d.select("ticker", "date", "split_factor").sort("date")
    inc = f["inc"].sort("period_end").join_asof(sfx.rename({"date": "period_end", "split_factor": "sf_pe"}),
                                                on="period_end", by="ticker", strategy="backward")
    snap = snap.sort("date")
    for tab, cols in ((inc, ["ttm_ni", "ttm_gp", "shares", "sf_pe"]), (f["bal"], ["total_assets", "equity", "assets_lag4"]),
                      (f["cf"], ["ttm_cfo"])):
        snap = snap.join_asof(tab.sort("avail").select("ticker", "avail", *cols), left_on="date", right_on="avail",
                              by="ticker", strategy="backward", tolerance="400d").drop("avail")
    snap = snap.with_columns(mcap=pl.col("close_adj") * pl.col("shares") / pl.col("sf_pe"))
    # short interest (settled >= 10 days before F), put on the latest share basis
    si = pl.read_parquet(C.REF_DIR / "short_interest.parquet").select("ticker", "settlement_date", "short_interest") \
        .sort("settlement_date").join_asof(sfx.rename({"date": "settlement_date", "split_factor": "sf_si"}),
                                           on="settlement_date", by="ticker", strategy="backward")
    snap = snap.with_columns(k=pl.col("date") - timedelta(days=10)).sort("k").join_asof(
        si.sort("settlement_date"), left_on="k", right_on="settlement_date", by="ticker", strategy="backward",
        tolerance="45d").drop("k")
    sic = pl.read_parquet(C.REF_DIR / "ticker_details.parquet").select("ticker", pl.col("sic").str.slice(0, 2).alias("ind"))
    snap = snap.join(sic, on="ticker", how="left")
    pos_eq = pl.col("equity") > 0
    snap = snap.with_columns(
        EP=pl.col("ttm_ni") / pl.col("mcap"),
        BP=pl.when(pos_eq).then(pl.col("equity") / pl.col("mcap")),
        CFP=pl.col("ttm_cfo") / pl.col("mcap"),
        GP_A=pl.col("ttm_gp") / pl.col("total_assets"),
        ROE=pl.when(pos_eq).then(pl.col("ttm_ni") / pl.col("equity")),
        ACCRUALS=-(pl.col("ttm_ni") - pl.col("ttm_cfo")) / pl.col("total_assets"),
        INVEST=-(pl.col("total_assets") / pl.col("assets_lag4") - 1),
        SHORT=-(pl.col("short_interest") / pl.col("sf_si")) / (pl.col("shares") / pl.col("sf_pe")),
    )
    ind_n = pl.len().over("date", "ind")
    snap = snap.with_columns(
        MOM_IND=pl.when(pl.col("ind").is_not_null() & (ind_n >= 5)).then(pl.col("MOM12_1") - pl.col("MOM12_1").mean().over("date", "ind")),
        REV1M_IND=pl.when(pl.col("ind").is_not_null() & (ind_n >= 5)).then(pl.col("REV1M") - pl.col("REV1M").mean().over("date", "ind")))
    # z-scores and COMBO
    zs = []
    for fct in FACTORS:
        x = pl.when(pl.col(fct).is_finite()).then(pl.col(fct))
        zs.append(((x - x.mean().over("date")) / x.std().over("date")).clip(-3, 3).alias(f"z_{fct}"))
    snap = snap.with_columns(zs)
    zc = [pl.col(f"z_{f}") for f in FACTORS]
    cnt = pl.sum_horizontal([c.is_not_null().cast(pl.Int32) for c in zc])
    snap = snap.with_columns(COMBO=pl.when(cnt >= 7).then(pl.mean_horizontal(zc)))
    return snap.with_columns(cost=pl.when(pl.col("adv20") >= 1e8).then(0.0005).when(pl.col("adv20") >= 2e7)
                             .then(0.0010).otherwise(0.0020))


def portfolios(p: pl.DataFrame, fct: str) -> pl.DataFrame:
    x = p.filter(pl.col(fct).is_finite()).with_columns(
        pct=(pl.col(fct).rank("average").over("date") / pl.len().over("date")))
    rows = []
    prev = {"L": set(), "S": set()}
    uni = p.group_by("date").agg(pl.col("fret").mean().alias("u")).sort("date")
    for (dt,), g in x.sort("date").group_by("date", maintain_order=True):
        legs = {"L": g.filter(pl.col("pct") > 0.8), "S": g.filter(pl.col("pct") <= 0.2)}
        out = {"date": dt}
        for k, leg in legs.items():
            names = set(leg["ticker"].to_list())
            turn = 1.0 if not prev[k] else 1 - len(names & prev[k]) / max(len(names), 1)
            prev[k] = names
            out[f"r{k}"] = leg["fret"].mean()
            out[f"c{k}"] = turn * 2 * leg["cost"].mean()
            out[f"n{k}"] = leg.height
            out[f"t{k}"] = turn
        rows.append(out)
    r = pl.DataFrame(rows).join(uni, on="date")
    return r.with_columns(ls_net=pl.col("rL") - pl.col("rS") - pl.col("cL") - pl.col("cS") - BORROW,
                          long_ex=pl.col("rL") - pl.col("cL") - pl.col("u"))


def summary(r: pl.DataFrame, fct: str) -> dict:
    n = r.height
    ls = r["ls_net"]
    eq = (1 + ls).cum_prod()
    le = r["long_ex"]
    return {"factor": fct, "months": n, "ls_net_bp_mo": round(ls.mean() * 1e4, 1),
            "t": round(ls.mean() / ls.std() * math.sqrt(n), 2), "sharpe_ann": round(ls.mean() / ls.std() * math.sqrt(12), 2),
            "maxDD_%": round(((eq / eq.cum_max()) - 1).min() * 100, 1), "hit": round((ls > 0).mean(), 2),
            "long_vs_univ_bp": round(le.mean() * 1e4, 1), "t_long": round(le.mean() / le.std() * math.sqrt(n), 2),
            "names_per_leg": int(r["nL"].mean()), "turnover_L": round(r["tL"].mean(), 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1 for the one frozen run).")
    lo, hi = PERIODS[a.period]
    p = panel().filter(pl.col("date").is_between(lo, hi))
    cov = p.group_by("date").agg(pl.len().alias("stocks"), *[pl.col(f).is_finite().mean().alias(f) for f in ALL]).mean()
    rows, yrs = [], []
    for f in ALL:
        r = portfolios(p, f)
        rows.append(summary(r, f))
        yrs.append(r.group_by(pl.col("date").dt.year().alias("year")).agg(
            ((1 + pl.col("ls_net")).product() - 1).mul(100).round(1).alias(f)))
    s = pl.DataFrame(rows).with_columns(pass_this_period=(pl.col("ls_net_bp_mo") > 0) & (pl.col("t") >= 2))
    y = yrs[0]
    for t in yrs[1:]:
        y = y.join(t, on="year")
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(25)
    pl.Config.set_tbl_width_chars(250)
    print(f"{a.period} formations {lo}..{hi}")
    print("average coverage per month:\n", cov)
    print(s)
    print("net long-short return by calendar year (%):\n", y.sort("year"))
    (common.RESULTS_DIR / f"factors_{a.period}.md").write_text(
        f"# Quant equity factors: {a.period} (formation months {lo} .. {hi})\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. "
        "Equal-weight quintiles, monthly, net of costs and 1%/yr borrow on shorts. `long_vs_univ` = long leg net of its "
        "costs minus the equal-weight universe.\n\n## Average monthly coverage (share of universe with the factor)\n\n"
        + common.to_markdown(cov) + "\n## Long-short results\n\n" + common.to_markdown(s)
        + "\n## Net long-short return by calendar year (%)\n\n" + common.to_markdown(y.sort("year")))
    common.log_variant("factors", {"period": a.period, "factors": ALL})
    print(f"wrote results/factors_{a.period}.md")


if __name__ == "__main__":
    main()
