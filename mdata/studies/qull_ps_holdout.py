"""Parabolic short (intraday) on the holdout, run once (results/qull_plan.md, holdout evaluation).

I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.qull_ps_holdout
"""
import math
from concurrent.futures import ThreadPoolExecutor

import polars as pl

from .. import config as C
from . import common
from . import qull as Q
from .runners import nbbo


def tstat(s):
    s = s.drop_nulls()
    return round(s.mean() / s.std() * math.sqrt(s.len()), 2) if s.len() > 2 and s.std() > 0 else None


def main():
    common.confirm_holdout()
    lo, hi = Q.PI["test"]
    d = Q.load()
    A = Q.Arr(d)
    t = Q.intraday_trades(d, lo, hi, setups={"PS"})
    tr = Q.simulate(A, t).select("ticker", pl.col("date").alias("d1"), "ret", "excess", "hold", "exit_date")
    dl = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet", columns=["ticker", "date", "low", "close"]).sort("ticker", "date") \
        .with_columns(pc=pl.col("close").shift(1).over("ticker")).with_columns(trig=pl.col("low") <= 0.9 * pl.col("pc"))
    dl = dl.with_columns(carry=pl.col("trig").shift(1).over("ticker")).select("ticker", pl.col("date").alias("d1"), "carry")
    t = t.join(dl, on=["ticker", "d1"], how="left").with_columns(ssr=pl.col("carry").fill_null(False) | (pl.col("entry_raw") <= 0.9 * pl.col("prev_raw")))

    def q(r):
        x = nbbo(r["ticker"], r["d1"], r["entry_min"], 30)
        return (x[1] - x[0]) / ((x[1] + x[0]) / 2) if x else None
    with ThreadPoolExecutor(16) as ex:
        sp = list(ex.map(q, t.select("ticker", "d1", "entry_min").to_dicts()))
    t = t.with_columns(spread=pl.Series(sp, dtype=pl.Float64))
    x = tr.join(t.select("ticker", "d1", "cost", "spread", "ssr", "close1"), on=["ticker", "d1"]).filter(pl.col("spread").is_not_null()) \
        .with_columns(mo=pl.col("d1").dt.truncate("1mo"))
    rows = []
    for borrow in (0.0, 1.0, 3.0):
        y = x.with_columns(adj=pl.col("excess") + 2 * pl.col("cost") - pl.col("spread") - borrow * (pl.col("hold") + 1) / 252)
        for name, z in (("all trades", y), ("no SSR at entry", y.filter(~pl.col("ssr")))):
            rows.append({"borrow_%/yr": int(borrow * 100), "subset": name, "trades": z.height, "months": z["mo"].n_unique(),
                         "median_spread_%": round(z["spread"].median() * 100, 2), "model_excess_%": round(z["excess"].mean() * 100, 2),
                         "real_cost_excess_%": round(z["adj"].mean() * 100, 2), "t_monthly": tstat(z.group_by("mo").agg(pl.col("adj").mean())["adj"]),
                         "t_daily": tstat(z.group_by("d1").agg(pl.col("adj").mean())["adj"]), "win": round((z["adj"] > 0).mean(), 3),
                         "median_%": round(z["adj"].median() * 100, 2)})
    r = pl.DataFrame(rows)
    x.write_parquet(common.RESULTS_DIR / "qull_ps_holdout_trades.parquet")
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(r)
    print("SSR share:", round(x["ssr"].mean(), 3), "| open at data end:", (x["exit_date"] == x["exit_date"].max()).sum(),
          "| monthly:", x.with_columns(adj=pl.col("excess") + 2 * pl.col("cost") - pl.col("spread") - (pl.col("hold") + 1) / 252)
          .group_by("mo").agg(pl.len(), (pl.col("adj").mean() * 100).round(2).alias("adj_%")).sort("mo").rows())
    (common.RESULTS_DIR / "qull_ps_holdout.md").write_text("# Parabolic short, intraday: holdout (run once)\n\n" + common.to_markdown(r))


if __name__ == "__main__":
    main()
