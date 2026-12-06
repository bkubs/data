"""Daily dollar P&L of the frozen quote model on the holdout, by trade size.

Uses the holdout trades (same simulation as quotes_holdout) and the displayed
top-of-book depth (median min(bid size, ask size) x price, 09:35-12:00, sampled from
a few holdout days) to cap the size of each trade.

Usage: I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.quotes_pnl
"""
from __future__ import annotations

import glob
import math
import os
from datetime import date

import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from ..rest import MassiveREST
from . import common
from . import quotes as Q
from .quotes_holdout import MODEL, simulate

SIZES = [5_000, 10_000, 25_000, 50_000]
HIGH_PRICED = ["MPWR", "APP", "GEV", "LLY", "META"]  # post-hoc observation, see README


def depth(tickers, days) -> pl.DataFrame:
    api = MassiveREST()
    rows = []
    for t in tickers:
        vals = []
        for d in days:
            q = pl.DataFrame(Q._fetch(api, "quotes", t, d))
            if q.height == 0:
                continue
            q = q.with_columns(tl=pl.from_epoch("sip_timestamp", time_unit="ns").dt.replace_time_zone("UTC")
                               .dt.convert_time_zone(C.TZ)).filter(
                pl.col("tl").dt.hour().is_between(9, 11), pl.col("bid_price") > 0,
                pl.col("ask_price") > pl.col("bid_price"))
            q = q.with_columns(dep=pl.min_horizontal("bid_size", "ask_size") * pl.col("bid_price"))
            vals.append(q["dep"].median())
        rows.append({"ticker": t, "touch_depth_usd": float(np.median(vals)) if vals else None})
    return pl.DataFrame(rows)


def main() -> None:
    common.confirm_holdout()
    lo, hi = common.PERIODS["holdout"]
    files = [p for p in glob.glob(str(Q.QDIR / "*.parquet")) if os.path.getsize(p) > 400]
    df = pl.concat([pl.read_parquet(p) for p in files], how="diagonal_relaxed").filter(
        pl.col("date").is_between(lo, hi), pl.all_horizontal(pl.col(c).is_finite() for c in ["imb", "spread_bp"]))
    px = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "open"]).rename({"open": "px"})
    df = df.join(px, on=["ticker", "date"], how="left").with_columns(fee_bp=2 * 0.003 / pl.col("px") * 1e4)
    df = df.with_columns(p=pl.Series(lgb.Booster(model_file=str(MODEL)).predict(df.select(Q.FEATS).to_numpy())))
    tickers = sorted(df["ticker"].unique().to_list())
    dep = depth(tickers, [date(2026, 9, 16), date(2026, 10, 14), date(2026, 11, 11)])
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_width_chars(220)
    print(dep.sort("touch_depth_usd"))
    out = []
    for k in (1.0, 1.5):
        t = simulate(df, k).join(dep, on="ticker", how="left")
        for universe in ("all 17", "excl. high-priced 5 (post hoc)"):
            tt = t if universe == "all 17" else t.filter(~pl.col("ticker").is_in(HIGH_PRICED))
            for n in SIZES:
                x = tt.with_columns(notional=pl.min_horizontal(pl.lit(float(n)), pl.col("touch_depth_usd")))
                x = x.with_columns(usd=pl.col("notional") * pl.col("pnl") / 1e4)
                d = x.group_by("date").agg(pl.col("usd").sum()).sort("date")
                # max concurrent positions -> capital needed (one per ticker, <= notional each)
                out.append({"k": k, "tickers": universe, "size_per_trade": n,
                            "avg_size": round(x["notional"].mean()),
                            "trades_per_day": round(x.height / d.height),
                            "mean_day": round(d["usd"].mean()), "median_day": round(d["usd"].median()),
                            "stdev_day": round(d["usd"].std()), "worst_day": round(d["usd"].min()),
                            "best_day": round(d["usd"].max()), "pct_up_days": round((d["usd"] > 0).mean(), 2),
                            "per_year_252d": round(d["usd"].mean() * 252),
                            "sharpe_ann": round(d["usd"].mean() / d["usd"].std() * math.sqrt(252), 1),
                            "capital_max": round(x["notional"].max() * x["ticker"].n_unique())})
    r = pl.DataFrame(out)
    print(r)
    md = ("# Daily dollar P&L, frozen quote model, holdout period\n\n"
          f"Holdout trades ({lo} .. {hi}), entries 09:35-12:00, 1 s delay, NBBO both ways, "
          "0.3c/share/side. Each trade's size = min(size per trade, median displayed touch depth "
          "for that ticker). `capital_max` = one max-size position in every ticker at once.\n\n"
          "## Displayed touch depth (median min(bid size, ask size) x price, 09:35-12:00)\n\n"
          + common.to_markdown(dep.sort("touch_depth_usd")) + "\n## Daily P&L\n\n" + common.to_markdown(r))
    (common.RESULTS_DIR / "holdout_quotes_pnl.md").write_text(md)
    print("wrote results/holdout_quotes_pnl.md")


if __name__ == "__main__":
    main()
