"""Studies 6-8 of results/ideas8_plan.md: volatility-managed SPY, seasonality (OPEX, same-month), pairs trading.

python -m mdata.studies.ideas_port [--only vm opex samemonth pairs] [--test]
"""
from __future__ import annotations

import argparse
import math
from datetime import date

import numpy as np
import polars as pl

from .. import config as C
from . import common
from .swing5 import long_etfs, metrics

PL_ = {"explore": (date(2004, 1, 1), date(2014, 12, 31)), "validate": (date(2015, 1, 1), date(2020, 12, 31)),
       "test": (date(2021, 1, 1), date(2026, 11, 30))}
PO = {"explore": (date(2003, 10, 1), date(2014, 12, 31)), "validate": (date(2015, 1, 1), date(2020, 12, 31)),
      "test": (date(2021, 1, 1), date(2026, 11, 30))}
PM = {"explore": (date(2020, 1, 1), date(2022, 12, 31)), "validate": (date(2023, 1, 1), date(2024, 6, 30)),
      "test": (date(2024, 7, 1), date(2026, 11, 30))}
PP = {"explore": (date(2018, 1, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
      "test": (date(2024, 1, 1), date(2026, 12, 31))}


def tstat(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return round(x.mean() / x.std(ddof=1) * math.sqrt(len(x)), 2) if len(x) > 2 and x.std() > 0 else None


def spy_rf():
    e, y = long_etfs()
    s = e.filter(pl.col("ticker") == "SPY").sort("date").filter(pl.col("r").is_not_null())
    s = s.join_asof(y, on="date", strategy="backward").with_columns(rf=pl.col("y3m").fill_null(strategy="forward").fill_null(0) / 100 / 252)
    return s


# ------------------------------------------------------------------ 6
def vm(periods) -> pl.DataFrame:
    s = spy_rf().with_columns(ym=pl.col("date").dt.strftime("%Y-%m"))
    mv = s.group_by("ym").agg((pl.col("r").std() * math.sqrt(252)).alias("rv")).sort("ym").with_columns(rv_prev=pl.col("rv").shift(1))
    s = s.join(mv.select("ym", "rv_prev"), on="ym", how="left").filter(pl.col("rv_prev").is_not_null())
    r, rf = s["r"].to_numpy(), s["rf"].to_numpy()
    ym = s["ym"].to_numpy()
    first = np.r_[True, ym[1:] != ym[:-1]]
    rows = []
    strat = {}
    for name, cap in (("VM1 cap 1.0 (primary)", 1.0), ("VM15 cap 1.5", 1.5)):
        w = np.minimum(cap, 0.16 / s["rv_prev"].to_numpy())
        dw = np.abs(np.diff(np.r_[w[0], w])) * first
        strat[name] = (w * r + (1 - w) * rf - np.where(w > 1, (w - 1) * 0.01 / 252, 0) - dw * 0.0002, w)
    strat["SPY buy & hold"] = (r, np.ones_like(r))
    d = s["date"].to_numpy()
    for p in periods:
        lo, hi = PL_[p]
        m = (d >= np.datetime64(lo)) & (d <= np.datetime64(hi))
        for k, (v, w) in strat.items():
            rows.append({"strategy": k, "period": p, **metrics(v[m], rf[m]), "avg_weight": round(float(w[m].mean()), 2)})
    return pl.DataFrame(rows)


# ------------------------------------------------------------------ 7a
def opex(periods) -> pl.DataFrame:
    s = spy_rf().with_columns(wk=pl.col("date").dt.strftime("%G-%V"))
    w = s.group_by("wk").agg(pl.col("date").max(), ((1 + pl.col("r")).product() - 1).alias("wr")).sort("date")
    # third Friday of the month: day 15..21 and a Friday; the week is an OPEX week if it contains one
    s = s.with_columns(third_fri=(pl.col("date").dt.weekday() == 5) & pl.col("date").dt.day().is_between(15, 21))
    ox = s.group_by("wk").agg(pl.col("third_fri").any().alias("opex"))
    w = w.join(ox, on="wk")
    rows = []
    for p in periods:
        lo, hi = PO[p]
        g = w.filter(pl.col("date").is_between(lo, hi))
        a, b = g.filter(pl.col("opex"))["wr"], g.filter(~pl.col("opex"))["wr"]
        diff = a.mean() - b.mean()
        se = math.sqrt(a.var() / a.len() + b.var() / b.len())
        rows.append({"period": p, "opex_weeks": a.len(), "other_weeks": b.len(), "opex_mean_bp": round(a.mean() * 1e4, 1),
                     "other_mean_bp": round(b.mean() * 1e4, 1), "diff_bp": round(diff * 1e4, 1), "t": round(diff / se, 2)})
    return pl.DataFrame(rows)


# ------------------------------------------------------------------ 7b
def samemonth(periods) -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "ret_tr", "adv20", "type"]) \
        .filter(pl.col("type") == "CS").sort("ticker", "date").with_columns(ym=pl.col("date").dt.truncate("1mo"))
    m = d.group_by("ticker", "ym").agg(((1 + pl.col("ret_tr").fill_null(0)).product() - 1).alias("mr"), pl.col("close").last().alias("c_end"),
                                       pl.col("adv20").last().alias("adv_end"), pl.len().alias("nd")).sort("ticker", "ym")
    m = m.with_columns(month=pl.col("ym").dt.month(), c_prev=pl.col("c_end").shift(1).over("ticker"), adv_prev=pl.col("adv_end").shift(1).over("ticker"))
    # same-calendar-month history: mean of the stock's returns in this calendar month in prior years
    m = m.sort("ticker", "month", "ym").with_columns(
        hist_sum=pl.col("mr").cum_sum().over("ticker", "month") - pl.col("mr"), hist_n=pl.int_range(pl.len()).over("ticker", "month"))
    m = m.with_columns(sig=pl.when(pl.col("hist_n") >= 3).then(pl.col("hist_sum") / pl.col("hist_n")))
    x = m.filter(pl.col("sig").is_not_null(), pl.col("c_prev") >= 5, pl.col("adv_prev") >= 5e6, pl.col("nd") >= 15)
    x = x.with_columns(dec=((pl.col("sig").rank("ordinal").over("ym") - 1) * 10 // pl.len().over("ym")).cast(pl.Int8))
    rows, prev = [], {"L": set(), "S": set()}
    for (ym,), g in x.sort("ym").group_by("ym", maintain_order=True):
        L, S = g.filter(pl.col("dec") == 9), g.filter(pl.col("dec") == 0)
        nl, ns = set(L["ticker"]), set(S["ticker"])
        turn = (len(nl ^ prev["L"]) / max(len(nl), 1) + len(ns ^ prev["S"]) / max(len(ns), 1)) if prev["L"] else 4.0
        prev = {"L": nl, "S": ns}
        gross = L["mr"].clip(-0.9, 3).mean() - S["mr"].clip(-0.9, 3).mean()
        rows.append({"ym": ym, "gross": gross, "net": gross - turn * 0.001 - 0.01 / 12, "n": g.height})
    w = pl.DataFrame(rows)
    out = []
    for p in periods:
        lo, hi = PM[p]
        g = w.filter(pl.col("ym").is_between(lo, hi))
        out.append({"period": p, "months": g.height, "stocks": int(g["n"].mean()), "gross_%/mo": round(g["gross"].mean() * 100, 2),
                    "t_gross": tstat(g["gross"]), "net_%/mo": round(g["net"].mean() * 100, 2), "t_net": tstat(g["net"])})
    return pl.DataFrame(out)


# ------------------------------------------------------------------ 8
def pairs(periods) -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "ret_tr", "adv20", "type"]) \
        .filter(pl.col("type") == "CS").sort("ticker", "date")
    sic = pl.read_parquet(C.REF_DIR / "ticker_details.parquet").select("ticker", pl.col("sic").str.slice(0, 2).alias("ind")).unique("ticker")
    R = d.pivot(on="ticker", index="date", values="ret_tr").sort("date")
    dates = R["date"].to_list()
    tick = [c for c in R.columns if c != "date"]
    Rm = R.select(tick).to_numpy()
    adv = d.pivot(on="ticker", index="date", values="adv20").sort("date").select(tick).to_numpy()
    cl = d.pivot(on="ticker", index="date", values="close").sort("date").select(tick).to_numpy()
    ind = dict(zip(sic["ticker"], sic["ind"]))
    starts = [date(y, m, 1) for y in range(2018, 2027) for m in (1, 7)]
    darr = np.array(dates, dtype="datetime64[D]")
    monthly = []
    for st in starts:
        i0 = int(np.searchsorted(darr, np.datetime64(st)))
        if i0 < 252 or i0 >= len(dates) - 5:
            continue
        i1 = min(int(np.searchsorted(darr, np.datetime64(date(st.year + (st.month == 7), 1 if st.month == 7 else 7, 1)))), len(dates))
        f = slice(i0 - 252, i0)
        ok = (~np.isnan(Rm[f]).any(0)) & (cl[i0 - 1] >= 10) & ~np.isnan(adv[i0 - 1])
        cand = np.flatnonzero(ok)
        cand = cand[np.argsort(-adv[i0 - 1, cand])][:500]
        P = np.cumprod(1 + Rm[f][:, cand], 0)
        P = P / P[0]
        best = []
        for a_ in range(len(cand)):
            ia = ind.get(tick[cand[a_]])
            if ia is None:
                continue
            for b_ in range(a_ + 1, len(cand)):
                if ind.get(tick[cand[b_]]) != ia:
                    continue
                best.append((float(((P[:, a_] - P[:, b_]) ** 2).sum()), a_, b_))
        best.sort()
        chosen, used = [], set()
        for ssd, a_, b_ in best:
            chosen.append((a_, b_))
            if len(chosen) == 20:
                break
        if not chosen:
            continue
        tr = Rm[i0:i1][:, cand]
        tr = np.nan_to_num(tr)
        daily = np.zeros(i1 - i0)
        for a_, b_ in chosen:
            sig = float(np.std(P[:, a_] - P[:, b_]))
            pa = np.cumprod(1 + tr[:, a_])
            pb = np.cumprod(1 + tr[:, b_])
            pos = 0
            for t in range(i1 - i0):
                ra, rb = tr[t, a_], tr[t, b_]
                if pos != 0:
                    daily[t] += pos * (ra - rb) / 2 - 0.01 / 252 / 2
                spr = pa[t] - pb[t]
                if pos == 0 and abs(spr) > 2 * sig:
                    pos = -1 if spr > 0 else 1  # long the cheaper leg
                    daily[t] -= 2 * 0.001 / 2 * 2 / 2  # 2 legs x 10 bp per side, on 1 unit split across legs
                elif pos != 0 and (spr * (-pos) <= 0):
                    pos = 0
                    daily[t] -= 2 * 0.001 / 2 * 2 / 2
        daily /= len(chosen)
        for t in range(i1 - i0):
            monthly.append((dates[i0 + t], daily[t]))
    mdf = pl.DataFrame(monthly, schema=["date", "r"], orient="row").with_columns(ym=pl.col("date").dt.truncate("1mo")) \
        .group_by("ym").agg(((1 + pl.col("r")).product() - 1).alias("mr")).sort("ym")
    out = []
    for p in periods:
        lo, hi = PP[p]
        g = mdf.filter(pl.col("ym").is_between(lo, hi))
        out.append({"period": p, "months": g.height, "mean_%/mo": round(g["mr"].mean() * 100, 2), "t": tstat(g["mr"]),
                    "ann_%": round(g["mr"].mean() * 12 * 100, 1), "sharpe": round(g["mr"].mean() / g["mr"].std() * math.sqrt(12), 2) if g.height > 2 else None})
    return pl.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=["vm", "opex", "samemonth", "pairs"])
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    periods = ["test"] if a.test else ["explore", "validate"]
    if a.test:
        common.confirm_holdout()
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    fns = {"vm": vm, "opex": opex, "samemonth": samemonth, "pairs": pairs}
    md = ["# Studies 6-8\n"]
    for k in a.only:
        r = fns[k](periods)
        print(k)
        print(r)
        md += [f"\n## {k}\n", common.to_markdown(r)]
    (common.RESULTS_DIR / f"ideas_port_{'test' if a.test else 'results'}.md").write_text("\n".join(md))


if __name__ == "__main__":
    main()
