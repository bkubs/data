"""9/21/50 EMA signals vs forward relative returns, all equities (results/ema_plan.md).

python -m mdata.studies.ema               explore + validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.ema --test
"""
from __future__ import annotations

import argparse
import math
from datetime import date

import polars as pl

from .. import config as C
from . import common

P = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
     "test": (date(2024, 1, 1), date(2026, 11, 30))}
HS = (1, 5, 21)


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def per(col):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def build() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["date", "ticker", "day_idx", "open", "low", "close", "split_factor", "close_adj", "adv20", "type"]) \
        .filter(pl.col("type") == "CS").with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    g = "ticker"
    d = d.with_columns(o=pl.col("open") * pl.col("split_factor"), lo=pl.col("low") * pl.col("split_factor"), c=pl.col("close_adj"))
    ema = lambda n: pl.col("c").ewm_mean(span=n, adjust=False).over(g)  # noqa: E731
    d = d.with_columns(e9=ema(9), e21=ema(21), e50=ema(50), n=pl.int_range(pl.len()).over(g), adv_prev=pl.col("adv20").shift(1).over(g),
                       r21=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(21).over(g) == 21).then(pl.col("c") / pl.col("c").shift(21).over(g) - 1))
    lag = lambda x: pl.col(x).shift(1).over(g)  # noqa: E731
    c, e9, e21, e50 = pl.col("c"), pl.col("e9"), pl.col("e21"), pl.col("e50")
    d = d.with_columns(
        above9=c > e9, above21=c > e21, above50=c > e50,
        stack_bull=(c > e9) & (e9 > e21) & (e21 > e50), stack_bear=(c < e9) & (e9 < e21) & (e21 < e50),
        x9_21_up=(e9 > e21) & (lag("e9") <= lag("e21")), x9_21_dn=(e9 < e21) & (lag("e9") >= lag("e21")),
        xc21_up=(c > e21) & (lag("c") <= lag("e21")), xc21_dn=(c < e21) & (lag("c") >= lag("e21")),
        xc50_up=(c > e50) & (lag("c") <= lag("e50")), xc50_dn=(c < e50) & (lag("c") >= lag("e50")),
        bounce21=(e9 > e21) & (e21 > e50) & (pl.col("lo") <= e21) & (c > e21),
        ext=(c - e21) / e21)
    nxt_ok = pl.col("day_idx").shift(-1).over(g) == pl.col("day_idx") + 1
    o1 = pl.col("o").shift(-1).over(g)
    for h in HS:
        ok = nxt_ok & (pl.col("day_idx").shift(-h).over(g) == pl.col("day_idx") + h)
        d = d.with_columns(pl.when(ok).then((pl.col("c").shift(-h).over(g) / o1 - 1).clip(-0.9, 5)).alias(f"f{h}"))
    u = d.filter(pl.col("close") >= 5, pl.col("adv_prev") >= 5e6, pl.col("n") >= 60, pl.col("r21").is_not_null(), pl.col("e50").is_not_null())
    u = u.with_columns(per=per(pl.col("date")), arank=pl.col("adv_prev").rank("ordinal", descending=True).over("date"),
                       rdec=((pl.col("r21").rank("ordinal").over("date") - 1) * 10 // pl.len().over("date")).cast(pl.Int8),
                       xq=((pl.col("ext").rank("ordinal").over("date") - 1) * 5 // pl.len().over("date")).cast(pl.Int8))
    for h in HS:
        u = u.with_columns((pl.col(f"f{h}") - pl.col(f"f{h}").mean().over("date")).alias(f"x{h}"),
                           (pl.col(f"f{h}") - pl.col(f"f{h}").mean().over("date", "rdec")).alias(f"cx{h}"))
    return u.with_columns(ext_top=pl.col("xq") == 4, ext_bot=pl.col("xq") == 0).filter(pl.col("per").is_not_null())


STATES = ["above9", "above21", "above50", "stack_bull", "stack_bear"]
EVENTS = ["x9_21_up", "x9_21_dn", "xc21_up", "xc21_dn", "xc50_up", "xc50_dn", "bounce21", "ext_top", "ext_bot"]


def summarize(u: pl.DataFrame, periods) -> pl.DataFrame:
    dates = u.select("date").unique().sort("date").with_row_index("k")
    u = u.join(dates, on="date")
    rows = []
    for scope, uu in (("broad", u), ("top-500 large caps", u.filter(pl.col("arank") <= 500))):
        uu = uu.filter(pl.col("per").is_in(periods))
        for sig in STATES + EVENTS:
            for h in HS:
                if sig in STATES:
                    dm = uu.group_by("per", "date", "k").agg(
                        (pl.col(f"x{h}").filter(pl.col(sig)).mean() - pl.col(f"x{h}").filter(~pl.col(sig)).mean()).alias("raw"),
                        (pl.col(f"cx{h}").filter(pl.col(sig)).mean() - pl.col(f"cx{h}").filter(~pl.col(sig)).mean()).alias("ctrl"),
                        pl.col(sig).mean().alias("share"))
                else:
                    dm = uu.filter(pl.col(sig)).group_by("per", "date", "k").agg(
                        pl.col(f"x{h}").mean().alias("raw"), pl.col(f"cx{h}").mean().alias("ctrl"), pl.len().alias("share"))
                dm = dm.filter(pl.col("k") % h == 0)
                for p, g2 in dm.group_by("per"):
                    rows.append({"scope": scope, "signal": sig, "type": "state: in - out" if sig in STATES else "event vs universe",
                                 "period": p[0], "h": h, "obs_days": g2.height,
                                 ("share_in_state" if sig in STATES else "events_per_day"): round(g2["share"].mean(), 2),
                                 "excess_bp": round(g2["raw"].mean() * 1e4, 1), "t": tstat(g2["raw"]),
                                 "controlled_bp": round(g2["ctrl"].mean() * 1e4, 1), "t_ctrl": tstat(g2["ctrl"])})
    return pl.DataFrame(rows, infer_schema_length=None).sort("scope", "signal", "h", "period")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        common.confirm_holdout()
    u = build()
    s = summarize(u, ["test"] if a.test else ["explore", "validate"])
    pl.Config.set_tbl_rows(400)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    (common.RESULTS_DIR / f"ema_{'test' if a.test else 'results'}.md").write_text("# 9/21/50 EMA signals, all equities\n\n" + common.to_markdown(s))
    w = s.filter(pl.col("h") == 5).pivot(on="period", index=["scope", "signal"], values=["controlled_bp", "t_ctrl", "excess_bp", "t"])
    print(w)


if __name__ == "__main__":
    main()
