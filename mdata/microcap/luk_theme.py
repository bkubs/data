"""Stock selection vs setup: (1) how concentrated the replica's profits are, compared with Luk's
reported "10 trades = +220R of +300R" in 2025; (2) CVNA, his reported +80% trade of 2024;
(3) a crude mechanical "hot theme" filter.

Hot theme (fixed before results were seen): on day t-1, at least 3 momentum leaders (the luk.py
leader definition) share the stock's 3-digit SIC code, the stock included. Variant: at least 5.
SIC codes come from Massive ticker details (latest known code per ticker); they are a coarse proxy
for themes (no "quantum" or "AI infrastructure" code exists).
Appended to results/microcap_luk.md by `python -m mdata.microcap.luk_theme`."""
from __future__ import annotations

import polars as pl

from .analysis import md
from .luk import LK, OUT, indicators
from .luk_sim import PERIODS
from .panel import MC


def leaders() -> pl.DataFrame:
    p = indicators().filter(pl.col("date") >= pl.date(2016, 6, 1))
    liq = (pl.col("close") >= 3) & (pl.col("dvol") >= 20e6) & (pl.col("n") >= 130)
    p = p.with_columns([pl.when(liq).then(pl.col(r)).otherwise(None).rank(descending=True).over("date")
                       .truediv(pl.when(liq).then(1).otherwise(None).sum().over("date")).alias("q" + r)
                        for r in ("r21", "r63", "r126")])
    lead = liq & (pl.col("adr") >= 0.04) & (pl.col("ema21") > pl.col("ema50")) & (pl.col("aclose") > pl.col("ema50")) \
        & ((pl.col("qr21") <= 0.03) | (pl.col("qr63") <= 0.03) | (pl.col("qr126") <= 0.03))
    return p.filter(lead).select("sid", "ticker", "date", "n")


def main() -> None:
    t = pl.read_parquet(LK / "trades.parquet")
    L = ["\n## Stock selection: concentration, CVNA and hot themes\n"]
    # (1) concentration
    out = []
    for y in range(2017, 2027):
        x = t.filter(pl.col("y") == y).sort("R", descending=True)
        out.append({"year": y, "trades": x.height, "net R (sum)": round(x["R"].sum(), 1),
                     "top 10 trades R": round(x.head(10)["R"].sum(), 1),
                     "rest R": round(x.tail(x.height - 10)["R"].sum(), 1),
                     "top 10": ", ".join(f"{a} {b:+.0f}R" for a, b in x.head(10).select("ticker", "R").iter_rows())})
    L += ["### Concentration (replica, base rules, R summed over all signals)\n",
          "Luk 2025 as reported: about 10 trades = +220R of about +300R net, from about ten themes.\n", md(pl.DataFrame(out))]
    # (2) CVNA
    c = t.filter(pl.col("ticker") == "CVNA").group_by("y").agg(
        pl.len().alias("trades"), (100 * (pl.col("net") > 0).mean()).round(0).alias("win %"),
        pl.col("R").sum().round(1).alias("net R (sum)"), (100 * pl.col("net").max()).round(1).alias("best trade %")).sort("y")
    L += ["\n### CVNA in the replica (Luk reported a +80% CVNA trade in 2024)\n", md(c)]
    # (3) theme filter
    det = pl.read_parquet(MC / "details.parquet").drop_nulls("sic_code").sort("date") \
        .group_by("ticker").agg(pl.col("sic_code").last()).with_columns(pl.col("sic_code").str.slice(0, 3).alias("sic3"))
    ld = leaders().join(det.select("ticker", "sic3"), on="ticker", how="left")
    cov = ld["sic3"].is_not_null().mean()
    cnt = ld.drop_nulls("sic3").group_by("date", "sic3").agg(pl.len().alias("peers"))
    # leaders on t-1 for a trade on t: use each sid's previous session date
    daily = pl.read_parquet(LK / "daily.parquet", columns=["sid", "ticker", "date"]).sort("sid", "date") \
        .with_columns(pl.col("date").shift(1).over("sid").alias("pdate"))
    tt = t.join(daily.select(pl.col("ticker"), "date", "pdate"), on=["ticker", "date"], how="left") \
        .join(det.select("ticker", "sic3"), on="ticker", how="left") \
        .join(cnt, left_on=["pdate", "sic3"], right_on=["date", "sic3"], how="left") \
        .with_columns(pl.col("peers").fill_null(0))
    out = []
    for lab, f in (("no SIC code", pl.col("sic3").is_null()), ("1-2 leaders in industry", pl.col("sic3").is_not_null() & (pl.col("peers") < 3)),
                   (">= 3 leaders (hot theme)", pl.col("peers") >= 3), (">= 5 leaders", pl.col("peers") >= 5)):
        x = tt.filter(f)
        out.append({"industry group (3-digit SIC) on t-1": lab, "trades": x.height,
                    "win %": round(100 * (x["net"] > 0).mean(), 1),
                    "avg win %": round(100 * x.filter(pl.col("net") > 0)["net"].mean(), 1),
                    "R / trade": round(x["R"].mean(), 3),
                    **{pn: round(x.filter(pl.col("y").is_between(a, z))["R"].mean(), 3) for pn, a, z in PERIODS}})
    top = tt.filter(pl.col("peers") >= 3).group_by("sic3").agg(pl.len().alias("n"), pl.col("ticker").unique().head(6)) \
        .sort("n", descending=True).head(8)
    L += [f"\n### Hot-theme filter (SIC coverage of leaders: {100*cov:.0f}%)\n", md(pl.DataFrame(out)),
          "\nMost frequent hot industry groups: " + "; ".join(
              f"SIC {r['sic3']} ({r['n']} trades: {', '.join(r['ticker'])})" for r in top.iter_rows(named=True)) + "\n"]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
