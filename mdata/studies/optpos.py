"""Options positioning: IV skew and call-put IV spread vs next-week stock returns (results/ideas8_plan.md, study 5).

python -m mdata.studies.optpos
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np
import polars as pl

from .. import config as C
from . import common
from . import optlib as O

H1_END = date(2025, 11, 30)


def universe() -> list[str]:
    d = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "close", "adv20"]).filter(
        pl.col("date") == date(2024, 12, 12), pl.col("type") == "CS", pl.col("close") >= 10, ~pl.col("ticker").is_in(["GOOG", "BRK.A"]))
    return d.sort("adv20", descending=True)["ticker"].head(200).to_list()


def signals_for(und: str, fridays: list, S: dict, rf: dict) -> list[dict]:
    out = []
    for d in fridays:
        s = S.get(d)
        if not s:
            continue
        try:
            ch = O.chain(und, d, d + timedelta(21), d + timedelta(45), k_lo=s * 0.85, k_hi=s * 1.1)
        except Exception:  # noqa: BLE001
            continue
        if not ch:
            continue
        exp = min({c["expiration_date"] for c in ch}, key=lambda e: (abs((date.fromisoformat(e) - d).days - 30), e))
        calls = {c["strike_price"]: c["ticker"] for c in ch if c["expiration_date"] == exp and c["contract_type"] == "call"}
        puts = {c["strike_price"]: c["ticker"] for c in ch if c["expiration_date"] == exp and c["contract_type"] == "put"}
        both = sorted(set(calls) & set(puts))
        if not both or not puts:
            continue
        katm = min(both, key=lambda k: abs(k - s))
        kotm = min(puts, key=lambda k: abs(k - 0.9 * s))
        if kotm >= katm:
            continue
        T = (date.fromisoformat(exp) - d).days / 365
        r = rf.get(d, 0.04)
        try:
            pc = O.daily_bars(calls[katm], exp).get(d)
            pp = O.daily_bars(puts[katm], exp).get(d)
            po = O.daily_bars(puts[kotm], exp).get(d)
        except Exception:  # noqa: BLE001
            continue
        if not (pc and pp and po):
            continue
        ivc, ivp, ivo = O.iv(s, katm, T, r, pc, "call"), O.iv(s, katm, T, r, pp, "put"), O.iv(s, kotm, T, r, po, "put")
        if not (ivc and ivp and ivo):
            continue
        out.append({"ticker": und, "date": d, "skew": ivo - ivc, "cpiv": ivc - ivp, "iv_atm": (ivc + ivp) / 2})
    return out


def main():
    unds = universe()
    px = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "ret_tr"]).filter(
        pl.col("ticker").is_in(unds), pl.col("date") >= date(2024, 12, 1)).sort("ticker", "date") \
        .with_columns(L=pl.col("ret_tr").fill_null(0).log1p().cum_sum().over("ticker"))
    cal = px.select("date").unique().sort("date").with_columns(wk=pl.col("date").dt.strftime("%G-%V"))
    fr = cal.group_by("wk").agg(pl.col("date").max()).sort("date")["date"].to_list()
    fr = [d for d in fr if O.START <= d <= date(2026, 12, 4)]
    nxt = dict(zip(fr[:-1], fr[1:]))
    rf = {k: v / 252 * 252 for k, v in O.rf_daily().items()}  # annual rate by date
    Smap = {t: dict(zip(g["date"], g["close"])) for (t,), g in px.group_by("ticker")}
    with ThreadPoolExecutor(16) as ex:
        res = [r for rs in ex.map(lambda u: signals_for(u, fr[:-1], Smap.get(u, {}), rf), unds) for r in rs]
    sg = pl.DataFrame(res)
    sg.write_parquet(common.RESULTS_DIR / "optpos_signals.parquet")
    Lx = px.select("ticker", "date", "L")
    x = sg.with_columns(nd=pl.col("date").replace_strict(nxt, default=None)).join(Lx, on=["ticker", "date"]).join(
        Lx.rename({"date": "nd", "L": "L1"}), on=["ticker", "nd"]).with_columns(fwd=(pl.col("L1") - pl.col("L")).exp() - 1)
    x = x.with_columns(fwd_x=pl.col("fwd") - pl.col("fwd").mean().over("date"),
                       half=pl.when(pl.col("date") <= H1_END).then(pl.lit("H1")).otherwise(pl.lit("H2")))
    rows = []
    for sig, sign in (("skew", -1), ("cpiv", 1)):
        x2 = x.with_columns(q=((pl.col(sig).rank("ordinal").over("date") - 1) * 5 // pl.len().over("date")).cast(pl.Int8))
        prevL, prevS, wk = set(), set(), []
        for (dt,), g in x2.sort("date").group_by("date", maintain_order=True):
            top, bot = g.filter(pl.col("q") == 4), g.filter(pl.col("q") == 0)
            L, Sx = (bot, top) if sign == -1 else (top, bot)
            nL, nS = set(L["ticker"]), set(Sx["ticker"])
            turn = (len(nL ^ prevL) / max(len(nL), 1) + len(nS ^ prevS) / max(len(nS), 1)) / 2 if prevL else 2.0
            prevL, prevS = nL, nS
            gross = L["fwd"].mean() - Sx["fwd"].mean()
            wk.append({"date": dt, "half": g["half"][0], "gross": gross, "net": gross - turn * 2 * 0.0005 - 0.01 / 52, "n": g.height})
        w = pl.DataFrame(wk)
        for h in ("H1", "H2"):
            z = w.filter(pl.col("half") == h)
            t = lambda s: round(s.mean() / s.std() * math.sqrt(s.len()), 2)  # noqa: E731
            rows.append({"signal": sig.upper() + (" (long low skew, primary)" if sig == "skew" else " (long high CPIV)"), "half": h,
                         "weeks": z.height, "stocks_per_week": int(z["n"].mean()), "gross_bp_wk": round(z["gross"].mean() * 1e4, 1),
                         "t_gross": t(z["gross"]), "net_bp_wk": round(z["net"].mean() * 1e4, 1), "t_net": t(z["net"]),
                         "net_ann_%": round(z["net"].mean() * 52 * 100, 1)})
    r = pl.DataFrame(rows)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    print(r)
    print("IC (rank corr signal vs next-week excess), by half:")
    print(x.group_by("half").agg(pl.corr("skew", "fwd_x", method="spearman").alias("skew_IC"), pl.corr("cpiv", "fwd_x", method="spearman").alias("cpiv_IC"), pl.len()))
    (common.RESULTS_DIR / "optpos_results.md").write_text("# Options positioning (skew, call-put IV spread)\n\n" + common.to_markdown(r))


if __name__ == "__main__":
    main()
