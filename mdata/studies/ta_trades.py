"""Trade rules for the level effects (results/ta_trades_plan.md).

Usage: python -m mdata.studies.ta_trades --period explore|validate|test
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import datetime

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .ta_levels import universe
from .ta_signals import PERIODS

COST = 0.0010
K = 5  # closes t .. t+4


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "open", "high", "low", "close_adj", "split_factor",
                                 "ret"]).filter(pl.col("ticker").is_in(universe()))
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "day_idx")
    sf = pl.col("split_factor")
    g = "ticker"
    d = d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"))
    d = d.with_columns(
        prev=pl.col("c").shift(1).over(g),
        hi252=pl.col("h").shift(1).rolling_max(252, min_samples=252).over(g),
        lo252=pl.col("l").shift(1).rolling_min(252, min_samples=252).over(g),
        **{f"c{k}": pl.col("c").shift(-k).over(g) for k in range(K + 1)},
        **{f"h{k}": pl.col("h").shift(-k).over(g) for k in range(K + 1)},
        **{f"l{k}": pl.col("l").shift(-k).over(g) for k in range(K + 1)},
        **{f"i{k}": pl.col("day_idx").shift(-k).over(g) for k in range(K + 1)})
    # equal-weight universe daily return index (for market-neutral excess)
    b = d.group_by("day_idx").agg(pl.col("ret").clip(-0.5, 1).mean().alias("br"),
                                  (pl.col("c") / pl.col("o") - 1).clip(-0.5, 1).mean().alias("bo")).sort("day_idx") \
        .with_columns(B=(1 + pl.col("br").fill_null(0)).log().cum_sum())
    return d.join(b.select("day_idx", "B"), on="day_idx", how="left"), b.select("day_idx", "B", "bo")


def cooldown(ev: pl.DataFrame, days: int = 10) -> pl.DataFrame:
    ev = ev.sort("ticker", "day_idx")
    keep, last = [], {}
    for i, (tk, di) in enumerate(ev.select("ticker", "day_idx").rows()):
        if tk in last and di - last[tk] <= days:
            continue
        last[tk] = di
        keep.append(i)
    return ev[keep]


def run_level(ev: pl.DataFrame, direction: int, confirm: bool) -> pl.DataFrame:
    """direction -1 = short at a high, +1 = long at a low. L in column 'L'."""
    L = ev["L"].to_numpy()
    o = ev["o"].to_numpy()
    if confirm:
        entry = ev["c0"].to_numpy()
        start = 1  # first close checked for the stop/exit is t+1
        start_idx = ev["day_idx"].to_numpy()
    else:
        entry = np.maximum(o, L) if direction == -1 else np.minimum(o, L)
        start = 0
        start_idx = ev["day_idx"].to_numpy()  # benchmark from the OPEN of the entry day (see stats)
    closes = np.stack([ev[f"c{k}"].to_numpy() for k in range(K + 1)], 1)
    idxs = np.stack([ev[f"i{k}"].to_numpy() for k in range(K + 1)], 1)
    n = len(ev)
    exit_px = np.full(n, np.nan)
    exit_idx = np.full(n, -1)
    stopped = np.zeros(n, dtype=bool)
    for k in range(start, start + K):
        ck = closes[:, k]
        todo = np.isnan(exit_px)
        stop = (ck > L * 1.01) if direction == -1 else (ck < L * 0.99)
        hit = todo & (stop | (k == start + K - 1)) & ~np.isnan(ck)
        exit_px[hit] = ck[hit]
        exit_idx[hit] = idxs[hit, k]
        stopped[hit & stop] = True
    r = direction * (exit_px / entry - 1)
    return ev.with_columns(r=pl.Series(r), exit_idx=pl.Series(exit_idx), start_idx=pl.Series(start_idx),
                           stopped=pl.Series(stopped), open_entry=pl.lit(not confirm)).filter(pl.col("r").is_not_nan())


def run_gap(ev: pl.DataFrame, bracket: bool) -> pl.DataFrame:
    o = ev["o"].to_numpy()
    tgt = ev["prev"].to_numpy()
    stop = o - (tgt - o)
    n = len(ev)
    exit_px = np.full(n, np.nan)
    exit_idx = np.full(n, -1)
    outcome = np.full(n, "", dtype=object)
    for k in range(K):
        hk, lk, ck = (ev[f"{x}{k}"].to_numpy() for x in ("h", "l", "c"))
        ik = ev[f"i{k}"].to_numpy()
        todo = np.isnan(exit_px) & ~np.isnan(ck)
        if bracket:
            s = todo & (lk <= stop)
            exit_px[s], exit_idx[s], outcome[s] = stop[s], ik[s], "stop"
            todo = todo & ~s
        t = todo & (hk >= tgt)
        exit_px[t], exit_idx[t], outcome[t] = tgt[t], ik[t], "target"
        todo = todo & ~t
        if k == K - 1:
            exit_px[todo], exit_idx[todo], outcome[todo] = ck[todo], ik[todo], "time"
    r = exit_px / o - 1
    return ev.with_columns(r=pl.Series(r), exit_idx=pl.Series(exit_idx), outcome=pl.Series(outcome.astype(str)),
                           start_idx=pl.col("day_idx"), open_entry=pl.lit(True)).filter(pl.col("r").is_not_nan())


def stats(t: pl.DataFrame, B: pl.DataFrame, direction: int, keys=None) -> pl.DataFrame:
    keys = keys or []
    # Benchmark aligned with the entry time: entries at the open (or intraday limit fills)
    # are hedged from the entry day's OPEN: (1 + open->close of day t) x close(t)->close(exit);
    # entries at the close are hedged from that close.
    t = t.join(B.rename({"day_idx": "start_idx", "B": "B0", "bo": "bo0"}), on="start_idx", how="left") \
        .join(B.select(pl.col("day_idx").alias("exit_idx"), pl.col("B").alias("B1")), on="exit_idx", how="left") \
        .with_columns(bench=pl.when(pl.col("open_entry"))
                      .then((1 + pl.col("bo0")) * (pl.col("B1") - pl.col("B0")).exp() - 1)
                      .otherwise((pl.col("B1") - pl.col("B0")).exp() - 1))
    t = t.with_columns(net=pl.col("r") - 2 * COST,
                       net_mn=pl.col("r") - direction * pl.col("bench") - 2 * COST,
                       month=pl.col("date").dt.truncate("1mo"))
    mo = t.group_by(keys + ["month"]).agg(pl.col("net_mn").mean().alias("m"), pl.col("net").mean().alias("mr"))
    tt = mo.group_by(keys).agg((pl.col("m").mean() / pl.col("m").std() * pl.len().sqrt()).round(2).alias("t_mn"),
                               (pl.col("mr").mean() / pl.col("mr").std() * pl.len().sqrt()).round(2).alias("t_raw"))
    a = t.group_by(keys).agg(pl.len().alias("trades"), (pl.col("net").mean() * 1e4).round(1).alias("net_bp"),
                             (pl.col("net_mn").mean() * 1e4).round(1).alias("net_mkt_neutral_bp"),
                             (pl.col("net").median() * 1e4).round(1).alias("median_bp"),
                             (pl.col("net") > 0).mean().round(3).alias("win"))
    return (a.join(tt, on=keys) if keys else pl.concat([a, tt], how="horizontal"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1, only for rules that passed validation).")
    lo, hi = PERIODS[a.period]
    d, B = load()
    d = d.filter(pl.col("date").is_between(lo, hi), pl.col("prev").is_not_null())
    rows, extra = [], []
    hi_touch = d.filter(pl.col("hi252").is_not_null(), pl.col("prev") <= pl.col("hi252") * 0.995,
                        pl.col("h") >= pl.col("hi252")).with_columns(L=pl.col("hi252"))
    lo_touch = d.filter(pl.col("lo252").is_not_null(), pl.col("prev") >= pl.col("lo252") * 1.005,
                        pl.col("l") <= pl.col("lo252")).with_columns(L=pl.col("lo252"))
    specs = {
        "H52_LIMIT": (-1, lambda: run_level(cooldown(hi_touch), -1, False)),
        "H52_CONFIRM": (-1, lambda: run_level(cooldown(hi_touch.filter(pl.col("c0") < pl.col("L"))), -1, True)),
        "L52_LIMIT": (1, lambda: run_level(cooldown(lo_touch), 1, False)),
        "L52_CONFIRM": (1, lambda: run_level(cooldown(lo_touch.filter(pl.col("c0") > pl.col("L"))), 1, True)),
    }
    gaps = cooldown(d.filter(pl.col("o") <= pl.col("prev") * 0.99)).with_columns(
        gap=pl.col("o") / pl.col("prev") - 1).with_columns(
        size=pl.when(pl.col("gap") > -0.02).then(pl.lit("1-2%")).when(pl.col("gap") > -0.04).then(pl.lit("2-4%"))
        .otherwise(pl.lit(">=4%")))
    specs["GAPDN_TARGET"] = (1, lambda: run_gap(gaps, False))
    specs["GAPDN_BRACKET"] = (1, lambda: run_gap(gaps, True))
    for name, (dr, fn) in specs.items():
        if a.only and name not in a.only:
            continue
        t = fn()
        s = stats(t, B, dr).with_columns(rule=pl.lit(name))
        if "stopped" in t.columns:
            s = s.with_columns(stopped=pl.lit(round(t["stopped"].mean(), 3)))
        if "outcome" in t.columns:
            s = s.with_columns(target_hit=pl.lit(round((t["outcome"] == "target").mean(), 3)))
            extra.append(stats(t, B, dr, ["size"]).with_columns(rule=pl.lit(name)))
        rows.append(s)
    r = pl.concat(rows, how="diagonal_relaxed").select("rule", pl.exclude("rule"))
    r = r.with_columns(pass_this_period=(pl.col("net_mkt_neutral_bp") > 0) & (pl.col("t_mn") >= 2))
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(240)
    print(f"{a.period} {lo}..{hi}")
    print(r)
    md = [f"# Level trades: {a.period} ({lo} .. {hi})\n", f"Generated {datetime.now():%Y-%m-%d %H:%M}. Net of 10 bp "
          "per side; market-neutral = minus the equal-weight universe over the same window; t on monthly clusters.\n",
          common.to_markdown(r)]
    if extra:
        e = pl.concat(extra).select("rule", pl.exclude("rule")).sort("rule", "size")
        print(e)
        md += ["\n## Gap-down trades by gap size (information only)\n", common.to_markdown(e)]
    (common.RESULTS_DIR / f"ta_trades_{a.period}.md").write_text("\n".join(md))
    common.log_variant("ta_trades", {"period": a.period, "rules": list(specs)})
    print(f"wrote results/ta_trades_{a.period}.md")


if __name__ == "__main__":
    main()
