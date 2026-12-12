"""Swing breakouts + market filter (results/swing_mkt_plan.md).

  python -m mdata.studies.swing_mkt train
  python -m mdata.studies.swing_mkt validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.swing_mkt test
"""
from __future__ import annotations

import argparse
import json
import math
import os
from datetime import date, datetime

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .swing import EXITS, PERIODS, bench, load, run, signals, summarize

SYSTEMS = ["S1 E_STOP", "S1 E_CLOSE", "S2 E_STOP", "RANDOM (S1 stocks, random days)"]
FILTERS = ["M1", "M2", "M3", "M4"]
TRAIN_MID = date(2019, 12, 31)
FROZEN = common.RESULTS_DIR / "swing_mkt_frozen.json"


def add_market(d: pl.DataFrame) -> pl.DataFrame:
    spy = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "close_adj"]) \
        .filter(pl.col("ticker") == "SPY").sort("date")
    spy = spy.with_columns(s50=pl.col("close_adj").rolling_mean(50, min_samples=50),
                           s200=pl.col("close_adj").rolling_mean(200, min_samples=200))
    spy = spy.with_columns(M1=pl.col("close_adj") > pl.col("s200"), M2=pl.col("close_adj") > pl.col("s50"),
                           M3=(pl.col("close_adj") > pl.col("s50")) & (pl.col("s50") > pl.col("s200")),
                           mko=(pl.col("close_adj") < pl.col("s50")).cast(pl.Int8))
    br = d.filter(pl.col("eligible"), pl.col("sma50").is_not_null()).group_by("date").agg(
        (pl.col("c") > pl.col("sma50")).mean().alias("breadth")).sort("date")
    m = spy.join(br, on="date", how="left").with_columns(M4=pl.col("breadth") > 0.5)
    # entry filters use the PRIOR day's close; the market exit uses the same day's close
    m = m.with_columns(*[pl.col(f).shift(1).fill_null(False).alias(f"{f}_prev") for f in FILTERS])
    return d.join(m.select("date", "mko", *[f"{f}_prev" for f in FILTERS]), on="date", how="left")


def evaluate(d, sigs, B, lo, hi, only=None):
    rows = []
    for name in SYSTEMS:
        sig0 = sigs[name].filter(pl.col("date").is_between(lo, hi))
        for f in FILTERS:
            sig = sig0.filter(pl.col(f"{f}_prev"))
            for xk in EXITS:
                for mx in (False, True):
                    key = f"{name} | {f}{' +MX' if mx else ''} | {xk}"
                    if only and key not in only and not (name.startswith("RANDOM") and any(key.split(" | ", 1)[1] == o.split(" | ", 1)[1] for o in only)):
                        continue
                    t = run(d, sig, xk, "mko" if mx else None)
                    s = summarize(t, B)
                    h1 = summarize(t.filter(pl.col("date") <= TRAIN_MID), B) if t.filter(pl.col("date") <= TRAIN_MID).height > 5 else {}
                    h2 = summarize(t.filter(pl.col("date") > TRAIN_MID), B) if t.filter(pl.col("date") > TRAIN_MID).height > 5 else {}
                    rows.append({"system": name, "filter": f + (" +MX" if mx else ""), "exit": xk, **s,
                                 "excess_h1": h1.get("excess_%"), "excess_h2": h2.get("excess_%"), "key": key})
    r = pl.DataFrame(rows, infer_schema_length=None)
    rnd = r.filter(pl.col("system").str.starts_with("RANDOM")).select("filter", "exit", pl.col("excess_%").alias("random_excess"))
    return r.join(rnd, on=["filter", "exit"], how="left")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["train", "validate", "test"])
    a = ap.parse_args()
    if a.step == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test locked.")
    per = {"train": "explore", "validate": "validate", "test": "test"}[a.step]
    lo, hi = PERIODS[per]
    d = add_market(load())
    B = bench(d)
    sigs = signals(d, np.random.default_rng(7))
    pl.Config.set_tbl_rows(50)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    show = ["system", "filter", "exit", "trades", "net_ret_%", "excess_%", "t_excess", "win", "excess_h1", "excess_h2", "random_excess"]
    if a.step == "train":
        r = evaluate(d, sigs, B, lo, hi)
        cand = r.filter(~pl.col("system").str.starts_with("RANDOM"), pl.col("trades") >= 300, pl.col("excess_h1") > 0,
                        pl.col("excess_h2") > 0, pl.col("excess_%") > pl.col("random_excess")).sort("t_excess", descending=True)
        print("market-filter time in market (share of days ON):",
              d.select("date", *[f"{f}_prev" for f in FILTERS]).unique("date").select(pl.exclude("date").mean()).to_dicts()[0])
        print(r.sort("t_excess", descending=True).select(show).head(25))
        print(f"qualifying: {cand.height} of {r.filter(~pl.col('system').str.starts_with('RANDOM')).height}")
        c = cand.row(0, named=True) if cand.height else None
        print("CANDIDATE:", c)
        FROZEN.write_text(json.dumps({"candidate": c["key"] if c else None, "train": c}, indent=2, default=str))
        (common.RESULTS_DIR / "swing_mkt_train.md").write_text(
            f"# Swing breakouts + market filter: TRAIN (explore)\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. Qualifying: "
            f"{cand.height}.\n\n**Candidate:** {c}\n\n" + common.to_markdown(r.sort("t_excess", descending=True).select(show)))
    else:
        f = json.loads(FROZEN.read_text())
        if not f.get("candidate"):
            raise SystemExit("No frozen candidate (training stopped).")
        r = evaluate(d, sigs, B, lo, hi, only=[f["candidate"]])
        print(r.select(show))
        c = r.filter(pl.col("key") == f["candidate"]).row(0, named=True)
        passed = (c["excess_%"] > 0) and ((c["t_excess"] or 0) >= 2) and (c["excess_%"] > (c["random_excess"] or -9))
        print("PASS:", passed)
        (common.RESULTS_DIR / f"swing_mkt_{a.step}.md").write_text(
            f"# Swing breakouts + market filter: {a.step.upper()} {lo} .. {hi}\n\nFrozen candidate: {f['candidate']}\n\n"
            + common.to_markdown(r.select(show)) + f"\n\nPASS: {passed}\n")
    common.log_variant("swing_mkt", {"step": a.step})


if __name__ == "__main__":
    main()
