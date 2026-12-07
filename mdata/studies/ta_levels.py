"""Support/resistance levels vs. placebo levels (results/ta_plan.md, part 1, daily).

Indicators: ROUND, HIGH52/LOW52, SWING20, PRIORDAY, FIB, GAPFILL.
Usage: python -m mdata.studies.ta_levels
"""
from __future__ import annotations

import math
from datetime import date, datetime

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .sma_respect import HI, LO, MID, norm_sf

A, T, B, HOLD, COOL = 0.005, 0.0025, 0.01, 5, 10


def universe() -> list[str]:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "close", "adv20"]) \
        .filter(pl.col("date").is_between(LO, HI))
    p = d.group_by("ticker").agg(pl.col("close").median().alias("m"), pl.col("close").last().alias("l"),
                                 pl.col("adv20").median().alias("a"), pl.len().alias("n")) \
        .filter(pl.col("m") > 50, pl.col("l") > 50, pl.col("a") >= 5e6, pl.col("n") >= 500)
    return p["ticker"].to_list()


def load(tickers) -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "open", "close", "high", "low", "close_adj",
                                 "split_factor", "vol60"]).filter(pl.col("ticker").is_in(tickers))
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "day_idx")
    sf = pl.col("split_factor")
    g = "ticker"
    d = d.with_columns(h=pl.col("high") * sf, l=pl.col("low") * sf, o=pl.col("open") * sf)
    d = d.with_columns(
        prev=pl.col("close_adj").shift(1).over(g), prev_raw=pl.col("close").shift(1).over(g),
        fmin=pl.col("close_adj").reverse().rolling_min(HOLD, min_samples=HOLD).reverse().over(g),
        fmax=pl.col("close_adj").reverse().rolling_max(HOLD, min_samples=HOLD).reverse().over(g),
        fmin_raw=pl.col("close").reverse().rolling_min(HOLD, min_samples=HOLD).reverse().over(g),
        fmax_raw=pl.col("close").reverse().rolling_max(HOLD, min_samples=HOLD).reverse().over(g),
        split_ok=(sf.shift(-(HOLD - 1)).over(g) == sf) & (sf.shift(1).over(g) == sf),
        hi252=pl.col("h").shift(1).rolling_max(252, min_samples=252).over(g),
        lo252=pl.col("l").shift(1).rolling_min(252, min_samples=252).over(g),
        hi20=pl.col("h").shift(1).rolling_max(20, min_samples=20).over(g),
        lo20=pl.col("l").shift(1).rolling_min(20, min_samples=20).over(g),
        pdh=pl.col("h").shift(1).over(g), pdl=pl.col("l").shift(1).over(g),
        month=pl.col("date").dt.truncate("1mo"),
        half=pl.when(pl.col("date") < MID).then(1).otherwise(2),
    )
    return add_fib(d)


def add_fib(d: pl.DataFrame) -> pl.DataFrame:
    """60-day swing (prior 60 closes): direction from the order of max and min."""
    out = []
    for (_,), g in d.group_by("ticker", maintain_order=True):
        c = g["close_adj"].to_numpy()
        n = len(c)
        hi = np.full(n, np.nan)
        lo = np.full(n, np.nan)
        up = np.zeros(n, dtype=bool)
        if n > 61:
            from numpy.lib.stride_tricks import sliding_window_view
            w = sliding_window_view(c[:-1], 60)  # windows ending at t-1 for t = 60..n-1
            im, ii = w.argmax(1), w.argmin(1)
            hi[60:] = w.max(1)
            lo[60:] = w.min(1)
            up[60:] = im > ii
        out.append(g.with_columns(sw_hi=pl.Series(hi), sw_lo=pl.Series(lo), sw_up=pl.Series(up)))
    d = pl.concat(out).with_columns(pl.col("sw_hi").fill_nan(None), pl.col("sw_lo").fill_nan(None))
    return d.with_columns(sw_ok=(pl.col("sw_hi") / pl.col("sw_lo") - 1) >= 0.10)


def round_level(side: str, shift: float) -> pl.Expr:
    p = pl.col("prev_raw")
    step = pl.when(p < 200).then(10.0).when(p < 1000).then(50.0).otherwise(100.0)
    base = shift * step
    if side == "support":  # highest grid level below the prior close
        return ((p - base) / step).floor() * step + base
    return ((p - base) / step).ceil() * step + base


def families() -> dict:
    """name -> list of (side, variant, real?, level expr, raw?, extra filter)"""
    f = {}
    f["ROUND"] = [(s, f"shift{k}", k == 0, round_level(s, k), True, None)
                  for s in ("support", "resistance") for k in (0, 0.23, 0.41, 0.67, 0.83)]
    mult = lambda col, offs: [(1 + o, f"x{1 + o:.3f}") for o in offs]  # noqa: E731
    for name, sup, res, offs in (("HIGH52_LOW52", "lo252", "hi252", (0.02, 0.03, 0.04)),
                                 ("SWING20", "lo20", "hi20", (0.02, 0.03, 0.04)),
                                 ("PRIORDAY", "pdl", "pdh", (0.01, 0.015, 0.02))):
        rows = []
        for s, col in (("support", sup), ("resistance", res)):
            rows.append((s, "real", True, pl.col(col), False, None))
            for o in offs:
                for sg in (1, -1):
                    rows.append((s, f"x{1 + sg * o:.3f}", False, pl.col(col) * (1 + sg * o), False, None))
        f[name] = rows
    fib = []
    for r, real in ((0.382, True), (0.5, True), (0.618, True), (0.30, False), (0.44, False), (0.56, False), (0.70, False)):
        rng = pl.col("sw_hi") - pl.col("sw_lo")
        fib.append(("support", f"r{r}", real, pl.col("sw_hi") - r * rng, False, pl.col("sw_up") & pl.col("sw_ok")))
        fib.append(("resistance", f"r{r}", real, pl.col("sw_lo") + r * rng, False, ~pl.col("sw_up") & pl.col("sw_ok")))
    f["FIB"] = fib
    return f


def events(d: pl.DataFrame, side: str, level: pl.Expr, raw: bool, extra) -> pl.DataFrame:
    prev = pl.col("prev_raw") if raw else pl.col("prev")
    lo, hi = (pl.col("low"), pl.col("high")) if raw else (pl.col("l"), pl.col("h"))
    fmin, fmax = ("fmin_raw", "fmax_raw") if raw else ("fmin", "fmax")
    x = d.with_columns(L=level)
    if side == "support":
        cond = (prev >= pl.col("L") * (1 + A)) & (lo <= pl.col("L") * (1 + T))
        held = pl.col(fmin) >= pl.col("L") * (1 - B)
    else:
        cond = (prev <= pl.col("L") * (1 - A)) & (hi >= pl.col("L") * (1 - T))
        held = pl.col(fmax) <= pl.col("L") * (1 + B)
    x = x.filter(cond, pl.col(fmin).is_not_null(), pl.col("L") > 0, pl.col("date").is_between(LO, HI))
    if raw:
        x = x.filter(pl.col("split_ok"))
    if extra is not None:
        x = x.filter(extra)
    x = x.with_columns(gap=pl.col("day_idx").diff().over("ticker")).filter(
        pl.col("gap").is_null() | (pl.col("gap") > COOL))
    return x.select("ticker", "month", "half", held.alias("held"))


def pooled(ev: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
    """real - placebo hold rate per month; t over months; plus by half."""
    m = ev.group_by(keys + ["month", "real"]).agg(pl.col("held").mean().alias("h"), pl.len().alias("n"))
    r = m.filter(pl.col("real")).drop("real").join(m.filter(~pl.col("real")).drop("real"),
                                                    on=keys + ["month"], suffix="_pl")
    r = r.with_columns(ex=pl.col("h") - pl.col("h_pl"), half=pl.when(pl.col("month") < MID).then(1).otherwise(2))
    t = lambda e: (e.mean() / e.std() * e.count().sqrt()).round(2)  # noqa: E731
    return r.group_by(keys).agg(
        pl.col("n").sum().alias("touches"), (pl.col("h") * pl.col("n")).sum().truediv(pl.col("n").sum()).round(3).alias("hold_real"),
        (pl.col("h_pl") * pl.col("n_pl")).sum().truediv(pl.col("n_pl").sum()).round(3).alias("hold_placebo"),
        pl.col("ex").mean().round(4).alias("excess"), t(pl.col("ex")).alias("t"),
        pl.col("ex").filter(pl.col("half") == 1).mean().round(4).alias("excess_h1"),
        pl.col("ex").filter(pl.col("half") == 2).mean().round(4).alias("excess_h2")).sort(keys)


def per_ticker(ev: pl.DataFrame, keys: list[str]) -> dict:
    a = ev.group_by(keys + ["ticker", "real"]).agg(pl.len().alias("n"), pl.col("held").sum().alias("k"))
    s = a.filter(pl.col("real")).drop("real").join(a.filter(~pl.col("real")).drop("real"), on=keys + ["ticker"],
                                                   suffix="_pl").filter(pl.col("n") >= 20)
    pool = (pl.col("k") + pl.col("k_pl")) / (pl.col("n") + pl.col("n_pl"))
    s = s.with_columns(z=(pl.col("k") / pl.col("n") - pl.col("k_pl") / pl.col("n_pl"))
                       / (pool * (1 - pool) * (1 / pl.col("n") + 1 / pl.col("n_pl"))).sqrt())
    p = norm_sf(s["z"].fill_nan(0).fill_null(0).to_numpy())
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank, i in enumerate(order[::-1]):
        prev = min(prev, p[i] * m / (m - rank))
        q[i] = prev
    # persistence
    b = ev.group_by(keys + ["ticker", "half", "real"]).agg(pl.col("held").mean().alias("h"), pl.len().alias("n"))
    bb = b.filter(pl.col("real")).drop("real").join(b.filter(~pl.col("real")).drop("real"),
                                                     on=keys + ["ticker", "half"], suffix="_pl") \
        .filter(pl.col("n") >= 10).with_columns(ex=pl.col("h") - pl.col("h_pl"))
    w = bb.filter(pl.col("half") == 1).select("ticker", *keys, pl.col("ex").alias("e1")).join(
        bb.filter(pl.col("half") == 2).select("ticker", *keys, pl.col("ex").alias("e2")), on=["ticker"] + keys)
    return {"tests": m, "nominal_p05": int((p < 0.05).sum()), "expected_by_chance": round(0.05 * m),
            "fdr_q05": int((q < 0.05).sum()),
            "persistence_corr": round(w.select(pl.corr("e1", "e2")).item(), 3) if w.height > 10 else None}


def gapfill(d: pl.DataFrame) -> pl.DataFrame:
    """Gap fill vs. reaching an equally distant level (in vol units) on no-gap days."""
    g = "ticker"
    x = d.with_columns(
        gap=pl.col("o") / pl.col("prev") - 1,
        mlow=pl.col("l").reverse().rolling_min(HOLD, min_samples=HOLD).reverse().over(g),
        mhigh=pl.col("h").reverse().rolling_max(HOLD, min_samples=HOLD).reverse().over(g),
    ).filter(pl.col("vol60") > 0, pl.col("mlow").is_not_null(), pl.col("date").is_between(LO, HI))
    rows = []
    for side in ("up", "down"):
        if side == "up":
            ev = x.filter(pl.col("gap") >= 0.01).with_columns(dist=pl.col("gap") / (1 + pl.col("gap")),
                                                               hit=pl.col("mlow") <= pl.col("prev"))
        else:
            ev = x.filter(pl.col("gap") <= -0.01).with_columns(dist=-pl.col("gap") / (1 + pl.col("gap")),
                                                                hit=pl.col("mhigh") >= pl.col("prev"))
        ev = ev.with_columns(b=(pl.col("dist") / pl.col("vol60") / 0.25).floor().clip(0, 20).cast(pl.Int32))
        nog = x.filter(pl.col("gap").abs() < 0.0025)
        # placebo: on no-gap days, did the price reach open*(1 -/+ d) for d at each bucket centre?
        pl_rows = []
        for b in range(0, 21):
            dist = (b + 0.5) * 0.25 * pl.col("vol60")
            lvl = pl.col("o") * (1 - dist) if side == "up" else pl.col("o") * (1 + dist)
            hit = (pl.col("mlow") <= lvl) if side == "up" else (pl.col("mhigh") >= lvl)
            pl_rows.append(nog.select(pl.lit(b).alias("b"), hit.alias("hit"), "month"))
        plc = pl.concat(pl_rows).group_by("b", "month").agg(pl.col("hit").mean().alias("p_pl"))
        e = ev.group_by("b", "month").agg(pl.col("hit").mean().alias("p"), pl.len().alias("n")).join(
            plc, on=["b", "month"], how="inner").with_columns(ex=pl.col("p") - pl.col("p_pl"))
        mo = e.group_by("month").agg(((pl.col("ex") * pl.col("n")).sum() / pl.col("n").sum()).alias("ex"))
        mo = mo.with_columns(half=pl.when(pl.col("month") < MID).then(1).otherwise(2))
        rows.append({"indicator": "GAPFILL", "side": f"gap {side}", "variant": "prior close",
                     "touches": int(ev.height), "hold_real": round(ev["hit"].mean(), 3),
                     "hold_placebo": round((e["p_pl"] * e["n"]).sum() / e["n"].sum(), 3),
                     "excess": round(mo["ex"].mean(), 4),
                     "t": round(mo["ex"].mean() / mo["ex"].std() * math.sqrt(mo.height), 2),
                     "excess_h1": round(mo.filter(pl.col("half") == 1)["ex"].mean(), 4),
                     "excess_h2": round(mo.filter(pl.col("half") == 2)["ex"].mean(), 4)})
    return pl.DataFrame(rows)


def main() -> None:
    tick = universe()
    d = load(tick)
    print(f"{len(tick)} securities, {d.height:,} rows", flush=True)
    res, scr = [], []
    for name, specs in families().items():
        evs = []
        for side, variant, real, expr, raw, extra in specs:
            e = events(d, side, expr, raw, extra).with_columns(
                side=pl.lit(side), variant=pl.lit(variant), real=pl.lit(real))
            evs.append(e)
        ev = pl.concat(evs)
        if name == "FIB":
            # each real ratio vs. the pooled placebo ratios
            for v in ("r0.382", "r0.5", "r0.618"):
                sub = ev.filter((pl.col("variant") == v) | ~pl.col("real"))
                r = pooled(sub, ["side"]).with_columns(indicator=pl.lit("FIB"), variant=pl.lit(v))
                res.append(r)
                scr.append({"indicator": f"FIB {v}", **per_ticker(sub, ["side"])})
        else:
            r = pooled(ev, ["side"]).with_columns(indicator=pl.lit(name), variant=pl.lit("real"))
            res.append(r)
            scr.append({"indicator": name, **per_ticker(ev, ["side"])})
        print(f"  {name} done", flush=True)
    res = pl.concat(res, how="diagonal_relaxed").select("indicator", "side", "variant", "touches", "hold_real",
                                                        "hold_placebo", "excess", "t", "excess_h1", "excess_h2")
    res = pl.concat([res, gapfill(d)], how="diagonal_relaxed")
    res = res.with_columns(better_than_random=(pl.col("excess") > 0) & (pl.col("t") >= 3)
                           & (pl.col("excess_h1") > 0) & (pl.col("excess_h2") > 0))
    scr = pl.DataFrame(scr)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(240)
    print(res)
    print(scr)
    md = ["# Support/resistance levels vs. placebo levels (daily)\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {len(tick)} securities (> $50, ADV >= $5M), {LO} .. {HI}. "
          "Hold rate = share of touches where the level held for 5 days; excess = real - placebo, "
          "t on monthly clusters. Gap fill: fill rate vs. reaching an equally distant level on no-gap days.\n",
          common.to_markdown(res), "\n## Per-security screen\n", common.to_markdown(scr)]
    (common.RESULTS_DIR / "ta_levels.md").write_text("\n".join(md))
    common.log_variant("ta_levels", {"families": list(families()) + ["GAPFILL"]})
    print("wrote results/ta_levels.md")


if __name__ == "__main__":
    main()


def robust(d: pl.DataFrame) -> pl.DataFrame:
    """Robustness check for the levels that beat the price-offset placebos.

    1. Distance-matched placebo: level = prior close x (real level / prior close) taken
       from the SAME ticker k = 5, 10, 20 trading days earlier. Same distance
       distribution, but the level is not today's prior-day/20d/52w extreme.
    2. Gap fill vs. the mirror level: on the same gap day, P(reach the prior close) vs.
       P(reach the level equally far from the open on the other side).
    """
    g = "ticker"
    rows = []
    for name, sup, res in (("PRIORDAY", "pdl", "pdh"), ("SWING20", "lo20", "hi20"), ("HIGH52_LOW52", "lo252", "hi252")):
        for side, col in (("support", sup), ("resistance", res)):
            evs = [events(d, side, pl.col(col), False, None).with_columns(real=pl.lit(True))]
            for k in (5, 10, 20):
                ratio = (pl.col(col) / pl.col("prev")).shift(k).over(g)
                evs.append(events(d, side, pl.col("prev") * ratio, False, None).with_columns(real=pl.lit(False)))
            r = pooled(pl.concat(evs), []) if False else None
            ev = pl.concat(evs).with_columns(side=pl.lit(side))
            r = pooled(ev, ["side"]).with_columns(indicator=pl.lit(name), check=pl.lit("distance-matched placebo"))
            rows.append(r)
    x = d.with_columns(
        gap=pl.col("o") / pl.col("prev") - 1,
        mlow=pl.col("l").reverse().rolling_min(HOLD, min_samples=HOLD).reverse().over(g),
        mhigh=pl.col("h").reverse().rolling_max(HOLD, min_samples=HOLD).reverse().over(g),
    ).filter(pl.col("mlow").is_not_null(), pl.col("date").is_between(LO, HI))
    for side in ("up", "down"):
        if side == "up":
            e = x.filter(pl.col("gap") >= 0.01).with_columns(
                fill=pl.col("mlow") <= pl.col("prev"),
                mirror=pl.col("mhigh") >= pl.col("o") * 2 - pl.col("prev"))
        else:
            e = x.filter(pl.col("gap") <= -0.01).with_columns(
                fill=pl.col("mhigh") >= pl.col("prev"),
                mirror=pl.col("mlow") <= pl.col("o") * 2 - pl.col("prev"))
        mo = e.group_by("month").agg(pl.col("fill").mean(), pl.col("mirror").mean(), pl.len().alias("n")) \
            .with_columns(ex=pl.col("fill") - pl.col("mirror"), half=pl.when(pl.col("month") < MID).then(1).otherwise(2))
        rows.append(pl.DataFrame([{"side": f"gap {side}", "touches": e.height,
                                   "hold_real": round(e["fill"].mean(), 3), "hold_placebo": round(e["mirror"].mean(), 3),
                                   "excess": round(mo["ex"].mean(), 4),
                                   "t": round(mo["ex"].mean() / mo["ex"].std() * math.sqrt(mo.height), 2),
                                   "excess_h1": round(mo.filter(pl.col("half") == 1)["ex"].mean(), 4),
                                   "excess_h2": round(mo.filter(pl.col("half") == 2)["ex"].mean(), 4),
                                   "indicator": "GAPFILL", "check": "vs. mirror level, same gap day"}]))
    out = pl.concat(rows, how="diagonal_relaxed").select("indicator", "check", "side", "touches", "hold_real",
                                                         "hold_placebo", "excess", "t", "excess_h1", "excess_h2")
    return out.with_columns(better_than_random=(pl.col("excess") > 0) & (pl.col("t") >= 3)
                            & (pl.col("excess_h1") > 0) & (pl.col("excess_h2") > 0))


def main_robust() -> None:
    d = load(universe())
    r = robust(d)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(240)
    print(r)
    with open(common.RESULTS_DIR / "ta_levels.md", "a") as fh:
        fh.write("\n## Robustness: distance-matched placebos and gap-fill mirror test\n\n" + common.to_markdown(r))
