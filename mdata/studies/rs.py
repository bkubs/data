"""Relative strength vs SPY as a cushion against market direction (results/rs_plan.md).

python -m mdata.studies.rs                 Part 1 (all periods incl. test) + Part 2 explore/validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.rs --holdout   Part 2 holdout
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import polars as pl

from .. import config as C
from . import common

P1 = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
      "test": (date(2024, 1, 1), date(2026, 12, 11))}
P2 = {"explore": (date(2024, 12, 2), date(2026, 2, 27)), "validate": (date(2026, 3, 2), date(2026, 8, 31)),
      "holdout": (date(2026, 9, 1), date(2026, 12, 11))}
COST = 0.0005  # per side


def tstat(x: pl.Series):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def period(dcol, periods):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(periods.items())):
        e = pl.when(dcol.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def signals() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "day_idx", "close", "ret_tr", "adv20", "type"]) \
        .filter((pl.col("type") == "CS") | (pl.col("ticker") == "SPY")).with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    spy = d.filter(pl.col("ticker") == "SPY").select("date", pl.col("ret_tr").alias("rs_spy"))
    d = d.join(spy, on="date", how="left").with_columns(lr=pl.col("ret_tr").log1p(), lrs=pl.col("rs_spy").log1p())
    g = "ticker"
    x, y = pl.col("ret_tr"), pl.col("rs_spy")
    d = d.with_columns(
        [(pl.col("lr").rolling_sum(n, min_samples=n).over(g) - pl.col("lrs").rolling_sum(n, min_samples=n).over(g)).alias(f"RS{n}") for n in (5, 20, 60)]
        + [((x * y).rolling_mean(60, min_samples=60).over(g) - x.rolling_mean(60, min_samples=60).over(g) * y.rolling_mean(60, min_samples=60).over(g))
           .alias("cov"), y.rolling_var(60, min_samples=60, ddof=0).over(g).alias("var")])
    d = d.with_columns(beta=(pl.col("cov") / pl.col("var")).clip(-1, 4),
                       fwd=pl.when(pl.col("day_idx").shift(-1).over(g) == pl.col("day_idx") + 1).then(pl.col("ret_tr").shift(-1).over(g)),
                       fwd_spy=pl.col("rs_spy").shift(-1).over(g), next_date=pl.col("date").shift(-1).over(g))
    # earnings: exclude when the NEXT day is within -1/0/+1 trading days of a filing
    cal = d.select("date", "day_idx").unique().sort("date")
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", pl.col("filing_date").alias("date")).unique() \
        .sort("date").join_asof(cal.sort("date"), on="date", strategy="forward")
    near = pl.concat([e.select("ticker", (pl.col("day_idx") + k).alias("nidx")) for k in (-1, 0, 1)]).unique().with_columns(near=pl.lit(True))
    d = d.with_columns(nidx=pl.col("day_idx") + 1).join(near, on=["ticker", "nidx"], how="left")
    u = d.filter(pl.col("ticker") != "SPY", pl.col("close") >= 10, pl.col("adv20") >= 2e7, pl.col("RS20").is_not_null(),
                 pl.col("beta").is_not_null(), pl.col("near").is_null())
    return u.with_columns([((pl.col(f"RS{n}").rank("ordinal").over("date") - 1) * 10 // pl.len().over("date") + 1).cast(pl.Int8).alias(f"dec{n}")
                           for n in (5, 20, 60)])


def part1(u: pl.DataFrame) -> pl.DataFrame:
    x = u.filter(pl.col("fwd").is_not_null(), pl.col("fwd_spy").is_not_null()).with_columns(
        per=period(pl.col("date"), P1), mkt=pl.when(pl.col("fwd_spy") > 0).then(pl.lit("SPY up")).otherwise(pl.lit("SPY down")),
        ex=pl.col("fwd") - pl.col("fwd_spy"), hedged=pl.col("fwd") - pl.col("beta") * pl.col("fwd_spy")).filter(pl.col("per").is_not_null())
    rows = []
    for sig in ("dec20", "dec5", "dec60"):
        dd = x.filter(pl.col(sig).is_in([1, 10])).group_by("per", "mkt", "date", sig).agg(
            pl.col("ex").mean(), pl.col("hedged").mean(), pl.col("beta").mean())
        for (per, mkt), g in dd.group_by("per", "mkt"):
            top, bot = g.filter(pl.col(sig) == 10), g.filter(pl.col(sig) == 1)
            sp = top.join(bot, on="date", suffix="_b").with_columns(sh=pl.col("hedged") - pl.col("hedged_b"), se=pl.col("ex") - pl.col("ex_b"))
            rows.append({"signal": sig.replace("dec", "RS"), "period": per, "next_day": mkt, "days": top.height,
                         "D10_beta": round(top["beta"].mean(), 2), "D1_beta": round(bot["beta"].mean(), 2),
                         "D10_minus_SPY_bp": round(top["ex"].mean() * 1e4, 1), "D1_minus_SPY_bp": round(bot["ex"].mean() * 1e4, 1),
                         "D10_hedged_bp": round(top["hedged"].mean() * 1e4, 1), "D10_hedged_t": tstat(top["hedged"]),
                         "D1_hedged_bp": round(bot["hedged"].mean() * 1e4, 1), "D1_hedged_t": tstat(bot["hedged"]),
                         "D10_minus_D1_hedged_bp": round(sp["sh"].mean() * 1e4, 1), "t": tstat(sp["sh"])})
        for per in P1:  # unconditional spread
            g = dd.filter(pl.col("per") == per)
            top = g.filter(pl.col(sig) == 10).group_by("date").agg(pl.col("hedged").mean())
            bot = g.filter(pl.col(sig) == 1).group_by("date").agg(pl.col("hedged").mean())
            sp = top.join(bot, on="date", suffix="_b").with_columns(sh=pl.col("hedged") - pl.col("hedged_b"))
            rows.append({"signal": sig.replace("dec", "RS"), "period": per, "next_day": "all days", "days": sp.height,
                         "D10_minus_D1_hedged_bp": round(sp["sh"].mean() * 1e4, 1), "t": tstat(sp["sh"])})
    return pl.DataFrame(rows).sort("signal", "period", "next_day")


def day_prices(d: date):
    f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
    if not f.exists():
        return None
    b = pl.read_parquet(f, columns=["ticker", "minute_of_day", "close", "session"]).filter(
        pl.col("session") == "rth", pl.col("minute_of_day").is_between(590, 599) | pl.col("minute_of_day").is_between(945, 954))
    p = b.with_columns(slot=pl.when(pl.col("minute_of_day") < 600).then(pl.lit("p10")).otherwise(pl.lit("p1555"))) \
        .sort("minute_of_day").group_by("ticker", "slot").agg(pl.col("close").last()).pivot(on="slot", index="ticker", values="close")
    return p.select("ticker", "p10", "p1555").with_columns(date=pl.lit(d)) if {"p10", "p1555"} <= set(p.columns) else None


def part2(u: pl.DataFrame, holdout: bool) -> pl.DataFrame:
    lo, hi = (P2["holdout"] if holdout else (P2["explore"][0], P2["validate"][1]))
    s = u.filter(pl.col("next_date").is_between(lo, hi)).select(pl.col("next_date").alias("date"), "ticker", "dec20", "beta")
    days = sorted(s["date"].unique().to_list())
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        px = pl.concat([p for p in ex.map(day_prices, days, chunksize=8) if p is not None])
    prev = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "prev_close_raw_today"]).filter(pl.col("ticker") == "SPY")
    spy = px.filter(pl.col("ticker") == "SPY").join(prev, on=["date", "ticker"]).select(
        "date", (pl.col("p10") / pl.col("prev_close_raw_today") - 1).alias("spy_at10"), (pl.col("p1555") / pl.col("p10") - 1).alias("spy_rest"))
    x = s.join(px, on=["date", "ticker"]).join(spy, on="date").with_columns(r=pl.col("p1555") / pl.col("p10") - 1) \
        .with_columns(hedged=pl.col("r") - pl.col("beta") * pl.col("spy_rest"),
                      day=pl.when(pl.col("spy_at10") <= -0.003).then(pl.lit("red")).when(pl.col("spy_at10") >= 0.003).then(pl.lit("green")),
                      per=period(pl.col("date"), P2)).filter(pl.col("day").is_not_null())
    x = x.with_columns(r_univ=pl.col("r").mean().over("date"), h_univ=pl.col("hedged").mean().over("date"))
    defs = {"L_STRONG_RED": ("red", 10, 1), "L_WEAK_RED (mirror)": ("red", 1, 1), "ALL_RED long": ("red", None, 1),
            "S_WEAK_GREEN": ("green", 1, -1), "S_STRONG_GREEN (mirror)": ("green", 10, -1), "ALL_GREEN short": ("green", None, -1)}
    rows = []
    for name, (dt, dec, sign) in defs.items():
        g = x.filter(pl.col("day") == dt)
        if dec is not None:
            g = g.filter(pl.col("dec20") == dec)
        dd = g.group_by("per", "date").agg(
            (sign * pl.col("r") - 2 * COST).mean().alias("raw"), (sign * pl.col("hedged") - 2 * COST).mean().alias("hedged"),
            (sign * (pl.col("r") - pl.col("r_univ"))).mean().alias("vs_univ"), pl.col("spy_rest").first(), pl.len().alias("n"))
        for per, h in dd.group_by("per"):
            rows.append({"trade": name, "period": per[0], "days": h.height, "stocks_per_day": round(h["n"].mean(), 0),
                         "raw_net_bp": round(h["raw"].mean() * 1e4, 1), "raw_t": tstat(h["raw"]),
                         "hedged_net_bp": round(h["hedged"].mean() * 1e4, 1), "hedged_t": tstat(h["hedged"]),
                         "vs_universe_bp": round(h["vs_univ"].mean() * 1e4, 1), "vs_univ_t": tstat(h["vs_univ"]),
                         "SPY_10_to_1555_bp": round(h["spy_rest"].mean() * 1e4, 1), "win_days": round((h["raw"] > 0).mean(), 3)})
    return pl.DataFrame(rows).sort("period", "trade")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    if a.holdout:
        common.confirm_holdout()
    u = signals()
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    md = ["# Relative strength vs SPY\n"]
    if not a.holdout:
        p1 = part1(u)
        print(p1)
        md += ["## Part 1: next-day returns by RS decile, split by SPY direction\n", common.to_markdown(p1)]
    p2 = part2(u, a.holdout)
    print(p2)
    md += ["\n## Part 2: intraday trades from 10:00 to 15:55\n", common.to_markdown(p2)]
    (common.RESULTS_DIR / f"rs_{'holdout' if a.holdout else 'results'}.md").write_text("\n".join(md))


if __name__ == "__main__":
    main()
