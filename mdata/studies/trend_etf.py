"""Part A of results/trend_plan.md: trend-following market timing on 18 ETFs.

Usage:
  python -m mdata.studies.trend_etf --period explore
  python -m mdata.studies.trend_etf --period validate
  I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.trend_etf --period test
"""
from __future__ import annotations

import argparse
import math
import os
from datetime import date, datetime

import polars as pl

from .. import config as C
from . import common

PERIODS = {"explore": (date(2017, 12, 1), date(2021, 12, 31)),
           "validate": (date(2022, 1, 1), date(2023, 12, 31)),
           "test": (date(2024, 1, 1), date(2026, 11, 30))}
ETFS = ["SPY", "QQQ", "IWM", "DIA", "EFA", "EEM", "TLT", "IEF", "GLD",
        "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
RULES = ["SMA200", "X50_200", "M10", "TSMOM12", "DONCH55_20"]
COST = 0.0005  # per side


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["ticker", "date", "close_adj", "ret_tr"]).filter(pl.col("ticker").is_in(ETFS))
    y = pl.read_parquet(C.REF_DIR / "treasury_yields.parquet").select("date", "yield_3_month").sort("date")
    d = d.sort("date").join_asof(y, on="date", strategy="backward").with_columns(
        rf=pl.col("yield_3_month") / 100 / 252)
    return d.sort("ticker", "date")


def signals(d: pl.DataFrame) -> pl.DataFrame:
    c = pl.col("close_adj")
    sma = lambda n: c.rolling_mean(n, min_samples=n).over("ticker")  # noqa: E731
    month_end = pl.col("date").dt.month() != pl.col("date").shift(-1).over("ticker").dt.month()
    d = d.with_columns(
        SMA200=(c > sma(200)),
        X50_200=(sma(50) > sma(200)),
        m10_raw=(c > sma(210)),
        tr_idx=(1 + pl.col("ret_tr").fill_null(0)).cum_prod().over("ticker"),
        hi55=c.shift(1).rolling_max(55, min_samples=55).over("ticker"),
        lo20=c.shift(1).rolling_min(20, min_samples=20).over("ticker"),
        month_end=month_end,
    ).with_columns(tsm_raw=(pl.col("tr_idx") / pl.col("tr_idx").shift(252).over("ticker") > 1))
    # monthly rules: evaluate at month-end, hold until the next month-end (forward fill)
    d = d.with_columns(
        M10=pl.when(pl.col("month_end")).then(pl.col("m10_raw")).forward_fill().over("ticker"),
        TSMOM12=pl.when(pl.col("month_end") & pl.col("tr_idx").shift(252).over("ticker").is_not_null())
        .then(pl.col("tsm_raw")).forward_fill().over("ticker"),
    )
    # Donchian: state machine per ticker
    out = []
    for (tk,), g in d.group_by("ticker", maintain_order=True):
        state, st = False, []
        for cl, hi, lo in zip(g["close_adj"], g["hi55"], g["lo20"]):
            if hi is None or lo is None:
                st.append(None)
                continue
            if not state and cl > hi:
                state = True
            elif state and cl < lo:
                state = False
            st.append(state)
        out.append(g.with_columns(DONCH55_20=pl.Series(st, dtype=pl.Boolean)))
    return pl.concat(out)


def strategy_returns(d: pl.DataFrame) -> pl.DataFrame:
    """Daily returns per ticker and rule. Signal at close t -> trade at close t+1 ->
    first return earned on day t+2, i.e. position on day k = signal of day k-2."""
    cols = []
    for r in RULES:
        pos = pl.col(r).cast(pl.Float64).shift(2).over("ticker")
        turn = (pos - pos.shift(1).over("ticker")).abs().fill_null(0)
        cols.append((pos * pl.col("ret_tr") + (1 - pos) * pl.col("rf") - COST * turn).alias(f"r_{r}"))
        cols.append(pos.alias(f"pos_{r}"))
        cols.append(turn.alias(f"turn_{r}"))
    return d.with_columns(*cols, r_BH=pl.col("ret_tr"))


def metrics(r: pl.Series, rf: pl.Series, pos: pl.Series | None = None, turn: pl.Series | None = None) -> dict:
    r = r.fill_null(0)
    n = len(r)
    eq = (1 + r).cum_prod()
    ex = r - rf.fill_null(0)
    out = {"CAGR_%": round(((eq[-1]) ** (252 / n) - 1) * 100, 2),
           "vol_%": round(r.std() * math.sqrt(252) * 100, 1),
           "sharpe": round(ex.mean() / ex.std() * math.sqrt(252), 2) if ex.std() else None,
           "maxDD_%": round(((eq / eq.cum_max()) - 1).min() * 100, 1)}
    if pos is not None:
        out["invested_%"] = round(pos.fill_null(0).mean() * 100)
        out["trades_yr"] = round(turn.fill_null(0).sum() / (n / 252), 1)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="explore", choices=list(PERIODS))
    a = ap.parse_args()
    if a.period == "test" and os.environ.get("I_UNDERSTAND_HOLDOUT") != "1":
        raise SystemExit("Test period is locked (I_UNDERSTAND_HOLDOUT=1 for the one frozen run).")
    lo, hi = PERIODS[a.period]
    d = strategy_returns(signals(load())).filter(pl.col("date").is_between(lo, hi))
    missing = set(ETFS) - set(d["ticker"].unique().to_list())
    if missing:
        print("missing ETFs:", missing)
    rf = d.group_by("date").agg(pl.col("rf").first()).sort("date")

    # equal-weight portfolios across ETFs (daily rebalanced)
    port = d.group_by("date").agg(*[pl.col(f"r_{x}").mean() for x in RULES + ["BH"]],
                                  *[pl.col(f"pos_{x}").mean() for x in RULES],
                                  *[pl.col(f"turn_{x}").mean() for x in RULES]).sort("date").join(rf, on="date")
    rows = [{"strategy": "BUY & HOLD (EW 18 ETFs)", **metrics(port["r_BH"], port["rf"])}]
    for x in RULES:
        rows.append({"strategy": x, **metrics(port[f"r_{x}"], port["rf"], port[f"pos_{x}"], port[f"turn_{x}"])})
    ptab = pl.DataFrame(rows)

    # per-ETF: does the rule beat buy-and-hold on Sharpe and drawdown?
    per = []
    for (tk,), g in d.sort("date").group_by("ticker", maintain_order=True):
        bh = metrics(g["r_BH"], g["rf"])
        row = {"etf": tk, "BH_sharpe": bh["sharpe"], "BH_maxDD": bh["maxDD_%"], "BH_CAGR": bh["CAGR_%"]}
        for x in RULES:
            m = metrics(g[f"r_{x}"], g["rf"], g[f"pos_{x}"], g[f"turn_{x}"])
            row |= {f"{x}_sharpe": m["sharpe"], f"{x}_maxDD": m["maxDD_%"]}
        per.append(row)
    etab = pl.DataFrame(per).sort("etf")
    wins = pl.DataFrame([{"rule": x,
                          "better_sharpe": int((etab[f"{x}_sharpe"] > etab["BH_sharpe"]).sum()),
                          "smaller_maxDD": int((etab[f"{x}_maxDD"] > etab["BH_maxDD"]).sum()),
                          "both": int(((etab[f"{x}_sharpe"] > etab["BH_sharpe"])
                                       & (etab[f"{x}_maxDD"] > etab["BH_maxDD"])).sum()),
                          "of": etab.height} for x in RULES])
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(f"{a.period} {lo}..{hi}, {d['date'].n_unique()} days")
    print(ptab)
    print(wins)
    print(etab.select("etf", "BH_CAGR", "BH_sharpe", "BH_maxDD", *[f"{x}_sharpe" for x in RULES]))
    passed = {x: bool(ptab.filter(pl.col("strategy") == x)["sharpe"][0] > ptab["sharpe"][0]
                      and ptab.filter(pl.col("strategy") == x)["maxDD_%"][0] > ptab["maxDD_%"][0]) for x in RULES}
    print("pass (higher Sharpe AND smaller max drawdown than EW buy & hold):", passed)
    md = [f"# Trend timing on 18 ETFs: {a.period} ({lo} .. {hi})\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M}. Total returns, T-bills when out, signal at close t "
          "-> trade at close t+1, 5 bp per side.\n",
          "## Equal-weight portfolio of the rule across the 18 ETFs\n", common.to_markdown(ptab),
          f"\nPass per plan (higher Sharpe AND smaller max drawdown than buy & hold): {passed}\n",
          "\n## How many ETFs improve with each rule\n", common.to_markdown(wins),
          "\n## Per ETF (Sharpe; max drawdown in the md file columns)\n", common.to_markdown(etab)]
    out = common.RESULTS_DIR / f"trend_etf_{a.period}.md"
    out.write_text("\n".join(md))
    common.log_variant("trend_etf", {"period": a.period, "rules": RULES, "etfs": ETFS})
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
