"""Wheel robustness on ETFs not in the original test, plus calendar-year split (follow-up to wheel_plan.md)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import polars as pl

from .. import config as C
from . import common
from . import wheel as w
from .trend_etf import ETFS as ALL

NEW = [e for e in ALL if e not in w.ETFS]
V = {"W1 hold": dict(delta=0.30, take=None, slip=0.03, basis_floor=False),
     "W4 calls>=assignment": dict(delta=0.30, take=None, slip=0.03, basis_floor=True)}


def main():
    unds = w.ETFS + NEW
    px = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "div", "ret_tr", "vol60"]) \
        .filter(pl.col("ticker").is_in(unds), pl.col("date").is_between(w.START, w.END)).rename({"vol60": "vol"})
    cal = sorted(px.filter(pl.col("ticker") == "SPY")["date"].to_list())
    y = pl.read_parquet(C.REF_DIR / "treasury_yields.parquet").select("date", "yield_3_month").sort("date")
    rf = {a: (b or 0) / 100 / 252 for a, b in pl.DataFrame({"date": cal}).join_asof(y, on="date", strategy="backward").iter_rows()}
    rfa = np.array([rf[x] for x in cal])
    eq = {"Buy & hold": {}}
    for u in unds:
        r = pl.DataFrame({"date": cal}).join(px.filter(pl.col("ticker") == u).select("date", "ret_tr"), on="date", how="left")["ret_tr"] \
            .fill_null(0).to_numpy().copy()
        r[0] = 0
        eq["Buy & hold"][u] = 1e5 * np.cumprod(1 + r)
    for name, v in V.items():
        with ThreadPoolExecutor(16) as ex:
            eq[name] = {u: e for u, (e, _) in zip(unds, ex.map(lambda u: w.sleeve(u, px, cal, rf, v), unds))}
    cal_a = np.array(cal, dtype="datetime64[D]")
    rows, per = [], []
    for grp, us in (("original 3 (SPY QQQ IWM)", w.ETFS), (f"{len(NEW)} new ETFs", NEW)):
        for name in eq:
            tot = sum(eq[name][u] for u in us)
            row = {"group": grp, "strategy": name, **w.metrics(tot, rfa)}
            for yr in (2025, 2026):
                m = (cal_a >= np.datetime64(f"{yr}-01-01")) & (cal_a <= np.datetime64(f"{yr}-12-31"))
                idx = np.flatnonzero(m)
                row[f"ret_{yr}_%"] = round((tot[idx[-1]] / tot[max(idx[0] - 1, 0)] - 1) * 100, 1)
            rows.append(row)
    for u in unds:
        per.append({"etf": u, **{n: round(((eq[n][u][-1] / 1e5) ** (252 / (len(cal) - 1)) - 1) * 100, 1) for n in eq},
                    **{f"sharpe {n}": w.metrics(eq[n][u], rfa)["sharpe"] for n in eq}})
    t, p = pl.DataFrame(rows), pl.DataFrame(per)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print(t)
    print(p)
    n = p.filter(pl.col("etf").is_in(NEW))
    for k in ("W1 hold", "W4 calls>=assignment"):
        print(k, "beats B&H CAGR on", (n[k] > n["Buy & hold"]).sum(), "of", n.height, "| Sharpe on",
              (n[f"sharpe {k}"] > n["sharpe Buy & hold"]).sum())
    (common.RESULTS_DIR / "wheel_etfs.md").write_text("# Wheel on more ETFs (robustness)\n\n" + common.to_markdown(t) + "\n\n" + common.to_markdown(p))


if __name__ == "__main__":
    main()
