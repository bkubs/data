"""VWAP rejection in weak stocks (results/vwap_reject_plan.md).

Usage: python -m mdata.studies.vwap_reject [--periods explore validate]
       I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.vwap_reject --periods holdout
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import datetime

import duckdb
import numpy as np
import polars as pl

from .. import config as C
from . import common
from .orb import _months

RUN, DEPTH, T0, T1 = 30, 0.005, 600, 900  # 30 bars below, 0.5% deep, entries 10:00-15:00
SLTP = [(0.005, 0.005), (0.005, 0.010), (0.010, 0.010), (0.010, 0.020)]
TIMES = [15, 30, 60]


def selection() -> pl.DataFrame:
    dl = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "close_adj"]).sort("ticker", "date")
    dl = dl.with_columns(sma=pl.col("close_adj").rolling_mean(200, min_samples=200).over("ticker")).with_columns(
        weak_prev=(pl.col("close_adj") < pl.col("sma")).shift(1).over("ticker"),
        has=pl.col("sma").shift(1).over("ticker").is_not_null())
    d = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "universe_equity", "prev_close_raw_today", "adv20"])
    d = d.filter(pl.col("universe_equity"), pl.col("prev_close_raw_today") >= 10, pl.col("adv20") >= 2e7)
    return d.join(dl.filter(pl.col("has")).select("ticker", "date", "weak_prev"), on=["ticker", "date"], how="inner") \
        .select("ticker", "date", pl.when(pl.col("weak_prev")).then(pl.lit("WEAK")).otherwise(pl.lit("STRONG")).alias("group"))


def month(con, sel: pl.DataFrame, a, b, rng) -> tuple[pl.DataFrame, pl.DataFrame]:
    s = sel.filter(pl.col("date").is_between(a, b))
    con.register("sel", s.to_arrow())
    bars = con.sql(f"""
        select b.ticker, b.date, s."group" grp, b.minute_of_day m, b.open, b.high, b.low, b.close,
               b.volume, coalesce(b.vwap, b.close) vw
        from read_parquet('{C.BARS_1M_DIR}/*.parquet') b join sel s using (ticker, date)
        where b.session = 'rth' and b.date between '{a}' and '{b}'""").pl().sort("ticker", "date", "m")
    spy = con.sql(f"""select date, minute_of_day m, close spy from read_parquet('{C.BARS_1M_DIR}/*.parquet')
                      where ticker = 'SPY' and session = 'rth' and date between '{a}' and '{b}'""").pl().sort("date", "m")
    g = ["ticker", "date"]
    bars = bars.with_columns(cv=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over(g))
    bars = bars.with_columns(below=pl.col("close") < pl.col("cv"),
                             depth=(pl.col("cv") - pl.col("close")) / pl.col("cv"))
    bars = bars.with_columns(rid=(~pl.col("below")).cast(pl.Int32).cum_sum().over(g))
    bars = bars.with_columns(run=pl.col("below").cast(pl.Int32).cum_sum().over(g + ["rid"]),
                             mdep=pl.col("depth").cum_max().over(g + ["rid"]))
    bars = bars.with_columns(prun=pl.col("run").shift(1).over(g), pdep=pl.col("mdep").shift(1).over(g),
                             pcv=pl.col("cv").shift(1).over(g),
                             lod_before=pl.col("low").cum_min().shift(1).over(g))
    touch = bars.filter(pl.col("m").is_between(T0, T1), pl.col("prun") >= RUN, pl.col("pdep") >= DEPTH,
                        pl.col("high") >= pl.col("pcv")).group_by(g, maintain_order=True).first()
    ev = []
    e1 = touch.with_columns(entry=pl.max_horizontal("open", "pcv"), entry_type=pl.lit("E1_TOUCH"))
    e2 = touch.filter(pl.col("close") < pl.col("cv")).with_columns(entry=pl.col("close"), entry_type=pl.lit("E2_REJECT"))
    ev = pl.concat([e1, e2]).select("ticker", "date", "grp", "entry_type", pl.col("m").alias("em"), "entry", "lod_before")
    # random-entry baseline on the same WEAK ticker-days as the E2 events
    rb = e2.filter(pl.col("grp") == "WEAK").select("ticker", "date", "grp")
    rb = rb.with_columns(em=pl.Series(rng.integers(T0, T1 + 1, rb.height)).cast(pl.Int16))
    after = bars.select("ticker", "date", "m", "high", "low", "close", "cv")
    rb = rb.sort("em").join_asof(after.sort("m").rename({"m": "em"}), on="em", by=["ticker", "date"],
                                 strategy="backward").select("ticker", "date", "grp", "em",
                                                             pl.col("close").alias("entry")).with_columns(
        entry_type=pl.lit("RANDOM"), lod_before=pl.lit(None, pl.Float64))
    ev = pl.concat([ev, rb.select(ev.columns)], how="vertical_relaxed").with_row_index("eid")
    x = ev.join(after, on=["ticker", "date"]).filter(pl.col("m") > pl.col("em"))
    cols = [pl.col("close").last().alias("eod_px"), pl.col("m").max().alias("eod_m")]
    for k in TIMES:
        cols.append(pl.col("close").filter(pl.col("m") <= pl.col("em") + k).last().alias(f"px_{k}"))
        cols.append(pl.col("m").filter(pl.col("m") <= pl.col("em") + k).last().alias(f"m_{k}"))
    rc = pl.col("close") > pl.col("cv") * 1.001
    cols += [pl.col("m").filter(rc).first().alias("rc_m"), pl.col("close").filter(rc).first().alias("rc_px")]
    for s_ in sorted({x for x, _ in SLTP}):
        cols.append(pl.col("m").filter(pl.col("high") >= pl.col("entry") * (1 + s_)).first().alias(f"sm_{s_}"))
    for t_ in sorted({y for _, y in SLTP}):
        cols.append(pl.col("m").filter(pl.col("low") <= pl.col("entry") * (1 - t_)).first().alias(f"tm_{t_}"))
    cols += [pl.col("m").filter(pl.col("low") <= pl.col("lod_before")).first().alias("lod_m")]
    agg = x.group_by("eid").agg(cols)
    ev = ev.join(agg, on="eid", how="inner")
    # resolve exits -> (exit price, exit minute)
    out = []
    def add(name, px, mm):
        out.append(ev.select("eid", "ticker", "date", "grp", "entry_type", "em", "entry",
                             pl.lit(name).alias("exit"), px.alias("xp"), mm.alias("xm")))
    add("EOD", pl.col("eod_px"), pl.col("eod_m"))
    for k in TIMES:
        add(f"T+{k}m", pl.col(f"px_{k}"), pl.col(f"m_{k}"))
    add("VWAP_RECLAIM", pl.coalesce("rc_px", "eod_px"), pl.coalesce("rc_m", "eod_m"))
    for s_, t_ in SLTP:
        sm, tm = pl.col(f"sm_{s_}"), pl.col(f"tm_{t_}")
        stop_first = sm.is_not_null() & (tm.is_null() | (sm <= tm))
        tgt_first = tm.is_not_null() & (sm.is_null() | (tm < sm))
        px = pl.when(stop_first).then(pl.col("entry") * (1 + s_)).when(tgt_first).then(pl.col("entry") * (1 - t_)) \
            .otherwise(pl.col("eod_px"))
        mm = pl.when(stop_first).then(sm).when(tgt_first).then(tm).otherwise(pl.col("eod_m"))
        add(f"SL{s_ * 100:g}%/TP{t_ * 100:g}%", px, mm)
    sm, tm = pl.col("sm_0.005"), pl.col("lod_m")
    stop_first = sm.is_not_null() & (tm.is_null() | (sm <= tm))
    tgt_first = tm.is_not_null() & (sm.is_null() | (tm < sm))
    add("LOD_TARGET/SL0.5%", pl.when(stop_first).then(pl.col("entry") * 1.005).when(tgt_first).then(pl.col("lod_before"))
        .otherwise(pl.col("eod_px")), pl.when(stop_first).then(sm).when(tgt_first).then(tm).otherwise(pl.col("eod_m")))
    t = pl.concat(out).filter(pl.col("xp").is_not_null())
    if t.filter(pl.col("entry_type") == "RANDOM").height:
        t = t.filter((pl.col("entry_type") != "RANDOM") | (pl.col("exit") == "EOD"))
    sp = spy.rename({"m": "k"})
    t = t.sort("em").join_asof(sp.rename({"k": "em", "spy": "spy0"}).sort("em"), on="em", by="date", strategy="backward") \
        .sort("xm").join_asof(sp.rename({"k": "xm", "spy": "spy1"}).sort("xm"), on="xm", by="date", strategy="backward")
    return t, ev.select("eid")


def summarize(t: pl.DataFrame, keys) -> pl.DataFrame:
    cost = pl.when(pl.col("entry") >= 20).then(0.0003).otherwise(0.0006)
    t = t.with_columns(r=-(pl.col("xp") / pl.col("entry") - 1), spr=pl.col("spy1") / pl.col("spy0") - 1)
    t = t.with_columns(net=pl.col("r") - 2 * cost, net_mn=pl.col("r") + pl.col("spr") - 2 * cost,
                       mins=pl.col("xm") - pl.col("em"))
    dly = t.group_by(keys + ["date"]).agg(pl.col("net_mn").mean().alias("d"))
    tt = dly.group_by(keys).agg((pl.col("d").mean() / pl.col("d").std() * pl.len().sqrt()).round(2).alias("t_mn"),
                                pl.len().alias("days"))
    a = t.group_by(keys).agg(pl.len().alias("trades"), (pl.col("r").mean() * 1e4).round(1).alias("gross_bp"),
                             (pl.col("net").mean() * 1e4).round(1).alias("net_bp"),
                             (pl.col("net_mn").mean() * 1e4).round(1).alias("net_mkt_neutral_bp"),
                             (pl.col("net") > 0).mean().round(3).alias("win"),
                             pl.col("mins").median().alias("median_hold_min"))
    return a.join(tt, on=keys).sort(keys)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--periods", nargs="+", default=["explore", "validate"])
    a = ap.parse_args()
    if "holdout" in a.periods and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Holdout is locked (I_UNDERSTAND_HOLDOUT=1, only if the primary passes).")
    sel = selection()
    con = duckdb.connect()
    con.sql("set memory_limit='8GB'")
    rng = np.random.default_rng(7)
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(240)
    md = ["# VWAP rejection in weak stocks\n", f"Generated {datetime.now():%Y-%m-%d %H:%M}. Short; net of 3-6 bp per side; "
          "market-neutral = plus SPY's move over the same minutes; t on daily clusters. PRIMARY = WEAK, E2_REJECT, EOD.\n"]
    for per in a.periods:
        lo, hi = common.PERIODS[per]
        parts = []
        for m0, m1 in _months(lo, hi):
            t, _ = month(con, sel, m0, m1, rng)
            parts.append(t)
            print(f"  {per} {m0:%Y-%m}: {t.filter(pl.col('exit') == 'EOD').height} trades (all entry types)", flush=True)
        t = pl.concat(parts)
        t.write_parquet(C.CLEAN_DIR / f"vwap_reject_{per}.parquet")
        s = summarize(t, ["grp", "entry_type", "exit"])
        prim = s.filter(pl.col("grp") == "WEAK", pl.col("entry_type") == "E2_REJECT", pl.col("exit") == "EOD")
        rnd = s.filter(pl.col("entry_type") == "RANDOM")
        print(f"\n== {per} {lo}..{hi}\n", s)
        print("PRIMARY:", prim.to_dicts(), "\nRANDOM baseline:", rnd.to_dicts())
        md += [f"\n## {per} ({lo} .. {hi})\n", "**Primary:** " + str(prim.to_dicts()) + "\n\n**Random-entry baseline "
               "(same weak ticker-days, EOD):** " + str(rnd.to_dicts()) + "\n", common.to_markdown(s)]
    (common.RESULTS_DIR / f"vwap_reject_{'_'.join(a.periods)}.md").write_text("\n".join(md))
    common.log_variant("vwap_reject", {"periods": a.periods, "run": RUN, "depth": DEPTH, "sltp": SLTP})
    print("written")


if __name__ == "__main__":
    main()
