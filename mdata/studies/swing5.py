"""Five swing candidates (results/swing5_plan.md).

python -m mdata.studies.swing5 rev|l52|trend|cal|ep|all
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.swing5 <study> --test
"""
from __future__ import annotations

import argparse
import math
from datetime import date, datetime, timedelta

import numpy as np
import polars as pl

from .. import config as C
from ..rest import MassiveREST
from . import common
from .ta_trades import cooldown, run_level, stats as level_stats

PS = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
      "test": (date(2024, 1, 1), date(2026, 11, 30))}
PL = {"explore": (date(2005, 1, 1), date(2014, 12, 31)), "validate": (date(2015, 1, 1), date(2020, 12, 31)),
      "test": (date(2021, 1, 1), date(2026, 11, 30))}
PC = {"explore": (date(2003, 10, 1), date(2014, 12, 31)), "validate": (date(2015, 1, 1), date(2020, 12, 31)),
      "test": (date(2021, 1, 1), date(2026, 11, 30))}  # calendar study: as in the plan, from 2003-10
TREND_ETFS = ["SPY", "EFA", "EEM", "IEF", "TLT", "TIP", "LQD", "GLD", "DBC", "VNQ"]


def tstat(x):
    x = x.drop_nulls() if isinstance(x, pl.Series) else pl.Series(x).drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def per(col, P):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def daily() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["date", "ticker", "day_idx", "open", "high", "low", "close", "volume", "close_adj", "split_factor",
                                 "ret", "ret_tr", "adv20", "type"]) \
        .filter(pl.col("type") == "CS").with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    sf, g = pl.col("split_factor"), "ticker"
    return d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"),
                          vol=pl.col("volume") / sf, prev_close=pl.col("close").shift(1).over(g), adv_prev=pl.col("adv20").shift(1).over(g),
                          L=pl.col("ret_tr").fill_null(0).log1p().cum_sum().over(g))


def sic2() -> pl.DataFrame:
    return pl.read_parquet(C.REF_DIR / "ticker_details.parquet").select("ticker", pl.col("sic").str.slice(0, 2).alias("ind")).unique("ticker")


# ------------------------------------------------------------------ 1. REV
def rev(periods) -> pl.DataFrame:
    d = daily()
    cal = d.select("date").unique().sort("date").with_columns(wk=pl.col("date").dt.strftime("%G-%V"))
    fr_all = cal.group_by("wk").agg(pl.col("date").max()).sort("date")["date"].to_list()
    # 5-day total return from the L index at daily resolution
    d = d.with_columns(r5=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(5).over("ticker") == 5)
                       .then((pl.col("L") - pl.col("L").shift(5).over("ticker")).exp() - 1))
    base = d.filter(pl.col("date").is_in(fr_all), pl.col("close") >= 10, pl.col("adv20") >= 5e7, pl.col("r5").is_not_null()) \
        .join(sic2(), on="ticker", how="left").filter(pl.col("ind").is_not_null())
    base = base.filter(pl.len().over("date", "ind") >= 5).with_columns(rel=pl.col("r5") - pl.col("r5").mean().over("date", "ind"),
                                                                       arank=pl.col("adv20").rank("ordinal", descending=True).over("date"),
                                                                       cost=pl.when(pl.col("adv20") >= 1e8).then(0.0005).otherwise(0.0010))
    Lidx = d.select("ticker", "date", "L")
    out = []
    for name, step, buffer, top in (("REV0 weekly deciles", 1, False, None), ("REV1 buffer 10/30 (primary)", 1, True, None),
                                    ("REV2 buffer, top-500", 1, True, 500), ("REV3 biweekly deciles", 2, False, None)):
        fr = fr_all[::step]
        nxt = dict(zip(fr[:-1], fr[1:]))
        x = base.filter(pl.col("date").is_in(fr[:-1]))
        if top:
            x = x.filter(pl.col("arank") <= top)
        x = x.with_columns(pct=pl.col("rel").rank().over("date") / pl.len().over("date"), nd=pl.col("date").replace_strict(nxt, default=None))
        x = x.join(Lidx.rename({"date": "nd", "L": "L1"}), on=["ticker", "nd"], how="left").with_columns(
            fwd=((pl.col("L1") - pl.col("L")).exp() - 1).clip(-0.95, 3))
        W = {"L": {}, "S": {}}
        rows = []
        for (dt,), g in x.sort("date").group_by("date", maintain_order=True):
            pct = dict(zip(g["ticker"], g["pct"]))
            fwd = dict(zip(g["ticker"], g["fwd"]))
            cst = dict(zip(g["ticker"], g["cost"]))
            o = {"date": dt}
            for leg in ("L", "S"):
                prev = W[leg]
                if buffer:
                    keep = {t for t in prev if t in pct and (pct[t] <= 0.30 if leg == "L" else pct[t] >= 0.70)}
                else:
                    keep = set()
                add = {t for t, p in pct.items() if (p <= 0.10 if leg == "L" else p > 0.90)}
                names = [t for t in keep | add if fwd.get(t) is not None and not np.isnan(fwd.get(t))]
                new = {t: 1 / len(names) for t in names} if names else {}
                turn_cost = sum(abs(new.get(t, 0) - prev.get(t, 0)) * cst.get(t, 0.0010) for t in set(new) | set(prev))
                o[f"r{leg}"] = float(np.mean([fwd[t] for t in names])) if names else 0.0
                o[f"c{leg}"] = turn_cost
                o[f"n{leg}"] = len(names)
                o[f"t{leg}"] = sum(abs(new.get(t, 0) - prev.get(t, 0)) for t in set(new) | set(prev)) / 2
                W[leg] = new
            rows.append(o)
        w = pl.DataFrame(rows).with_columns(per=per(pl.col("date"), PS),
                                            gross=pl.col("rL") - pl.col("rS"),
                                            net=pl.col("rL") - pl.col("rS") - pl.col("cL") - pl.col("cS") - 0.01 / 52 * step)
        for p in periods:
            g = w.filter(pl.col("per") == p)
            ann = 52 / step
            eq = (1 + g["net"]).cum_prod()
            out.append({"variant": name, "period": p, "obs": g.height, "names_per_leg": int(g["nL"].mean()),
                        "one_way_turnover_per_rebal": round(g["tL"].mean(), 2), "gross_bp": round(g["gross"].mean() * 1e4, 1),
                        "t_gross": tstat(g["gross"]), "net_bp": round(g["net"].mean() * 1e4, 1), "t_net": tstat(g["net"]),
                        "net_ann_%": round(g["net"].mean() * ann * 100, 1), "sharpe": round(g["net"].mean() / g["net"].std() * math.sqrt(ann), 2),
                        "maxDD_%": round(((eq / eq.cum_max()) - 1).min() * 100, 1)})
    return pl.DataFrame(out)


# ------------------------------------------------------------------ 2. L52
def l52(periods) -> pl.DataFrame:
    d = daily()
    K = 5
    g = "ticker"
    d = d.with_columns(prev=pl.col("c").shift(1).over(g), lo252=pl.col("l").shift(1).rolling_min(252, min_samples=252).over(g),
                       r20=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(20).over(g) == 20).then(pl.col("c") / pl.col("c").shift(20).over(g) - 1),
                       **{f"c{k}": pl.col("c").shift(-k).over(g) for k in range(K + 1)},
                       **{f"i{k}": pl.col("day_idx").shift(-k).over(g) for k in range(K + 1)})
    d = d.with_columns(elig=(pl.col("prev_close") >= 10) & (pl.col("adv_prev") >= 2e7)).join(sic2(), on="ticker", how="left")
    # industry-relative 20-day return at the prior close
    d = d.with_columns(ind_r20=pl.when(pl.col("elig") & pl.col("ind").is_not_null()).then(pl.col("r20").mean().over("date", "ind", "elig")),
                       ind_n=pl.len().over("date", "ind", "elig"))
    d = d.with_columns(rel20_prev=pl.when(pl.col("ind_n") >= 5).then(pl.col("r20") - pl.col("ind_r20")).shift(1).over(g))
    B = d.filter(pl.col("elig")).group_by("day_idx").agg(pl.col("ret").clip(-0.5, 1).mean().alias("br"),
                                                       (pl.col("c") / pl.col("o") - 1).clip(-0.5, 1).mean().alias("bo")).sort("day_idx") \
        .with_columns(B=(1 + pl.col("br").fill_null(0)).log().cum_sum()).select("day_idx", "B", "bo")
    rows = []
    for p in periods:
        lo, hi = PS[p]
        x = d.filter(pl.col("date").is_between(lo, hi), pl.col("elig"), pl.col("lo252").is_not_null(),
                     pl.col("prev") >= pl.col("lo252") * 1.005, pl.col("l") <= pl.col("lo252")).with_columns(L=pl.col("lo252"))
        for name, sub in (("L52W wider universe (primary)", x), ("L52I stock-specific low (rel20 <= -5%)", x.filter(pl.col("rel20_prev") <= -0.05)),
                          ("  complement: industry-wide low", x.filter(pl.col("rel20_prev") > -0.05))):
            t = run_level(cooldown(sub), 1, False)
            s = level_stats(t, B, 1).with_columns(variant=pl.lit(name), period=pl.lit(p), stopped=pl.lit(round(t["stopped"].mean(), 3)))
            rows.append(s)
    return pl.concat(rows, how="diagonal_relaxed").select("variant", "period", pl.exclude("variant", "period"))


# ------------------------------------------------------------------ 3/4. long-history ETFs
def long_etfs() -> tuple[pl.DataFrame, pl.DataFrame]:
    f, fy = C.REF_DIR / "long_etf_tr.parquet", C.REF_DIR / "long_tbill.parquet"
    if f.exists() and fy.exists():
        return pl.read_parquet(f), pl.read_parquet(fy)
    api = MassiveREST()
    spl = pl.read_parquet(C.REF_DIR / "splits.parquet")
    parts = []
    for tk in TREND_ETFS:
        bars = list(api.paginate(f"/v2/aggs/ticker/{tk}/range/1/day/2003-09-01/2026-12-11", {"adjusted": "true", "limit": 50000}))
        b = pl.DataFrame({"date": [datetime.utcfromtimestamp(x["t"] / 1000 + 12 * 3600).date() for x in bars], "close": [x["c"] for x in bars]})
        dv = list(api.paginate("/v3/reference/dividends", {"ticker": tk, "limit": 1000}))
        dv = pl.DataFrame({"date": [date.fromisoformat(x["ex_dividend_date"]) for x in dv], "div": [x["cash_amount"] for x in dv]}) \
            if dv else pl.DataFrame(schema={"date": pl.Date, "div": pl.Float64})
        s = spl.filter(pl.col("ticker") == tk).select("execution_date", (pl.col("split_to") / pl.col("split_from")).alias("k"))
        if dv.height and s.height:  # put raw dividends on the split-adjusted price basis
            adj = [float(np.prod([k for e, k in s.iter_rows() if e > dd])) for dd in dv["date"]]
            dv = dv.with_columns(div=pl.col("div") / pl.Series(adj))
        dv = dv.group_by("date").agg(pl.col("div").sum())
        b = b.join(dv, on="date", how="left").sort("date").with_columns(pl.col("div").fill_null(0))
        b = b.with_columns(r=(pl.col("close") + pl.col("div")) / pl.col("close").shift(1) - 1, ticker=pl.lit(tk))
        parts.append(b)
    e = pl.concat(parts)
    ys = list(api.paginate("/fed/v1/treasury-yields", {"date.gte": "2003-08-01", "date.lte": "2026-12-11", "limit": 50000}))
    y = pl.DataFrame({"date": [date.fromisoformat(x["date"]) for x in ys], "y3m": [x.get("yield_3_month") for x in ys]}).sort("date")
    e.write_parquet(f)
    y.write_parquet(fy)
    return e, y


def metrics(r: np.ndarray, rf: np.ndarray) -> dict:
    eq = np.cumprod(1 + r)
    ex = r - rf
    yrs = len(r) / 252
    return {"CAGR_%": round((eq[-1] ** (1 / yrs) - 1) * 100, 1), "vol_%": round(r.std() * math.sqrt(252) * 100, 1),
            "sharpe": round(ex.mean() / ex.std() * math.sqrt(252), 2), "maxDD_%": round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1)}


def trend(periods) -> pl.DataFrame:
    e, y = long_etfs()
    R = e.pivot(on="ticker", index="date", values="r").sort("date")
    P = e.pivot(on="ticker", index="date", values="close").sort("date")
    dates = R["date"].to_list()
    rf = pl.DataFrame({"date": dates}).join_asof(y, on="date", strategy="backward")["y3m"].fill_null(strategy="forward").fill_null(0).to_numpy() / 100 / 252
    r = R.select(TREND_ETFS).to_numpy()
    px = P.select(TREND_ETFS).to_numpy()
    tri = np.where(np.isnan(r), 0, r)
    logtri = np.cumsum(np.log1p(tri), 0)
    logtri[np.isnan(px)] = np.nan
    rf_cum = np.cumsum(np.log1p(rf))
    n_obs = np.cumsum(~np.isnan(px), 0)
    month = np.array([d.year * 12 + d.month for d in dates])
    is_me = np.r_[month[1:] != month[:-1], True]
    nT = len(dates)
    W = {k: np.zeros((nT, len(TREND_ETFS))) for k in ("TREND1 12m TSMOM (primary)", "TREND2 10-month SMA", "ALWAYS (same weights, always on)")}
    cur = {k: np.zeros(len(TREND_ETFS)) for k in W}
    cost = {k: np.zeros(nT) for k in W}
    for t in range(nT):
        for k in W:
            W[k][t] = cur[k]
        if not is_me[t] or t < 252:
            continue
        avail = (n_obs[t] >= 253) & ~np.isnan(px[t])
        N = avail.sum()
        if N == 0:
            continue
        vol = np.array([np.nanstd(r[t - 62:t + 1, j]) * math.sqrt(252) if avail[j] else np.nan for j in range(len(TREND_ETFS))])
        base = np.where(avail, np.minimum(1, 0.10 / vol) / N, 0)
        mom = (logtri[t] - logtri[t - 252]) > (rf_cum[t] - rf_cum[t - 252])
        sma = px[t] > np.nanmean(px[t - 209:t + 1], 0)
        for k, sig in (("TREND1 12m TSMOM (primary)", mom), ("TREND2 10-month SMA", sma), ("ALWAYS (same weights, always on)", np.ones_like(mom, bool))):
            new = np.where(avail & sig, base, 0)
            cost[k][t] = np.abs(new - cur[k]).sum() * 0.0005
            cur[k] = new
    rows = []
    rr = np.nan_to_num(r)
    port = {}
    for k in W:
        wprev = np.vstack([np.zeros((1, len(TREND_ETFS))), W[k][:-1]])  # weights set at close t apply from t+1
        port[k] = (wprev * rr).sum(1) + (1 - wprev.sum(1)) * rf - np.r_[0, cost[k][:-1]]
    i_spy, i_ief = TREND_ETFS.index("SPY"), TREND_ETFS.index("IEF")
    port["60/40 SPY/IEF"] = 0.6 * rr[:, i_spy] + 0.4 * rr[:, i_ief]
    port["SPY buy & hold"] = rr[:, i_spy]
    darr = np.array(dates)
    for p in periods:
        lo, hi = PL[p]
        m = (darr >= lo) & (darr <= hi)
        for k, v in port.items():
            ex = W.get(k)
            rows.append({"strategy": k, "period": p, **metrics(v[m], rf[m]),
                         "avg_invested_%": round(float(ex[m].sum(1).mean() * 100), 0) if ex is not None else 100})
    return pl.DataFrame(rows)


def cal(periods) -> pl.DataFrame:
    e, y = long_etfs()
    s = e.filter(pl.col("ticker") == "SPY").sort("date").filter(pl.col("r").is_not_null())
    s = s.join_asof(y, on="date", strategy="backward").with_columns(rf=pl.col("y3m").fill_null(strategy="forward") / 100 / 252)
    s = s.with_columns(ym=pl.col("date").dt.strftime("%Y-%m"), nxt=pl.col("date").shift(-1))
    s = s.with_columns(k_in_month=pl.int_range(pl.len()).over("ym") + 1, n_in_month=pl.len().over("ym"))
    wd = pl.col("date").dt.weekday()  # 1=Mon
    gap = (pl.col("nxt") - pl.col("date")).dt.total_days()
    s = s.with_columns(TOM=(pl.col("k_in_month") == pl.col("n_in_month")) | (pl.col("k_in_month") <= 3),
                       PREHOL=pl.when(wd <= 4).then(gap > 1).otherwise(gap > 3).fill_null(False),
                       per=per(pl.col("date"), PC))
    s = s.with_columns(IN=pl.col("TOM") | pl.col("PREHOL"))
    rows = []
    for p in periods:
        g = s.filter(pl.col("per") == p)
        for win in ("TOM", "PREHOL", "IN"):
            a, b = g.filter(pl.col(win))["r"], g.filter(~pl.col(win))["r"]
            diff = a.mean() - b.mean()
            se = math.sqrt(a.var() / a.len() + b.var() / b.len())
            pos = g[win].cast(pl.Int8).to_numpy()
            chg = np.abs(np.diff(np.r_[0, pos]))
            strat = np.where(pos == 1, g["r"].to_numpy(), g["rf"].to_numpy()) - chg * 0.0002
            rows.append({"window": {"TOM": "turn of month (-1..+3)", "PREHOL": "pre-holiday", "IN": "either (strategy)"}[win], "period": p,
                         "days_in_window": a.len(), "share_of_days_%": round(a.len() / g.height * 100, 1),
                         "mean_in_bp": round(a.mean() * 1e4, 1), "mean_other_bp": round(b.mean() * 1e4, 1), "diff_bp": round(diff * 1e4, 1),
                         "t": round(diff / se, 2), **{f"strat_{k}": v for k, v in metrics(strat, g["rf"].to_numpy()).items()}})
        rows.append({"window": "SPY buy & hold", "period": p, **{f"strat_{k}": v for k, v in metrics(g["r"].to_numpy(), g["rf"].to_numpy()).items()}})
    return pl.DataFrame(rows, infer_schema_length=None)


# ------------------------------------------------------------------ 5. EP
def ep(periods) -> pl.DataFrame:
    d = daily()
    g = "ticker"
    d = d.with_columns(avgvol50=pl.col("vol").rolling_mean(50, min_samples=40).shift(1).over(g),
                       prev_c=pl.col("c").shift(1).over(g),
                       r63_prev=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(64).over(g) == 64)
                       .then(pl.col("c").shift(1).over(g) / pl.col("c").shift(64).over(g) - 1),
                       **{f"ok{h}": pl.col("day_idx").shift(-h).over(g) - pl.col("day_idx") == h for h in (20, 60)},
                       **{f"L{h}": pl.col("L").shift(-h).over(g) for h in (20, 60)})
    d = d.with_columns(elig=(pl.col("prev_close") >= 5) & (pl.col("adv_prev") >= 5e6))
    U = d.filter(pl.col("elig")).group_by("date").agg(pl.col("ret_tr").clip(-0.5, 1).mean().alias("ur")).sort("date") \
        .with_columns(U=(1 + pl.col("ur").fill_null(0)).log().cum_sum()).select("date", "U")
    cal = U.select("date").with_row_index("k")
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", pl.col("filing_date").alias("date")).unique().sort("date") \
        .join_asof(cal, on="date", strategy="forward").drop_nulls("k")
    cand = pl.concat([e.select("ticker", (pl.col("k") + j).alias("k"), pl.lit(j).alias("j")) for j in (0, 1)]).join(cal, on="k")
    x = d.join(cand.select("ticker", "date", "j"), on=["ticker", "date"]).filter(
        pl.col("elig"), pl.col("o") >= 1.10 * pl.col("prev_c"), pl.col("vol") >= 3 * pl.col("avgvol50"))
    x = x.sort("ticker", "date", "j").unique(["ticker", "date"], keep="first").sort("ticker", "date")
    # one event per filing: drop day +1 if day 0 already qualified
    x = x.with_columns(gap_prev=(pl.col("day_idx") - pl.col("day_idx").shift(1).over(g)).fill_null(99)).filter(pl.col("gap_prev") > 1)
    x = x.join(U, on="date").with_columns(per=per(pl.col("date"), PS),
                                          cost=pl.when((pl.col("close") >= 10) & (pl.col("adv_prev") >= 2e7)).then(0.001).otherwise(0.0025),
                                          strong=(pl.col("c") >= pl.col("o")) & ((pl.col("c") - pl.col("l")) / (pl.col("h") - pl.col("l")) >= 0.7),
                                          neglected=pl.col("r63_prev").is_between(-0.2, 0.2))
    dU = U.select(pl.col("date").alias("xd"), pl.col("U").alias("U1"))
    lookup = d.select("ticker", pl.col("day_idx").alias("xi"), pl.col("date").alias("xd"))
    rows = []
    for h in (20, 60):
        y = x.filter(pl.col(f"ok{h}")).with_columns(xi=pl.col("day_idx") + h).join(lookup, on=["ticker", "xi"]).join(dU, on="xd")
        y = y.with_columns(ret=(pl.col(f"L{h}") - pl.col("L")).exp() - 1 - 2 * pl.col("cost"),
                           uret=(pl.col("U1") - pl.col("U")).exp() - 1, mo=pl.col("date").dt.truncate("1mo"))
        y = y.with_columns(ex=pl.col("ret") - pl.col("uret"))
        for name, cond in (("EP0 all events", pl.lit(True)), ("EPC strong close", pl.col("strong")), ("EPN neglected", pl.col("neglected")),
                           ("EPB strong close + neglected (primary)", pl.col("strong") & pl.col("neglected")),
                           ("  control: events failing EPB", ~(pl.col("strong") & pl.col("neglected")))):
            for p in periods:
                z = y.filter(cond.fill_null(False), pl.col("per") == p)
                m = z.group_by("mo").agg(pl.col("ex").mean())
                rows.append({"variant": name, "hold": f"H{h}", "period": p, "events": z.height, "net_%": round(z["ret"].mean() * 100, 2),
                             "excess_%": round(z["ex"].mean() * 100, 2), "median_excess_%": round(z["ex"].median() * 100, 2),
                             "t": tstat(m["ex"]), "win_vs_univ": round((z["ex"] > 0).mean(), 3)})
    return pl.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("study", choices=["rev", "l52", "trend", "cal", "ep", "all"])
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    periods = ["test"] if a.test else ["explore", "validate"]
    if a.test:
        common.confirm_holdout()
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    fns = {"rev": rev, "l52": l52, "trend": trend, "cal": cal, "ep": ep}
    for k in (fns if a.study == "all" else [a.study]):
        r = fns[k](periods)
        print(k)
        print(r)
        (common.RESULTS_DIR / f"swing5_{k}_{'test' if a.test else 'results'}.md").write_text(f"# swing5 {k}\n\n" + common.to_markdown(r))


if __name__ == "__main__":
    main()
