"""2x vs 3x leveraged index funds: buy and hold and the 200-day filter, 2003-2026, with the real 2x funds
(SSO since 2006-06, QLD since 2006-06) used to calibrate and check the synthetic series.
Appends to results/lev3x.md.   python -m mdata.levx
Same method as mdata/lev3x.py; synthetic leveraged return = L x index total return - (L-1) x cash - annual cost / 252,
the cost fitted per fund family over the common history."""
from __future__ import annotations

import datetime as dt

import numpy as np
import polars as pl

from .lev3x import OUT, cash_series, metrics, run, tr_series, window
from .microcap.analysis import md


def build(idx, stitch, fund2, fund3):
    ix = tr_series(idx, stitch).rename({"close": "px", "r": "ri"}).drop_nulls("ri")
    df = ix.join(cash_series(ix["date"].to_list()), on="date").sort("date")
    fits, out = [], df
    for L, fund in ((2, fund2), (3, fund3)):
        real = tr_series(fund).select("date", pl.col("r").alias("r_real")).drop_nulls("r_real")
        # a few days in the provider's history are corrupt (e.g. an unadjusted split on 2007-12-20: SSO +65%, QLD +325%):
        # days where the fund differs from L x the index by more than 5 points are dropped from the calibration
        rj = df.join(real, on="date").drop_nulls()
        bad = rj.filter((pl.col("r_real") - L * pl.col("ri")).abs() > 0.05)
        real = real.join(bad.select("date"), on="date", how="anti")
        cmp = df.join(real, on="date").drop_nulls()
        best = min(((abs(np.log1p(L * cmp["ri"].to_numpy() - (L - 1) * cmp["rc"].to_numpy() - c / 252).sum() - np.log1p(cmp["r_real"].to_numpy()).sum()), c)
                    for c in np.arange(0, 0.05, 0.0005)))
        c = best[1]
        s = L * cmp["ri"].to_numpy() - (L - 1) * cmp["rc"].to_numpy() - c / 252
        fits.append({"fund": fund, "since": str(cmp["date"].min()), "days excluded (corrupt)": bad.height, "annual cost used %": round(100 * c, 2),
                     "daily correlation": round(float(np.corrcoef(s, cmp["r_real"].to_numpy())[0, 1]), 4),
                     "real CAGR %": round(100 * (np.exp(np.log1p(cmp["r_real"].to_numpy()).sum() * 252 / cmp.height) - 1), 1),
                     "synthetic CAGR %": round(100 * (np.exp(np.log1p(s).sum() * 252 / cmp.height) - 1), 1)})
        out = out.with_columns(pl.Series(f"r{L}", L * df["ri"].to_numpy() - (L - 1) * df["rc"].to_numpy() - c / 252))
        out = out.join(real.rename({"r_real": f"real{L}"}), on="date", how="left")
    return out, fits


def underwater(dts, eq):
    peak = np.maximum.accumulate(eq)
    best = cur = 0
    for e, p in zip(eq, peak):
        cur = cur + 1 if e < p else 0
        best = max(best, cur)
    return round(best / 252, 1)


def main() -> None:
    L = ["\n\n# 2x vs 3x: do lower leverage funds survive crashes better?\n",
         "Method as above; the real 2x funds SSO and QLD (launched 2006-06) cover the 2008 crash, so the synthetic series can be checked there.\n"]
    fits, rows, wins, real_rows, chk = [], [], [], [], []
    for name, (ix, st, f2, f3) in {"S&P 500": ("SPY", None, "SSO", "UPRO"), "Nasdaq 100": ("QQQ", ["QQQ", "QQQQ"], "QLD", "TQQQ")}.items():
        df, ft = build(ix, st, f2, f3)
        fits += ft
        rc = df["rc"].to_numpy()
        curves = {}
        for lab, col, kw in (("1x, buy and hold", "ri", dict(filt=False)), ("1x, 200-day filter", "ri", {}),
                             ("2x, buy and hold", "r2", dict(filt=False)), ("2x, 200-day filter", "r2", {}),
                             ("3x, buy and hold", "r3", dict(filt=False)), ("3x, 200-day filter", "r3", {})):
            dts, eq, pos, sw = run(df, col, **kw)
            curves[lab] = (dts, eq)
            m = metrics(dts, eq, rc, pos, sw)
            dd = eq / np.maximum.accumulate(eq) - 1
            rows.append({"index": name, "strategy": lab, **m, "gain needed to recover from max DD %": round(100 * (1 / (1 + dd.min()) - 1)),
                         "longest underwater (yrs)": underwater(dts, eq)})
        for lab in ("1x, buy and hold", "2x, buy and hold", "2x, 200-day filter", "3x, buy and hold", "3x, 200-day filter"):
            dts, eq = curves[lab]
            for wl, a, b in (("2007-10 to 2009-03 (financial crisis)", dt.date(2007, 10, 9), dt.date(2009, 3, 9)),
                             ("2020-02-19 to 2020-03-23 (Covid crash)", dt.date(2020, 2, 19), dt.date(2020, 3, 23)),
                             ("2021-11 to 2023-12 (rate shock)", dt.date(2021, 11, 19), dt.date(2023, 12, 29))):
                ret, mdd = window(dts, eq, a, b)
                wins.append({"index": name, "window": wl, "strategy": lab, "return %": ret, "max drawdown %": mdd})
        # real 2x fund vs synthetic over the crisis window
        for fund, col, rcol in ((f2, "r2", "real2"),):
            a, b = dt.date(2007, 10, 9), dt.date(2009, 3, 9)
            x = df.filter(pl.col("date").is_between(a, b)).drop_nulls(rcol)
            chk.append({"fund": fund, "window": "2007-10-09 to 2009-03-09", "real %": round(100 * (np.prod(1 + x[rcol].to_numpy()) - 1), 1),
                        "synthetic %": round(100 * (np.prod(1 + x[col].to_numpy()) - 1), 1)})
        d2 = df.drop_nulls("real2")
        for lab, col, kw in (("real 2x fund, buy and hold", "real2", dict(filt=False)), ("real 2x fund, 200-day filter", "real2", {})):
            dts, eq, pos, sw = run(df.with_columns(pl.col("real2").fill_null(pl.col("r2"))), col, start=d2["date"].min(), **kw)
            m = metrics(dts, eq, rc, pos, sw)
            real_rows.append({"fund": f2, "strategy": lab, **m, "longest underwater (yrs)": underwater(dts, eq)})
    L += ["### Calibration of the synthetic series\n", md(pl.DataFrame(fits)),
          "\nCheck on the 2008 crash, real vs synthetic 2x fund:\n", md(pl.DataFrame(chk)),
          "\n### Whole period, 2004-06 to 2026-12 (same start for every row)\n", md(pl.DataFrame(rows)),
          "\n### Crashes\n", md(pl.DataFrame(wins)),
          "\n### Real 2x funds only (SSO and QLD since 2006-06)\n", md(pl.DataFrame(real_rows))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
