"""Intraday floor-trader pivots vs. placebo levels (results/ta_plan.md, PIVOT).

Prior RTH day: P = (H + L + C) / 3, S1 = 2P - H, R1 = 2P - L (raw prices; days after a
split are skipped). 5-minute RTH bars 2024-12-02 .. 2026-11-30.
Touch: previous bar close >= 0.15% on one side, bar low (support) / high (resistance)
within 0.05% of the level. Held: the touch bar and the next 5 bar closes (30 minutes) no
more than 0.25% through. First touch per ticker / day / level / variant / side.
Placebos: level x (1 +/- 0.5 / 0.75 / 1%).

Usage: python -m mdata.studies.ta_pivots
"""
from __future__ import annotations

import math
from datetime import date, datetime

import duckdb
import polars as pl

from .. import config as C
from . import common
from .orb import _months
from .ta_levels import universe

LO, HI = date(2024, 12, 2), date(2026, 11, 30)
MID = date(2025, 12, 1)
APP, TOUCH, BRK, NB = 0.0015, 0.0005, 0.0025, 6
OFFS = [0.0, 0.005, -0.005, 0.0075, -0.0075, 0.01, -0.01]
MATCHED = False
LEVELS = [("P", "support"), ("P", "resistance"), ("S1", "support"), ("R1", "resistance")]


def main() -> None:
    tick = universe()
    dd = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "high", "low", "close", "split_factor"]) \
        .filter(pl.col("ticker").is_in(tick)).sort("ticker", "date").with_columns(
        H=pl.col("high").shift(1).over("ticker"), L=pl.col("low").shift(1).over("ticker"),
        Cl=pl.col("close").shift(1).over("ticker"),
        same=pl.col("split_factor") == pl.col("split_factor").shift(1).over("ticker"))
    dd = dd.filter(pl.col("same")).with_columns(P=(pl.col("H") + pl.col("L") + pl.col("Cl")) / 3) \
        .with_columns(S1=2 * pl.col("P") - pl.col("H"), R1=2 * pl.col("P") - pl.col("L")) \
        .select("ticker", "date", "Cl", "P", "S1", "R1").drop_nulls()
    if MATCHED:
        # distance-matched placebos: prior close x (level / prior close) from k days earlier
        dd = dd.sort("ticker", "date").with_columns(
            **{f"{lv}_k{k}": pl.col("Cl") * (pl.col(lv) / pl.col("Cl")).shift(k).over("ticker")
               for lv in ("P", "S1", "R1") for k in (5, 10, 20)}).drop_nulls()
    con = duckdb.connect()
    con.register("piv", dd.to_arrow())
    parts = []
    for a, b in _months(LO, HI):
        bars = con.sql(f"""
            select b.ticker, b.date, b.minute_of_day m, b.high, b.low, b.close, p.* exclude (ticker, date)
            from read_parquet('{C.BARS_5M_DIR}/*.parquet') b join piv p using (ticker, date)
            where b.session = 'rth' and b.date between '{a}' and '{b}'""").pl().sort("ticker", "date", "m")
        g = ["ticker", "date"]
        bars = bars.with_columns(
            prev=pl.col("close").shift(1).over(g),
            fmin=pl.col("close").reverse().rolling_min(NB, min_samples=NB).reverse().over(g),
            fmax=pl.col("close").reverse().rolling_max(NB, min_samples=NB).reverse().over(g))
        for lev, side in LEVELS:
            variants = ([(True, pl.col(lev))] + [(False, pl.col(f"{lev}_k{k}")) for k in (5, 10, 20)]) if MATCHED \
                else [(o == 0, pl.col(lev) * (1 + o)) for o in OFFS]
            for is_real, Lv in variants:
                if side == "support":
                    cond = (pl.col("prev") >= Lv * (1 + APP)) & (pl.col("low") <= Lv * (1 + TOUCH))
                    held = pl.col("fmin") >= Lv * (1 - BRK)
                else:
                    cond = (pl.col("prev") <= Lv * (1 - APP)) & (pl.col("high") >= Lv * (1 - TOUCH))
                    held = pl.col("fmax") <= Lv * (1 + BRK)
                e = bars.filter(cond, pl.col("fmin").is_not_null()).group_by(g).agg(held.first().alias("held"))
                parts.append(e.with_columns(level=pl.lit(lev), side=pl.lit(side), real=pl.lit(is_real),
                                            month=pl.col("date").dt.truncate("1mo")).select(
                    "ticker", "month", "level", "side", "real", "held"))
        print(f"  {a:%Y-%m}", flush=True)
    ev = pl.concat(parts)
    m = ev.group_by("level", "side", "month", "real").agg(pl.col("held").mean().alias("h"), pl.len().alias("n"))
    r = m.filter(pl.col("real")).drop("real").join(m.filter(~pl.col("real")).drop("real"),
                                                    on=["level", "side", "month"], suffix="_pl") \
        .with_columns(ex=pl.col("h") - pl.col("h_pl"), half=pl.when(pl.col("month") < MID).then(1).otherwise(2))
    t = lambda e: (e.mean() / e.std() * e.count().sqrt()).round(2)  # noqa: E731
    out = r.group_by("level", "side").agg(
        pl.col("n").sum().alias("touches"),
        ((pl.col("h") * pl.col("n")).sum() / pl.col("n").sum()).round(3).alias("hold_real"),
        ((pl.col("h_pl") * pl.col("n_pl")).sum() / pl.col("n_pl").sum()).round(3).alias("hold_placebo"),
        pl.col("ex").mean().round(4).alias("excess"), t(pl.col("ex")).alias("t"),
        pl.col("ex").filter(pl.col("half") == 1).mean().round(4).alias("excess_h1"),
        pl.col("ex").filter(pl.col("half") == 2).mean().round(4).alias("excess_h2")).sort("level", "side") \
        .with_columns(better_than_random=(pl.col("excess") > 0) & (pl.col("t") >= 3)
                      & (pl.col("excess_h1") > 0) & (pl.col("excess_h2") > 0))
    pl.Config.set_tbl_width_chars(220)
    pl.Config.set_tbl_cols(20)
    print(out)
    if MATCHED:
        with open(common.RESULTS_DIR / "ta_pivots.md", "a") as fh:
            fh.write("\n## Robustness: distance-matched placebos (prior close x level/prior-close ratio "
                     "from 5/10/20 days earlier)\n\n" + common.to_markdown(out))
        return
    (common.RESULTS_DIR / "ta_pivots.md").write_text(
        "# Intraday pivot points vs. placebo levels (5-minute bars)\n\n"
        f"Generated {datetime.now():%Y-%m-%d %H:%M}. {len(tick)} securities, {LO} .. {HI}; held = 30 minutes "
        "without a close more than 0.25% through; placebos x(1 +/- 0.5/0.75/1%); t on monthly clusters "
        "(24 months).\n\n" + common.to_markdown(out))
    common.log_variant("ta_pivots", {"levels": LEVELS, "offsets": OFFS})
    print("wrote results/ta_pivots.md")


if __name__ == "__main__":
    import sys
    MATCHED = "--matched" in sys.argv
    main()
