"""Exploratory (data-mined) grid around the gap-and-go rules: does ANY nearby variant work?
Appended to results/microcap_gapgo.md by `python -m mdata.microcap.gapgo_grid`."""
from __future__ import annotations

import itertools

import numpy as np
import polars as pl

from .analysis import md
from .gapgo import GG, OUT, screen_all
from .gapgo_analysis import ACCT, RISK, bars_for, walk


def main() -> None:
    s = screen_all().join(pl.read_parquet(GG / "meta.parquet"), on="cid", how="left") \
        .filter(pl.col("shares") < 20e6).with_columns(pl.col("date").dt.year().alias("y"))
    bars = bars_for(set(s["cid"].to_list()))
    info = {r["cid"]: r for r in s.iter_rows(named=True)}
    rows = []
    for tgt_r, (lo, hi), last_entry, min_gap, pmax in itertools.product(
            (1, 2, 3, 99), ((0.02, 0.10), (0.05, 0.15)), (600, 660), (0.2, 0.4), (10, 20)):
        for cid, b in bars.items():
            r = info[cid]
            if r["gap"] < min_gap or r["pm_last"] > pmax:
                continue
            mm, o, h, l = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
            reg = np.where((mm >= 570) & (mm < last_entry))[0]
            trig = r["pm_high"] + 0.01
            hit = reg[h[reg] >= trig]
            if not len(hit):
                continue
            i = hit[0]
            fill = max(trig, o[i])
            prior = l[max(0, i - 5):i]
            risk = min(max(fill - (prior.min() if len(prior) else l[i]), lo * fill), hi * fill)
            px, why, _ = walk(b, i, fill, fill - risk, fill + tgt_r * risk, 660 if tgt_r < 99 else 955, False)
            rows.append({"tgt": tgt_r, "stop band": f"{lo:.0%}-{hi:.0%}", "entry by": "10:00" if last_entry == 600 else "11:00",
                         "gap>=": min_gap, "price<=": pmax, "y": r["y"], "fill": fill, "exit": px, "riskps": risk})
    t = pl.DataFrame(rows)
    sh = pl.min_horizontal(ACCT * RISK / pl.col("riskps"), ACCT / pl.col("fill")).floor()
    t = t.with_columns(((sh * (pl.col("exit") * 0.999 - pl.col("fill") * 1.001) - 2 * pl.max_horizontal(pl.lit(0.35), 0.0035 * sh))
                        / (ACCT * RISK)).alias("R"), (pl.col("exit") / pl.col("fill") - 1).alias("g"))
    keys = ["tgt", "stop band", "entry by", "gap>=", "price<="]
    g = t.group_by(keys).agg(
        pl.len().alias("trades"),
        (100 * pl.col("g").mean()).round(2).alias("gross %"),
        pl.col("R").filter(pl.col("y") <= 2020).mean().round(3).alias("R 2017-20"),
        pl.col("R").filter(pl.col("y").is_between(2021, 2023)).mean().round(3).alias("R 2021-23"),
        pl.col("R").filter(pl.col("y") >= 2024).mean().round(3).alias("R 2024-26")).sort("R 2017-20", descending=True)
    n = g.height
    pos_all = g.filter((pl.col("R 2017-20") > 0) & (pl.col("R 2021-23") > 0) & (pl.col("R 2024-26") > 0)).height
    best = g.head(1).row(0, named=True)
    L = ["\n## Exploratory grid (data-mined; float < 20M, E1, slippage 0.1% + commission)\n",
         f"{n} variants: target 1R/2R/3R/none (hold to 15:55), stop band 2-10% or 5-15%, entry by 10:00 or 11:00, "
         f"gap >= 20% or 40%, price <= $10 or $20. tgt 99 = no target.\n",
         f"Variants with positive net R in all three periods: **{pos_all} of {n}**. "
         f"Variants with positive gross mean return: {g.filter(pl.col('gross %') > 0).height} of {n}. "
         f"The best variant picked on 2017-20 ({best['tgt']}R, {best['stop band']}, entry by {best['entry by']}, "
         f"gap >= {best['gap>=']}, price <= {best['price<=']}): R {best['R 2017-20']} -> {best['R 2021-23']} -> {best['R 2024-26']}.\n",
         "Top 10 by 2017-20 R and the 5 best by 2024-26 R:\n", md(g.head(10)), "", md(g.sort("R 2024-26", descending=True).head(5))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
