"""One-time holdout test of the frozen quote model (results/holdout_plan_quotes.md).

Requires I_UNDERSTAND_HOLDOUT=1. Usage:
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.quotes_holdout
"""
from __future__ import annotations

import math
from datetime import datetime

import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from . import common
from . import quotes as Q

MODEL = common.RESULTS_DIR / "models" / "quotes_model_h300_INVALID_lookahead.txt"  # retrain after the fix
KS = [1.0, 1.5]
LAST_ENTRY_HOUR = 12
HOLD_S = 300


def simulate(df: pl.DataFrame, k: float) -> pl.DataFrame:
    """One position per ticker: enter when flat and |p| >= k (before 12:00), hold 300 s."""
    df = df.sort("ticker", "date", "tl")
    P = df["p"].to_numpy()
    T = df["tl"].to_numpy()
    hour = df["tl"].dt.hour().to_numpy()
    key = (df["ticker"] + "|" + df["date"].cast(pl.Utf8)).to_numpy()
    pnl = np.where(P > 0, df["long_300_d1"].to_numpy(), df["short_300_d1"].to_numpy()) \
        - df["fee_bp"].to_numpy()
    rows, i, n = [], 0, len(P)
    while i < n:
        if abs(P[i]) >= k and hour[i] < LAST_ENTRY_HOUR and np.isfinite(pnl[i]):
            rows.append((key[i], T[i], float(pnl[i]), "long" if P[i] > 0 else "short"))
            j = i + 1
            while j < n and key[j] == key[i] and (T[j] - T[i]) < np.timedelta64(HOLD_S, "s"):
                j += 1
            i = j
        else:
            i += 1
    t = pl.DataFrame(rows, schema={"key": pl.Utf8, "tl": pl.Datetime("us"), "pnl": pl.Float64,
                                   "side": pl.Utf8}, orient="row")
    return t.with_columns(ticker=pl.col("key").str.split("|").list.get(0),
                          date=pl.col("key").str.split("|").list.get(1).str.to_date())


def main() -> None:
    common.confirm_holdout()
    lo, hi = common.PERIODS["holdout"]
    hi = min(hi, pl.read_parquet(C.CALENDAR_PATH)["date"].max())
    cal = pl.read_parquet(C.CALENDAR_PATH).filter(pl.col("date").is_between(lo, hi), ~pl.col("early_close"))
    days = cal["date"].to_list()
    tickers = Q.pick_tickers()
    df = Q.collect(tickers, days)
    df = df.filter(pl.col("date").is_between(lo, hi),
                   pl.all_horizontal(pl.col(c).is_finite() for c in ["imb", "spread_bp"]))
    px = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "open"]).rename({"open": "px"})
    df = df.join(px, on=["ticker", "date"], how="left").with_columns(fee_bp=2 * 0.003 / pl.col("px") * 1e4)
    m = lgb.Booster(model_file=str(MODEL))
    df = df.with_columns(p=pl.Series(m.predict(df.select(Q.FEATS).to_numpy())))

    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_width_chars(200)
    md = [f"# Holdout result: quote model ({lo} .. {hi})\n",
          f"Run {datetime.now():%Y-%m-%d %H:%M}, once, per `holdout_plan_quotes.md`. "
          f"{df['date'].n_unique()} days, {df['ticker'].n_unique()} tickers, {df.height:,} snapshots.\n"]
    for k in KS:
        t = simulate(df, k)
        d = t.group_by("date").agg(pl.col("pnl").sum().alias("s"), pl.len().alias("n"))
        tstat = d["s"].mean() / d["s"].std() * math.sqrt(d.height)
        passed = t["pnl"].mean() > 0 and tstat >= 2
        line = (f"k={k}: {t.height} trades ({t.height / d.height / len(tickers):.1f}/ticker/day), "
                f"net/trade {t['pnl'].mean():.2f} bp, daily t {tstat:.2f}, positive days "
                f"{(d['s'] > 0).mean():.0%} -> {'PASS' if passed else 'FAIL'}")
        print(line)
        by_t = t.group_by("ticker").agg(pl.len().alias("n"), pl.col("pnl").mean().round(2).alias("net_bp")).sort("net_bp")
        by_h = t.with_columns(hr=pl.col("tl").dt.hour()).group_by("hr").agg(
            pl.len().alias("n"), pl.col("pnl").mean().round(2).alias("net_bp")).sort("hr")
        by_s = t.group_by("side").agg(pl.len().alias("n"), pl.col("pnl").mean().round(2).alias("net_bp"))
        by_m = t.group_by(pl.col("date").dt.strftime("%Y-%m").alias("month")).agg(
            pl.len().alias("n"), pl.col("pnl").mean().round(2).alias("net_bp")).sort("month")
        print(by_t, by_h, by_s, by_m)
        md += [f"\n## k = {k}\n", f"**{line}**\n", common.to_markdown(by_t), common.to_markdown(by_h),
               common.to_markdown(by_s), common.to_markdown(by_m)]
    out = common.RESULTS_DIR / "holdout_quotes.md"
    out.write_text("\n".join(md))
    common.log_variant("quotes_holdout", {"ks": KS, "period": [str(lo), str(hi)], "run": "once"})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
