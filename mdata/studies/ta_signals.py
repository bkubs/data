"""Signal indicators vs. the same-day universe average (results/ta_plan.md, part 2).

Entry at the close of the day after the signal; hold 5 days (oscillators, candles) or 20
days (MACD, chart patterns); 10 bp per side; total returns; excess = direction x (stock -
equal-weight universe over the same window). One event per ticker per signal per holding
period (no overlapping trades). t on monthly averages.

Usage: python -m mdata.studies.ta_signals --period explore|validate|test [--only NAME ...]
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .ta_levels import universe

PERIODS = {"explore": (date(2017, 12, 1), date(2021, 12, 31)),
           "validate": (date(2022, 1, 1), date(2023, 12, 31)),
           "test": (date(2024, 1, 1), date(2026, 11, 30))}
COST = 0.0010
# name -> (direction, holding days)
SIGNALS = {"RSI2_LT10_UPTREND": (1, 5), "BOLLINGER_LOWER": (1, 5), "DOWN3": (1, 5),
           "MACD_BULL_CROSS": (1, 20), "MACD_BEAR_CROSS": (-1, 20), "STOCH_CROSS_UP20": (1, 5),
           "BULL_ENGULFING": (1, 5), "BEAR_ENGULFING": (-1, 5), "HAMMER": (1, 5), "SHOOTING_STAR": (-1, 5),
           "DOJI_ABS": (0, 5), "INV_HEAD_SHOULDERS": (1, 20), "HEAD_SHOULDERS": (-1, 20),
           "DOUBLE_BOTTOM": (1, 20), "DOUBLE_TOP": (-1, 20)}


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "open", "high", "low", "close_adj", "split_factor",
                                 "ret_tr"]).filter(pl.col("ticker").is_in(universe()))
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "day_idx")
    sf = pl.col("split_factor")
    return d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf,
                          c=pl.col("close_adj"),
                          tri=(1 + pl.col("ret_tr").fill_null(0)).cum_prod().over("ticker"))


def indicators(d: pl.DataFrame) -> pl.DataFrame:
    g = "ticker"
    c, o, h, l = pl.col("c"), pl.col("o"), pl.col("h"), pl.col("l")
    ch = c.diff().over(g)
    # RSI(2), Wilder smoothing (alpha = 1/2)
    up = ch.clip(0, None).ewm_mean(alpha=0.5, adjust=False).over(g)
    dn = (-ch).clip(0, None).ewm_mean(alpha=0.5, adjust=False).over(g)
    ema = lambda s, n: s.ewm_mean(span=n, adjust=False).over(g)  # noqa: E731
    d = d.with_columns(
        rsi2=100 - 100 / (1 + up / dn),
        sma200=c.rolling_mean(200, min_samples=200).over(g),
        sma20=c.rolling_mean(20, min_samples=20).over(g), sd20=c.rolling_std(20, min_samples=20).over(g),
        macd=ema(c, 12) - ema(c, 26),
        hh14=h.rolling_max(14, min_samples=14).over(g), ll14=l.rolling_min(14, min_samples=14).over(g),
        c1=c.shift(1).over(g), c2=c.shift(2).over(g), c3=c.shift(3).over(g), c5=c.shift(5).over(g),
        o1=o.shift(1).over(g),
        body=(c - o).abs(), rng=h - l,
        lower=pl.min_horizontal(o, c) - l, upper=h - pl.max_horizontal(o, c),
    ).with_columns(
        macd_sig=pl.col("macd").ewm_mean(span=9, adjust=False).over(g),
        k_fast=100 * (c - pl.col("ll14")) / (pl.col("hh14") - pl.col("ll14")),
    ).with_columns(k_slow=pl.col("k_fast").rolling_mean(3, min_samples=3).over(g)).with_columns(
        md=pl.col("macd") - pl.col("macd_sig"))
    down_prior = pl.col("c1") < pl.col("c5")
    up_prior = pl.col("c1") > pl.col("c5")
    sig = {
        "RSI2_LT10_UPTREND": (pl.col("rsi2") < 10) & (c > pl.col("sma200")),
        "BOLLINGER_LOWER": c < pl.col("sma20") - 2 * pl.col("sd20"),
        "DOWN3": (c < pl.col("c1")) & (pl.col("c1") < pl.col("c2")) & (pl.col("c2") < pl.col("c3")),
        "MACD_BULL_CROSS": (pl.col("md") > 0) & (pl.col("md").shift(1).over(g) <= 0),
        "MACD_BEAR_CROSS": (pl.col("md") < 0) & (pl.col("md").shift(1).over(g) >= 0),
        "STOCH_CROSS_UP20": (pl.col("k_slow") >= 20) & (pl.col("k_slow").shift(1).over(g) < 20),
        "BULL_ENGULFING": (pl.col("c1") < pl.col("o1")) & (c > o) & (o <= pl.col("c1")) & (c >= pl.col("o1")) & down_prior,
        "BEAR_ENGULFING": (pl.col("c1") > pl.col("o1")) & (c < o) & (o >= pl.col("c1")) & (c <= pl.col("o1")) & up_prior,
        "HAMMER": (pl.col("rng") > 0) & (pl.col("lower") >= 2 * pl.col("body")) & (pl.col("upper") <= 0.5 * pl.col("body"))
        & (pl.col("body") <= 0.35 * pl.col("rng")) & down_prior,
        "SHOOTING_STAR": (pl.col("rng") > 0) & (pl.col("upper") >= 2 * pl.col("body")) & (pl.col("lower") <= 0.5 * pl.col("body"))
        & (pl.col("body") <= 0.35 * pl.col("rng")) & up_prior,
        "DOJI_ABS": (pl.col("rng") > 0) & (pl.col("body") <= 0.1 * pl.col("rng")),
    }
    d = d.with_columns(**{k: v.fill_null(False) for k, v in sig.items()})
    return add_patterns(d)


def add_patterns(d: pl.DataFrame, w: int = 3, tol: float = 0.03, span: int = 60) -> pl.DataFrame:
    """Chart patterns from confirmed local extrema of closes (extremum within +/- w days,
    known w days later). Signal = first close through the neckline within 20 days of the
    last extremum's confirmation."""
    out = []
    names = ["HEAD_SHOULDERS", "INV_HEAD_SHOULDERS", "DOUBLE_TOP", "DOUBLE_BOTTOM"]
    for (_,), g in d.group_by("ticker", maintain_order=True):
        c = g["c"].to_numpy()
        n = len(c)
        flags = {k: np.zeros(n, dtype=bool) for k in names}
        ext = []  # (idx, type +1 max / -1 min, value)
        pending = []  # (name, neckline, direction, deadline)
        for t in range(n):
            i = t - w  # extremum candidate confirmed today
            if i >= w:
                win = c[i - w:i + w + 1]
                typ = 1 if c[i] == win.max() else (-1 if c[i] == win.min() else 0)
                if typ:
                    if ext and ext[-1][1] == typ:  # keep the more extreme of consecutive same-type points
                        if (typ == 1 and c[i] > ext[-1][2]) or (typ == -1 and c[i] < ext[-1][2]):
                            ext[-1] = (i, typ, c[i])
                    else:
                        ext.append((i, typ, c[i]))
                    e = ext[-5:]
                    if len(e) == 5 and e[-1][0] - e[0][0] <= span:
                        v = [x[2] for x in e]
                        if e[0][1] == 1 and v[2] > v[0] and v[2] > v[4] and abs(v[0] - v[4]) <= tol * (v[0] + v[4]) / 2 \
                                and abs(v[1] - v[3]) <= tol * (v[1] + v[3]) / 2:
                            pending.append(("HEAD_SHOULDERS", min(v[1], v[3]), -1, t + 20))
                        if e[0][1] == -1 and v[2] < v[0] and v[2] < v[4] and abs(v[0] - v[4]) <= tol * (v[0] + v[4]) / 2 \
                                and abs(v[1] - v[3]) <= tol * (v[1] + v[3]) / 2:
                            pending.append(("INV_HEAD_SHOULDERS", max(v[1], v[3]), 1, t + 20))
                    e3 = ext[-3:]
                    if len(e3) == 3 and 10 <= e3[2][0] - e3[0][0] <= span:
                        a, b, cc = (x[2] for x in e3)
                        if e3[0][1] == 1 and abs(a - cc) <= 0.02 * (a + cc) / 2 and b <= min(a, cc) * 0.97:
                            pending.append(("DOUBLE_TOP", b, -1, t + 20))
                        if e3[0][1] == -1 and abs(a - cc) <= 0.02 * (a + cc) / 2 and b >= max(a, cc) * 1.03:
                            pending.append(("DOUBLE_BOTTOM", b, 1, t + 20))
            keep = []
            for nm, neck, dr, dl in pending:
                if t > dl:
                    continue
                if (dr == -1 and c[t] < neck) or (dr == 1 and c[t] > neck):
                    flags[nm][t] = True
                else:
                    keep.append((nm, neck, dr, dl))
            pending = keep
        out.append(g.with_columns(**{k: pl.Series(v) for k, v in flags.items()}))
    return pl.concat(out)


def evaluate(d: pl.DataFrame, lo, hi, only=None) -> pl.DataFrame:
    s = d.select("ticker", pl.col("day_idx").alias("k"), "tri").sort("k")
    cal_months = d.select("day_idx", "date").unique()
    rows = []
    benches = {}
    for name, (dr, H) in SIGNALS.items():
        if only and name not in only:
            continue
        ev = d.filter(pl.col(name), pl.col("date").is_between(lo, hi)).select("ticker", "day_idx", "date") \
            .sort("ticker", "day_idx")
        # one event per ticker per holding period (no overlapping trades)
        keep, last = [], {}
        for tk, di in ev.select("ticker", "day_idx").rows():
            if tk in last and di - last[tk] <= H:
                continue
            last[tk] = di
            keep.append((tk, di))
        ev = pl.DataFrame(keep, schema={"ticker": pl.Utf8, "day_idx": pl.Int64}, orient="row") \
            .join(cal_months, on="day_idx").with_columns(e=pl.col("day_idx") + 1, x=pl.col("day_idx") + 1 + H)
        if H not in benches:
            u = d.filter(pl.col("date").is_between(lo, hi)).select("ticker", pl.col("day_idx").alias("e"),
                                                                   pl.col("tri").alias("t0"))
            u = u.with_columns(k=pl.col("e") + H).sort("k").join_asof(s, on="k", by="ticker", strategy="backward")
            benches[H] = u.with_columns(r=(pl.col("tri") / pl.col("t0") - 1).clip(-1, 3)).group_by("e").agg(
                pl.col("r").mean().alias("bench"))
        a = ev.join(s.rename({"k": "e", "tri": "t0"}), on=["ticker", "e"], how="inner")
        b = a.select("ticker", "e", pl.col("x").alias("k")).sort("k").join_asof(s, on="k", by="ticker", strategy="backward")
        r = a.join(b.select("ticker", "e", pl.col("tri").alias("t1")), on=["ticker", "e"]).with_columns(
            r=(pl.col("t1") / pl.col("t0") - 1).clip(-1, 3)).join(benches[H], on="e", how="left") \
            .with_columns(ex=pl.col("r") - pl.col("bench"), month=pl.col("date").dt.truncate("1mo"))
        if dr == 0:  # doji: is the next move bigger than usual? |excess| vs. all days of the same ticker
            base = d.filter(pl.col("date").is_between(lo, hi)).select("ticker", pl.col("day_idx").alias("e"))
            r = r.with_columns(net=pl.col("ex").abs())
            allabs = base.join(s.rename({"k": "e", "tri": "t0"}), on=["ticker", "e"]).with_columns(k=pl.col("e") + H) \
                .sort("k").join_asof(s, on="k", by="ticker", strategy="backward").with_columns(
                rr=(pl.col("tri") / pl.col("t0") - 1).clip(-1, 3)).join(benches[H], on="e") \
                .group_by("ticker").agg((pl.col("rr") - pl.col("bench")).abs().mean().alias("base_abs"))
            r = r.join(allabs, on="ticker").with_columns(net=pl.col("net") - pl.col("base_abs"))
        else:
            r = r.with_columns(net=dr * pl.col("ex") - 2 * COST)
        mo = r.group_by("month").agg(pl.col("net").mean())
        rows.append({"signal": name, "direction": {1: "long", -1: "short", 0: "|move|"}[dr], "hold_days": H,
                     "events": r.height, "mean_net_bp": round(r["net"].mean() * 1e4, 1),
                     "median_net_bp": round(r["net"].median() * 1e4, 1), "hit": round((r["net"] > 0).mean(), 3),
                     "t": round(mo["net"].mean() / mo["net"].std() * math.sqrt(mo.height), 2), "months": mo.height})
    return pl.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1, only for signals that passed validation).")
    lo, hi = PERIODS[a.period]
    d = indicators(load())
    r = evaluate(d, lo, hi, a.only)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print(f"{a.period} {lo}..{hi}")
    print(r)
    (common.RESULTS_DIR / f"ta_signals_{a.period}.md").write_text(
        f"# Signal indicators: {a.period} ({lo} .. {hi})\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. "
        "Net excess return per trade vs. the same-day equal-weight universe (1,410 securities > $50), entry "
        "next close, 10 bp per side; doji row = |excess move| minus the stock's usual |excess move|. "
        "t on monthly averages.\n\n" + common.to_markdown(r))
    common.log_variant("ta_signals", {"period": a.period, "signals": a.only or list(SIGNALS)})
    print(f"wrote results/ta_signals_{a.period}.md")


if __name__ == "__main__":
    main()
