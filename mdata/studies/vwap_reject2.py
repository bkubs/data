"""VWAP rejection, refinement round (results/vwap_reject2_plan.md).

  python -m mdata.studies.vwap_reject2 build --periods explore validate holdout
  python -m mdata.studies.vwap_reject2 train
  python -m mdata.studies.vwap_reject2 validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.vwap_reject2 holdout
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
from datetime import date, datetime

import duckdb
import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from . import common
from .orb import _months
from .vwap_reject import DEPTH, RUN, T0, T1

FILTERS = ["F1_MKT_WEAK", "F2_RED_DAY", "F3_LOW_RALLY_VOL", "F4_DEEP", "F5_LONG_BELOW", "F6_AFTERNOON",
           "F7_DOWNTREND", "F8_WICK"]
CONT = ["spy_dev", "day_chg", "rally_vol", "pdep", "prun", "m", "sma200_dist", "wick"]
EXITS = ["EOD", "SL1%/TP2%", "BAR_HIGH/2R"]
TRAIN_MID = date(2025, 7, 16)
FROZEN = C.CLEAN_DIR.parent.parent / "results" / "vwap_reject2_frozen.json"


def selection() -> pl.DataFrame:
    dl = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "close_adj"]).sort("ticker", "date")
    c = pl.col("close_adj")
    dl = dl.with_columns(s200=c.rolling_mean(200, min_samples=200).over("ticker"),
                         s50=c.rolling_mean(50, min_samples=50).over("ticker")).with_columns(
        sma200_dist=(c / pl.col("s200") - 1).shift(1).over("ticker"),
        below50=(c < pl.col("s50")).shift(1).over("ticker"))
    d = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "universe_equity", "prev_close_raw_today", "adv20"])
    d = d.filter(pl.col("universe_equity"), pl.col("prev_close_raw_today") >= 10, pl.col("adv20") >= 2e7)
    return d.join(dl.select("ticker", "date", "sma200_dist", "below50"), on=["ticker", "date"]) \
        .filter(pl.col("sma200_dist") < 0).select("ticker", "date", "sma200_dist", "below50",
                                                  pl.col("prev_close_raw_today").alias("pc"))


def month(con, sel, a, b) -> pl.DataFrame:
    con.register("sel", sel.filter(pl.col("date").is_between(a, b)).to_arrow())
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    bars = con.sql(f"""
        select b.ticker, b.date, s.sma200_dist, s.below50, s.pc, b.minute_of_day m, b.open, b.high, b.low, b.close,
               b.volume, coalesce(b.vwap, b.close) vw
        from {src} b join sel s using (ticker, date)
        where b.session = 'rth' and b.date between '{a}' and '{b}'""").pl().sort("ticker", "date", "m")
    spy = con.sql(f"""select date, minute_of_day m, close spy, volume, coalesce(vwap, close) vw from {src}
                      where ticker = 'SPY' and session = 'rth' and date between '{a}' and '{b}'""").pl().sort("date", "m")
    spy = spy.with_columns(scv=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over("date")) \
        .with_columns(spy_dev=pl.col("spy") / pl.col("scv") - 1).select("date", "m", "spy", "spy_dev")
    g = ["ticker", "date"]
    bars = bars.with_columns(cv=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over(g),
                             nb=pl.int_range(1, pl.len() + 1).over(g),
                             day_open=pl.col("open").first().over(g))
    bars = bars.with_columns(below=pl.col("close") < pl.col("cv"), depth=(pl.col("cv") - pl.col("close")) / pl.col("cv"))
    bars = bars.with_columns(rid=(~pl.col("below")).cast(pl.Int32).cum_sum().over(g))
    bars = bars.with_columns(run=pl.col("below").cast(pl.Int32).cum_sum().over(g + ["rid"]),
                             mdep=pl.col("depth").cum_max().over(g + ["rid"]))
    bars = bars.with_columns(prun=pl.col("run").shift(1).over(g), pdep=pl.col("mdep").shift(1).over(g),
                             pcv=pl.col("cv").shift(1).over(g),
                             vol10=pl.col("volume").rolling_sum(10, min_samples=1).shift(1).over(g),
                             avgvol=(pl.col("volume").cum_sum() / pl.col("nb")).shift(1).over(g))
    ev = bars.filter(pl.col("m").is_between(T0, T1), pl.col("prun") >= RUN, pl.col("pdep") >= DEPTH,
                     pl.col("high") >= pl.col("pcv")).group_by(g, maintain_order=True).first()
    ev = ev.filter(pl.col("close") < pl.col("cv")).with_columns(
        entry=pl.col("close"), wick=(pl.col("high") - pl.col("close")) / (pl.col("high") - pl.col("low")),
        rally_vol=pl.col("vol10") / (10 * pl.col("avgvol")), day_chg=pl.col("close") / pl.col("pc") - 1,
        bar_high=pl.col("high")).select("ticker", "date", pl.col("m").alias("em"), "entry", "bar_high", "wick",
                                        "rally_vol", "day_chg", "pdep", "prun", "sma200_dist", "below50")
    ev = ev.sort("em").join_asof(spy.rename({"m": "em"}).sort("em"), on="em", by="date", strategy="backward")
    ev = ev.with_row_index("eid")
    x = ev.select("eid", "ticker", "date", "em", "entry", "bar_high").join(
        bars.select("ticker", "date", "m", "high", "low", "close"), on=["ticker", "date"]).filter(pl.col("m") > pl.col("em"))
    stop_bh = pl.col("bar_high") * 1.0005
    tgt_bh = pl.col("entry") - 2 * (stop_bh - pl.col("entry"))
    agg = x.group_by("eid").agg(
        pl.col("close").last().alias("eod_px"), pl.col("m").max().alias("eod_m"),
        pl.col("m").filter(pl.col("high") >= pl.col("entry") * 1.01).first().alias("s1"),
        pl.col("m").filter(pl.col("low") <= pl.col("entry") * 0.98).first().alias("t2"),
        pl.col("m").filter(pl.col("high") >= stop_bh).first().alias("sb"),
        pl.col("m").filter(pl.col("low") <= tgt_bh).first().alias("tb"))
    ev = ev.join(agg, on="eid", how="inner")

    def resolve(sm, tm, sp, tp):
        sf = pl.col(sm).is_not_null() & (pl.col(tm).is_null() | (pl.col(sm) <= pl.col(tm)))
        tf = pl.col(tm).is_not_null() & (pl.col(sm).is_null() | (pl.col(tm) < pl.col(sm)))
        return (pl.when(sf).then(sp).when(tf).then(tp).otherwise(pl.col("eod_px")),
                pl.when(sf).then(pl.col(sm)).when(tf).then(pl.col(tm)).otherwise(pl.col("eod_m")))
    p1, m1 = resolve("s1", "t2", pl.col("entry") * 1.01, pl.col("entry") * 0.98)
    pb, mb = resolve("sb", "tb", stop_bh, tgt_bh)
    ev = ev.with_columns(**{"xp_EOD": pl.col("eod_px"), "xm_EOD": pl.col("eod_m"),
                            "xp_SL1%/TP2%": p1, "xm_SL1%/TP2%": m1, "xp_BAR_HIGH/2R": pb, "xm_BAR_HIGH/2R": mb})
    sp = spy.select("date", "m", "spy")
    for e in EXITS:
        ev = ev.sort(f"xm_{e}").join_asof(sp.rename({"m": f"xm_{e}", "spy": f"spy_{e}"}).sort(f"xm_{e}"),
                                          on=f"xm_{e}", by="date", strategy="backward")
    cost = pl.when(pl.col("entry") >= 20).then(0.0006).otherwise(0.0012)
    ev = ev.with_columns(*[(-(pl.col(f"xp_{e}") / pl.col("entry") - 1) + (pl.col(f"spy_{e}") / pl.col("spy") - 1) - cost)
                           .alias(f"mn_{e}") for e in EXITS])
    return ev.with_columns(
        F1_MKT_WEAK=pl.col("spy_dev") < 0, F2_RED_DAY=pl.col("day_chg") < 0, F3_LOW_RALLY_VOL=pl.col("rally_vol") < 1,
        F4_DEEP=pl.col("pdep") >= 0.01, F5_LONG_BELOW=pl.col("prun") >= 60, F6_AFTERNOON=pl.col("em") >= 780,
        F7_DOWNTREND=(pl.col("sma200_dist") <= -0.10) & pl.col("below50").fill_null(False),
        F8_WICK=pl.col("wick").fill_nan(0) >= 0.5, m=pl.col("em"))


def build(periods) -> None:
    sel = selection()
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    for per in periods:
        lo, hi = common.PERIODS[per]
        parts = []
        for a, b in _months(lo, hi):
            parts.append(month(con, sel, a, b))
            print(f"  {per} {a:%Y-%m}: {parts[-1].height} events", flush=True)
        pl.concat(parts).write_parquet(C.CLEAN_DIR / f"vwap_reject2_{per}.parquet")


def stat(t: pl.DataFrame, e: str) -> dict:
    d = t.group_by("date").agg(pl.col(f"mn_{e}").mean().alias("x"))
    n = d.height
    return {"trades": t.height, "net_mn_bp": round(t[f"mn_{e}"].mean() * 1e4, 1),
            "win": round((t[f"mn_{e}"] > 0).mean(), 3),
            "t": round(d["x"].mean() / d["x"].std() * math.sqrt(n), 2) if n > 2 and d["x"].std() else None}


def train() -> None:
    t = pl.read_parquet(C.CLEAN_DIR / "vwap_reject2_explore.parquet")
    rows = [{"rule": "BASE (no filter)", "exit": e, **stat(t, e)} for e in EXITS]
    combos = [(f,) for f in FILTERS] + list(itertools.combinations(FILTERS, 2))
    for combo in combos:
        s = t.filter(pl.all_horizontal([pl.col(f) for f in combo]))
        for e in EXITS:
            h1, h2 = s.filter(pl.col("date") < TRAIN_MID), s.filter(pl.col("date") >= TRAIN_MID)
            rows.append({"rule": " & ".join(combo), "exit": e, **stat(s, e),
                         "net_h1": round(h1[f"mn_{e}"].mean() * 1e4, 1) if h1.height else None,
                         "net_h2": round(h2[f"mn_{e}"].mean() * 1e4, 1) if h2.height else None})
    r = pl.DataFrame(rows, infer_schema_length=None)
    ok = r.filter(pl.col("trades") >= 1000, pl.col("net_h1") > 0, pl.col("net_h2") > 0).sort("t", descending=True)
    cand_a = ok.row(0, named=True) if ok.height else None
    # candidate B: LightGBM, months 1-10 train, months 11-15 choose threshold + exit
    months = sorted(t["date"].dt.truncate("1mo").unique().to_list())
    cut = months[10]
    tr, tu = t.filter(pl.col("date") < cut), t.filter(pl.col("date") >= cut)
    X = lambda df: df.select(CONT).to_numpy()  # noqa: E731
    params = dict(objective="regression", learning_rate=0.03, num_leaves=15, min_data_in_leaf=300, lambda_l2=10.0,
                  feature_fraction=0.9, verbose=-1, num_threads=4, seed=7)
    best_b = None
    models = {}
    for e in EXITS:
        m = lgb.train(params, lgb.Dataset(X(tr), tr[f"mn_{e}"].clip(-0.05, 0.05).to_numpy()), 300)
        p = m.predict(X(tu))
        thr = float(np.quantile(p, 0.8))
        sel = tu.filter(pl.Series(p >= thr))
        st = stat(sel, e)
        models[e] = (m, thr)
        if best_b is None or (st["t"] or -9) > (best_b["t"] or -9):
            best_b = {"exit": e, "threshold": thr, **st}
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print("BASE:\n", r.filter(pl.col("rule") == "BASE (no filter)"))
    print("Top 20 train variants by t (all):\n", r.sort("t", descending=True).head(20))
    print(f"qualifying (>=1000 trades, positive in both halves): {ok.height} of {r.height - 3}")
    print("Candidate A:", cand_a)
    print("Candidate B (LightGBM, top 20% on train months 11-15):", best_b)
    frozen = {"A": cand_a, "B": {k: v for k, v in best_b.items()}}
    if best_b:
        models[best_b["exit"]][0].save_model(str(C.CLEAN_DIR.parent.parent / "results" / "models" / "vwap_reject2_B.txt"))
    FROZEN.write_text(json.dumps(frozen, indent=2, default=str))
    md = ["# VWAP rejection refinement: TRAIN (explore 2024-12 .. 2026-02)\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Market-neutral net per trade (bp); t on daily clusters.\n",
          f"Qualifying variants (>= 1,000 trades, positive in both train halves): {ok.height} of {r.height - 3}.\n",
          f"\n**Candidate A:** {cand_a}\n\n**Candidate B:** {best_b}\n",
          "\n## All variants, sorted by t\n", common.to_markdown(r.sort("t", descending=True))]
    (common.RESULTS_DIR / "vwap_reject2_train.md").write_text("\n".join(md))
    common.log_variant("vwap_reject2_train", {"variants": r.height, "candidates": ["A", "B"]})


def evaluate(per: str) -> None:
    f = json.loads(FROZEN.read_text())
    t = pl.read_parquet(C.CLEAN_DIR / f"vwap_reject2_{per}.parquet")
    out = {"BASE": {e: stat(t, e) for e in EXITS}}
    if f.get("A"):
        a = f["A"]
        combo = a["rule"].split(" & ")
        out["A " + a["rule"] + " / " + a["exit"]] = stat(t.filter(pl.all_horizontal([pl.col(c) for c in combo])), a["exit"])
    if f.get("B"):
        b = f["B"]
        m = lgb.Booster(model_file=str(C.CLEAN_DIR.parent.parent / "results" / "models" / "vwap_reject2_B.txt"))
        p = m.predict(t.select(CONT).to_numpy())
        out["B LightGBM / " + b["exit"]] = stat(t.filter(pl.Series(p >= b["threshold"])), b["exit"])
    for k, v in out.items():
        print(k, v)
    passed = {k: (v.get("net_mn_bp", 0) > 0 and (v.get("t") or 0) >= 2) for k, v in out.items() if k != "BASE"}
    print("pass:", passed)
    (common.RESULTS_DIR / f"vwap_reject2_{per}.md").write_text(
        f"# VWAP rejection refinement: {per.upper()} {common.PERIODS[per]}\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. "
        f"Frozen candidates from TRAIN.\n\n```\n" + "\n".join(f"{k}: {v}" for k, v in out.items())
        + f"\npass: {passed}\n```\n")
    common.log_variant("vwap_reject2_eval", {"period": per, "pass": passed})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["build", "train", "validate", "holdout"])
    ap.add_argument("--periods", nargs="+", default=["explore", "validate", "holdout"])
    a = ap.parse_args()
    if a.step == "build":
        build(a.periods)
    elif a.step == "train":
        train()
    elif a.step == "validate":
        evaluate("validate")
    else:
        if os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
            raise SystemExit("Holdout locked.")
        evaluate("holdout")


if __name__ == "__main__":
    main()
