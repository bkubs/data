"""Part B of results/trend_plan.md: trend on individual stocks.

B1 ABOVE200: weekly equal-weight portfolio of universe stocks with close > SMA200
   (Friday close signal, held from the next trading day's close) vs. equal-weight universe.
B2 HIGH52:   first close at a 252-day high in 60 days; long from the next close for
   20 / 60 days vs. same-day, same-liquidity-tier universe stocks (buy-and-hold).

Usage: python -m mdata.studies.trend_stocks --period explore|validate|test
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import datetime

import polars as pl

from .. import config as C
from . import common
from .trend_etf import PERIODS

EQUITY = ["CS", "ADRC", "OS"]
COST_SIDE = 0.0010


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "close", "close_adj", "ret_tr", "adv20", "type"])
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "day_idx")
    c = pl.col("close_adj")
    return d.with_columns(
        tri=(1 + pl.col("ret_tr").fill_null(0)).cum_prod().over("ticker"),
        sma200=c.rolling_mean(200, min_samples=200).over("ticker"),
        hi252=c.shift(1).rolling_max(252, min_samples=252).over("ticker"),
        uni=pl.col("type").is_in(EQUITY) & (pl.col("close") >= 5) & (pl.col("adv20") >= 2e7),
    )


def hold_ret(d: pl.DataFrame, keys: pl.DataFrame, exit_col: str) -> pl.DataFrame:
    """Total return from close(e) to close(exit) (last available close if it stops trading)."""
    s = d.select("ticker", pl.col("day_idx").alias("k"), "tri").sort("k")
    a = keys.join(s.rename({"k": "e", "tri": "t0"}), on=["ticker", "e"], how="inner")
    b = a.select("ticker", "e", pl.col(exit_col).alias("k")).sort("k").join_asof(
        s, on="k", by="ticker", strategy="backward").rename({"tri": "t1"})
    return a.join(b.select("ticker", "e", "t1"), on=["ticker", "e"]).with_columns(
        hr=(pl.col("t1") / pl.col("t0") - 1).clip(-1, 3))


def b1(d: pl.DataFrame, lo, hi) -> tuple[pl.DataFrame, dict]:
    cal = d.select("date", "day_idx").unique().sort("day_idx")
    cal = cal.with_columns(wk=pl.col("date").dt.strftime("%G-%V"))
    form = cal.group_by("wk").agg(pl.col("day_idx").max().alias("f"), pl.col("date").max().alias("fdate")).sort("f")
    form = form.with_columns(e=pl.col("f") + 1, x=(pl.col("f") + 1).shift(-1)).drop_nulls("x") \
        .filter(pl.col("fdate").is_between(lo, hi))
    snap = d.filter(pl.col("uni"), pl.col("sma200").is_not_null()).join(
        form.select(pl.col("f").alias("day_idx"), "e", "x", "fdate"), on="day_idx", how="inner")
    snap = snap.with_columns(sig=pl.col("close_adj") > pl.col("sma200"))
    h = hold_ret(d, snap.select("ticker", "e", "x", "sig", "fdate"), "x")
    wk = h.group_by("fdate").agg(pl.col("hr").filter(pl.col("sig")).mean().alias("port"),
                                 pl.col("hr").mean().alias("bench"),
                                 pl.col("sig").mean().alias("share_above"),
                                 pl.col("ticker").filter(pl.col("sig")).alias("names")).sort("fdate")
    # turnover: share of the portfolio's names replaced week to week
    names = wk["names"].to_list()
    turn = [1.0] + [1 - len(set(a) & set(b)) / max(len(b), 1) for a, b in zip(names[:-1], names[1:])]
    wk = wk.drop("names").with_columns(turnover=pl.Series(turn),
                                       port_net=pl.col("port") - 2 * COST_SIDE * pl.Series(turn))
    wk = wk.with_columns(excess=pl.col("port_net") - pl.col("bench"))
    n = wk.height
    ann = lambda s: ((1 + s).product() ** (52 / n) - 1) * 100  # noqa: E731
    dd = lambda s: (((1 + s).cum_prod() / (1 + s).cum_prod().cum_max()) - 1).min() * 100  # noqa: E731
    summ = {"weeks": n, "avg_names": round(wk["share_above"].mean() * 100), "turnover_wk": round(wk["turnover"].mean(), 2),
            "port_CAGR_%": round(ann(wk["port_net"]), 1), "bench_CAGR_%": round(ann(wk["bench"]), 1),
            "port_maxDD_%": round(dd(wk["port_net"]), 1), "bench_maxDD_%": round(dd(wk["bench"]), 1),
            "port_vol_%": round(wk["port_net"].std() * math.sqrt(52) * 100, 1),
            "bench_vol_%": round(wk["bench"].std() * math.sqrt(52) * 100, 1),
            "excess_bp_wk": round(wk["excess"].mean() * 1e4, 1),
            "t_excess": round(wk["excess"].mean() / wk["excess"].std() * math.sqrt(n), 2)}
    return wk, summ


def b2(d: pl.DataFrame, lo, hi) -> pl.DataFrame:
    x = d.filter(pl.col("hi252").is_not_null()).with_columns(new_hi=pl.col("close_adj") > pl.col("hi252"))
    # first new high in 60 trading days (counted over all new highs), then universe filter
    ev = x.filter(pl.col("new_hi")).sort("ticker", "day_idx")
    ev = ev.with_columns(gap=pl.col("day_idx").diff().over("ticker")).filter(
        pl.col("gap").is_null() | (pl.col("gap") > 60)).filter(pl.col("uni"), pl.col("date").is_between(lo, hi))
    ev = ev.select("ticker", "date", (pl.col("day_idx") + 1).alias("e"), "adv20")
    tier = lambda c: pl.when(c >= 1e8).then(pl.lit(">=$100M")).otherwise(pl.lit("$20-100M"))  # noqa: E731
    rows = []
    days = ev.select("e").unique()
    peers = d.filter(pl.col("uni")).select("ticker", pl.col("day_idx").alias("f"), "adv20").with_columns(
        e=pl.col("f") + 1).join(days, on="e", how="inner")
    for h in (20, 60):
        evh = hold_ret(d, ev.with_columns(x=pl.col("e") + h), "x").with_columns(tier=tier(pl.col("adv20")))
        ph = hold_ret(d, peers.with_columns(x=pl.col("e") + h), "x").with_columns(tier=tier(pl.col("adv20")))
        bench = ph.group_by("e", "tier").agg(pl.col("hr").mean().alias("bench"))
        y = evh.join(bench, on=["e", "tier"], how="left").with_columns(
            ex=pl.col("hr") - pl.col("bench"), month=pl.col("date").dt.truncate("1mo"))
        y = y.with_columns(net=pl.col("ex") - 2 * COST_SIDE)
        mo = y.group_by("month").agg(pl.col("net").mean())
        rows.append({"h": h, "events": y.height, "raw_bp": round(y["hr"].mean() * 1e4), "peers_bp": round(y["bench"].mean() * 1e4),
                     "excess_bp": round(y["ex"].mean() * 1e4), "median_excess_bp": round(y["ex"].median() * 1e4),
                     "net_bp": round(y["net"].mean() * 1e4),
                     "t_net": round(mo["net"].mean() / mo["net"].std() * math.sqrt(mo.height), 2)})
    return pl.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1 for the one frozen run).")
    lo, hi = PERIODS[a.period]
    d = load()
    wk, s1 = b1(d, lo, hi)
    t2 = b2(d, lo, hi)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print("B1 ABOVE200 weekly portfolio vs equal-weight universe:", s1)
    yr = wk.group_by(pl.col("fdate").dt.year().alias("year")).agg(
        ((1 + pl.col("port_net")).product() - 1).mul(100).round(1).alias("port_%"),
        ((1 + pl.col("bench")).product() - 1).mul(100).round(1).alias("bench_%")).sort("year")
    print(yr)
    print("B2 HIGH52 vs peers:\n", t2)
    md = [f"# Stock trend rules: {a.period} ({lo} .. {hi})\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Universe: common/ADR, >= $5, ADV >= $20M; total returns; "
          "10 bp per side.\n", "## B1: stocks above their 200-day average (weekly, equal weight) vs. all universe stocks\n",
          common.to_markdown(pl.DataFrame([s1])), "\nBy year (net of costs):\n", common.to_markdown(yr),
          "\n## B2: first close at a 52-week high, vs. same-day same-liquidity peers\n", common.to_markdown(t2)]
    out = common.RESULTS_DIR / f"trend_stocks_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("trend_stocks", {"period": a.period, "rules": ["ABOVE200", "HIGH52"]})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
