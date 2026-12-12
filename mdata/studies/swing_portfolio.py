"""Account-level view of a swing system: max 10 positions x 10% of equity, signals taken in
RS order, equity marked at cost until exit (approximation). Usage: python -m mdata.studies.swing_portfolio"""
from __future__ import annotations

import math

import polars as pl

from .. import config as C
from . import common

SYSTEM, SLOTS = "S1 E_STOP X1", 10


def main() -> None:
    t = pl.concat([pl.read_parquet(C.CLEAN_DIR / f"swing_trades_{p}.parquet") for p in ("explore", "validate")]) \
        .filter(pl.col("system") == SYSTEM).sort("date", "rs", descending=[False, True])
    days = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "ret_tr"]) \
        .filter(pl.col("ticker") == "SPY", pl.col("date").is_between(t["date"].min(), t["xdate"].max())).sort("date")
    by_day = {d: g for (d,), g in t.group_by("date")}
    cash, open_pos, eq_curve, taken = 1.0, [], [], 0
    for d in days["date"].to_list():
        still = []
        for p in open_pos:
            if p["xdate"] <= d:
                cash += p["size"] * (1 + p["ret"])
            else:
                still.append(p)
        open_pos = still
        equity = cash + sum(p["size"] for p in open_pos)
        if d in by_day:
            for r in by_day[d].iter_rows(named=True):
                if len(open_pos) >= SLOTS or any(p["ticker"] == r["ticker"] for p in open_pos):
                    continue
                size = min(equity / SLOTS, cash)
                if size <= 0:
                    break
                cash -= size
                open_pos.append({**r, "size": size})
                taken += 1
        eq_curve.append((d, cash + sum(p["size"] for p in open_pos)))
    e = pl.DataFrame(eq_curve, schema=["date", "eq"], orient="row")
    yrs = days.height / 252
    spy = (1 + days["ret_tr"].fill_null(0)).cum_prod()
    dd = lambda s: round(((s / s.cum_max()) - 1).min() * 100, 1)  # noqa: E731
    rows = [{"account": f"{SYSTEM}, max {SLOTS} positions", "trades": taken,
             "CAGR_%": round((e["eq"][-1] ** (1 / yrs) - 1) * 100, 1), "maxDD_%": dd(e["eq"])},
            {"account": "SPY buy & hold", "trades": 0, "CAGR_%": round((spy[-1] ** (1 / yrs) - 1) * 100, 1), "maxDD_%": dd(spy)}]
    y = e.with_columns(y=pl.col("date").dt.year()).group_by("y").agg(pl.col("eq").last().alias("end")).sort("y")
    y = y.with_columns(ret=(pl.col("end") / pl.col("end").shift(1, fill_value=1.0) - 1).mul(100).round(1))
    ys = days.with_columns(y=pl.col("date").dt.year()).group_by("y").agg(((1 + pl.col("ret_tr")).product() - 1).mul(100).round(1).alias("spy")).sort("y")
    out = pl.DataFrame(rows)
    yy = y.select("y", pl.col("ret").alias("system_%")).join(ys, on="y")
    print(out)
    print(yy)
    (common.RESULTS_DIR / "swing_portfolio.md").write_text(
        f"# Account view: {SYSTEM} (explore + validate, {days['date'].min()} .. {days['date'].max()})\n\n"
        "Max 10 positions x 10% of equity, signals in RS order, marked at cost until exit (approximation), net of "
        "10 bp per side.\n\n" + common.to_markdown(out) + "\n" + common.to_markdown(yy))


if __name__ == "__main__":
    main()
