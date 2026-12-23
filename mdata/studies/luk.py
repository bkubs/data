"""Martin Luk-style EMA swing strategy (results/luk_plan.md).

python -m mdata.studies.luk                 A (intraday, explore+validate) and B (daily, explore+validate)
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.luk --holdout
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numba
import numpy as np
import polars as pl

from .. import config as C
from . import common

PA = {"explore": (date(2024, 12, 2), date(2026, 2, 27)), "validate": (date(2026, 3, 2), date(2026, 8, 31)),
      "holdout": (date(2026, 9, 1), date(2026, 12, 11))}
PB = {"explore": (date(2017, 12, 1), date(2021, 12, 31)), "validate": (date(2022, 1, 1), date(2023, 12, 31)),
      "test": (date(2024, 1, 1), date(2026, 11, 30))}
COST = 0.001
EXITS = {"X9": 0, "X21": 1, "XP": 2}
MAXD = 60


def per(col, P):
    e = pl.lit(None, pl.String)
    for k, (lo, hi) in reversed(list(P.items())):
        e = pl.when(col.is_between(lo, hi)).then(pl.lit(k)).otherwise(e)
    return e


def tstat(x):
    x = x.drop_nulls()
    return round(x.mean() / x.std() * math.sqrt(x.len()), 2) if x.len() > 2 and x.std() > 0 else None


def load() -> pl.DataFrame:
    d = pl.read_parquet(C.CLEAN_DIR / "daily_long.parquet",
                        columns=["date", "ticker", "day_idx", "open", "high", "low", "close", "split_factor", "close_adj", "adv20", "type"]) \
        .filter(pl.col("type") == "CS").with_columns(pl.col("day_idx").cast(pl.Int64)).sort("ticker", "date")
    g, sf = "ticker", pl.col("split_factor")
    d = d.with_columns(o=pl.col("open") * sf, h=pl.col("high") * sf, l=pl.col("low") * sf, c=pl.col("close_adj"))
    ema = lambda n: pl.col("c").ewm_mean(span=n, adjust=False).over(g)  # noqa: E731
    d = d.with_columns(e9=ema(9), e21=ema(21), e50=ema(50), n=pl.int_range(pl.len()).over(g),
                       r63=pl.when(pl.col("day_idx") - pl.col("day_idx").shift(63).over(g) == 63).then(pl.col("c") / pl.col("c").shift(63).over(g) - 1),
                       adv_prev=pl.col("adv20").shift(1).over(g))
    d = d.with_columns(eligible=(pl.col("close") >= 10) & (pl.col("adv_prev") >= 2e7) & (pl.col("n") >= 60))
    d = d.with_columns(r63_pct=pl.when(pl.col("eligible")).then(pl.col("r63").rank().over("date", pl.col("eligible")) /
                                                                   pl.col("r63").count().over("date", pl.col("eligible"))))
    leader = (pl.col("eligible") & (pl.col("r63_pct") >= 0.9) & (pl.col("e9") > pl.col("e21")) & (pl.col("e21") > pl.col("e50"))
              & (pl.col("e50") > pl.col("e50").shift(10).over(g)) & (pl.col("c") > pl.col("e21")))
    inside = (pl.col("h") < pl.col("h").shift(1).over(g)) & (pl.col("l") > pl.col("l").shift(1).over(g))
    d = d.with_columns(leader=leader.fill_null(False),
                       s1=(leader & (pl.col("l") <= pl.col("e9") * 1.01) & (pl.col("c") >= pl.col("e21"))).fill_null(False),
                       s2=(leader & inside & ((pl.col("e9") - pl.col("e50")) / pl.col("c") <= 0.06)).fill_null(False))
    # next row = entry day (must be the next trading day)
    nxt = pl.col("day_idx").shift(-1).over(g) == pl.col("day_idx") + 1
    d = d.with_columns(entry_ok=nxt.fill_null(False), next_date=pl.col("date").shift(-1).over(g))
    # equal-weight universe cumulative log return (close to close)
    u = d.filter(pl.col("eligible")).with_columns(r=(pl.col("c") / pl.col("c").shift(1).over(g) - 1).clip(-0.5, 1)) \
        .group_by("date").agg(pl.col("r").mean()).sort("date").with_columns(U=(1 + pl.col("r").fill_null(0)).log().cum_sum())
    return d.join(u.select("date", "U"), on="date", how="left").with_row_index("row")


@numba.njit(cache=True)
def follow(i0, e, stop, mode, o, h, l, c, e9, e21, di, tick_end):
    """Hold from the day after entry row i0. Returns (proceeds per unit, exit row)."""
    frac, val, partial = 1.0, 0.0, False
    j = i0
    while j < tick_end:
        j += 1
        if di[j] - di[j - 1] > 5:
            return val + frac * c[j - 1], j - 1
        if o[j] <= stop:
            return val + frac * o[j], j
        if l[j] <= stop:
            return val + frac * stop, j
        if mode == 2 and not partial and di[j] - di[i0] >= 3:
            val += frac / 3 * c[j]
            frac *= 2.0 / 3.0
            partial = True
        tr = e9[j] if mode == 0 else e21[j]
        if c[j] < tr or di[j] - di[i0] >= MAXD:
            return val + frac * c[j], j
    return val + frac * c[tick_end], tick_end


def run_exits(d: pl.DataFrame, t: pl.DataFrame) -> pl.DataFrame:
    """t: rows with entry_row, entry (adj), stop (adj), stopped_day0 (bool), exit0 (adj proceeds if stopped day 0)."""
    o, h, l, c = (d[x].to_numpy() for x in ("o", "h", "l", "c"))
    e9, e21, di = d["e9"].to_numpy(), d["e21"].to_numpy(), d["day_idx"].to_numpy()
    tick_end = d.group_by("ticker").agg(pl.col("row").max().alias("tend"))
    t = t.join(tick_end, on="ticker")
    U = d["U"].fill_null(strategy="forward").to_numpy()
    dates = d["date"].to_numpy()
    rows = []
    for r in t.iter_rows(named=True):
        i0, e, s = r["entry_row"], r["entry"], r["stop"]
        for xn, mode in EXITS.items():
            if r["stopped_day0"]:
                val, xr = r["exit0"], i0
            elif mode == 0 and c[i0] < e9[i0]:
                val, xr = c[i0], i0
            elif mode == 1 and c[i0] < e21[i0]:
                val, xr = c[i0], i0
            else:
                val, xr = follow(i0, e, s, mode, o, h, l, c, e9, e21, di, r["tend"])
            ret = val / e - 1 - 2 * COST
            uret = math.exp(U[xr] - U[i0 - 1]) - 1 if i0 > 0 else 0.0
            rows.append({"setup": r["setup"], "ticker": r["ticker"], "date": dates[i0], "exit": xn, "ret": ret, "excess": ret - uret,
                         "R": (val / e - 1) / max(1 - s / e, 1e-4), "risk": 1 - s / e, "hold": int(di[xr] - di[i0]),
                         "exit_date": dates[xr]})
    return pl.DataFrame(rows)


# ---------------------------------------------------------------- A. intraday entries
def intraday_day(args):
    day, cands = args  # cands: list of (ticker, kind) kind in {"S1","S2","RANDOM"}
    f = C.CLEAN_DIR / "bars_1m" / f"{day}.parquet"
    if not f.exists():
        return []
    tks = list({t for t, _ in cands})
    b = pl.read_parquet(f, columns=["ticker", "minute_of_day", "session", "open", "high", "low", "close"]).filter(
        pl.col("ticker").is_in(tks), pl.col("session") == "rth").sort("ticker", "minute_of_day")
    out = []
    by = {k[0]: v for k, v in b.partition_by("ticker", as_dict=True).items()}
    for tk, kind in cands:
        x = by.get(tk)
        if x is None or x.height < 30:
            continue
        m, op, hi, lo, cl = (x[col].to_numpy() for col in ("minute_of_day", "open", "high", "low", "close"))
        if m[0] > 571:
            continue
        orm = m <= 574
        if kind == "RANDOM":
            k = np.flatnonzero(m <= 599)
            if len(k) == 0:
                continue
            k = k[-1]
            entry, stop = cl[k], lo[: k + 1].min()
        else:
            orh = hi[orm].max()
            trig = orh * 1.001
            ks = np.flatnonzero((m >= 575) & (m <= 659) & (hi >= trig))
            if len(ks) == 0:
                continue
            k = ks[0]
            entry = max(op[k], trig)
            stop = lo[: k + 1].min()
        if stop >= entry:
            continue
        after = np.flatnonzero((np.arange(len(m)) > k) & (lo <= stop))
        stopped = len(after) > 0
        exit0 = (min(op[after[0]], stop) if stopped else None)
        out.append({"ticker": tk, "setup": kind, "date": day, "entry_raw": entry, "stop_raw": stop, "stopped_day0": stopped,
                    "exit0_raw": exit0, "entry_min": int(m[k])})
    return out


def part_a(d: pl.DataFrame, holdout: bool, seed=7) -> pl.DataFrame:
    lo, hi = PA["holdout"] if holdout else (PA["explore"][0], PA["validate"][1])
    sig = d.filter(pl.col("entry_ok"), pl.col("next_date").is_between(lo, hi))
    cand = pl.concat([sig.filter(pl.col("s1")).select(pl.col("next_date").alias("date"), "ticker", pl.lit("S1").alias("setup")),
                      sig.filter(pl.col("s2")).select(pl.col("next_date").alias("date"), "ticker", pl.lit("S2").alias("setup"))])
    lead = sig.filter(pl.col("leader")).select(pl.col("next_date").alias("date"), "ticker")
    rng = np.random.default_rng(seed)
    idx = rng.choice(lead.height, min(lead.height, 6000), replace=False)
    cand = pl.concat([cand, lead[np.sort(idx)].with_columns(setup=pl.lit("RANDOM"))])
    jobs = [(k[0], list(zip(g["ticker"], g["setup"]))) for k, g in cand.group_by("date")]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        res = [r for rs in ex.map(intraday_day, jobs, chunksize=4) for r in rs]
    t = pl.DataFrame(res)
    t = t.join(d.select("ticker", "date", pl.col("row").alias("entry_row"), "split_factor"), on=["ticker", "date"]).with_columns(
        entry=pl.col("entry_raw") * pl.col("split_factor"), stop=pl.col("stop_raw") * pl.col("split_factor"),
        exit0=pl.col("exit0_raw") * pl.col("split_factor"))
    out = run_exits(d, t)
    return out.with_columns(period=per(pl.col("date"), PA))


# ---------------------------------------------------------------- B. daily entries
def part_b(d: pl.DataFrame, seed=7) -> pl.DataFrame:
    sig = d.filter(pl.col("entry_ok"), pl.col("next_date").is_between(PB["explore"][0], PB["validate"][1]))
    nx = d.select("ticker", pl.col("date").alias("next_date"), pl.col("row").alias("entry_row"),
                  pl.col("o").alias("o1"), pl.col("h").alias("h1"), pl.col("l").alias("l1"))
    s = sig.select("ticker", "next_date", "h", "l", "s1", "s2", "leader").join(nx, on=["ticker", "next_date"])
    rows = []
    for name, cond in (("S1", "s1"), ("S2", "s2")):
        x = s.filter(pl.col(cond)).with_columns(trig=pl.col("h") * 1.001).filter(pl.col("h1") >= pl.col("trig")).with_columns(
            entry=pl.max_horizontal("o1", "trig"), stop=pl.col("l"))
        for bound in ("conservative", "optimistic"):
            stopped = (pl.col("l1") <= pl.col("stop")) if bound == "conservative" else pl.lit(False)
            rows.append(x.with_columns(setup=pl.lit(f"{name} [{bound}]"), stopped_day0=stopped,
                                       exit0=pl.min_horizontal("o1", "stop")))
    lead = s.filter(pl.col("leader"))
    rng = np.random.default_rng(seed)
    rl = lead[np.sort(rng.choice(lead.height, min(lead.height, 20000), replace=False))].with_columns(
        entry=pl.col("o1"), stop=pl.col("l"), setup=pl.lit("RANDOM [conservative]"))
    rl = rl.filter(pl.col("stop") < pl.col("entry")).with_columns(stopped_day0=pl.col("l1") <= pl.col("stop"), exit0=pl.col("stop"))
    rows.append(rl)
    t = pl.concat([r.select("ticker", "setup", "entry_row", "entry", "stop", "stopped_day0", "exit0") for r in rows])
    t = t.filter(pl.col("stop") < pl.col("entry"))
    return run_exits(d, t).with_columns(period=per(pl.col("date"), PB))


def summarize(t: pl.DataFrame) -> pl.DataFrame:
    rows = []
    t = t.with_columns(mo=pl.col("date").cast(pl.Date).dt.truncate("1mo"))
    for k, g in t.group_by("period", "setup", "exit", maintain_order=True):
        m = g.group_by("mo").agg(pl.col("excess").mean())
        w, ls = g.filter(pl.col("ret") > 0), g.filter(pl.col("ret") <= 0)
        rows.append(dict(zip(("period", "setup", "exit"), k)) | {
            "trades": g.height, "net_%": round(g["ret"].mean() * 100, 2), "excess_%": round(g["excess"].mean() * 100, 2),
            "t": tstat(m["excess"]), "win": round(w.height / g.height, 3), "avg_win_%": round(w["ret"].mean() * 100, 1) if w.height else None,
            "avg_loss_%": round(ls["ret"].mean() * 100, 1) if ls.height else None, "avg_R": round(g["R"].mean(), 2),
            "median_risk_%": round(g["risk"].median() * 100, 1), "median_hold": int(g["hold"].median())})
    return pl.DataFrame(rows).sort("period", "setup", "exit")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    if a.holdout:
        common.confirm_holdout()
    d = load()
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(260)
    ta = part_a(d, a.holdout)
    ta.write_parquet(common.RESULTS_DIR / f"luk_trades_A_{'holdout' if a.holdout else 'ev'}.parquet")
    sa = summarize(ta)
    print(sa)
    md = ["# Martin Luk-style EMA strategy\n", "## A. Intraday entries (5-min ORH break, LOD stop)\n", common.to_markdown(sa)]
    if not a.holdout:
        tb = part_b(d)
        sb = summarize(tb)
        print(sb)
        md += ["\n## B. Daily entries (prior-day-high break, setup-day-low stop)\n", common.to_markdown(sb)]
    (common.RESULTS_DIR / f"luk_{'holdout' if a.holdout else 'results'}.md").write_text("\n".join(md))


if __name__ == "__main__":
    main()
