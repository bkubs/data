"""Does VWAP carry real predictive information in 1m/5m direction classifiers?

For each ticker, a LightGBM classifier predicts the direction of the next move from
causal features (everything known at the close of bar t). Trained on the EXPLORE
period, scored on VALIDATE (out of sample in time). The holdout is not used.

Targets (within the same session; ties dropped)
  close    sign(close[t+h] / close[t] - 1)                         the usual target
  vwap     sign(VWAP of bars t+1..t+h / VWAP of bar t - 1)         bounce-free: compares
           volume-weighted prices, so where bar t's CLOSE printed (bid vs ask)
           can't drive it

Feature groups
  base     ret_1/5/15/30 (log), ret_open, gap, vol_30, vrel_1, cumvol_rel, tod,
           range_pos, spy_ret_5
  vwap     vwap_dev (close / session VWAP - 1), vwap_dev_z (/ daily vol),
           vwap_slope_15, frac_above, spy_vwap_dev
  barvw    bar_vw_dev (bar's own VWAP / its close - 1): where volume traded inside
           the bar relative to the last print
  LEAK     dayvwap_dev: close / FULL-DAY VWAP - 1. Uses the rest of the day, i.e.
           lookahead (e.g. the `vw` field of daily bars). Demo only.

Significance = drop in out-of-sample AUC when a group is removed and the model is
retrained, with a 95% CI from a day-block bootstrap of the test set.

Usage: python -m mdata.studies.ml_vwap [--tickers MPWR ...] [--quick]
"""
from __future__ import annotations

import argparse
import warnings
from datetime import datetime

import duckdb
import lightgbm as lgb
import numpy as np
import polars as pl
from sklearn.metrics import roc_auc_score

from .. import config as C
from . import common

warnings.filterwarnings("ignore")
BASE = ["ret_1", "ret_5", "ret_15", "ret_30", "ret_open", "gap", "vol_30", "vrel_1",
        "cumvol_rel", "tod", "range_pos", "spy_ret_5"]
VWAP = ["vwap_dev", "vwap_dev_z", "vwap_slope_15", "frac_above", "spy_vwap_dev"]
BARVW = ["bar_vw_dev"]
LEAK = ["dayvwap_dev"]
PEERS = ["MPWR", "KLAC", "LRCX", "AMAT", "AVGO", "NVDA", "AMD", "ADI", "TXN", "QCOM",
         "MU", "AAPL", "MSFT", "COST", "LLY"]
PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=300,
              feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
              verbose=-1, num_threads=4, seed=7)


def load(tickers: list[str], freq: str) -> pl.DataFrame:
    root = {"1m": C.BARS_1M_DIR, "5m": C.BARS_5M_DIR}[freq]
    lo, hi = common.PERIODS["explore"][0], common.PERIODS["validate"][1]
    tl = ", ".join(f"'{t}'" for t in tickers + ["SPY"])
    b = duckdb.sql(f"""select date, ticker, minute_of_day m, open, high, low, close, volume,
                              coalesce(vwap, close) vw
                       from read_parquet('{root}/*.parquet')
                       where session = 'rth' and ticker in ({tl})
                         and date between '{lo}' and '{hi}'""").pl()
    d = pl.read_parquet(C.DAILY_PATH, columns=["date", "ticker", "gap", "vol20", "avg_vol20",
                                               "split_factor", "vwap"])
    return b.join(d.rename({"vwap": "day_vwap"}), on=["date", "ticker"], how="left")


def features(b: pl.DataFrame, freq: str) -> pl.DataFrame:
    step = 1 if freq == "1m" else 5
    k = lambda n: max(1, n // step)  # noqa: E731  bars in n minutes
    g = ["ticker", "date"]
    lc = pl.col("close").log()
    b = b.sort("ticker", "date", "m").with_columns(
        cvwap=((pl.col("vw") * pl.col("volume")).cum_sum() / pl.col("volume").cum_sum()).over(g),
        r1=lc.diff().over(g),
        day_open=pl.col("open").first().over(g),
        hi_sofar=pl.col("high").cum_max().over(g),
        lo_sofar=pl.col("low").cum_min().over(g),
        cumvol=pl.col("volume").cum_sum().over(g),
    )
    f = b.with_columns(
        *[(lc - lc.shift(k(n))).over(g).alias(f"ret_{n}") for n in (1, 5, 15, 30)],
        ret_open=pl.col("close") / pl.col("day_open") - 1,
        vol_30=pl.col("r1").rolling_std(k(30), min_samples=3).over(g),
        vrel_1=(pl.col("volume") / pl.col("volume").rolling_mean(k(30), min_samples=3)).over(g),
        cumvol_rel=pl.col("cumvol") / (pl.col("avg_vol20") * pl.col("split_factor")
                                       * (pl.col("m") - C.RTH_START + step) / 390),
        tod=pl.col("m"),
        range_pos=(pl.col("close") - pl.col("lo_sofar"))
        / (pl.col("hi_sofar") - pl.col("lo_sofar")).replace(0, None),
        vwap_dev=pl.col("close") / pl.col("cvwap") - 1,
        vwap_slope_15=(pl.col("cvwap") / pl.col("cvwap").shift(k(15)) - 1).over(g),
        frac_above=(pl.col("close") > pl.col("cvwap")).cast(pl.Float64).cum_sum().over(g)
        / pl.int_range(1, pl.len() + 1).over(g),
        bar_vw_dev=pl.col("vw") / pl.col("close") - 1,
        dayvwap_dev=pl.col("close") / pl.col("day_vwap") - 1,
    ).with_columns(vwap_dev_z=pl.col("vwap_dev") / pl.col("vol20"))
    spy = f.filter(pl.col("ticker") == "SPY").select(
        "date", "m", pl.col("ret_5").alias("spy_ret_5"), pl.col("vwap_dev").alias("spy_vwap_dev"))
    return f.filter(pl.col("ticker") != "SPY").join(spy, on=["date", "m"], how="left")


def targets(f: pl.DataFrame, h: int) -> pl.DataFrame:
    g = ["ticker", "date"]
    fut_close = pl.col("close").shift(-h).over(g)
    pv = (pl.col("vw") * pl.col("volume"))
    # VWAP of the next h bars: (sum_{t+1..t+h} vw*v) / (sum v)
    nxt_pv = pv.reverse().rolling_sum(h, min_samples=h).reverse().shift(-1).over(g)
    nxt_v = pl.col("volume").reverse().rolling_sum(h, min_samples=h).reverse().shift(-1).over(g)
    return f.with_columns(
        y_close=pl.when(fut_close > pl.col("close")).then(1).when(fut_close < pl.col("close")).then(0),
        y_vwap=pl.when(nxt_pv / nxt_v > pl.col("vw")).then(1).when(nxt_pv / nxt_v < pl.col("vw")).then(0),
    )


def fit_auc(tr: pl.DataFrame, te: pl.DataFrame, cols: list[str], y: str):
    tr = tr.filter(pl.col(y).is_not_null())
    te = te.filter(pl.col(y).is_not_null())
    n = tr.height
    cut = int(n * 0.8)  # last 20% of the (time-ordered) training period for early stopping
    X, Y = tr.select(cols).to_numpy(), tr[y].to_numpy()
    dtr = lgb.Dataset(X[:cut], Y[:cut])
    dva = lgb.Dataset(X[cut:], Y[cut:], reference=dtr)
    m = lgb.train(PARAMS, dtr, 1000, valid_sets=[dva],
                  callbacks=[lgb.early_stopping(50, verbose=False)])
    p = m.predict(te.select(cols).to_numpy(), num_iteration=m.best_iteration)
    return p, te[y].to_numpy(), te["date"].to_numpy(), m


def boot_delta(y, pa, pb, days, n=300, seed=0):
    """Day-block bootstrap of AUC(a) - AUC(b) on the same test rows."""
    rng = np.random.default_rng(seed)
    ud, inv = np.unique(days, return_inverse=True)
    idx_by_day = [np.where(inv == i)[0] for i in range(len(ud))]
    out = []
    for _ in range(n):
        pick = rng.integers(0, len(ud), len(ud))
        ix = np.concatenate([idx_by_day[i] for i in pick])
        out.append(roc_auc_score(y[ix], pa[ix]) - roc_auc_score(y[ix], pb[ix]))
    return np.percentile(out, [2.5, 97.5])


def perm_importance(m, te: pl.DataFrame, cols, y, reps=3, seed=0):
    te = te.filter(pl.col(y).is_not_null())
    X, Y = te.select(cols).to_numpy(), te[y].to_numpy()
    base = roc_auc_score(Y, m.predict(X, num_iteration=m.best_iteration))
    rng = np.random.default_rng(seed)
    imp = {}
    for j, c in enumerate(cols):
        drops = []
        for _ in range(reps):
            Xp = X.copy()
            Xp[:, j] = rng.permutation(Xp[:, j])
            drops.append(base - roc_auc_score(Y, m.predict(Xp, num_iteration=m.best_iteration)))
        imp[c] = float(np.mean(drops))
    return dict(sorted(imp.items(), key=lambda kv: -kv[1]))


def run_one(f: pl.DataFrame, ticker: str, y: str, detail: bool):
    lo_e, hi_e = common.PERIODS["explore"]
    lo_v, hi_v = common.PERIODS["validate"]
    t = f.filter(pl.col("ticker") == ticker)
    tr = t.filter(pl.col("date").is_between(lo_e, hi_e))
    te = t.filter(pl.col("date").is_between(lo_v, hi_v))
    sets = {"full": BASE + VWAP + BARVW, "no_vwap": BASE + BARVW, "no_barvw": BASE + VWAP,
            "base_only": BASE}
    if detail:
        sets |= {"vwap_only": VWAP + BARVW, "full+LEAK": BASE + VWAP + BARVW + LEAK}
    res, preds, model = {}, {}, None
    for name, cols in sets.items():
        p, yy, dd, m = fit_auc(tr, te, cols, y)
        preds[name] = p
        res[name] = roc_auc_score(yy, p)
        if name == "full":
            model, y_te, d_te = m, yy, dd
    row = {"ticker": ticker, "target": y, "n_test": len(y_te),
           **{f"auc_{k}": round(v, 4) for k, v in res.items()}}
    for k in ("no_vwap", "no_barvw", "base_only"):
        lo, hi = boot_delta(y_te, preds["full"], preds[k], d_te)
        row[f"d_{k}"] = round(res["full"] - res[k], 4)
        row[f"ci_{k}"] = f"[{lo:+.4f}, {hi:+.4f}]"
    imp = perm_importance(model, te, sets["full"], y) if detail else None
    return row, imp


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="+", default=PEERS)
    ap.add_argument("--quick", action="store_true", help="MPWR detail only")
    a = ap.parse_args()
    tick = ["MPWR"] if a.quick else a.tickers
    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_width_chars(260)
    pl.Config.set_tbl_rows(60)
    md = [f"# Is VWAP predictive in 1m/5m direction models?\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Train: explore period; test: "
          "validate period (out of sample). AUC on the test period; `d_X` = AUC(full) - "
          "AUC(without X), with 95% day-block bootstrap CI.\n"]
    configs = [("1m", 5), ("1m", 15), ("5m", 1), ("5m", 3)]
    for freq, h in configs:
        f = targets(features(load(tick, freq), freq), h)
        rows = []
        for t in tick:
            for y in ("y_close", "y_vwap"):
                detail = t == "MPWR"
                row, imp = run_one(f, t, y, detail)
                rows.append(row)
                if imp:
                    top = ", ".join(f"{k} {v * 1e4:.0f}" for k, v in list(imp.items())[:8])
                    line = f"MPWR {freq} h={h} {y}: permutation importance (AUC drop x1e4): {top}"
                    print(line, flush=True)
                    md.append(f"- {line}\n")
            print(f"  done {t} {freq} h={h}", flush=True)
        tbl = pl.DataFrame(rows)
        print(f"\n== {freq} bars, horizon {h} bars\n{tbl}", flush=True)
        md += [f"\n## {freq} bars, horizon {h} bar(s)\n", common.to_markdown(tbl)]
    out = common.RESULTS_DIR / "ml_vwap.md"
    out.write_text("\n".join(md))
    common.log_variant("ml_vwap", {"tickers": tick, "configs": configs, "train": "explore",
                                   "test": "validate"})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
