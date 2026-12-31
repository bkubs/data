"""Studies 1-4 of results/ideas8_plan.md: earnings-announcement premium, late reporters, 8-K warning signs,
buybacks and dividend events.

python -m mdata.studies.events8 [--only eap late redflags positive] [--test]
"""
from __future__ import annotations

import argparse
import math
from datetime import date, timedelta

import numpy as np
import polars as pl

from .. import config as C
from . import common

P = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
     "test": (date(2024, 1, 1), date(2026, 11, 30))}


def per(col):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


class Daily:
    def __init__(self):
        d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["date", "ticker", "close", "ret_tr", "adv20", "type"]) \
            .filter(pl.col("type") == "CS").sort("ticker", "date")
        g = "ticker"
        d = d.with_columns(L=pl.col("ret_tr").fill_null(0).log1p().cum_sum().over(g), prev_close=pl.col("close").shift(1).over(g),
                           adv_prev=pl.col("adv20").shift(1).over(g))
        d = d.with_columns(elig=(pl.col("prev_close") >= 5) & (pl.col("adv_prev") >= 5e6),
                           cost=pl.when((pl.col("close") >= 10) & (pl.col("adv_prev") >= 2e7)).then(0.001).otherwise(0.0025))
        U = d.filter(pl.col("elig")).group_by("date").agg(pl.col("ret_tr").clip(-0.5, 1).mean().alias("ur")).sort("date") \
            .with_columns(U=(1 + pl.col("ur").fill_null(0)).log().cum_sum())
        self.d = d.join(U.select("date", "U"), on="date", how="left").with_row_index("row")
        self.cal = U["date"].to_list()
        self.cidx = {x: i for i, x in enumerate(self.cal)}
        te = self.d.group_by("ticker").agg(pl.col("row").max().alias("tend"))
        self.tend = dict(zip(te["ticker"], te["tend"]))
        self.L = self.d["L"].to_numpy()
        self.Ud = dict(zip(U["date"], U["U"]))
        self.dates = self.d["date"].to_numpy()

    def next_td(self, dts: pl.Series, k: int = 1) -> pl.Series:
        """k-th trading day strictly after each calendar date."""
        cal = pl.DataFrame({"td": self.cal}).with_row_index("i")
        s = pl.DataFrame({"x": dts}).with_row_index("o").sort("x").join_asof(
            cal.with_columns(x=pl.col("td")).sort("x"), on="x", strategy="forward", allow_exact_matches=False).sort("o")
        i = s["i"].to_numpy().astype(float) + (k - 1)
        return pl.Series([self.cal[int(j)] if not np.isnan(j) and j < len(self.cal) else None for j in i], dtype=pl.Date)

    def returns(self, ev: pl.DataFrame, hold, side: int) -> pl.DataFrame:
        """ev: ticker, entry (trading date; enter at that close), label; hold: int or column name with #days."""
        e = ev.join(self.d.select("ticker", pl.col("date").alias("entry"), "row", "elig", "cost"), on=["ticker", "entry"]).filter(pl.col("elig"))
        h = e[hold].to_numpy() if isinstance(hold, str) else np.full(e.height, hold)
        rows = e["row"].to_numpy()
        tend = np.array([self.tend[t] for t in e["ticker"]])
        xr = np.minimum(rows + h, tend)  # truncate at the ticker's last bar (delistings stay in)
        ret = np.exp(self.L[xr] - self.L[rows]) - 1
        xd = self.dates[xr]
        u0 = np.array([self.Ud.get(x) for x in e["entry"]], dtype=float)
        u1 = np.array([self.Ud.get(x) for x in pl.Series(xd).cast(pl.Date)], dtype=float)
        uret = np.exp(u1 - u0) - 1
        days = (xr - rows).astype(float)
        cost = 2 * e["cost"].to_numpy() + (0.01 * days / 252 if side == -1 else 0)
        return e.with_columns(ret=pl.Series(ret), uret=pl.Series(uret), held=pl.Series(days),
                              pnl=pl.Series(side * ret - cost), excess=pl.Series(side * (ret - uret) - cost),
                              period=per(pl.col("entry")), mo=pl.col("entry").dt.truncate("1mo"))


def summarize(r: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
    rows = []
    for k, g in r.filter(pl.col("period").is_not_null()).group_by(keys + ["period"], maintain_order=True):
        m = g.group_by("mo").agg(pl.col("excess").mean())
        rows.append(dict(zip(keys + ["period"], k)) | {"events": g.height, "pnl_%": round(g["pnl"].mean() * 100, 2),
                                                      "excess_%": round(g["excess"].mean() * 100, 2), "median_excess_%": round(g["excess"].median() * 100, 2),
                                                      "t": tstat(m["excess"]), "win_vs_univ": round((g["excess"] > 0).mean(), 3)})
    return pl.DataFrame(rows).sort(keys + ["period"])


def earnings_dates() -> pl.DataFrame:
    return pl.read_parquet(C.REF_DIR / "earnings.parquet").select("ticker", "filing_date").unique().sort("ticker", "filing_date")


def eap_and_late(D: Daily, periods) -> tuple[pl.DataFrame, pl.DataFrame]:
    e = earnings_dates()
    # expected date one year after each filing (same weekday), as the next trading day on/after it
    ex = e.with_columns(E_raw=pl.col("filing_date") + timedelta(days=364))
    ex = ex.with_columns(E=D.next_td(ex["E_raw"] - timedelta(days=1)))
    ex = ex.drop_nulls("E").unique(["ticker", "E"]).with_columns(iE=pl.col("E").replace_strict(D.cidx, default=None)).drop_nulls("iE")
    ex = ex.with_columns(wk=pl.col("E").dt.truncate("1w")).unique(["ticker", "wk"]).sort("ticker", "E")
    cal = D.cal
    ex = ex.filter(pl.col("iE") >= 6, pl.col("iE") + 3 < len(cal))
    ex = ex.with_columns(entry=pl.col("iE").map_elements(lambda i: cal[i - 6], return_dtype=pl.Date))
    r1 = pl.concat([D.returns(ex, 5, 1).with_columns(variant=pl.lit("EAP: buy E-6 close, sell E-1 close (primary)")),
                    D.returns(ex, 7, 1).with_columns(variant=pl.lit("EAP_THRU: hold to E+1 close"))])
    # late reporters: no 2.02 filing in [E_raw - 25d, cal[iE+3]] -> short at close of E+3
    ex2 = ex.with_columns(chk=pl.col("iE").map_elements(lambda i: cal[i + 3], return_dtype=pl.Date), lo=pl.col("E_raw") - timedelta(days=25))
    act = e.rename({"filing_date": "act"})
    j = ex2.select("ticker", "E", "chk", "lo").join(act, on="ticker").filter(pl.col("act") >= pl.col("lo"))
    first = j.group_by("ticker", "E").agg(pl.col("act").min().alias("first_act"))
    late = ex2.join(first, on=["ticker", "E"], how="left").filter(pl.col("first_act").is_null() | (pl.col("first_act") > pl.col("chk")))
    late = late.with_columns(entry=pl.col("chk"), cover=D.next_td(late["first_act"].fill_null(date(2099, 1, 1))))
    late = late.with_columns(ci=pl.col("cover").replace_strict(D.cidx, default=None), ei=pl.col("entry").replace_strict(D.cidx, default=None))
    late = late.with_columns(h=pl.min_horizontal(pl.lit(30), (pl.col("ci") - pl.col("ei")).fill_null(30)).clip(1, 30))
    r2 = D.returns(late, "h", -1).with_columns(variant=pl.lit("LATE: short after missing expected date by 3 days"))
    return r1, r2


def cik_map() -> pl.DataFrame:
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").select("cik", "ticker", "filing_date").sort("filing_date") \
        .group_by("cik").agg(pl.col("ticker").last())
    t = pl.read_parquet(C.REF_DIR / "tickers.parquet").filter(pl.col("type") == "CS").select("cik", "ticker").drop_nulls().unique()
    t = t.filter(pl.len().over("cik") == 1)
    m = pl.concat([e, t.join(e.select("cik"), on="cik", how="anti")])
    return m.with_columns(pl.col("cik").cast(pl.Utf8).str.zfill(10))


def redflags_and_positive(D: Daily, periods) -> tuple[pl.DataFrame, pl.DataFrame]:
    k = pl.read_parquet(C.REF_DIR / "8k_items.parquet").with_columns(pl.col("cik").cast(pl.Utf8).str.zfill(10))
    k = k.join(cik_map(), on="cik").with_columns(entry=D.next_td(k.join(cik_map(), on="cik")["filing_date"]))
    has = lambda it: pl.col("items").str.contains(it, literal=True)  # noqa: E731
    k = k.with_columns(i402=has("4.02"), i401=has("4.01"), i301=has("3.01"), i206=has("2.06"), i105=has("1.05"))
    k = k.with_columns(basket=pl.col("i402") | pl.col("i401") | pl.col("i301") | pl.col("i206") | pl.col("cfo_out"))
    rows = []
    for name, col in (("BASKET (4.02/4.01/3.01/2.06/CFO out) (primary)", "basket"), ("4.02 restatement", "i402"), ("4.01 auditor change", "i401"),
                      ("3.01 delisting notice", "i301"), ("2.06 impairment", "i206"), ("CFO departure", "cfo_out"), ("1.05 cyber", "i105")):
        ev = k.filter(pl.col(col)).sort("ticker", "entry").drop_nulls("entry")
        ev = ev.with_columns(ei=pl.col("entry").replace_strict(D.cidx, default=None)).drop_nulls("ei")
        ev = ev.filter((pl.col("ei") - pl.col("ei").shift(1).over("ticker")).fill_null(999) > 20)
        for h in (20, 60):
            rows.append(D.returns(ev, h, -1).with_columns(variant=pl.lit(name), hold=pl.lit(h)))
    red = pl.concat(rows, how="diagonal_relaxed")
    pos = []
    bb = k.filter(pl.col("buyback")).sort("ticker", "entry").drop_nulls("entry").with_columns(ei=pl.col("entry").replace_strict(D.cidx, default=None)).drop_nulls("ei")
    bb = bb.filter((pl.col("ei") - pl.col("ei").shift(1).over("ticker")).fill_null(999) > 20)
    for h in (20, 60):
        pos.append(D.returns(bb, h, 1).with_columns(variant=pl.lit("BUYBACK authorization (primary)"), hold=pl.lit(h)))
    # regular = distribution_type "recurring"; amounts compared on the split-adjusted basis
    dv = pl.read_parquet(C.REF_DIR / "dividends.parquet").filter(pl.col("distribution_type") == "recurring", pl.col("cash_amount") > 0,
                                                                 pl.col("declaration_date").is_not_null(), pl.col("currency").fill_null("USD") == "USD") \
        .select("ticker", pl.col("ex_dividend_date").cast(pl.Date).alias("ex"), pl.col("declaration_date").str.to_date(strict=False).alias("decl"),
                pl.col("split_adjusted_cash_amount").fill_null(pl.col("cash_amount")).alias("cash_amount"), "frequency") \
        .drop_nulls("decl").sort("ticker", "ex")
    dv = dv.with_columns(prev_ex=pl.col("ex").shift(1).over("ticker"), prev_amt=pl.col("cash_amount").shift(1).over("ticker"),
                         prev_freq=pl.col("frequency").shift(1).over("ticker"))
    first_day = D.d.group_by("ticker").agg(pl.col("date").min().alias("first"))
    dv = dv.join(first_day, on="ticker", how="left")
    init = dv.filter(pl.col("decl") >= date(2017, 12, 6), (pl.col("prev_ex").is_null()) | ((pl.col("decl") - pl.col("prev_ex")).dt.total_days() > 365),
                     (pl.col("decl") - pl.col("first")).dt.total_days() >= 365)
    up = dv.filter(pl.col("prev_amt").is_not_null(), pl.col("frequency") == pl.col("prev_freq"), pl.col("cash_amount") >= 1.10 * pl.col("prev_amt"),
                   (pl.col("ex") - pl.col("prev_ex")).dt.total_days() <= 400)
    for name, ev in (("DIV_INIT first regular dividend", init), ("DIV_UP raise >= 10%", up)):
        ev = ev.with_columns(entry=D.next_td(ev["decl"])).drop_nulls("entry").unique(["ticker", "entry"])
        for h in (20, 60):
            pos.append(D.returns(ev, h, 1).with_columns(variant=pl.lit(name), hold=pl.lit(h)))
    return red, pl.concat(pos, how="diagonal_relaxed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=["eap", "late", "redflags", "positive"])
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    periods = ["test"] if a.test else ["explore", "validate"]
    if a.test:
        common.confirm_holdout()
    D = Daily()
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(240)
    md = ["# Event studies 1-4\n"]
    if {"eap", "late"} & set(a.only):
        r1, r2 = eap_and_late(D, periods)
        s = pl.concat([summarize(r1, ["variant"]), summarize(r2, ["variant"])]).filter(pl.col("period").is_in(periods))
        print(s)
        md += ["## 1-2. Earnings timing\n", common.to_markdown(s)]
    if {"redflags", "positive"} & set(a.only):
        red, pos = redflags_and_positive(D, periods)
        s3 = summarize(red, ["variant", "hold"]).filter(pl.col("period").is_in(periods))
        s4 = summarize(pos, ["variant", "hold"]).filter(pl.col("period").is_in(periods))
        print(s3)
        print(s4)
        md += ["\n## 3. 8-K warning signs (short)\n", common.to_markdown(s3), "\n## 4. Buybacks and dividend events (long)\n", common.to_markdown(s4)]
    (common.RESULTS_DIR / f"events8_{'test' if a.test else 'results'}.md").write_text("\n".join(md))


if __name__ == "__main__":
    main()
