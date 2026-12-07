"""Which securities (> $50/share) 'respect' their 50/100/200-day SMA, statistically?

Event (support test): close(t-1) >= 0.5% above the level, and low(t) <= level x 1.0025.
Event (resistance test): close(t-1) >= 0.5% below the level, and high(t) >= level x 0.9975.
Held: none of the closes t .. t+4 ends more than 1% on the wrong side of the level (fixed at t).
One event per ticker / SMA / level / direction per 10 trading days (first touch after a
quiet spell).

Placebo levels: SMA x (1 +/- 2%, 3%, 4%) through the identical procedure. A ticker
"respects" an SMA if its hold rate AT the SMA beats its pooled placebo hold rate:
two-proportion z-test. Multiple testing: Benjamini-Hochberg q across all ticker x SMA tests.
Persistence: excess hold rate in 2017-12..2022-05 vs. 2022-06..2026-11.

Universe: median and latest close > $50 (raw), median 20-day ADV >= $5M, all security types.

Usage: python -m mdata.studies.sma_respect
"""
from __future__ import annotations

import math
from datetime import date, datetime

import numpy as np
import polars as pl

from .. import config as C
from . import common

SMAS = [50, 100, 200]
OFFSETS = [0.0, -0.04, -0.03, -0.02, 0.02, 0.03, 0.04]
LO, MID, HI = date(2017, 12, 1), date(2022, 6, 1), date(2026, 11, 30)
APPROACH, TOUCH, BREAK, HOLD_DAYS, COOLDOWN = 0.005, 0.0025, 0.01, 5, 10


def norm_sf(z: np.ndarray) -> np.ndarray:
    return 0.5 * np.vectorize(math.erfc)(z / math.sqrt(2))


def main() -> None:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "close", "high", "low", "close_adj",
                                 "split_factor", "adv20", "type"]).with_columns(pl.col("day_idx").cast(pl.Int64))
    per = d.filter(pl.col("date").is_between(LO, HI))
    pick = per.group_by("ticker").agg(pl.col("close").median().alias("med_px"), pl.col("close").last().alias("last_px"),
                                      pl.col("adv20").median().alias("med_adv"), pl.len().alias("days"),
                                      pl.col("type").last()) \
        .filter(pl.col("med_px") > 50, pl.col("last_px") > 50, pl.col("med_adv") >= 5e6, pl.col("days") >= 500)
    print(f"{pick.height} securities qualify", flush=True)
    d = d.filter(pl.col("ticker").is_in(pick["ticker"].implode())).sort("ticker", "day_idx").with_columns(
        h=pl.col("high") * pl.col("split_factor"), l=pl.col("low") * pl.col("split_factor"))
    g = "ticker"
    c = pl.col("close_adj")
    d = d.with_columns(
        prev=c.shift(1).over(g),
        fmin=c.reverse().rolling_min(HOLD_DAYS, min_samples=HOLD_DAYS).reverse().over(g),
        fmax=c.reverse().rolling_max(HOLD_DAYS, min_samples=HOLD_DAYS).reverse().over(g),
        **{f"sma{n}": c.rolling_mean(n, min_samples=n).over(g) for n in SMAS})
    rows = []
    for n in SMAS:
        for off in OFFSETS:
            L = pl.col(f"sma{n}") * (1 + off)
            Lp = pl.col(f"sma{n}").shift(1).over(g) * (1 + off)
            x = d.with_columns(
                sup=(pl.col("prev") >= Lp * (1 + APPROACH)) & (pl.col("l") <= L * (1 + TOUCH)),
                res=(pl.col("prev") <= Lp * (1 - APPROACH)) & (pl.col("h") >= L * (1 - TOUCH)),
                lev=L)
            for side, cond, held in (("support", "sup", pl.col("fmin") >= pl.col("lev") * (1 - BREAK)),
                                     ("resistance", "res", pl.col("fmax") <= pl.col("lev") * (1 + BREAK))):
                e = x.filter(pl.col(cond), pl.col("fmin").is_not_null(), pl.col("date").is_between(LO, HI))
                e = e.with_columns(gap=pl.col("day_idx").diff().over(g)).filter(
                    pl.col("gap").is_null() | (pl.col("gap") > COOLDOWN))
                e = e.with_columns(held=held, half=pl.when(pl.col("date") < MID).then(1).otherwise(2))
                rows.append(e.group_by("ticker", "half").agg(pl.len().alias("n"), pl.col("held").sum().alias("k"))
                            .with_columns(sma=pl.lit(n), off=pl.lit(off), side=pl.lit(side)))
        print(f"  SMA{n} done", flush=True)
    ev = pl.concat(rows)
    ev = ev.with_columns(kind=pl.when(pl.col("off") == 0).then(pl.lit("sma")).otherwise(pl.lit("placebo")))

    def test(df: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
        a = df.group_by(keys + ["kind"]).agg(pl.sum("n"), pl.sum("k"))
        s = a.filter(pl.col("kind") == "sma").drop("kind")
        p = a.filter(pl.col("kind") == "placebo").drop("kind").rename({"n": "n_pl", "k": "k_pl"})
        t = s.join(p, on=keys, how="inner").with_columns(
            hold=pl.col("k") / pl.col("n"), hold_pl=pl.col("k_pl") / pl.col("n_pl"))
        pool = (pl.col("k") + pl.col("k_pl")) / (pl.col("n") + pl.col("n_pl"))
        t = t.with_columns(excess=pl.col("hold") - pl.col("hold_pl"),
                           z=(pl.col("hold") - pl.col("hold_pl"))
                           / (pool * (1 - pool) * (1 / pl.col("n") + 1 / pl.col("n_pl"))).sqrt())
        return t

    full = test(ev, ["ticker", "sma"]).filter(pl.col("n") >= 20)
    pvals = norm_sf(full["z"].fill_nan(0).to_numpy())
    order = np.argsort(pvals)
    m = len(pvals)
    q = np.empty(m)
    prev = 1.0
    for rank, i in enumerate(order[::-1]):
        r = m - rank
        prev = min(prev, pvals[i] * m / r)
        q[i] = prev
    full = full.with_columns(p=pl.Series(pvals), q=pl.Series(q)).join(
        pick.select("ticker", "type", pl.col("med_px").round(0), (pl.col("med_adv") / 1e6).round(0).alias("adv_m")),
        on="ticker")

    # overall: does the SMA beat the placebo on average?
    agg = test(ev, ["sma", "side"]).select("sma", "side", "n", pl.col("hold").round(3), pl.col("hold_pl").round(3),
                                           pl.col("excess").round(3), pl.col("z").round(1))
    # persistence
    h1 = test(ev.filter(pl.col("half") == 1), ["ticker", "sma"]).filter(pl.col("n") >= 10)
    h2 = test(ev.filter(pl.col("half") == 2), ["ticker", "sma"]).filter(pl.col("n") >= 10)
    hh = h1.select("ticker", "sma", pl.col("excess").alias("ex1"), pl.col("z").alias("z1")).join(
        h2.select("ticker", "sma", pl.col("excess").alias("ex2")), on=["ticker", "sma"])
    pers = hh.group_by("sma").agg(pl.len().alias("tickers"), pl.corr("ex1", "ex2").round(3).alias("corr_h1_h2"))
    top = hh.sort("z1", descending=True).group_by("sma").head(50).group_by("sma").agg(
        pl.col("ex1").mean().round(3).alias("top50_excess_h1"), pl.col("ex2").mean().round(3).alias("their_excess_h2"))
    allh2 = hh.group_by("sma").agg(pl.col("ex2").mean().round(3).alias("all_excess_h2"))
    pers = pers.join(top, on="sma").join(allh2, on="sma").sort("sma")

    n_sig = int((full["q"] < 0.05).sum())
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print("\n== all securities pooled: hold rate at the SMA vs. placebo levels\n", agg)
    print(f"\nticker x SMA tests with >= 20 SMA touches: {full.height}; significant at FDR q < 0.05: {n_sig} "
          f"(nominal p < 0.05: {int((full['p'] < 0.05).sum())}, ~{round(0.05 * full.height)} expected by chance)")
    print("\n== persistence (first half vs second half)\n", pers)
    best = full.sort("z", descending=True).select(
        "ticker", "type", "med_px", "adv_m", "sma", "n", pl.col("hold").round(3), pl.col("hold_pl").round(3),
        pl.col("excess").round(3), pl.col("z").round(2), pl.col("q").round(4))
    print("\n== top 30 ticker x SMA by z\n", best.head(30))
    md = ["# Which securities respect their 50/100/200-day SMA?\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {pick.height} securities (median and latest price > $50, "
          f"median ADV >= $5M), {LO} .. {HI}. Hold = no close more than 1% through the level in the next 5 days "
          "after touching it from the other side; compared with placebo levels at SMA +/- 2/3/4%.\n",
          "## All securities pooled\n", common.to_markdown(agg),
          f"\n**{n_sig}** of {full.height} ticker x SMA tests significant at FDR q < 0.05 "
          f"(nominal p < 0.05: {int((full['p'] < 0.05).sum())}, ~{round(0.05 * full.height)} expected by chance).\n",
          "\n## Persistence: first half (2017-12 .. 2022-05) vs. second half (2022-06 .. 2026-11)\n",
          common.to_markdown(pers), "\n## Top 50 ticker x SMA by z-score\n", common.to_markdown(best.head(50))]
    (common.RESULTS_DIR / "sma_respect.md").write_text("\n".join(md))
    best.write_parquet(C.CLEAN_DIR / "sma_respect.parquet")
    common.log_variant("sma_respect", {"smas": SMAS, "offsets": OFFSETS, "hold_days": HOLD_DAYS})
    print("wrote results/sma_respect.md")


if __name__ == "__main__":
    main()
