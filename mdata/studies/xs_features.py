"""Which bar-based features predict the NEXT 30 MINUTES well beyond the spread?

Panel: the 500 most liquid names (explore median ADV, price >= $10), sampled at the
end of each half-hour slot 10:00 ... 15:30 (early-close days excluded).
Target: next-30-minute return (slot close to next slot close), minus SPY.

Features (all known at the checkpoint):
  seas_20     mean return of this ticker in the NEXT slot over the previous 20 days
              (Heston-Korajczyk-Sadka intraday periodicity)
  seas_1      same, previous day only
  ind_r30     equal-weight return of same-industry (SIC 2-digit) peers, last 30 min
  rel_r30     own last-30-min return minus ind_r30 (industry-relative move)
  rel_r60     same over 60 min
  r30, r60    own returns (minus SPY)
  bvc_30      bulk-volume-classified order-flow imbalance, last 30 min:
              sum(v * (2*Phi(r / sigma) - 1)) / sum(v), sigma = daily vol / sqrt(390)
  clv_30      volume-weighted close location in bar range, last 30 min
  vsurp       volume in the last slot / avg volume of that slot over prior 20 days
  rv_ratio    realized 1m vol last 30 min / (daily vol / sqrt(13))
  r_open, gap, r_prev_day, vwap_dev, spy_r30, slot

Evaluation (explore = in-sample, validate = out of sample):
  IC        daily average of the cross-sectional Spearman correlation with the target
  q5-q1     top-minus-bottom quintile next-30-min return (bp), long-short
  net       q5-q1 minus the round trip on both legs (avg Roll spread of the names)
  Model     LightGBM on all features, trained on explore, IC/q5-q1/net on validate,
            plus permutation importance (IC drop).

Usage: python -m mdata.studies.xs_features [--n 500]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import math
import warnings
from datetime import datetime

import duckdb
import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from ..rest import MassiveREST
from . import common
from .orb import _months

warnings.filterwarnings("ignore")
FEATS = ["seas_20", "seas_1", "ind_r30", "rel_r30", "rel_r60", "r30", "r60", "bvc_30", "clv_30",
         "vsurp", "rv_ratio", "r_open", "gap", "r_prev_day", "vwap_dev", "spy_r30", "slot"]
SLOT = 30


def sic_map(tickers: list[str]) -> pl.DataFrame:
    p = C.REF_DIR / "ticker_details.parquet"
    have = pl.read_parquet(p) if p.exists() else pl.DataFrame(schema={"ticker": pl.Utf8, "sic": pl.Utf8})
    todo = [t for t in tickers if t not in set(have["ticker"].to_list())]
    api = MassiveREST()

    def one(t):
        try:
            r = api.get(f"/v3/reference/tickers/{t}").get("results") or {}
        except Exception:  # noqa: BLE001
            r = {}
        return {"ticker": t, "sic": r.get("sic_code")}

    if todo:
        with cf.ThreadPoolExecutor(16) as ex:
            new = pl.DataFrame(list(ex.map(one, todo)), schema={"ticker": pl.Utf8, "sic": pl.Utf8})
        have = pl.concat([have, new])
        have.write_parquet(p)
    return have.filter(pl.col("ticker").is_in(tickers))


def slots_month(con, lo, hi) -> pl.DataFrame:
    src = f"read_parquet('{C.BARS_1M_DIR}/*.parquet')"
    return con.sql(f"""
      with b as (
        select b.date, b.ticker, b.minute_of_day m, b.close, b.high, b.low, b.volume,
               coalesce(b.vwap, b.close) vw, u.vol20,
               ln(b.close / lag(b.close) over (partition by b.ticker, b.date order by b.minute_of_day)) r
        from {src} b join u using (ticker, date)
        where b.session = 'rth' and b.date between '{lo}' and '{hi}'
      ), c as (
        select *, sum(vw * volume) over w / sum(volume) over w cvwap
        from b window w as (partition by ticker, date order by m)
      )
      select date, ticker, (m - {C.RTH_START}) // {SLOT} slot,
             arg_max(close, m) close, arg_max(cvwap, m) cvwap, sum(volume) vol,
             -- 2*Phi(z)-1 ~= tanh(0.851 z) (logistic approximation of the normal CDF)
             sum(volume * tanh(0.851 * r / (vol20 / sqrt(390)))) filter (where r is not null) bvc_num,
             sum(volume * (2 * close - high - low) / nullif(high - low, 0)) clv_num,
             sum(volume) filter (where high > low) clv_den,
             sqrt(sum(r * r)) rv
      from c group by all""").pl()


def build(n: int) -> pl.DataFrame:
    lo_e, hi_e = common.PERIODS["explore"]
    lo_v, hi_v = common.PERIODS["validate"]
    d = pl.read_parquet(C.DAILY_PATH)
    pick = (d.filter(pl.col("universe_equity"), pl.col("date").is_between(lo_e, hi_e))
              .group_by("ticker").agg(pl.col("adv20").median(), pl.col("close").median().alias("px"),
                                       pl.len().alias("days"))
              .filter(pl.col("px") >= 10, pl.col("days") >= 250)
              .sort("adv20", descending=True).head(n)["ticker"].to_list())
    cal = pl.read_parquet(C.CALENDAR_PATH)
    u = (d.filter(pl.col("ticker").is_in(pick + ["SPY"]),
                  pl.col("date") <= hi_v)
           .join(cal.select("date", "early_close"), on="date")
           .filter(~pl.col("early_close"), pl.col("vol20") > 0)
           .select("date", "ticker", "vol20", "gap", "close_adj", "prev_close_adj"))
    con = duckdb.connect()
    con.sql("set memory_limit='9GB'")
    con.register("u_df", u.to_arrow())
    con.sql("create table u as select * from u_df")
    # warm-up month before explore for seasonality / volume baselines
    start = common.PERIODS["explore"][0].replace(day=1)
    from datetime import date as _d
    start = _d(start.year - (start.month == 1), (start.month - 2) % 12 + 1, 1)
    parts = []
    for a, b in _months(start, hi_v):
        parts.append(slots_month(con, a, b))
        print(f"  {a:%Y-%m}: {parts[-1].height:,}", flush=True)
    s = pl.concat(parts).sort("ticker", "date", "slot")

    # Full slot grid per ticker-day is assumed (liquid names); drop days with gaps.
    s = s.filter(pl.col("slot").is_between(0, 12))
    g = ["ticker", "date"]
    s = s.with_columns(
        r_slot=(pl.col("close") / pl.col("close").shift(1).over(g) - 1),
    )
    # first slot's return is from the day's open print; use close vs. first bar close is
    # fine for seasonality; set slot-0 return from prev close (includes gap) to null.
    s = s.with_columns(pl.when(pl.col("slot") == 0).then(None).otherwise(pl.col("r_slot")).alias("r_slot"))
    spy = s.filter(pl.col("ticker") == "SPY").select("date", "slot", pl.col("r_slot").alias("spy_r"),
                                                    pl.col("close").alias("spy_close"))
    s = s.filter(pl.col("ticker") != "SPY").join(spy, on=["date", "slot"], how="left")
    s = s.with_columns(ar=pl.col("r_slot") - pl.col("spy_r"))

    # target: next slot's market-adjusted return
    s = s.with_columns(y=pl.col("ar").shift(-1).over(g), y_raw=pl.col("r_slot").shift(-1).over(g),
                       r_next_slot_id=pl.col("slot") + 1)
    # seasonality: same (next) slot on previous days, per ticker
    seas = (s.select("ticker", "date", "slot", "ar").sort("ticker", "slot", "date")
              .with_columns(seas_20=pl.col("ar").shift(1).rolling_mean(20, min_samples=10).over("ticker", "slot"),
                            seas_1=pl.col("ar").shift(1).over("ticker", "slot"),
                            vbase=pl.lit(None))
              .select("ticker", "date", pl.col("slot").alias("r_next_slot_id"), "seas_20", "seas_1"))
    vb = (s.select("ticker", "date", "slot", "vol").sort("ticker", "slot", "date")
            .with_columns(vbase=pl.col("vol").shift(1).rolling_mean(20, min_samples=10).over("ticker", "slot"))
            .select("ticker", "date", "slot", "vbase"))
    s = s.join(seas, on=["ticker", "date", "r_next_slot_id"], how="left") \
         .join(vb, on=["ticker", "date", "slot"], how="left")

    sic = sic_map(pick).with_columns(ind=pl.col("sic").str.slice(0, 2))
    s = s.join(sic.select("ticker", "ind"), on="ticker", how="left")
    s = s.with_columns(
        r30=pl.col("ar"),
        r60=pl.col("ar") + pl.col("ar").shift(1).over(g),
    )
    ind = s.group_by("date", "slot", "ind").agg(pl.col("r30").mean().alias("ind_r30"),
                                                 pl.col("r60").mean().alias("ind_r60"),
                                                 pl.len().alias("ind_n"))
    s = s.join(ind, on=["date", "slot", "ind"], how="left").with_columns(
        ind_r30=pl.when(pl.col("ind_n") >= 3).then(pl.col("ind_r30")),
        ind_r60=pl.when(pl.col("ind_n") >= 3).then(pl.col("ind_r60")))
    dd = d.filter(pl.col("ticker").is_in(pick)).select(
        "ticker", "date", "gap", "open", "vol20",
        (pl.col("close_adj") / pl.col("prev_close_adj") - 1).shift(1).over("ticker").alias("r_prev_day"))
    s = s.join(dd, on=["ticker", "date"], how="left")
    s = s.with_columns(
        rel_r30=pl.col("r30") - pl.col("ind_r30"),
        rel_r60=pl.col("r60") - pl.col("ind_r60"),
        bvc_30=pl.col("bvc_num") / pl.col("vol"),
        clv_30=pl.col("clv_num") / pl.col("clv_den"),
        vsurp=pl.col("vol") / pl.col("vbase"),
        rv_ratio=pl.col("rv") / (pl.col("vol20") / math.sqrt(13)),
        r_open=pl.col("close") / pl.col("open") - 1,
        vwap_dev=pl.col("close") / pl.col("cvwap") - 1,
        spy_r30=pl.col("spy_r"),
    )
    s = s.filter(pl.col("slot").is_between(0, 11), pl.col("y").is_not_null(),
                 pl.col("date").is_between(lo_e, hi_v))
    roll = pl.read_parquet(C.CLEAN_DIR / "barvw_scan.parquet").filter(pl.col("period") == "explore") \
        .select("ticker", (pl.col("roll_bp") / 1e4).alias("spread"))
    s = s.join(roll, on="ticker", how="left").with_columns(
        pl.col("spread").fill_null(pl.col("spread").median()).clip(0.0001, None))
    s = s.with_columns(period=pl.when(pl.col("date") <= hi_e).then(pl.lit("explore")).otherwise(pl.lit("validate")))
    return s


def ic_table(s: pl.DataFrame, col: str) -> dict:
    out = {"feature": col}
    for per in ("explore", "validate"):
        x = s.filter(pl.col("period") == per, pl.col(col).is_not_null(), pl.col(col).is_finite())
        if x.height == 0:
            continue
        x = x.with_columns(rf=pl.col(col).rank().over("date", "slot"), ry=pl.col("y").rank().over("date", "slot"),
                           q=(pl.col(col).rank().over("date", "slot") / pl.len().over("date", "slot") * 5).ceil().clip(1, 5))
        ic = x.group_by("date", "slot").agg(pl.corr("rf", "ry").alias("ic")) \
              .group_by("date").agg(pl.col("ic").mean()).drop_nulls()
        qs = x.group_by("date", "slot", "q").agg(pl.col("y").mean(), pl.col("spread").mean())
        top = qs.filter(pl.col("q") == 5)
        bot = qs.filter(pl.col("q") == 1)
        ls = top.join(bot, on=["date", "slot"], suffix="_b").with_columns(
            ls=pl.col("y") - pl.col("y_b"), cost=pl.col("spread") + pl.col("spread_b"))
        out |= {f"IC_{per[:3]}": round(ic["ic"].mean(), 4),
                f"t_{per[:3]}": round(ic["ic"].mean() / ic["ic"].std() * math.sqrt(ic.height), 2),
                f"q5q1_bp_{per[:3]}": round(ls["ls"].mean() * 1e4, 2),
                f"net_bp_{per[:3]}": round((abs(ls["ls"].mean() or 0) - (ls["cost"].mean() or 0)) * 1e4, 2)}
        if per == "explore" and ls.height:
            out["cost_bp"] = round(ls["cost"].mean() * 1e4, 2)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--rebuild", action="store_true", help="rebuild the cached panel")
    a = ap.parse_args()
    cache = C.CLEAN_DIR / f"xs_panel_{a.n}.parquet"
    if cache.exists() and not a.rebuild:
        s = pl.read_parquet(cache)
    else:
        s = build(a.n)
        keep = ["ticker", "date", "period", "y", "spread"] + FEATS  # FEATS includes slot
        s = s.select(keep)
        s.write_parquet(cache)
    print(f"panel: {s.height:,} rows, {s['ticker'].n_unique()} tickers", flush=True)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    # spy_r30 and slot are the same for every stock at a checkpoint: model inputs only.
    uni = pl.DataFrame([ic_table(s, f) for f in FEATS if f not in ("slot", "spy_r30")])
    print("\n== single features: next-30-min return vs SPY\n", uni)

    # model
    tr = s.filter(pl.col("period") == "explore").sort("date", "slot")
    te = s.filter(pl.col("period") == "validate")
    # cross-sectionally demeaned target so the model learns relative returns
    # target: cross-sectional rank of the next-30-min return (0..1, centred), robust to outliers
    tr = tr.with_columns(yd=pl.col("y").rank().over("date", "slot") / pl.len().over("date", "slot") - 0.5)
    X, Y = tr.select(FEATS).to_numpy(), tr["yd"].to_numpy()
    cut = int(len(Y) * 0.8)
    params = dict(objective="regression", learning_rate=0.03, num_leaves=31, min_data_in_leaf=2000,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0,
                  verbose=-1, num_threads=4, seed=7)
    dtr = lgb.Dataset(X[:cut], Y[:cut])
    m = lgb.train(params, dtr, 2000, valid_sets=[lgb.Dataset(X[cut:], Y[cut:], reference=dtr)],
                  callbacks=[lgb.early_stopping(100, verbose=False)])
    te = te.with_columns(pred=pl.Series(m.predict(te.select(FEATS).to_numpy(), num_iteration=m.best_iteration)))
    res = ic_table(te.with_columns(period=pl.lit("validate")), "pred")
    print("\n== LightGBM (trained on explore), validate:", {k: v for k, v in res.items() if "val" in k},
          f"best_iter={m.best_iteration}")

    def ic_of(df, col):
        x = df.with_columns(rf=pl.col(col).rank().over("date", "slot"), ry=pl.col("y").rank().over("date", "slot"))
        return x.group_by("date", "slot").agg(pl.corr("rf", "ry").alias("ic"))["ic"].mean()

    base = ic_of(te, "pred")
    rng = np.random.default_rng(0)
    imp = {}
    Xte = te.select(FEATS).to_numpy()
    for j, f in enumerate(FEATS):
        Xp = Xte.copy()
        Xp[:, j] = rng.permutation(Xp[:, j])
        imp[f] = round(base - ic_of(te.with_columns(pred=pl.Series(m.predict(Xp, num_iteration=m.best_iteration))), "pred"), 4)
    imp = dict(sorted(imp.items(), key=lambda kv: -kv[1]))
    print("permutation importance (validate IC drop):", imp)

    md = ["# Bar-based features for next-30-minute returns (500 liquid names)\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {s.height:,} ticker-slot rows. Target: next "
          "30-min return minus SPY. IC = daily mean cross-sectional Spearman; t on days; q5q1 = "
          "top-minus-bottom quintile (bp per 30 min); net = |q5q1| minus round trip on both legs "
          "(Roll spread). `exp` = explore (in-sample), `val` = validate (out of sample).\n",
          common.to_markdown(uni),
          "\n## LightGBM on all features (trained on explore, scored on validate)\n",
          str({k: v for k, v in res.items() if "val" in k}) + "\n",
          "\nPermutation importance (drop in validate IC): " + str(imp) + "\n"]
    out = common.RESULTS_DIR / "xs_features.md"
    out.write_text("\n".join(md))
    common.log_variant("xs_features", {"n": a.n, "features": FEATS, "horizon": "30m",
                                       "model": "lgbm regression on demeaned y"})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
