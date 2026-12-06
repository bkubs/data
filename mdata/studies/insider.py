"""Insider open-market purchases. Spec: results/insider_plan.md (pre-registered).

Usage:
  python -m mdata.studies.insider --period explore
  python -m mdata.studies.insider --period validate --signals CLUSTER
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.insider --period test --signals CLUSTER
"""
from __future__ import annotations

import argparse
import math
import os
import re
from datetime import date, datetime, timedelta

import polars as pl

from .. import config as C
from . import common

PERIODS = {"explore": (date(2017, 1, 1), date(2020, 12, 31)),
           "validate": (date(2021, 1, 1), date(2023, 6, 30)),
           "test": (date(2023, 7, 1), date(2026, 9, 30))}
HS = [5, 10, 20, 60]
EQUITY = ["CS", "ADRC", "OS"]
CEO_CFO = re.compile(r"\bCEO\b|CHIEF EXECUTIVE|\bCFO\b|CHIEF FINANCIAL", re.I)


def purchases() -> pl.DataFrame:
    f = pl.read_parquet(C.REF_DIR / "form4_purchases.parquet")
    price = pl.col("transaction_price_per_share")
    f = f.filter(pl.col("form_type") == "4", pl.col("security_type") == "non_derivative",
                 pl.col("transaction_acquired_disposed") == "A", price > 0, pl.col("transaction_shares") > 0,
                 ~pl.col("aff_10b5_one").fill_null(False),
                 pl.col("is_officer").fill_null(False) | pl.col("is_director").fill_null(False))
    f = f.with_columns(value=pl.coalesce("transaction_value", pl.col("transaction_shares") * price),
                       ceo_cfo=pl.col("officer_title").fill_null("").str.contains(CEO_CFO.pattern))
    return f.group_by("issuer_cik", "owner_cik", "filing_date").agg(
        pl.col("value").sum(), pl.col("ceo_cfo").any(), pl.col("ticker_f4").first())


def signals(p: pl.DataFrame) -> dict[str, pl.DataFrame]:
    day = p.group_by("issuer_cik", "filing_date").agg(
        pl.col("value").sum().alias("value"), pl.col("owner_cik").n_unique().alias("n_ins"),
        (pl.col("value") * pl.col("ceo_cfo")).sum().alias("ceo_value"), pl.col("ticker_f4").first()
    ).sort("issuer_cik", "filing_date")

    def cooldown(df: pl.DataFrame, days: int) -> pl.DataFrame:
        out, last = [], {}
        for r in df.sort("issuer_cik", "filing_date").iter_rows(named=True):
            k = r["issuer_cik"]
            if k in last and (r["filing_date"] - last[k]).days < days:
                continue
            last[k] = r["filing_date"]
            out.append(r)
        return pl.DataFrame(out, schema=df.schema)

    sig = {"ALL": cooldown(day, 30),
           "VALUE": cooldown(day.filter(pl.col("value") >= 1e5), 30),
           "CEO_CFO": cooldown(day.filter(pl.col("ceo_value") >= 5e4), 30)}
    # CLUSTER: >= 2 distinct insiders within 30 days, combined >= $100k
    rows = []
    for (cik,), g in p.sort("filing_date").group_by("issuer_cik", maintain_order=True):
        recs = g.select("filing_date", "owner_cik", "value", "ticker_f4").rows()
        last_evt = None
        for i, (fd, _, _, tk) in enumerate(recs):
            if last_evt and (fd - last_evt).days < 60:
                continue
            win = [r for r in recs[: i + 1] if (fd - r[0]).days < 30]
            owners = {r[1] for r in win}
            val = sum(r[2] for r in win)
            if len(owners) >= 2 and val >= 1e5 and (i + 1 == len(recs) or recs[i + 1][0] != fd):
                rows.append({"issuer_cik": cik, "filing_date": fd, "value": val, "n_ins": len(owners),
                             "ceo_value": 0.0, "ticker_f4": tk})
                last_evt = fd
    sig["CLUSTER"] = pl.DataFrame(rows, schema=day.schema)
    return sig


def map_tickers(ev: pl.DataFrame, d: pl.DataFrame) -> pl.DataFrame:
    """CIK -> ticker trading on the filing date (highest ADV share class); else Form 4 ticker."""
    t = pl.read_parquet(C.REF_DIR / "tickers.parquet").filter(pl.col("cik").is_not_null()).select(
        pl.col("cik").alias("issuer_cik"), "ticker",
        pl.col("delisted_date").fill_null(date(2100, 1, 1)).alias("until"))
    cand = ev.select("issuer_cik", "filing_date").unique().join(t, on="issuer_cik", how="inner") \
        .filter(pl.col("until") >= pl.col("filing_date"))
    adv = d.select("ticker", "date", "adv20").sort("date")
    cand = cand.sort("filing_date").join_asof(adv, left_on="filing_date", right_on="date", by="ticker",
                                              strategy="backward", tolerance="10d")
    best = cand.filter(pl.col("adv20").is_not_null()).sort("adv20", descending=True) \
        .unique(["issuer_cik", "filing_date"], keep="first").select("issuer_cik", "filing_date", "ticker")
    ev = ev.join(best, on=["issuer_cik", "filing_date"], how="left")
    return ev.with_columns(ticker=pl.coalesce("ticker", "ticker_f4")).drop_nulls("ticker")


def returns(ev: pl.DataFrame, d: pl.DataFrame) -> pl.DataFrame:
    cal = d.select("date", "day_idx").unique().sort("date")
    # entry = first trading day strictly after the filing date
    ev = ev.with_columns(k=pl.col("filing_date") + timedelta(days=1)).sort("k").join_asof(
        cal, left_on="k", right_on="date", strategy="forward").drop_nulls("day_idx").rename({"day_idx": "e"})
    # one event per ticker per entry day (several issuer CIKs can map to one ticker)
    ev = ev.sort("value", descending=True).unique(["ticker", "e"], keep="first")
    s = d.select("ticker", pl.col("day_idx").alias("k"), "close_adj", "close", "adv20", "type").sort("k")
    ent = ev.select("ticker", "e").unique().join(s.rename({"k": "e"}), on=["ticker", "e"], how="inner")
    ev = ev.join(ent, on=["ticker", "e"], how="inner")
    spy = d.filter(pl.col("ticker") == "SPY").select(pl.col("day_idx").alias("k"), pl.col("close_adj").alias("spy"))
    ev = ev.join(spy.rename({"k": "e", "spy": "spy_e"}), on="e", how="left")
    for h in HS:
        k = ev.select("ticker", "e").unique().with_columns(k=pl.col("e") + h).sort("k")
        x = k.join_asof(s.select("ticker", "k", pl.col("close_adj").alias(f"cx{h}")), on="k", by="ticker",
                        strategy="backward")
        ev = ev.join(x.select("ticker", "e", f"cx{h}"), on=["ticker", "e"], how="left") \
            .join(spy.select((pl.col("k") - h).alias("e"), pl.col("spy").alias(f"sx{h}")), on="e", how="left")
        ev = ev.with_columns(((pl.col(f"cx{h}") / pl.col("close_adj") - 1)
                              - (pl.col(f"sx{h}") / pl.col("spy_e") - 1)).alias(f"abn_{h}"))
    ev = ev.filter(pl.col("type").is_in(EQUITY), pl.col("close") >= 2, pl.col("adv20") >= 1e6)
    return ev.with_columns(
        rt_cost=pl.when(pl.col("adv20") >= 1e8).then(0.0010).when(pl.col("adv20") >= 2e7).then(0.0020)
        .when(pl.col("adv20") >= 5e6).then(0.0040).otherwise(0.0080),
        size=pl.col("adv20").cut([5e6, 2e7, 1e8], labels=["$1-5M", "$5-20M", "$20-100M", ">=$100M"]),
        month=pl.col("filing_date").dt.truncate("1mo"))


def stats(ev: pl.DataFrame, h: int, keys: list[str]) -> pl.DataFrame:
    x = ev.filter(pl.col(f"abn_{h}").is_not_null()).with_columns(r=pl.col(f"abn_{h}").clip(-1, 3))
    x = x.with_columns(net=pl.col("r") - pl.col("rt_cost"))
    mo = x.group_by(keys + ["month"]).agg(pl.col("net").mean().alias("m"))
    t = mo.group_by(keys).agg((pl.col("m").mean() / pl.col("m").std() * pl.len().sqrt()).round(2).alias("t_net"),
                              pl.len().alias("months"))
    a = x.group_by(keys).agg(pl.len().alias("events"), (pl.col("r").mean() * 1e4).round(0).alias("mean_bp"),
                             (pl.col("r").median() * 1e4).round(0).alias("median_bp"),
                             (pl.col("r") > 0).mean().round(3).alias("hit"),
                             (pl.col("net").mean() * 1e4).round(0).alias("net_bp"))
    return a.join(t, on=keys).sort(keys)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--signals", nargs="+", default=["ALL", "VALUE", "CLUSTER", "CEO_CFO"])
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1 for the one frozen run).")
    lo, hi = PERIODS[a.period]
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "close", "close_adj", "adv20", "type"]) \
        .with_columns(pl.col("day_idx").cast(pl.Int64))
    sig = signals(purchases())
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    md = [f"# Insider buying: {a.period} ({lo} .. {hi})\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Long at the close of the first trading day after "
          "the Form 4 filing date; returns vs. SPY (clipped -100%..+300%) in bp; net = after round-trip "
          "costs by liquidity; t on monthly averages of net returns.\n"]
    allrows = []
    for name in a.signals:
        ev = returns(map_tickers(sig[name].filter(pl.col("filing_date").is_between(lo, hi)), d), d)
        tab = pl.concat([stats(ev.with_columns(signal=pl.lit(name)), h, ["signal"]).with_columns(h=pl.lit(h))
                         for h in HS])
        allrows.append(tab)
        if name == "CLUSTER" or a.period == "explore":
            by = pl.concat([stats(ev, h, ["size"]).with_columns(h=pl.lit(h)) for h in (20, 60)])
            yr = stats(ev.with_columns(year=pl.col("filing_date").dt.year()), 20, ["year"])
            md += [f"\n## {name}: by liquidity (h = 20, 60)\n", common.to_markdown(by),
                   f"\n## {name}: by year (h = 20)\n", common.to_markdown(yr)]
            print(f"\n== {name} by liquidity\n", by, f"\n== {name} by year (h=20)\n", yr)
    res = pl.concat(allrows).select("signal", "h", pl.exclude("signal", "h"))
    print("\n== summary\n", res)
    md.insert(2, "## Summary\n\n" + common.to_markdown(res))
    out = common.RESULTS_DIR / f"insider_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("insider", {"period": a.period, "signals": a.signals, "horizons": HS})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
