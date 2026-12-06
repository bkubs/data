"""Quote/trade features: do they predict the MID beyond the spread?

Stocks   MPWR + the 4 highest-ADV names in each Roll-spread tier (<2, 2-4, 4-8, >=8 bp)
         from barvw_scan (liquid common stock, price >= $10).
Days     45 random explore days + 35 random validate days (seed 7), no early closes,
         and per ticker no earnings window (-1/0/+1).
Grid     every 10 s from 09:35:00 to 15:50:00 ET. State = last NBBO at/before t.
Features (all known at t)
  imb        (bid size - ask size) / (bid size + ask size)
  ofi_10/60  Cont-Kukanov-Stoikov order-flow imbalance over the last 10/60 s,
             normalized by the trailing 30-min median top-of-book depth
  tsv_10/60  signed trade volume share (Lee-Ready: price vs. prevailing mid) last 10/60 s
  ntr_60     trades in the last 60 s (relative to the trailing 30-min average)
  lt_pos     last trade price vs. mid, in half-spreads (-1 = at bid, +1 = at ask)
  r_mid_60/300  past mid return (bp)
  spr_rel    spread / trailing 30-min median spread;  spread_bp
NOTE: results produced before this fix (whole-day normalizers) are INVALID: lookahead.
Targets  dmid_60 / dmid_300: future mid change (bp)
         taker P&L: long = bid(t+h)/ask(t) - 1, short = bid(t)/ask(t+h) - 1 (bp)
         latency: the same with entry at the NBBO 0.25 / 1 / 5 s after the signal
         (pnl_delay_025s / _1s / _5s), exit h seconds after entry

Evaluation
  1. Per feature, deciles (per-ticker thresholds from explore): mean future mid move
     vs. mean spread, explore and validate.
  2. LightGBM (pooled, scale-free features + spread) predicting dmid in units of
     the spread; trained on explore days, then on validate: trade only when the
     predicted move exceeds k x spread; report taker P&L per trade.
Costs: NBBO quoted spread (round lots only; for high-priced stocks much of the real
liquidity is odd lots INSIDE the NBBO) and effective spread = 2 x |trade - mid| / mid,
size-weighted over the last 60 s of actual trades. Exchange fees (~0.3c/share) are
not included.

Usage: python -m mdata.studies.quotes [--explore-days 45 --validate-days 35]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import math
import multiprocessing as mp
import random
import warnings
from datetime import date, datetime, time, timedelta

import lightgbm as lgb
import numpy as np
import polars as pl

from .. import config as C
from ..rest import MassiveREST
from . import common

warnings.filterwarnings("ignore")
QDIR = C.DATA_DIR / "quotes"
FEATS = ["imb", "ofi_10", "ofi_60", "tsv_10", "tsv_60", "ntr_60", "lt_pos", "r_mid_60",
         "r_mid_300", "spr_rel", "spread_bp"]
HS = [60, 300]
DELAYS = [(0.25, "025"), (1, "1"), (5, "5")]  # execution latency scenarios (seconds)


def pick_tickers() -> list[str]:
    s = pl.read_parquet(C.CLEAN_DIR / "barvw_scan.parquet").filter(
        pl.col("period") == "explore", pl.col("roll_bp") > 0, pl.col("px") >= 10, pl.col("adv_m") >= 50)
    s = s.with_columns(tier=pl.col("roll_bp").cut([2, 4, 8], labels=["<2", "2-4", "4-8", ">=8"]))
    out = ["MPWR"]
    for t in ["<2", "2-4", "4-8", ">=8"]:
        out += [x for x in s.filter(pl.col("tier") == t).sort("adv_m", descending=True)["ticker"].head(5)
                if x not in out][:4]
    return out


def pick_days(n_e: int, n_v: int) -> list[date]:
    cal = pl.read_parquet(C.CALENDAR_PATH).filter(~pl.col("early_close"))
    rng = random.Random(7)
    out = []
    for per, n in (("explore", n_e), ("validate", n_v)):
        lo, hi = common.PERIODS[per]
        ds = cal.filter(pl.col("date").is_between(lo, hi))["date"].to_list()
        out += sorted(rng.sample(ds, n))
    return out


def _fetch(api, kind: str, t: str, d: date) -> list[dict]:
    lo = datetime.combine(d, time(9, 29)).isoformat() + "-04:00" if _dst(d) else \
        datetime.combine(d, time(9, 29)).isoformat() + "-05:00"
    hi = datetime.combine(d, time(16, 0)).isoformat() + ("-04:00" if _dst(d) else "-05:00")
    fields = {"quotes": ["sip_timestamp", "bid_price", "ask_price", "bid_size", "ask_size"],
              "trades": ["sip_timestamp", "price", "size"]}[kind]
    rows = []
    for r in api.paginate(f"/v3/{kind}/{t}", {"timestamp.gte": lo, "timestamp.lt": hi, "limit": 50000,
                                              "order": "asc", "sort": "timestamp"}):
        rows.append({k: r.get(k) for k in fields})
    return rows


def _dst(d: date) -> bool:
    """US daylight saving: second Sunday of March .. first Sunday of November."""
    m2 = date(d.year, 3, 8) + timedelta((6 - date(d.year, 3, 8).weekday()) % 7)
    n1 = date(d.year, 11, 1) + timedelta((6 - date(d.year, 11, 1).weekday()) % 7)
    return m2 <= d < n1


def ticker_day(t: str, d: date) -> str:
    QDIR.mkdir(parents=True, exist_ok=True)
    out = QDIR / f"{t}_{d}.parquet"
    if out.exists():
        return "skip"
    api = MassiveREST()
    q = pl.DataFrame(_fetch(api, "quotes", t, d), schema={"sip_timestamp": pl.Int64, "bid_price": pl.Float64,
                     "ask_price": pl.Float64, "bid_size": pl.Float64, "ask_size": pl.Float64})
    tr = pl.DataFrame(_fetch(api, "trades", t, d), schema={"sip_timestamp": pl.Int64, "price": pl.Float64,
                      "size": pl.Float64})
    q = q.rename({"sip_timestamp": "ts", "bid_price": "b", "ask_price": "a", "bid_size": "bs",
                  "ask_size": "as_"}).filter(pl.col("b") > 0, pl.col("a") > pl.col("b"),
                                             pl.col("bs") > 0, pl.col("as_") > 0).sort("ts")
    if q.height < 100:
        pl.DataFrame().write_parquet(out)
        return "empty"
    q = q.with_columns(mid=(pl.col("a") + pl.col("b")) / 2, depth=(pl.col("bs") + pl.col("as_")) / 2)
    bp, ap, bsp, asp = (pl.col(c).shift(1) for c in ("b", "a", "bs", "as_"))
    e = ((pl.col("b") >= bp).cast(pl.Float64) * pl.col("bs") - (pl.col("b") <= bp).cast(pl.Float64) * bsp
         - (pl.col("a") <= ap).cast(pl.Float64) * pl.col("as_") + (pl.col("a") >= ap).cast(pl.Float64) * asp)
    q = q.with_columns(ofi_cum=e.fill_null(0).cum_sum())
    # CAUSAL normalizers: trailing 30-minute medians of depth and relative spread up to
    # each quote (an earlier version used whole-day medians, which leaked the day's
    # future price level through spread_bp / spr_rel and invalidated the results).
    q = q.with_columns(dt_=pl.from_epoch("ts", time_unit="ns"))
    q = q.with_columns(
        med_depth=pl.col("depth").rolling_median_by("dt_", window_size="30m"),
        med_spread=((pl.col("a") - pl.col("b")) / pl.col("mid")).rolling_median_by("dt_", window_size="30m"),
    ).drop("dt_")

    tr = tr.rename({"sip_timestamp": "ts"}).filter(pl.col("size") > 0).sort("ts")
    tr = tr.join_asof(q.select("ts", "mid", "a", "b"), on="ts", strategy="backward",
                      allow_exact_matches=False)
    tr = tr.with_columns(sgn=pl.when(pl.col("price") > pl.col("mid")).then(1.0)
                         .when(pl.col("price") < pl.col("mid")).then(-1.0).otherwise(0.0))
    tr = tr.with_columns(es=2 * (pl.col("price") - pl.col("mid")).abs() / pl.col("mid") * 1e4)
    tr = tr.with_columns(es_cum=(pl.col("es") * pl.col("size")).fill_null(0).cum_sum(),
                         sv_cum=(pl.col("sgn") * pl.col("size")).cum_sum(), v_cum=pl.col("size").cum_sum(),
                         n_cum=pl.int_range(1, pl.len() + 1))
    tz = "America/New_York"
    t0 = datetime.combine(d, time(9, 35))
    t1 = datetime.combine(d, time(15, 50))
    grid = pl.DataFrame({"tl": pl.datetime_range(t0, t1, "10s", eager=True)}).with_columns(
        ts=pl.col("tl").dt.replace_time_zone(tz).dt.timestamp("ns"))

    def at(df, cols, off_s, suffix):
        g = grid.select(pl.col("ts") + int(off_s * 1e9)).with_columns(key=pl.col("ts")).sort("ts")
        r = g.join_asof(df.select(["ts"] + cols), on="ts", strategy="backward")
        return r.select(pl.col("key").alias("ts_k"), *[pl.col(c).alias(f"{c}{suffix}") for c in cols]) \
            .with_columns((pl.col("ts_k") - int(off_s * 1e9)).alias("ts")).drop("ts_k")

    qc = ["b", "a", "bs", "as_", "mid", "ofi_cum", "med_depth", "med_spread"]
    tc = ["sv_cum", "v_cum", "n_cum", "price", "es_cum"]
    f = grid
    offs = [(0, ""), (-10, "_m10"), (-60, "_m60"), (-300, "_m300"), (60, "_p60"), (300, "_p300")]
    # execution delay: enter at the NBBO `dl` seconds after the signal, exit h seconds later
    offs += [(dl + h, f"_d{tag}_p{h}") for dl, tag in DELAYS for h in (0,) + tuple(HS)]
    for off, suf in offs:
        f = f.join(at(q, qc, off, suf), on="ts", how="left")
    for off, suf in ((0, ""), (-10, "_m10"), (-60, "_m60")):
        f = f.join(at(tr, tc, off, suf), on="ts", how="left")
    spread = pl.col("a") - pl.col("b")
    f = f.with_columns(
        imb=(pl.col("bs") - pl.col("as_")) / (pl.col("bs") + pl.col("as_")),
        ofi_10=(pl.col("ofi_cum") - pl.col("ofi_cum_m10")) / pl.col("med_depth"),
        ofi_60=(pl.col("ofi_cum") - pl.col("ofi_cum_m60")) / pl.col("med_depth"),
        tsv_10=(pl.col("sv_cum") - pl.col("sv_cum_m10")) / (pl.col("v_cum") - pl.col("v_cum_m10")),
        tsv_60=(pl.col("sv_cum") - pl.col("sv_cum_m60")) / (pl.col("v_cum") - pl.col("v_cum_m60")),
        ntr_60=(pl.col("n_cum") - pl.col("n_cum_m60")),
        lt_pos=(pl.col("price") - pl.col("mid")) / (spread / 2),
        r_mid_60=(pl.col("mid") / pl.col("mid_m60") - 1) * 1e4,
        r_mid_300=(pl.col("mid") / pl.col("mid_m300") - 1) * 1e4,
        spread_bp=spread / pl.col("mid") * 1e4,
        eff_spread_bp=(pl.col("es_cum") - pl.col("es_cum_m60")) / (pl.col("v_cum") - pl.col("v_cum_m60")),
        spr_rel=(spread / pl.col("mid")) / pl.col("med_spread"),
        dmid_60=(pl.col("mid_p60") / pl.col("mid") - 1) * 1e4,
        dmid_300=(pl.col("mid_p300") / pl.col("mid") - 1) * 1e4,
        long_60=(pl.col("b_p60") / pl.col("a") - 1) * 1e4,
        short_60=(pl.col("b") / pl.col("a_p60") - 1) * 1e4,
        long_300=(pl.col("b_p300") / pl.col("a") - 1) * 1e4,
        short_300=(pl.col("b") / pl.col("a_p300") - 1) * 1e4,
    ).with_columns(
                   # trades in the last 60 s relative to the trailing 30-min average (causal)
                   ntr_60=pl.col("ntr_60") / pl.col("ntr_60").rolling_mean(180, min_samples=6),
                   *[(pl.col(f"b_d{tag}_p{h}") / pl.col(f"a_d{tag}_p0") - 1).mul(1e4).alias(f"long_{h}_d{tag}")
                     for _, tag in DELAYS for h in HS],
                   *[(pl.col(f"b_d{tag}_p0") / pl.col(f"a_d{tag}_p{h}") - 1).mul(1e4).alias(f"short_{h}_d{tag}")
                     for _, tag in DELAYS for h in HS])
    keep = ["tl"] + FEATS + ["eff_spread_bp", "dmid_60", "dmid_300", "long_60", "short_60", "long_300",
                             "short_300"] + [f"{sd}_{h}_d{tag}" for sd in ("long", "short") for _, tag in DELAYS
                                             for h in HS]
    f.select(keep).with_columns(ticker=pl.lit(t), date=pl.lit(d)).write_parquet(out)
    return "ok"


def collect(tickers, days, workers=12):
    QDIR.mkdir(parents=True, exist_ok=True)
    ne = pl.read_parquet(C.DAILY_PATH, columns=["ticker", "date", "near_earnings"]).filter(
        pl.col("ticker").is_in(tickers), pl.col("near_earnings"))
    bad = set(zip(ne["ticker"].to_list(), ne["date"].to_list()))
    jobs = [(t, d) for t in tickers for d in days if (t, d) not in bad]
    print(f"{len(tickers)} tickers x {len(days)} days -> {len(jobs)} ticker-days "
          f"({len(tickers) * len(days) - len(jobs)} earnings-window days skipped)", flush=True)
    done = 0
    with cf.ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as ex:
        futs = {ex.submit(ticker_day, t, d): (t, d) for t, d in jobs}
        for fu in cf.as_completed(futs):
            try:
                fu.result()
            except Exception as e:  # noqa: BLE001
                print("  FAILED", futs[fu], e, flush=True)
            done += 1
            if done % 100 == 0:
                print(f"  {done}/{len(jobs)}", flush=True)
    files = [QDIR / f"{t}_{d}.parquet" for t, d in jobs]
    return pl.concat([pl.read_parquet(p) for p in files if p.exists() and p.stat().st_size > 400],
                     how="diagonal_relaxed")


def deciles(df: pl.DataFrame, feat: str, h: int) -> pl.DataFrame:
    lo_e, hi_e = common.PERIODS["explore"]
    thr = df.filter(pl.col("date") <= hi_e).group_by("ticker").agg(
        pl.col(feat).quantile(q).alias(f"q{int(q * 10)}") for q in (0.1, 0.9))
    x = df.join(thr, on="ticker").with_columns(
        side=pl.when(pl.col(feat) >= pl.col("q9")).then(pl.lit("top10%"))
        .when(pl.col(feat) <= pl.col("q1")).then(pl.lit("bottom10%")))
    x = x.filter(pl.col("side").is_not_null(), pl.col(f"dmid_{h}").is_not_null()).with_columns(
        period=pl.when(pl.col("date") <= hi_e).then(pl.lit("exp")).otherwise(pl.lit("val")))
    return x.group_by("period", "side").agg(pl.col(f"dmid_{h}").mean().round(2).alias("dmid_bp"),
                                             pl.col("spread_bp").mean().round(2).alias("spread_bp"),
                                             pl.col("eff_spread_bp").mean().round(2).alias("eff_bp"),
                                             pl.len().alias("n")).sort("period", "side")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--explore-days", type=int, default=45)
    ap.add_argument("--validate-days", type=int, default=35)
    a = ap.parse_args()
    tickers = pick_tickers()
    days = pick_days(a.explore_days, a.validate_days)
    df = collect(tickers, days)
    df = df.filter(pl.all_horizontal(pl.col(c).is_finite() for c in ["imb", "spread_bp", "dmid_60"]))
    lo_e, hi_e = common.PERIODS["explore"]
    tiers = pl.read_parquet(C.CLEAN_DIR / "barvw_scan.parquet").filter(pl.col("period") == "explore") \
        .select("ticker", "roll_bp")
    df = df.join(tiers, on="ticker", how="left")
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    summ = df.group_by("ticker").agg(pl.col("spread_bp").median().round(2).alias("quoted_spread_bp"),
                                     pl.col("roll_bp").first(), pl.len().alias("samples"),
                                     pl.col("eff_spread_bp").median().round(2).alias("effective_spread_bp"),
                                     pl.col("dmid_60").abs().median().round(2).alias("med_abs_dmid60"),
                                     pl.col("dmid_300").abs().median().round(2).alias("med_abs_dmid300")) \
        .sort("quoted_spread_bp")
    print(summ)
    md = ["# Quote/trade features vs. the spread\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. {df.height:,} 10-second samples, "
          f"{df['ticker'].n_unique()} tickers, {df['date'].n_unique()} days (explore + validate). "
          "Mid moves and spreads in bp. Taker P&L = cross the spread to enter and exit.\n",
          "## Tickers\n", common.to_markdown(summ)]

    rows = []
    for feat in FEATS:
        if feat in ("spread_bp", "spr_rel"):
            continue
        for h in HS:
            t = deciles(df, feat, h)
            g = {(r["period"], r["side"]): r for r in t.iter_rows(named=True)}
            for per in ("exp", "val"):
                top, bot = g.get((per, "top10%")), g.get((per, "bottom10%"))
                if top and bot:
                    rows.append({"feature": feat, "h": h, "period": per,
                                 "dmid_top10": top["dmid_bp"], "dmid_bot10": bot["dmid_bp"],
                                 "top_minus_bot": round(top["dmid_bp"] - bot["dmid_bp"], 2),
                                 "quoted_spread": round((top["spread_bp"] + bot["spread_bp"]) / 2, 2),
                                 "eff_spread": round(((top["eff_bp"] or 0) + (bot["eff_bp"] or 0)) / 2, 2)})
    u = pl.DataFrame(rows)
    print("\n== single features: mid move (bp) after top/bottom decile vs. spread\n", u)
    md += ["\n## Single features: future mid move after the top/bottom decile\n",
           "`top_minus_bot` should be compared with the spread (a taker pays ~1 spread per round "
           "trip). `quoted_spread` = NBBO (round lots only); `eff_spread` = 2 x |trade - mid| of "
           "actual trades in the last 60 s (what small orders typically pay, odd lots inside "
           "the NBBO included).\n", common.to_markdown(u)]

    # Model
    df = df.with_columns(period=pl.when(pl.col("date") <= hi_e).then(pl.lit("exp")).otherwise(pl.lit("val")))
    res = []
    for h in HS:
        d_ = df.filter(pl.col(f"dmid_{h}").is_not_null()).with_columns(
            yz=pl.col(f"dmid_{h}") / pl.col("spread_bp"))
        tr = d_.filter(pl.col("period") == "exp").sort("date", "tl")
        te = d_.filter(pl.col("period") == "val")
        X, Y = tr.select(FEATS).to_numpy(), tr["yz"].clip(-10, 10).to_numpy()
        cut = int(len(Y) * 0.8)
        params = dict(objective="huber", alpha=1.0, learning_rate=0.03, num_leaves=31, min_data_in_leaf=500,
                      feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0,
                      verbose=-1, num_threads=4, seed=7)
        dtr = lgb.Dataset(X[:cut], Y[:cut])
        m = lgb.train(params, dtr, 2000, valid_sets=[lgb.Dataset(X[cut:], Y[cut:], reference=dtr)],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        te = te.with_columns(p=pl.Series(m.predict(te.select(FEATS).to_numpy(), num_iteration=m.best_iteration)))
        corr = te.select(pl.corr("p", "yz", method="spearman")).item()
        for k in (0.25, 0.5, 0.75, 1.0, 1.5):
            sel = te.filter(pl.col("p").abs() >= k)
            if sel.height == 0:
                res.append({"h": h, "k_spreads": k, "trades": 0})
                continue
            pnl = pl.when(pl.col("p") > 0).then(pl.col(f"long_{h}")).otherwise(pl.col(f"short_{h}"))
            dm = pl.col(f"dmid_{h}") * pl.col("p").sign()
            sel = sel.with_columns(pnl=pnl, dm=dm)
            daily = sel.group_by("date").agg(pl.col("pnl").mean())
            res.append({"h": h, "k_spreads": k, "trades": sel.height,
                        "share_of_samples": round(sel.height / te.height, 4),
                        "mid_move_bp": round(sel["dm"].mean(), 2),
                        "spread_bp": round(sel["spread_bp"].mean(), 2),
                        "eff_spread_bp": round(sel["eff_spread_bp"].mean(), 2),
                        "taker_pnl_nbbo_bp": round(sel["pnl"].mean(), 2),
                        "pnl_at_eff_spread_bp": round(sel["dm"].mean() - sel["eff_spread_bp"].mean(), 2),
                        **{f"pnl_delay_{tag}s": round(sel.select(pl.when(pl.col("p") > 0)
                                                                .then(pl.col(f"long_{h}_d{tag}"))
                                                                .otherwise(pl.col(f"short_{h}_d{tag}"))).to_series().mean(), 2)
                           for _, tag in DELAYS},
                        "t_daily": round(daily["pnl"].mean() / daily["pnl"].std() * math.sqrt(daily.height), 2)
                        if daily.height > 2 else None,
                        "tickers": sel["ticker"].n_unique()})
        imp = dict(zip(FEATS, m.feature_importance("gain").round(0)))
        res_line = f"h={h}s: validate rank corr(pred, mid move) = {corr:.3f}; best_iter {m.best_iteration}; " \
                   f"gain importance {dict(sorted(imp.items(), key=lambda kv: -kv[1]))}"
        print(res_line)
        md.append(f"\n- {res_line}\n")
    r = pl.DataFrame(res)
    print("\n== model, validate: trade only when |predicted mid move| >= k x spread\n", r)
    md += ["\n## LightGBM (trained on explore days), validate days: taker P&L when "
           "|predicted mid move| >= k spreads\n", common.to_markdown(r)]
    out = common.RESULTS_DIR / "quotes.md"
    out.write_text("\n".join(md))
    common.log_variant("quotes", {"tickers": tickers, "days": len(days), "grid": "10s",
                                  "horizons": HS, "features": FEATS})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
