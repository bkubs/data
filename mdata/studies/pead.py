"""Post-earnings announcement drift. Spec: results/pead_plan.md (pre-registered).

Usage:
  python -m mdata.studies.pead --period explore
  python -m mdata.studies.pead --period validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.pead --period test
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime

import polars as pl

from .. import config as C
from . import common

PERIODS = {"explore": (date(2020, 1, 1), date(2022, 12, 31)),
           "validate": (date(2023, 1, 1), date(2024, 6, 30)),
           "test": (date(2024, 7, 1), date(2026, 10, 30))}
HS = [5, 10, 20, 40]
EQUITY = ["CS", "ADRC", "OS"]


def build_events() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "close", "close_adj", "adv20", "vol60", "type"])
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64))
    cal = d.select("date", "day_idx").unique().sort("date")
    spy = d.filter(pl.col("ticker") == "SPY").select("day_idx", pl.col("close_adj").alias("spy"))
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", "filing_date").sort("filing_date")
    e = e.join_asof(cal, left_on="filing_date", right_on="date", strategy="forward").drop_nulls("day_idx")
    # one event per ticker per ~30 days (21 trading days): drop follow-ups to the same release
    e = e.sort("ticker", "day_idx").with_columns(gap=pl.col("day_idx").diff().over("ticker"))
    e = e.filter(pl.col("gap").is_null() | (pl.col("gap") > 21)).select("ticker", pl.col("date").alias("D"),
                                                                         pl.col("day_idx").alias("d"))
    s = d.sort("day_idx")

    def at(df, offset, cols, name, exact=False):
        k = df.select("ticker", "d", (pl.col("d") + offset).alias("k")).sort("k")
        if exact:
            r = k.join(s.select("ticker", pl.col("day_idx").alias("k"), *cols), on=["ticker", "k"], how="left")
        else:
            r = k.join_asof(s.select("ticker", pl.col("day_idx").alias("k"), *cols), on="k", by="ticker",
                            strategy="backward")
        return r.select("ticker", "d", *[pl.col(c).alias(f"{c}_{name}") for c in cols])

    e = (e.join(at(e, -2, ["close_adj", "vol60"], "m2"), on=["ticker", "d"])
          .join(at(e, 1, ["close_adj", "close", "adv20", "type"], "p1", exact=True), on=["ticker", "d"])
          .join(at(e, 2, ["close_adj"], "p2", exact=True), on=["ticker", "d"]))
    for h in HS:
        e = e.join(at(e, 2 + h, ["close_adj"], f"x{h}"), on=["ticker", "d"])
    sp = lambda off, nm: spy.select((pl.col("day_idx") - off).alias("d"), pl.col("spy").alias(nm))  # noqa: E731
    e = e.join(sp(-2, "spy_m2"), on="d", how="left").join(sp(1, "spy_p1"), on="d", how="left") \
         .join(sp(2, "spy_p2"), on="d", how="left")
    for h in HS:
        e = e.join(sp(2 + h, f"spy_x{h}"), on="d", how="left")
    e = e.with_columns(
        ear=(pl.col("close_adj_p1") / pl.col("close_adj_m2") - 1) - (pl.col("spy_p1") / pl.col("spy_m2") - 1),
    ).with_columns(z=pl.col("ear") / (pl.col("vol60_m2") * math.sqrt(3)))
    for h in HS:
        e = e.with_columns(((pl.col(f"close_adj_x{h}") / pl.col("close_adj_p2") - 1)
                            - (pl.col(f"spy_x{h}") / pl.col("spy_p2") - 1)).alias(f"abn_{h}"))
    e = e.filter(pl.col("type_p1").is_in(EQUITY), pl.col("close_p1") >= 5, pl.col("adv20_p1") >= 5e6,
                 pl.col("z").is_finite(), pl.col("close_adj_p2").is_not_null())
    e = e.with_columns(
        rt_cost=pl.when(pl.col("adv20_p1") >= 1e8).then(0.0010).when(pl.col("adv20_p1") >= 2e7).then(0.0020)
        .otherwise(0.0040),
        month=pl.col("D").dt.truncate("1mo"),
        size=pl.col("adv20_p1").cut([2e7, 1e8], labels=["$5-20M", "$20-100M", ">=$100M"]))
    return add_sue(e)


def add_sue(e: pl.DataFrame) -> pl.DataFrame:
    """Standardized unexpected earnings (seasonal random walk):
    SUE = (EPS_q - EPS_q-4) / std of that difference over the prior 8 quarters (>= 4).
    The quarter = latest fiscal period ending 5..120 days before the release.
    CAVEAT: Massive returns the latest (possibly restated) values, not as first reported."""
    q = pl.read_parquet(C.REF_DIR / "eps_quarterly.parquet").drop_nulls(["eps", "fq", "fy"]) \
        .unique(["ticker", "fy", "fq"]).sort("ticker", "fq", "fy")
    q = q.with_columns(diff=pl.col("eps") - pl.col("eps").shift(1).over("ticker", "fq"),
                       yr_gap=pl.col("fy") - pl.col("fy").shift(1).over("ticker", "fq"))
    q = q.with_columns(diff=pl.when(pl.col("yr_gap") == 1).then(pl.col("diff"))).sort("ticker", "period_end")
    q = q.with_columns(sd=pl.col("diff").shift(1).rolling_std(8, min_samples=4).over("ticker"))
    q = q.with_columns(sue=pl.col("diff") / pl.col("sd")).select("ticker", "period_end", "sue")
    k = e.select("ticker", "D", (pl.col("D") - pl.duration(days=5)).alias("key")).sort("key")
    m = k.join_asof(q.sort("period_end").rename({"period_end": "pe"}), left_on="key", right_on="pe",
                    by="ticker", strategy="backward", tolerance="115d")
    return e.join(m.select("ticker", "D", "sue"), on=["ticker", "D"], how="left")


def deciles(e: pl.DataFrame, col: str = "z") -> pl.DataFrame:
    """Decile of `col` using cutoffs from events in the prior 12 months (>= 3 months needed)."""
    months = e.select("month").unique().sort("month")["month"].to_list()
    rows = []
    for m in months:
        lo = date(m.year - 1, m.month, 1)
        prior = e.filter(pl.col("month") >= lo, pl.col("month") < m)
        if prior.select(pl.col("month").n_unique()).item() < 3:
            continue
        qs = [prior[col].drop_nulls().quantile(q / 10) for q in range(1, 10)]
        rows.append({"month": m, **{f"c{i}": v for i, v in enumerate(qs, 1)}})
    cut = pl.DataFrame(rows)
    e = e.join(cut, on="month", how="inner")
    return e.with_columns(decile=1 + pl.sum_horizontal([(pl.col(col) > pl.col(f"c{i}")).cast(pl.Int8)
                                                         for i in range(1, 10)])).drop([f"c{i}" for i in range(1, 10)])


def long_short(e: pl.DataFrame, h: int, keys: list[str] | None = None) -> pl.DataFrame:
    """Per month: mean(top decile) - mean(bottom decile); t-stat over months."""
    keys = keys or []
    x = e.filter(pl.col("decile").is_in([1, 10]), pl.col(f"abn_{h}").is_not_null())
    x = x.with_columns(r=pl.col(f"abn_{h}").clip(-1, 3))  # guard against bad prints (+300% / -100%)
    mo = x.group_by(keys + ["month", "decile"]).agg(pl.col("r").mean(), pl.col("rt_cost").mean(), pl.len())
    top = mo.filter(pl.col("decile") == 10)
    bot = mo.filter(pl.col("decile") == 1)
    ls = top.join(bot, on=keys + ["month"], suffix="_b").with_columns(
        ls=pl.col("r") - pl.col("r_b"), cost=pl.col("rt_cost") + pl.col("rt_cost_b"))
    return ls.group_by(keys).agg(
        pl.len().alias("months"), (pl.col("len") + pl.col("len_b")).sum().alias("events"),
        (pl.col("r").mean() * 1e4).round(1).alias("long_bp"), (pl.col("r_b").mean() * 1e4).round(1).alias("short_leg_bp"),
        (pl.col("ls").mean() * 1e4).round(1).alias("ls_bp"),
        ((pl.col("ls") - pl.col("cost")).mean() * 1e4).round(1).alias("net_bp"),
        (pl.col("ls").mean() / pl.col("ls").std() * pl.len().sqrt()).round(2).alias("t"),
        ((pl.col("ls") - pl.col("cost")).mean() / pl.col("ls").std() * pl.len().sqrt()).round(2).alias("t_net"),
    ).sort(keys) if keys else ls.select(
        pl.len().alias("months"), (pl.col("len") + pl.col("len_b")).sum().alias("events"),
        (pl.col("r").mean() * 1e4).round(1).alias("long_bp"), (pl.col("r_b").mean() * 1e4).round(1).alias("short_leg_bp"),
        (pl.col("ls").mean() * 1e4).round(1).alias("ls_bp"),
        ((pl.col("ls") - pl.col("cost")).mean() * 1e4).round(1).alias("net_bp"),
        (pl.col("ls").mean() / pl.col("ls").std() * pl.len().sqrt()).round(2).alias("t"),
        ((pl.col("ls") - pl.col("cost")).mean() / pl.col("ls").std() * pl.len().sqrt()).round(2).alias("t_net"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--signal", default="ear", choices=["ear", "sue", "combo"],
                    help="ear: price reaction; sue: EPS surprise; combo: SUE decile, traded only "
                         "when the price reaction agrees (long: SUE d10 & EAR>0, short: SUE d1 & EAR<0)")
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (set I_UNDERSTAND_HOLDOUT=1 for the one frozen run).")
    lo, hi = PERIODS[a.period]
    e = build_events()
    if a.signal == "ear":
        e = deciles(e, "z")
    else:
        e = deciles(e.filter(pl.col("sue").is_finite()), "sue")
        if a.signal == "combo":
            e = e.filter(~((pl.col("decile") == 10) & (pl.col("ear") <= 0)),
                         ~((pl.col("decile") == 1) & (pl.col("ear") >= 0)))
    e = e.filter(pl.col("D").is_between(lo, hi))
    pl.Config.set_tbl_rows(50)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    head = (f"{a.period} {lo}..{hi}: {e.height:,} events, {e['ticker'].n_unique():,} tickers, "
            f"{e['month'].n_unique()} months")
    print(head)
    md = [f"# PEAD ({a.signal}): {a.period} ({lo} .. {hi})\n", f"Generated {datetime.now():%Y-%m-%d %H:%M}. {head}. "
          "Returns vs. SPY in bp, entry at close of d+2. Long-short = decile 10 minus decile 1, "
          "averaged per month; t over months; net = minus round-trip costs on both legs.\n"]
    dec = e.group_by("decile").agg(pl.len().alias("n"), (pl.col("ear").mean() * 1e4).round(0).alias("ear_bp"),
                                   *[(pl.col(f"abn_{h}").clip(-1, 3).mean() * 1e4).round(1).alias(f"abn_{h}d")
                                     for h in HS]).sort("decile")
    print("\n== by decile of earnings reaction\n", dec)
    md += ["\n## Mean drift by decile of the earnings reaction\n", common.to_markdown(dec)]
    rows = []
    for h in HS:
        r = long_short(e, h).with_columns(h=pl.lit(h))
        rows.append(r)
    ls = pl.concat(rows).select("h", pl.exclude("h"))
    print("\n== long decile 10 / short decile 1\n", ls)
    md += ["\n## Long-short by holding period (trading days)\n", common.to_markdown(ls)]
    if a.period == "explore":
        for k in ("size",):
            t = pl.concat([long_short(e, h, [k]).with_columns(h=pl.lit(h)) for h in (20, 40)])
            print(f"\n== by {k}\n", t)
            md += [f"\n## Long-short by {k}\n", common.to_markdown(t)]
        yr = pl.concat([long_short(e.with_columns(year=pl.col("D").dt.year()), h, ["year"]).with_columns(h=pl.lit(h))
                        for h in (20,)])
        print("\n== by year (h=20)\n", yr)
        md += ["\n## Long-short by year (h=20)\n", common.to_markdown(yr)]
    out = common.RESULTS_DIR / f"pead_{a.signal}_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("pead", {"period": a.period, "signal": a.signal, "horizons": HS, "splits": ["decile", "size", "year"]})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
