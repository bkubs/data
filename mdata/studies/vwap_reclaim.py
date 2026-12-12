"""VWAP reclaim (long) in weak stocks (results/vwap_reclaim_plan.md).

  python -m mdata.studies.vwap_reclaim build
  python -m mdata.studies.vwap_reclaim train
  python -m mdata.studies.vwap_reclaim validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.vwap_reclaim holdout
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
from datetime import datetime

import duckdb
import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from . import common
from .orb import _months
from .vwap_reject import DEPTH, RUN, T0, T1
from .vwap_reject2 import TRAIN_MID, selection

FILTERS = ["G1_MKT_STRONG", "G2_GREEN_DAY", "G3_HIGH_RALLY_VOL", "G4_DEEP", "G5_LONG_BELOW", "G6_AFTERNOON",
           "G7_MILD_WEAKNESS", "G8_STRONG_CLOSE"]
CONT = ["spy_dev", "day_chg", "rally_vol", "pdep", "prun", "m", "sma200_dist", "close_pos"]
EXITS = ["EOD", "T+30m", "T+60m", "SL1%/TP2%", "VWAP_LOSS"]
RES = C.CLEAN_DIR.parent.parent / "results"
FROZEN = RES / "vwap_reclaim_frozen.json"


def month(con, sel, a, b) -> pl.DataFrame:
    con.register("sel", sel.filter(pl.col("date").is_between(a, b)).to_arrow())
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    bars = con.sql(f"""
        select b.ticker, b.date, s.sma200_dist, s.pc, b.minute_of_day m, b.open, b.high, b.low, b.close, b.volume,
               coalesce(b.vwap, b.close) vw
        from {src} b join sel s using (ticker, date)
        where b.session = 'rth' and b.date between '{a}' and '{b}'""").pl().sort("ticker", "date", "m")
    spy = con.sql(f"""select date, minute_of_day m, close spy, volume, coalesce(vwap, close) vw from {src}
                      where ticker = 'SPY' and session = 'rth' and date between '{a}' and '{b}'""").pl().sort("date", "m")
    spy = spy.with_columns(scv=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over("date")) \
        .with_columns(spy_dev=pl.col("spy") / pl.col("scv") - 1).select("date", "m", "spy", "spy_dev")
    g = ["ticker", "date"]
    bars = bars.with_columns(cv=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over(g),
                             nb=pl.int_range(1, pl.len() + 1).over(g))
    bars = bars.with_columns(below=pl.col("close") < pl.col("cv"), depth=(pl.col("cv") - pl.col("close")) / pl.col("cv"))
    bars = bars.with_columns(rid=(~pl.col("below")).cast(pl.Int32).cum_sum().over(g))
    bars = bars.with_columns(run=pl.col("below").cast(pl.Int32).cum_sum().over(g + ["rid"]),
                             mdep=pl.col("depth").cum_max().over(g + ["rid"]))
    bars = bars.with_columns(prun=pl.col("run").shift(1).over(g), pdep=pl.col("mdep").shift(1).over(g),
                             vol10=pl.col("volume").rolling_sum(10, min_samples=1).over(g),
                             avgvol=(pl.col("volume").cum_sum() / pl.col("nb")).shift(1).over(g))
    ev = bars.filter(pl.col("m").is_between(T0, T1), pl.col("prun") >= RUN, pl.col("pdep") >= DEPTH,
                     pl.col("close") > pl.col("cv") * 1.001).group_by(g, maintain_order=True).first()
    ev = ev.with_columns(entry=pl.col("close"),
                         close_pos=(pl.col("close") - pl.col("low")) / (pl.col("high") - pl.col("low")),
                         rally_vol=pl.col("vol10") / (10 * pl.col("avgvol")), day_chg=pl.col("close") / pl.col("pc") - 1) \
        .select("ticker", "date", pl.col("m").alias("em"), "entry", "close_pos", "rally_vol", "day_chg", "pdep",
                "prun", "sma200_dist")
    ev = ev.sort("em").join_asof(spy.rename({"m": "em"}).sort("em"), on="em", by="date", strategy="backward") \
        .with_row_index("eid")
    x = ev.select("eid", "ticker", "date", "em", "entry").join(
        bars.select("ticker", "date", "m", "high", "low", "close", "cv"), on=["ticker", "date"]).filter(pl.col("m") > pl.col("em"))
    agg = x.group_by("eid").agg(
        pl.col("close").last().alias("eod_px"), pl.col("m").max().alias("eod_m"),
        *[pl.col("close").filter(pl.col("m") <= pl.col("em") + k).last().alias(f"px{k}") for k in (30, 60)],
        *[pl.col("m").filter(pl.col("m") <= pl.col("em") + k).last().alias(f"m{k}") for k in (30, 60)],
        pl.col("m").filter(pl.col("low") <= pl.col("entry") * 0.99).first().alias("s1"),
        pl.col("m").filter(pl.col("high") >= pl.col("entry") * 1.02).first().alias("t2"),
        pl.col("m").filter(pl.col("close") < pl.col("cv") * 0.999).first().alias("vl_m"),
        pl.col("close").filter(pl.col("close") < pl.col("cv") * 0.999).first().alias("vl_px"))
    ev = ev.join(agg, on="eid", how="inner")
    sf = pl.col("s1").is_not_null() & (pl.col("t2").is_null() | (pl.col("s1") <= pl.col("t2")))
    tf = pl.col("t2").is_not_null() & (pl.col("s1").is_null() | (pl.col("t2") < pl.col("s1")))
    ev = ev.with_columns(**{
        "xp_EOD": pl.col("eod_px"), "xm_EOD": pl.col("eod_m"),
        "xp_T+30m": pl.col("px30"), "xm_T+30m": pl.col("m30"), "xp_T+60m": pl.col("px60"), "xm_T+60m": pl.col("m60"),
        "xp_SL1%/TP2%": pl.when(sf).then(pl.col("entry") * 0.99).when(tf).then(pl.col("entry") * 1.02).otherwise(pl.col("eod_px")),
        "xm_SL1%/TP2%": pl.when(sf).then(pl.col("s1")).when(tf).then(pl.col("t2")).otherwise(pl.col("eod_m")),
        "xp_VWAP_LOSS": pl.coalesce("vl_px", "eod_px"), "xm_VWAP_LOSS": pl.coalesce("vl_m", "eod_m")})
    sp = spy.select("date", "m", "spy")
    for e in EXITS:
        ev = ev.sort(f"xm_{e}").join_asof(sp.rename({"m": f"xm_{e}", "spy": f"spy_{e}"}).sort(f"xm_{e}"),
                                          on=f"xm_{e}", by="date", strategy="backward")
    cost = pl.when(pl.col("entry") >= 20).then(0.0006).otherwise(0.0012)
    ev = ev.with_columns(*[((pl.col(f"xp_{e}") / pl.col("entry") - 1) - (pl.col(f"spy_{e}") / pl.col("spy") - 1) - cost)
                           .alias(f"mn_{e}") for e in EXITS])
    return ev.with_columns(
        G1_MKT_STRONG=pl.col("spy_dev") > 0, G2_GREEN_DAY=pl.col("day_chg") > 0, G3_HIGH_RALLY_VOL=pl.col("rally_vol") > 1,
        G4_DEEP=pl.col("pdep") >= 0.01, G5_LONG_BELOW=pl.col("prun") >= 60, G6_AFTERNOON=pl.col("em") >= 780,
        G7_MILD_WEAKNESS=pl.col("sma200_dist") >= -0.10, G8_STRONG_CLOSE=pl.col("close_pos").fill_nan(0) >= 0.5,
        m=pl.col("em"))


def stat(t: pl.DataFrame, e: str) -> dict:
    t = t.filter(pl.col(f"mn_{e}").is_not_null())
    d = t.group_by("date").agg(pl.col(f"mn_{e}").mean().alias("x"))
    n = d.height
    return {"trades": t.height, "net_mn_bp": round(t[f"mn_{e}"].mean() * 1e4, 1) if t.height else None,
            "win": round((t[f"mn_{e}"] > 0).mean(), 3) if t.height else None,
            "t": round(d["x"].mean() / d["x"].std() * math.sqrt(n), 2) if n > 2 and d["x"].std() else None}


def build() -> None:
    sel = selection()
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    for per in ("explore", "validate", "holdout"):
        lo, hi = common.PERIODS[per]
        parts = []
        for a, b in _months(lo, hi):
            parts.append(month(con, sel, a, b))
            print(f"  {per} {a:%Y-%m}: {parts[-1].height} events", flush=True)
        pl.concat(parts).write_parquet(C.CLEAN_DIR / f"vwap_reclaim_{per}.parquet")


def train() -> None:
    t = pl.read_parquet(C.CLEAN_DIR / "vwap_reclaim_explore.parquet")
    rows = []
    for combo in [()] + [(f,) for f in FILTERS] + list(itertools.combinations(FILTERS, 2)):
        s = t.filter(pl.all_horizontal([pl.col(f) for f in combo])) if combo else t
        for e in EXITS:
            h1, h2 = s.filter(pl.col("date") < TRAIN_MID), s.filter(pl.col("date") >= TRAIN_MID)
            rows.append({"rule": " & ".join(combo) or "BASE", "exit": e, **stat(s, e),
                         "net_h1": round(h1[f"mn_{e}"].mean() * 1e4, 1) if h1.height else None,
                         "net_h2": round(h2[f"mn_{e}"].mean() * 1e4, 1) if h2.height else None})
    r = pl.DataFrame(rows, infer_schema_length=None)
    ok = r.filter(pl.col("rule") != "BASE", pl.col("trades") >= 1000, pl.col("net_h1") > 0, pl.col("net_h2") > 0) \
        .sort("t", descending=True)
    cand_a = ok.row(0, named=True) if ok.height else None
    months = sorted(t["date"].dt.truncate("1mo").unique().to_list())
    tr, tu = t.filter(pl.col("date") < months[10]), t.filter(pl.col("date") >= months[10])
    params = dict(objective="regression", learning_rate=0.03, num_leaves=15, min_data_in_leaf=300, lambda_l2=10.0,
                  feature_fraction=0.9, verbose=-1, num_threads=4, seed=7)
    best_b, models = None, {}
    for e in EXITS:
        trr = tr.filter(pl.col(f"mn_{e}").is_not_null())
        m = lgb.train(params, lgb.Dataset(trr.select(CONT).to_numpy(), trr[f"mn_{e}"].clip(-0.05, 0.05).to_numpy()), 300)
        p = m.predict(tu.select(CONT).to_numpy())
        thr = float(np.quantile(p, 0.8))
        st = stat(tu.filter(pl.Series(p >= thr)), e)
        models[e] = m
        if best_b is None or (st["t"] or -9) > (best_b["t"] or -9):
            best_b = {"exit": e, "threshold": thr, **st}
    models[best_b["exit"]].save_model(str(RES / "models" / "vwap_reclaim_B.txt"))
    FROZEN.write_text(json.dumps({"A": cand_a, "B": best_b}, indent=2, default=str))
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print("BASE:\n", r.filter(pl.col("rule") == "BASE"))
    print("Top 20 by t:\n", r.sort("t", descending=True, nulls_last=True).head(20))
    print(f"qualifying: {ok.height} of {r.height - len(EXITS)}")
    print("Candidate A:", cand_a)
    print("Candidate B:", best_b)
    (RES / "vwap_reclaim_train.md").write_text(
        f"# VWAP reclaim (long), TRAIN (explore)\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. Qualifying: {ok.height} of "
        f"{r.height - len(EXITS)}.\n\n**Candidate A:** {cand_a}\n\n**Candidate B:** {best_b}\n\n"
        + common.to_markdown(r.sort("t", descending=True, nulls_last=True)))
    common.log_variant("vwap_reclaim_train", {"variants": r.height})


def evaluate(per: str) -> None:
    f = json.loads(FROZEN.read_text())
    t = pl.read_parquet(C.CLEAN_DIR / f"vwap_reclaim_{per}.parquet")
    out = {"BASE " + e: stat(t, e) for e in EXITS}
    if f.get("A"):
        a = f["A"]
        out[f"A {a['rule']} / {a['exit']}"] = stat(t.filter(pl.all_horizontal([pl.col(c) for c in a["rule"].split(" & ")])), a["exit"])
    if f.get("B"):
        b = f["B"]
        p = lgb.Booster(model_file=str(RES / "models" / "vwap_reclaim_B.txt")).predict(t.select(CONT).to_numpy())
        out[f"B LightGBM / {b['exit']}"] = stat(t.filter(pl.Series(p >= b["threshold"])), b["exit"])
    passed = {k: bool((v["net_mn_bp"] or 0) > 0 and (v["t"] or 0) >= 2) for k, v in out.items() if not k.startswith("BASE")}
    for k, v in out.items():
        print(k, v)
    print("pass:", passed)
    (RES / f"vwap_reclaim_{per}.md").write_text(f"# VWAP reclaim (long): {per.upper()} {common.PERIODS[per]}\n\n```\n"
                                                + "\n".join(f"{k}: {v}" for k, v in out.items()) + f"\npass: {passed}\n```\n")
    common.log_variant("vwap_reclaim_eval", {"period": per, "pass": passed})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["build", "train", "validate", "holdout"])
    a = ap.parse_args()
    if a.step == "holdout" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Holdout locked.")
    {"build": build, "train": train, "validate": lambda: evaluate("validate"),
     "holdout": lambda: evaluate("holdout")}[a.step]()


if __name__ == "__main__":
    main()
