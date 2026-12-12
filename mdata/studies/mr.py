"""Mean reversion on daily bars (results/mr_plan.md).

Usage:
  python -m mdata.studies.mr --period explore
  python -m mdata.studies.mr --period validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.mr --period test --only A1 B1_E_CLOSE C
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime, timedelta

import numba
import numpy as np
import polars as pl

from .. import config as C
from . import common
from .trend_etf import ETFS

PERIODS = {"explore": (date(2017, 12, 1), date(2021, 12, 31)),
           "validate": (date(2022, 1, 1), date(2023, 12, 31)),
           "test": (date(2024, 1, 1), date(2026, 11, 30))}
EXIT_SMA5, EXIT_HI7, EXIT_NEXT = 0, 1, 2


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "day_idx", "open", "high", "low", "close", "close_adj", "split_factor",
                                 "adv20", "type", "ret_tr"])
    d = d.filter((pl.col("type") == "CS") | pl.col("ticker").is_in(ETFS)).with_columns(pl.col("day_idx").cast(pl.Int64)) \
        .sort("ticker", "date")
    sf, g = pl.col("split_factor"), "ticker"
    d = d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"))
    c = pl.col("c")
    ch = c.diff().over(g)
    up = ch.clip(0, None).ewm_mean(alpha=0.5, adjust=False).over(g)
    dn = (-ch).clip(0, None).ewm_mean(alpha=0.5, adjust=False).over(g)
    return d.with_columns(
        rsi2=100 - 100 / (1 + up / dn), sma5=c.rolling_mean(5, min_samples=5).over(g),
        sma200=c.rolling_mean(200, min_samples=200).over(g),
        lo7=c.rolling_min(7, min_samples=7).over(g), hi7=c.rolling_max(7, min_samples=7).over(g),
        ibs=(c - pl.col("l")) / (pl.col("h") - pl.col("l")),
        down3=(c < c.shift(1).over(g)) & (c.shift(1).over(g) < c.shift(2).over(g)) & (c.shift(2).over(g) < c.shift(3).over(g)),
        ret3=c / c.shift(3).over(g) - 1, prev_close=pl.col("close").shift(1).over(g),
        nxt_o=pl.col("o").shift(-1).over(g), nxt_l=pl.col("l").shift(-1).over(g),
        nxt_gap=pl.col("day_idx").shift(-1).over(g) - pl.col("day_idx"),
        eligible=(pl.col("type") == "CS") & (pl.col("close") >= 10) & (pl.col("adv20") >= 2e7))


@numba.njit(cache=True)
def simulate(erow, entry, same_day, tend, c, sma5, hi7, di, mode, maxd):
    n = len(erow)
    xrow = np.full(n, -1, np.int64)
    xpx = np.full(n, np.nan)
    last = -1
    for k in range(n):
        i = erow[k]
        if i <= last:
            continue
        j = i if same_day[k] else i + 1
        done = False
        while j <= tend[k]:
            if j > i and di[j] - di[j - 1] > 5:
                xrow[k], xpx[k], done = j - 1, c[j - 1], True
                break
            hit = False
            if mode == 0:
                hit = c[j] > sma5[j]
            elif mode == 1:
                hit = c[j] >= hi7[j] and j > i
            else:
                hit = j >= i + 1
            if hit or di[j] - di[i] >= maxd:
                xrow[k], xpx[k], done = j, c[j], True
                break
            j += 1
        if not done:
            jj = min(j, tend[k])
            xrow[k], xpx[k] = jj, c[jj]
        last = xrow[k]
    return xrow, xpx


def trades(d: pl.DataFrame, sig: pl.DataFrame, mode: int, limit: bool, cost: float, maxd: int = 10) -> pl.DataFrame:
    d = d.with_row_index("row")
    ends = d.group_by("ticker").agg(pl.col("row").max().alias("tend"))
    s = sig.join(d.select("ticker", "date", "row"), on=["ticker", "date"]).join(ends, on="ticker")
    if limit:  # buy limit 2% below the signal close on the next day
        lim = pl.col("c") * 0.98
        s = s.filter(pl.col("nxt_gap") == 1, pl.col("nxt_l") <= lim).with_columns(
            erow=pl.col("row") + 1, entry=pl.min_horizontal("nxt_o", lim), same_day=pl.lit(True))
    else:
        s = s.with_columns(erow=pl.col("row"), entry=pl.col("c"), same_day=pl.lit(False))
    s = s.sort("ticker", "erow")
    xr = np.full(s.height, -1, np.int64)
    xp = np.full(s.height, np.nan)
    arr = [d[x].fill_null(np.nan).to_numpy().astype(np.float64) for x in ("c", "sma5", "hi7")] + \
          [d["day_idx"].to_numpy().astype(np.int64)]
    tick = s["ticker"].to_numpy()
    b = np.flatnonzero(np.r_[True, tick[1:] != tick[:-1], True])
    E, P, S, T = (s["erow"].to_numpy(), s["entry"].to_numpy().astype(np.float64), s["same_day"].to_numpy(), s["tend"].to_numpy())
    for a0, a1 in zip(b[:-1], b[1:]):
        r1, p1 = simulate(E[a0:a1], P[a0:a1], S[a0:a1], T[a0:a1], *arr, mode, maxd)
        xr[a0:a1], xp[a0:a1] = r1, p1
    dates = d["date"].to_numpy()
    s = s.with_columns(xrow=pl.Series(xr), xp=pl.Series(xp)).filter(pl.col("xrow") >= 0)
    return s.with_columns(edate=pl.Series(dates[s["erow"].to_numpy()]), xdate=pl.Series(dates[s["xrow"].to_numpy()]),
                          hold=pl.col("xrow") - pl.col("erow"), ret=pl.col("xp") / pl.col("entry") - 1 - 2 * cost)


def per_trade(t: pl.DataFrame, B: pl.DataFrame | None = None) -> dict:
    t = t.with_columns(month=pl.col("date").dt.truncate("1mo"))
    col = "ret"
    if B is not None:  # close entries: benchmark from signal close; limit entries: from entry-day open
        b0 = B.select("date", pl.col("U").alias("U0c"), pl.col("Uo").alias("U0o"))
        t = t.join(b0.rename({"date": "edate"}), on="edate", how="left").join(
            B.select(pl.col("date").alias("xdate"), pl.col("U").alias("U1")), on="xdate", how="left") \
            .with_columns(U0=pl.when(pl.col("same_day")).then(pl.col("U0o")).otherwise(pl.col("U0c"))) \
            .with_columns(ex=pl.col("ret") - ((pl.col("U1") - pl.col("U0")).exp() - 1))
        col = "ex"
    mo = t.group_by("month").agg(pl.col(col).mean())
    out = {"trades": t.height, "net_ret_%": round(t["ret"].mean() * 100, 3), "win": round((t["ret"] > 0).mean(), 3),
           "median_hold": int(t["hold"].median()) if t.height else None,
           "t": round(mo[col].mean() / mo[col].std() * math.sqrt(mo.height), 2) if mo.height > 2 else None}
    if B is not None:
        out["excess_%"] = round(t["ex"].mean() * 100, 3)
        out["_mo"] = mo
    return out


def etf_portfolio(d, t, lo, hi, cost) -> dict:
    """Equal-weight sleeves per ETF: in the ETF while a trade is open, T-bills otherwise."""
    y = pl.read_parquet(C.REF_DIR / "treasury_yields.parquet").select("date", "yield_3_month").sort("date")
    e = d.filter(pl.col("ticker").is_in(ETFS), pl.col("date").is_between(lo, hi)).select("ticker", "date", "ret_tr") \
        .sort("date").join_asof(y, on="date", strategy="backward").with_columns(rf=pl.col("yield_3_month") / 100 / 252)
    held = t.select("ticker", "edate", "xdate").with_columns(
        days=pl.date_ranges("edate", "xdate", closed="right")).explode("days").select("ticker", pl.col("days").alias("date")) \
        .unique().with_columns(inpos=pl.lit(True))
    ent = t.select("ticker", pl.col("xdate").alias("date")).with_columns(cst=pl.lit(2 * cost))
    e = e.join(held, on=["ticker", "date"], how="left").join(ent.group_by("ticker", "date").agg(pl.col("cst").sum()),
                                                              on=["ticker", "date"], how="left")
    e = e.with_columns(r=pl.when(pl.col("inpos")).then(pl.col("ret_tr")).otherwise(pl.col("rf")) - pl.col("cst").fill_null(0))
    p = e.group_by("date").agg(pl.col("r").mean(), pl.col("ret_tr").mean().alias("bh"), pl.col("rf").first(),
                               pl.col("inpos").fill_null(False).mean().alias("expo")).sort("date")

    def m(r, rf):
        eq = (1 + r).cum_prod()
        ex = r - rf
        return (round((eq[-1] ** (252 / len(r)) - 1) * 100, 2), round(ex.mean() / ex.std() * math.sqrt(252), 2),
                round(((eq / eq.cum_max()) - 1).min() * 100, 1))
    s = m(p["r"], p["rf"])
    b = m(p["bh"], p["rf"])
    return {"CAGR_%": s[0], "sharpe": s[1], "maxDD_%": s[2], "exposure_%": round(p["expo"].mean() * 100),
            "BH_CAGR_%": b[0], "BH_sharpe": b[1], "BH_maxDD_%": b[2]}


def weekly_reversal(d: pl.DataFrame, lo, hi) -> dict:
    sic = pl.read_parquet(C.REF_DIR / "ticker_details.parquet").select("ticker", pl.col("sic").str.slice(0, 2).alias("ind"))
    s = d.filter(pl.col("type") == "CS").with_columns(tri=(1 + pl.col("ret_tr").fill_null(0)).cum_prod().over("ticker"))
    s = s.with_columns(r5=pl.col("tri") / pl.col("tri").shift(5).over("ticker") - 1)
    cal = s.select("date").unique().sort("date").with_columns(wk=pl.col("date").dt.strftime("%G-%V"))
    fr = cal.group_by("wk").agg(pl.col("date").max()).sort("date")["date"].to_list()
    nxt = dict(zip(fr[:-1], fr[1:]))
    x = s.filter(pl.col("date").is_in(fr[:-1]), pl.col("close") >= 10, pl.col("adv20") >= 5e7, pl.col("r5").is_not_null(),
                 pl.col("date").is_between(lo, hi)).join(sic, on="ticker", how="left")
    x = x.with_columns(nd=pl.col("date").replace_strict(nxt, default=None))
    n_ind = pl.len().over("date", "ind")
    x = x.filter(pl.col("ind").is_not_null(), n_ind >= 5).with_columns(rel=pl.col("r5") - pl.col("r5").mean().over("date", "ind"))
    fwd = x.select("ticker", "date", "nd").sort("nd").join_asof(
        s.select("ticker", pl.col("date").alias("nd"), pl.col("tri").alias("t1")).sort("nd"), on="nd", by="ticker", strategy="backward")
    x = x.join(fwd.select("ticker", "date", "t1"), on=["ticker", "date"]).with_columns(
        fr=(pl.col("t1") / pl.col("tri") - 1).clip(-1, 3), pct=pl.col("rel").rank().over("date") / pl.len().over("date"),
        cost=pl.when(pl.col("adv20") >= 1e8).then(0.0005).otherwise(0.0010))
    rows, prev = [], {"L": set(), "S": set()}
    for (dt,), g in x.sort("date").group_by("date", maintain_order=True):
        legs = {"L": g.filter(pl.col("pct") <= 0.1), "S": g.filter(pl.col("pct") > 0.9)}
        o = {"date": dt}
        for k, leg in legs.items():
            names = set(leg["ticker"].to_list())
            turn = 1.0 if not prev[k] else 1 - len(names & prev[k]) / max(len(names), 1)
            prev[k] = names
            o[f"r{k}"], o[f"c{k}"], o[f"n{k}"], o[f"t{k}"] = leg["fr"].mean(), turn * 2 * leg["cost"].mean(), leg.height, turn
        rows.append(o)
    w = pl.DataFrame(rows).with_columns(gross=pl.col("rL") - pl.col("rS"),
                                        net=pl.col("rL") - pl.col("rS") - pl.col("cL") - pl.col("cS") - 0.01 / 52)
    n = w.height
    eq = (1 + w["net"]).cum_prod()
    return {"weeks": n, "names_per_leg": int(w["nL"].mean()), "turnover": round(w["tL"].mean(), 2),
            "gross_bp_wk": round(w["gross"].mean() * 1e4, 1), "net_bp_wk": round(w["net"].mean() * 1e4, 1),
            "t": round(w["net"].mean() / w["net"].std() * math.sqrt(n), 2), "t_gross": round(w["gross"].mean() / w["gross"].std() * math.sqrt(n), 2),
            "sharpe_ann": round(w["net"].mean() / w["net"].std() * math.sqrt(52), 2),
            "maxDD_%": round(((eq / eq.cum_max()) - 1).min() * 100, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test locked (only for passes).")
    lo, hi = PERIODS[a.period]
    want = lambda k: not a.only or k in a.only  # noqa: E731
    d = load()
    inp = pl.col("date").is_between(lo, hi)
    etf = d.filter(pl.col("ticker").is_in(ETFS))
    c = pl.col("c")
    up200 = c > pl.col("sma200")
    rows_a, rows_b = [], []
    for key, cond, mode in (("A1", (pl.col("rsi2") < 10) & up200, EXIT_SMA5), ("A2", (c <= pl.col("lo7")) & up200, EXIT_HI7),
                            ("A3", pl.col("ibs") < 0.2, EXIT_NEXT), ("A4", pl.col("down3") & up200, EXIT_SMA5)):
        if not want(key):
            continue
        t = trades(d, etf.filter(cond, inp), mode, False, 0.0003)
        rows_a.append({"rule": key, **per_trade(t), **etf_portfolio(d, t, lo, hi, 0.0003)})
    eligible = d.filter(pl.col("eligible"))
    U = eligible.with_columns(r=(pl.col("close") / pl.col("prev_close") - 1).clip(-0.5, 1),
                              g=(pl.col("open") / pl.col("prev_close") - 1).clip(-0.5, 1)) \
        .group_by("date").agg(pl.col("r").mean(), pl.col("g").mean()).sort("date") \
        .with_columns(U=(1 + pl.col("r").fill_null(0)).log().cum_sum()) \
        .with_columns(Uo=pl.col("U").shift(1).fill_null(0) + (1 + pl.col("g").fill_null(0)).log()).select("date", "U", "Uo")
    rnd_pool = eligible.filter(up200, inp)
    rng = np.random.default_rng(7)
    for key, cond in (("B1", (pl.col("rsi2") < 5) & up200), ("B2", (pl.col("ret3") <= -0.10) & up200)):
        for lim in (False, True):
            k = f"{key}_{'E_LIMIT2' if lim else 'E_CLOSE'}"
            if not want(k):
                continue
            sig = eligible.filter(cond, inp)
            t = trades(d, sig, EXIT_SMA5, lim, 0.0010)
            rows_b.append({"rule": k, **per_trade(t, U)})
    if want("RANDOM"):
        idx = np.sort(rng.choice(rnd_pool.height, min(40000, rnd_pool.height), replace=False))
        for lim in (False, True):
            t = trades(d, rnd_pool[idx], EXIT_SMA5, lim, 0.0010)
            rows_b.append({"rule": f"RANDOM_{'E_LIMIT2' if lim else 'E_CLOSE'}", **per_trade(t, U)})
    mos = {r["rule"]: r.pop("_mo") for r in rows_b}
    for r in rows_b:  # monthly paired difference vs. the random control with the same entry type
        ctl = mos.get("RANDOM_E_LIMIT2" if "LIMIT" in r["rule"] else "RANDOM_E_CLOSE")
        if ctl is None or r["rule"].startswith("RANDOM"):
            continue
        j = mos[r["rule"]].join(ctl, on="month", suffix="_r").with_columns(df=pl.col("ex") - pl.col("ex_r"))
        r["vs_random_%"] = round(j["df"].mean() * 100, 3)
        r["t_vs_random"] = round(j["df"].mean() / j["df"].std() * math.sqrt(j.height), 2)
    rc = weekly_reversal(d, lo, hi) if want("C") else None
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    md = [f"# Mean reversion: {a.period} ({lo} .. {hi})\n", f"Generated {datetime.now():%Y-%m-%d %H:%M}.\n"]
    if rows_a:
        ra = pl.DataFrame(rows_a)
        print("A. ETFs (pooled per trade; portfolio = equal-weight sleeves, T-bills when flat)\n", ra)
        md += ["## A. ETFs\n", common.to_markdown(ra)]
    if rows_b:
        rb = pl.DataFrame(rows_b)
        print("B. Liquid stocks (t on monthly clusters of excess vs. universe)\n", rb)
        md += ["\n## B. Liquid stocks\n", common.to_markdown(rb)]
    if rc:
        print("C. Weekly industry-relative reversal, market-neutral:", rc)
        md += ["\n## C. Weekly cross-sectional reversal\n", common.to_markdown(pl.DataFrame([rc]))]
    (common.RESULTS_DIR / f"mr_{a.period}.md").write_text("\n".join(md))
    common.log_variant("mr", {"period": a.period, "only": a.only})
    print(f"wrote results/mr_{a.period}.md")


if __name__ == "__main__":
    main()
