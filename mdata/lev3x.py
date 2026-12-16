"""Buy-and-hold vs a 200-day moving-average filter on 3x leveraged index funds (UPRO-like on the
S&P 500, TQQQ-like on the Nasdaq 100).  ->  results/lev3x.md       python -m mdata.lev3x

Data: Massive daily bars (split-adjusted; dividends added back to get total returns), from the files
fetched into data/lev3x/ (SPY, QQQ/QQQQ/QQQ stitched, BIL, TQQQ, UPRO and their dividends).
Cash: BIL total return from 2007-05; before that approximate 3-month T-bill yields by calendar year
(2003 1.0%, 2004 1.4%, 2005 3.2%, 2006 4.7%, 2007 4.9%; from memory, only used in 2003-09..2007-05).
Synthetic 3x fund: daily return = 3 x index total return - 2 x cash return - annual cost / 252, with the
cost chosen so that the synthetic fund matches the real UPRO/TQQQ over their common history.
Rule (fixed before looking at results): hold the 3x fund on day t when the index closed above its 200-day
simple moving average on day t-1, otherwise hold cash (BIL); 0.05% cost per switch, per side.
Variants: 100/150/250-day averages, a 2% band (buy above 1.02x, sell below 0.98x), one extra day of
lag, the same filter on the unleveraged index, and the real UPRO/TQQQ in place of the synthetic funds.
Taxes are ignored (every switch would realize a taxable gain in a taxable account).
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import polars as pl

from .config import DATA_DIR

D = DATA_DIR / "lev3x"
OUT = Path(__file__).resolve().parents[1] / "results" / "lev3x.md"
TBILL = {2003: 0.010, 2004: 0.014, 2005: 0.032, 2006: 0.047, 2007: 0.049}


def split_adjust(dv: pl.DataFrame, ticker: str) -> pl.DataFrame:
    """The dividend feed gives cash per share as paid at the time, while the bars are adjusted to today's shares:
    scale each dividend by from/to of every later split (otherwise funds with many splits, e.g. SSO or TQQQ,
    get dividends that are several times too large)."""
    sp = pl.read_parquet(DATA_DIR / "microcap" / "splits.parquet").filter(pl.col("ticker") == ticker)
    f = np.ones(dv.height)
    ex = dv["ex"].to_list()
    for r in sp.iter_rows(named=True):
        f *= np.array([r["split_from"] / r["split_to"] if e < r["execution_date"] else 1.0 for e in ex])
    return dv.with_columns(pl.col("amt") * pl.Series(f))


def tr_series(t: str, stitch: list[str] | None = None) -> pl.DataFrame:
    """Total-return index (reinvest dividends on the ex-date) from split-adjusted closes + cash dividends."""
    names = stitch or [t]
    b = pl.concat([pl.read_parquet(D / f"{n}_bars.parquet").with_columns(pl.lit(n).alias("src")) for n in names]).sort("date")
    if stitch:   # QQQ -> QQQQ -> QQQ: keep each ticker only in its own window
        keep = (((pl.col("src") == "QQQ") & (pl.col("date") < dt.date(2004, 12, 1))) |
                ((pl.col("src") == "QQQQ") & (pl.col("date") <= dt.date(2011, 3, 22))) |
                ((pl.col("src") == "QQQ") & (pl.col("date") >= dt.date(2011, 3, 23))))
        b = b.filter(keep)
    dv = pl.concat([split_adjust(pl.read_parquet(D / f"{n}_divs.parquet"), n) for n in names if (D / f"{n}_divs.parquet").exists()]) \
        .group_by("ex").agg(pl.col("amt").sum())
    b = b.join(dv, left_on="date", right_on="ex", how="left").with_columns(pl.col("amt").fill_null(0.0)).sort("date")
    b = b.with_columns(((pl.col("close") + pl.col("amt")) / pl.col("close").shift(1) - 1).alias("r"))
    return b.select("date", "close", "r")


def cash_series(dates: list) -> pl.DataFrame:
    bil = tr_series("BIL").select("date", pl.col("r").alias("rc"))
    d = pl.DataFrame({"date": dates}).join(bil, on="date", how="left")
    early = pl.col("date").dt.year().replace_strict(TBILL, default=0.049).truediv(252)
    return d.with_columns(pl.coalesce(pl.col("rc"), early).alias("rc")).select("date", "rc")


def build(idx_name: str, stitch: list[str] | None, fund: str, ret_cost: float | None = None):
    idx = tr_series(idx_name, stitch).rename({"close": "px", "r": "ri"}).drop_nulls("ri")
    cs = cash_series(idx["date"].to_list())
    df = idx.join(cs, on="date").sort("date")
    # calibrate the annual cost against the real fund over their common history
    real = tr_series(fund).select("date", pl.col("r").alias("rf")).drop_nulls("rf")
    # a few days in the provider's history are corrupt: drop days where the fund differs from 3x the index by > 5 points
    bad = df.join(real, on="date").drop_nulls().filter((pl.col("rf") - 3 * pl.col("ri")).abs() > 0.05)
    real = real.join(bad.select("date"), on="date", how="anti")
    cmp = df.join(real, on="date").drop_nulls()
    def synth(cost, d):
        return 3 * d["ri"].to_numpy() - 2 * d["rc"].to_numpy() - cost / 252
    best = None
    for c in np.arange(0.0, 0.05, 0.0005):
        s = synth(c, cmp)
        e = abs(np.log1p(s).sum() - np.log1p(cmp["rf"].to_numpy()).sum())
        if best is None or e < best[0]:
            best = (e, c)
    cost = best[1] if ret_cost is None else ret_cost
    s = synth(cost, cmp)
    fit = {"fund": fund, "since": str(cmp["date"].min()), "days": cmp.height, "annual cost used %": round(100 * cost, 2),
           "daily correlation": round(float(np.corrcoef(s, cmp["rf"].to_numpy())[0, 1]), 4),
           "real CAGR %": round(100 * (np.exp(np.log1p(cmp["rf"].to_numpy()).sum() * 252 / cmp.height) - 1), 1),
           "synthetic CAGR %": round(100 * (np.exp(np.log1p(s).sum() * 252 / cmp.height) - 1), 1)}
    df = df.with_columns(pl.Series("r3", synth(cost, df)))
    df = df.join(real, on="date", how="left")
    return df, fit


def run(df: pl.DataFrame, rcol: str, n: int = 200, band: float = 0.0, lag: int = 0, switch_cost: float = 0.0005,
        filt: bool = True, start=None):
    d = df.sort("date")
    if start:
        d = d.filter(pl.col("date") >= start)
    px = df.sort("date")["px"].to_numpy()
    sma = np.full(len(px), np.nan)
    c = np.cumsum(np.insert(px, 0, 0.0))
    sma[n - 1:] = (c[n:] - c[:-n]) / n
    full = df.sort("date").with_columns(pl.Series("sma", sma))
    if start:
        full = full.filter(pl.col("date") >= start)
    px, sma = full["px"].to_numpy(), full["sma"].to_numpy()
    r = full[rcol].to_numpy()
    rc = full["rc"].to_numpy()
    dates = full["date"].to_list()
    pos = np.zeros(len(px), dtype=bool)
    cur = False
    for t in range(1, len(px)):
        if np.isnan(sma[t - 1]):
            continue
        if not filt:
            cur = True
        else:
            if cur and px[t - 1] < sma[t - 1] * (1 - band):
                cur = False
            elif not cur and px[t - 1] > sma[t - 1] * (1 + band):
                cur = True
        pos[t] = cur
    if lag:
        pos = np.concatenate([np.zeros(lag, dtype=bool), pos[:-lag]])
    ok = ~np.isnan(sma)
    first = int(np.argmax(ok)) + 1
    eq = np.ones(len(px))
    sw = 0
    for t in range(first, len(px)):
        rr = r[t] if pos[t] else rc[t]
        if pos[t] != pos[t - 1]:
            rr -= switch_cost
            sw += 1
        eq[t] = eq[t - 1] * (1 + rr)
    eq = eq[first - 1:]
    dts = dates[first - 1:]
    return dts, eq, pos[first - 1:], sw


def metrics(dts, eq, rc, pos=None, sw=0):
    yrs = (dts[-1] - dts[0]).days / 365.25
    r = np.diff(eq) / eq[:-1]
    ex = r - rc[-len(r):]
    dd = eq / np.maximum.accumulate(eq) - 1
    y = pl.DataFrame({"d": dts, "e": eq}).with_columns(pl.col("d").dt.year().alias("y")).group_by("y").agg(pl.col("e").last()).sort("y")
    e = y["e"].to_numpy()
    yr = np.diff(np.insert(e, 0, 1.0)) / np.insert(e, 0, 1.0)[:-1]
    # first partial year is excluded from the year stats
    return {"CAGR %": round(100 * (eq[-1] ** (1 / yrs) - 1), 1), "$10k": int(10000 * eq[-1]), "MaxDD %": round(100 * dd.min(), 1),
            "vol %": round(100 * r.std() * np.sqrt(252), 1), "Sharpe": round(float(np.sqrt(252) * ex.mean() / ex.std()), 2),
            "worst year %": round(100 * yr[1:].min(), 0), "in market %": round(100 * pos.mean(), 0) if pos is not None else 100,
            "switches / yr": round(sw / yrs, 1)}


def window(dts, eq, a, b):
    m = [(a <= d <= b) for d in dts]
    e = np.array(eq)[m]
    return round(100 * (e[-1] / e[0] - 1), 1), round(100 * (e / np.maximum.accumulate(e) - 1).min(), 1)


def main() -> None:
    from .microcap.analysis import md
    L = ["# 3x leveraged index funds: buy and hold vs a 200-day moving-average filter\n",
         "Method: docstring of `mdata/lev3x.py`. Total returns (dividends included). 3x funds before the real funds existed "
         "are synthetic (3x daily index return, financed at the T-bill rate, with a cost calibrated to the real fund).\n"]
    sets = {"S&P 500 (UPRO-like)": ("SPY", None, "UPRO"), "Nasdaq 100 (TQQQ-like)": ("QQQ", ["QQQ", "QQQQ"], "TQQQ")}
    fits, rows, wins, sens, real_rows = [], [], [], [], []
    for name, (ix, st, fu) in sets.items():
        df, fit = build(ix, st, fu)
        fits.append(fit)
        rc = df["rc"].to_numpy()
        first = None
        cfgs = [("1x index, buy and hold", "ri", dict(filt=False)), ("1x index, 200-day filter", "ri", dict()),
                ("3x, buy and hold", "r3", dict(filt=False)), ("3x, 200-day filter", "r3", dict()),
                ("3x, 200-day filter with 2% band", "r3", dict(band=0.02)), ("3x, 200-day filter, one extra day of lag", "r3", dict(lag=1))]
        curves = {}
        for lab, col, kw in cfgs:
            dts, eq, pos, sw = run(df, col, **kw)
            curves[lab] = (dts, eq)
            rows.append({"index": name, "strategy": lab, **metrics(dts, eq, rc, pos, sw)})
        # same start date for all rows: the first filtered date (SMA warm-up) -> note below
        for lab in ("3x, buy and hold", "3x, 200-day filter", "1x index, buy and hold"):
            dts, eq = curves[lab]
            for wl, a, b in (("2007-10 to 2009-03 (financial crisis)", dt.date(2007, 10, 9), dt.date(2009, 3, 9)),
                             ("2009-03 to 2010-12 (rebound)", dt.date(2009, 3, 9), dt.date(2010, 12, 31)),
                             ("2020-02 to 2020-12 (Covid)", dt.date(2020, 2, 19), dt.date(2020, 12, 31)),
                             ("2021-11 to 2023-12 (rate shock)", dt.date(2021, 11, 19), dt.date(2023, 12, 29)),
                             ("2024-01 to now", dt.date(2024, 1, 2), dt.date(2026, 12, 4))):
                if dts[0] <= a:
                    ret, mdd = window(dts, eq, a, b)
                    wins.append({"index": name, "window": wl, "strategy": lab, "return %": ret, "max drawdown %": mdd})
        for n in (100, 150, 200, 250):
            dts, eq, pos, sw = run(df, "r3", n=n)
            sens.append({"index": name, "average": f"{n}-day", **metrics(dts, eq, rc, pos, sw)})
        # real funds
        d2 = df.drop_nulls("rf")
        dfr = df.with_columns(pl.col("rf").fill_null(pl.col("r3")))   # corrupt days replaced by the synthetic return
        for lab, kw in (("real fund, buy and hold", dict(filt=False)), ("real fund, 200-day filter (signal from the full index history)", dict())):
            dts, eq, pos, sw = run(dfr, "rf", start=d2["date"].min(), **kw)
            real_rows.append({"fund": fu, "strategy": lab, **metrics(dts, eq, rc, pos, sw)})
    L += ["### How well the synthetic 3x funds match the real ones\n", md(pl.DataFrame(fits)),
          "\n### Whole period (2003-09 start; the filter strategies start after the 200-day warm-up, about 2004-06)\n", md(pl.DataFrame(rows)),
          "\n### Crisis and rebound windows (return over the window, and the worst drawdown inside it)\n", md(pl.DataFrame(wins)),
          "\n### Moving-average length (3x, filtered)\n", md(pl.DataFrame(sens)),
          "\n### Real funds only (UPRO since 2009-06, TQQQ since 2010-02)\n", md(pl.DataFrame(real_rows))]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
