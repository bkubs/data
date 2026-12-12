"""Momentum swing-trading systems on daily bars (results/swing_plan.md).

Usage:
  python -m mdata.studies.swing --period explore
  python -m mdata.studies.swing --period validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.swing --period test --only "S1 E_STOP X1"
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime

import numba
import numpy as np
import polars as pl

from .. import config as C
from . import common

PERIODS = {"explore": (date(2017, 12, 1), date(2021, 12, 31)),
           "validate": (date(2022, 1, 1), date(2023, 12, 31)),
           "test": (date(2024, 1, 1), date(2026, 11, 30))}
COST = 0.0010
# exit: (stop mode 0=7% 1=entry-day low, trail column or None, target or 0, max days)
EXITS = {"X1": (0, "sma50", 0.0, 120), "X2": (1, "sma10", 0.0, 60), "X3": (0, None, 0.20, 40)}


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "open", "high", "low", "close", "close_adj", "volume",
                                 "split_factor", "adv20", "type"]).filter(pl.col("type") == "CS")
    d = d.with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    sf = pl.col("split_factor")
    g = "ticker"
    d = d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"),
                       v=pl.col("volume") / sf)
    c = pl.col("c")
    sma = lambda n: c.rolling_mean(n, min_samples=n).over(g)  # noqa: E731
    ret = lambda n: c / c.shift(n).over(g) - 1  # noqa: E731
    d = d.with_columns(
        sma10=sma(10), sma20=sma(20), sma50=sma(50), sma150=sma(150), sma200=sma(200),
        hi252=pl.col("h").rolling_max(252, min_samples=200).over(g),
        lo252=pl.col("l").rolling_min(252, min_samples=200).over(g),
        avgv50=pl.col("v").shift(1).rolling_mean(50, min_samples=40).over(g),
        r63=ret(63), rs_raw=0.4 * ret(63) + 0.2 * ret(126) + 0.2 * ret(189) + 0.2 * ret(252),
        hh20=pl.col("h").shift(1).rolling_max(20, min_samples=20).over(g),
        ll20=pl.col("l").shift(1).rolling_min(20, min_samples=20).over(g),
        hh10=pl.col("h").shift(1).rolling_max(10, min_samples=10).over(g),
        ll10=pl.col("l").shift(1).rolling_min(10, min_samples=10).over(g),
        prev_c=c.shift(1).over(g),
        eligible=(pl.col("close").shift(1).over(g) >= 10) & (pl.col("adv20") >= 2e7),
    ).with_columns(sma200_l21=pl.col("sma200").shift(21).over(g))
    el = pl.col("eligible") & pl.col("rs_raw").is_not_null()
    d = d.with_columns(
        rs=pl.when(el).then(pl.col("rs_raw").rank().over("date") / pl.col("rs_raw").count().over("date")),
        r63_pct=pl.when(el).then(pl.col("r63").rank().over("date") / pl.col("r63").count().over("date")))
    tt = ((c > pl.col("sma50")) & (pl.col("sma50") > pl.col("sma150")) & (pl.col("sma150") > pl.col("sma200"))
          & (pl.col("sma200") > pl.col("sma200_l21")) & (c >= 1.3 * pl.col("lo252")) & (c >= 0.75 * pl.col("hi252")))
    d = d.with_columns(tt=(tt & (pl.col("rs") >= 0.70)).fill_null(False), tt80=(tt & (pl.col("rs") >= 0.80)).fill_null(False))
    d = d.with_columns(tt_prev=pl.col("tt").shift(1).over(g).fill_null(False),
                       mom_prev=((pl.col("r63_pct") >= 0.95) & (c > pl.col("sma20")) & (c > pl.col("sma50")))
                       .shift(1).over(g).fill_null(False))
    # earnings day map for episodic pivots
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", "filing_date")
    cal = d.select("date").unique().sort("date").with_row_index("di")
    e = e.sort("filing_date").join_asof(cal, left_on="filing_date", right_on="date", strategy="forward").drop_nulls("di")
    ed = pl.concat([e.select("ticker", pl.col("di") + k) for k in (0, 1)]).unique().with_columns(earn=pl.lit(True))
    d = d.join(cal, on="date").join(ed, on=["ticker", "di"], how="left").with_columns(pl.col("earn").fill_null(False))
    return d.drop("di")


def signals(d: pl.DataFrame, rng) -> dict[str, pl.DataFrame]:
    """name -> rows with entry price, entry low and whether the entry is intraday."""
    c, h, o = pl.col("c"), pl.col("h"), pl.col("o")
    vol_ok = pl.col("v") >= 1.5 * pl.col("avgv50")
    s1 = pl.col("eligible") & pl.col("tt_prev") & ((pl.col("hh20") - pl.col("ll20")) / pl.col("hh20") <= 0.15)
    s2 = pl.col("eligible") & pl.col("mom_prev") & ((pl.col("hh10") - pl.col("ll10")) / pl.col("hh10") <= 0.10)
    out = {}
    for name, cond, piv in (("S1", s1, "hh20"), ("S2", s2, "hh10")):
        stop_px = pl.col(piv) * 1.001
        out[f"{name} E_STOP"] = d.filter(cond, h >= stop_px).with_columns(
            entry=pl.max_horizontal(o, stop_px), intraday=pl.lit(True))
        out[f"{name} E_CLOSE"] = d.filter(cond, c > pl.col(piv), vol_ok).with_columns(entry=c, intraday=pl.lit(False))
    out["S3 EP"] = d.filter(pl.col("eligible"), pl.col("earn"), o >= 1.10 * pl.col("prev_c"),
                            pl.col("v") >= 3 * pl.col("avgv50")).with_columns(entry=c, intraday=pl.lit(False))
    out["S4 PULLBACK"] = d.filter(pl.col("eligible"), pl.col("tt80"), pl.col("prev_c") > pl.col("sma20").shift(1).over("ticker"),
                                  pl.col("l") <= pl.col("sma20"), c > pl.col("sma20")).with_columns(
        entry=c, intraday=pl.lit(False))
    tt_rows = d.filter(pl.col("eligible"), pl.col("tt"))
    n = min(out["S1 E_STOP"].height, tt_rows.height)
    idx = np.sort(rng.choice(tt_rows.height, n, replace=False))
    out["RANDOM (S1 stocks, random days)"] = tt_rows[idx].with_columns(entry=c, intraday=pl.lit(False))
    return out


@numba.njit(cache=True)
def simulate(row, entry, intraday, tend, o, h, l, c, di, trail, mko, stop_mode, target, maxd):
    n = len(row)
    xrow = np.full(n, -1, np.int64)
    xpx = np.full(n, np.nan)
    stopped = np.zeros(n, np.bool_)
    last_exit = -1
    for k in range(n):
        i = row[k]
        if i <= last_exit:
            continue  # already in a position in this ticker
        e = entry[k]
        stop = e * 0.93 if stop_mode == 0 else min(l[i], e * 0.999)
        tgt = e * (1 + target) if target > 0 else 1e18
        j = i
        # Same-day stop only if we bought at the open (gap above the pivot): otherwise the
        # day's low most likely came BEFORE the breakout entry.
        if intraday[k] and o[i] >= e * 0.9999 and l[i] <= stop:
            xrow[k], xpx[k], stopped[k] = i, stop, True
            last_exit = i
            continue
        if not intraday[k]:
            j = i + 1
        done = False
        while j <= tend[k]:
            # a gap in the ticker's history (delisting / symbol reuse): close at the last bar before it
            if j > i and di[j] - di[j - 1] > 5:
                xrow[k], xpx[k], done = j - 1, c[j - 1], True
                break
            if j > i:
                if o[j] <= stop:
                    xrow[k], xpx[k], stopped[k], done = j, o[j], True, True
                    break
                if l[j] <= stop:
                    xrow[k], xpx[k], stopped[k], done = j, stop, True, True
                    break
                if h[j] >= tgt:
                    xrow[k], xpx[k], done = j, max(o[j], tgt), True
                    break
            if (not np.isnan(trail[j]) and c[j] < trail[j]) or (j > i and mko[j] > 0):
                xrow[k], xpx[k], done = j, c[j], True
                break
            if di[j] - di[i] >= maxd:
                xrow[k], xpx[k], done = j, c[j], True
                break
            j += 1
        if not done:
            jj = min(j, tend[k])
            xrow[k], xpx[k] = jj, c[jj]
        last_exit = xrow[k]
    return xrow, xpx, stopped


def run(d: pl.DataFrame, sig: pl.DataFrame, exit_key: str, mko_col: str | None = None) -> pl.DataFrame:
    """mko_col: optional 0/1 column; a close with 1 exits any open position (market exit)."""
    stop_mode, trail_col, target, maxd = EXITS[exit_key]
    d = d.with_row_index("row")
    ends = d.group_by("ticker").agg(pl.col("row").max().alias("tend"))
    s = sig.join(d.select("ticker", "date", "row"), on=["ticker", "date"]).join(ends, on="ticker").sort("ticker", "row")
    trail = d[trail_col].fill_null(np.nan).to_numpy() if trail_col else np.full(d.height, np.nan)
    mko = d[mko_col].fill_null(0).cast(pl.Float64).to_numpy() if mko_col else np.zeros(d.height)
    # one open trade per ticker: simulate ticker by ticker (rows are contiguous per ticker)
    xrow = np.full(s.height, -1, np.int64)
    xpx = np.full(s.height, np.nan)
    stp = np.zeros(s.height, bool)
    arrs = [d[x].to_numpy().astype(np.float64) for x in ("o", "h", "l", "c")] + [d["day_idx"].to_numpy().astype(np.int64)]
    tick = s["ticker"].to_numpy()
    bounds = np.flatnonzero(np.r_[True, tick[1:] != tick[:-1], True])
    R, E, I, T = (s["row"].to_numpy(), s["entry"].to_numpy().astype(np.float64), s["intraday"].to_numpy(),
                  s["tend"].to_numpy())
    for a, b in zip(bounds[:-1], bounds[1:]):
        xr, xp, st = simulate(R[a:b], E[a:b], I[a:b], T[a:b], *arrs, trail, mko, stop_mode, target, maxd)
        xrow[a:b], xpx[a:b], stp[a:b] = xr, xp, st
    s = s.with_columns(xrow=pl.Series(xrow), xp=pl.Series(xpx), stopped=pl.Series(stp)).filter(pl.col("xrow") >= 0)
    dates = d["date"].to_numpy()
    s = s.with_columns(xdate=pl.Series(dates[s["xrow"].to_numpy()]),
                       hold=pl.col("xrow") - pl.col("row"),
                       ret=pl.col("xp") / pl.col("entry") - 1 - 2 * COST,
                       risk=pl.when(pl.lit(stop_mode == 0)).then(0.07).otherwise(1 - pl.col("l") / pl.col("entry")))
    return s.with_columns(R=pl.col("ret") / pl.col("risk").clip(0.005, None))


def bench(d: pl.DataFrame) -> pl.DataFrame:
    b = d.filter(pl.col("eligible")).with_columns(r=(pl.col("c") / pl.col("prev_c") - 1).clip(-0.5, 1)) \
        .group_by("date").agg(pl.col("r").mean()).sort("date")
    return b.with_columns(U=(1 + pl.col("r").fill_null(0)).log().cum_sum()).select("date", "U")


def summarize(t: pl.DataFrame, B: pl.DataFrame) -> dict:
    t = t.join(B.rename({"U": "U0"}), on="date", how="left").join(B.rename({"date": "xdate", "U": "U1"}), on="xdate", how="left") \
        .with_columns(ex=pl.col("ret") - ((pl.col("U1") - pl.col("U0")).exp() - 1), month=pl.col("date").dt.truncate("1mo"))
    mo = t.group_by("month").agg(pl.col("ex").mean())
    w, lo = t.filter(pl.col("ret") > 0), t.filter(pl.col("ret") <= 0)
    return {"trades": t.height, "net_ret_%": round(t["ret"].mean() * 100, 2), "excess_%": round(t["ex"].mean() * 100, 2),
            "t_excess": round(mo["ex"].mean() / mo["ex"].std() * math.sqrt(mo.height), 2) if mo.height > 2 else None,
            "win": round(w.height / max(t.height, 1), 3), "avg_win_%": round(w["ret"].mean() * 100, 1) if w.height else None,
            "avg_loss_%": round(lo["ret"].mean() * 100, 1) if lo.height else None,
            "avg_R": round(t["R"].mean(), 2), "median_hold": int(t["hold"].median()), "stopped": round(t["stopped"].mean(), 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1, only for passes).")
    lo, hi = PERIODS[a.period]
    d = load()
    B = bench(d)
    sigs = signals(d, np.random.default_rng(7))
    rows, trades = [], []
    for name, sig in sigs.items():
        sig = sig.filter(pl.col("date").is_between(lo, hi))
        for xk in EXITS:
            key = f"{name} {xk}"
            if a.only and key not in a.only:
                continue
            t = run(d, sig, xk)
            rows.append({"system": key, **summarize(t, B)})
            trades.append(t.select("ticker", "date", "xdate", "ret", "rs").with_columns(system=pl.lit(key)))
    r = pl.DataFrame(rows)
    rnd = {x: r.filter(pl.col("system") == f"RANDOM (S1 stocks, random days) {x}")["excess_%"] for x in EXITS}
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(f"{a.period} {lo}..{hi}")
    print(r)
    pl.concat(trades).write_parquet(C.CLEAN_DIR / f"swing_trades_{a.period}.parquet")
    (common.RESULTS_DIR / f"swing_{a.period}.md").write_text(
        f"# Momentum swing systems: {a.period} ({lo} .. {hi})\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}. Per trade, "
        "net of 10 bp per side; excess = minus the equal-weight universe over the same days; t on monthly clusters; "
        "R = return / initial risk. PRIMARY = S1 E_STOP X1.\n\n" + common.to_markdown(r))
    common.log_variant("swing", {"period": a.period, "systems": r["system"].to_list()})
    print(f"wrote results/swing_{a.period}.md")


if __name__ == "__main__":
    main()
