"""Exploratory (data-mined) splits of the base Luk-replica trades: where, if anywhere, is the edge?
Appended to results/microcap_luk.md by `python -m mdata.microcap.luk_explore`."""
from __future__ import annotations

import numpy as np
import polars as pl

from .analysis import md
from .luk import LK, OUT
from .luk_sim import bench


def main() -> None:
    t = pl.read_parquet(LK / "trades.parquet")
    s = pl.read_parquet(LK / "setups.parquet").select(pl.col("edate").alias("date"), pl.col("eticker").alias("ticker"), "adr")
    t = t.join(s.unique(["date", "ticker"]), on=["date", "ticker"], how="left")
    _, risk_on, _ = bench()
    cal = sorted(risk_on)
    prev = {d: cal[i - 1] for i, d in enumerate(cal) if i}
    t = t.with_columns(pl.col("date").map_elements(lambda d: risk_on.get(prev.get(d), None), return_dtype=pl.Boolean).alias("qqq_up"),
                       ((pl.col("net") + 0.002) / pl.col("risk_pct")).alias("R_gross"))
    splits = {
        "momentum rank (best of 1/3/6-month)": pl.when(pl.col("qbest") <= 0.01).then(pl.lit("top 1%")).otherwise(pl.lit("top 1-3%")),
        "ADR": pl.when(pl.col("adr") < 0.06).then(pl.lit("4-6%")).when(pl.col("adr") < 0.09).then(pl.lit("6-9%")).otherwise(pl.lit(">= 9%")),
        "QQQ vs its 21-day EMA (day before)": pl.when(pl.col("qqq_up")).then(pl.lit("above")).otherwise(pl.lit("below")),
        "entry time": pl.when(pl.col("emm") <= 580).then(pl.lit("9:35-9:40")).when(pl.col("emm") <= 630).then(pl.lit("9:41-10:30")).otherwise(pl.lit("after 10:30")),
        "stop distance": pl.when(pl.col("risk_pct") < 0.015).then(pl.lit("< 1.5%")).when(pl.col("risk_pct") < 0.03).then(pl.lit("1.5-3%")).otherwise(pl.lit(">= 3%")),
        "price": pl.when(pl.col("fill_u") < 10).then(pl.lit("$3-10")).when(pl.col("fill_u") < 50).then(pl.lit("$10-50")).otherwise(pl.lit(">= $50")),
    }
    out = []
    for name, e in splits.items():
        g = t.with_columns(e.alias("bucket")).group_by("bucket").agg(
            pl.len().alias("trades"), (100 * (pl.col("net") > 0).mean()).round(1).alias("win %"),
            pl.col("R_gross").mean().round(3).alias("R before costs"), pl.col("R").mean().round(3).alias("R net 0.1%"),
            pl.col("R").filter(pl.col("y") <= 2020).mean().round(3).alias("2017-20"),
            pl.col("R").filter(pl.col("y").is_between(2021, 2023)).mean().round(3).alias("2021-23"),
            pl.col("R").filter(pl.col("y") >= 2024).mean().round(3).alias("2024-26")).sort("bucket")
        out.append(g.with_columns(pl.lit(name).alias("split")).select("split", pl.exclude("split")))
    L = ["\n## Exploratory splits (data-mined; base trades, R per trade)\n",
         "'R before costs' adds back the 0.2% round-trip slippage. A real edge should be positive in all three periods.\n",
         md(pl.concat(out))]
    # account results for the subsets that look best (picked after seeing the table above)
    from .luk_sim import ACCT, Rule, account, load, perf, trades
    from .panel import MC
    s2, mins, daily = load()
    tr = [x for x in trades(s2, mins, daily, Rule()) if x["skip"] is None]
    cal = [d for d in pl.read_parquet(MC / "calendar.parquet")["date"].to_list() if s2["edate"].min() <= d <= s2["edate"].max()]
    _, ro, bil = bench()
    adr = dict(zip(zip(s["date"].to_list(), s["ticker"].to_list()), s["adr"].to_list()))
    out = []
    for name, f in (("all trades (base)", lambda x: True), ("stop >= 3%", lambda x: x["risk_pct"] >= 0.03),
                    ("ADR >= 9%", lambda x: (adr.get((x["date"], x["ticker"])) or 0) >= 0.09),
                    ("entry after 10:30", lambda x: x["emm"] > 630)):
        sub = [x for x in tr if f(x)]
        for lab, a, z in (("2017-2026", 2017, 2026), ("2024-2026", 2024, 2026)):
            ss = [x for x in sub if a <= x["date"].year <= z]
            cc = [d for d in cal if a <= d.year <= z]
            c, n = account(ss, cc, ro, bil)
            out.append({"subset": name, "period": lab, "trades taken": n, **perf(c)})
    L += ["\n$13k cash account, 0.5% risk, on those subsets (selected with hindsight, so an upper bound):\n",
          md(pl.DataFrame(out))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
