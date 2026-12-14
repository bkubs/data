"""Low-float premarket runners (results/runners_plan.md).

python -m mdata.studies.runners                  explore + validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.runners --holdout
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, time, timedelta

import orjson
import polars as pl

from .. import config as C
from . import common
from . import optlib as O

PERIODS = {"explore": (date(2024, 12, 2), date(2026, 2, 27)), "validate": (date(2026, 3, 2), date(2026, 8, 31)),
           "holdout": (date(2026, 9, 1), date(2026, 12, 11))}
EVENTS = common.RESULTS_DIR.parent / "data" / "clean" / "runner_events.parquet"
TIMES = {"open": 570, "t0945": 585, "t1030": 630, "t1555": 955}


def detect_day(d: date) -> pl.DataFrame | None:
    f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
    if not f.exists():
        return None
    meta = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "prev_close_raw_today", "avg_vol20",
                                                                    "near_earnings"]).filter(
        pl.col("date") == d, pl.col("type") == "CS", pl.col("prev_close_raw_today").is_between(1, 20), pl.col("avg_vol20") > 0)
    if meta.height == 0:
        return None
    b = pl.read_parquet(f, columns=["ticker", "minute_of_day", "session", "open", "high", "low", "close", "volume"]) \
        .join(meta.select("ticker", "prev_close_raw_today", "avg_vol20"), on="ticker").sort("ticker", "minute_of_day")
    pre = b.filter(pl.col("session") == "pre", pl.col("minute_of_day").is_between(240, 565)).with_columns(
        cumv=pl.col("volume").cum_sum().over("ticker"))
    hit = pre.filter(pl.col("close") >= 1.2 * pl.col("prev_close_raw_today"), pl.col("cumv") >= 5e5,
                     pl.col("cumv") >= pl.col("avg_vol20")).group_by("ticker").agg(pl.all().sort_by("minute_of_day").first())
    if hit.height == 0:
        return None
    hit = hit.select("ticker", pl.col("minute_of_day").alias("trig_m"), pl.col("close").alias("trig_px"), "prev_close_raw_today",
                     "avg_vol20", pl.col("cumv").alias("trig_cumv"))
    rth = b.filter(pl.col("session") == "rth").join(hit.select("ticker"), on="ticker")
    stats = rth.group_by("ticker").agg(
        pl.col("open").sort_by("minute_of_day").first().alias("rth_open"), pl.col("close").sort_by("minute_of_day").last().alias("rth_close"),
        pl.col("high").max().alias("hod"), pl.col("minute_of_day").sort_by("high", descending=True).first().alias("hod_m"),
        pl.col("low").min().alias("lod"), pl.col("volume").sum().alias("rth_vol"),
        pl.col("minute_of_day").min().alias("first_rth_m"))
    prestats = pre.join(hit.select("ticker"), on="ticker").group_by("ticker").agg(pl.col("high").max().alias("pm_high"),
                                                                                  pl.col("volume").sum().alias("pm_vol"))
    mins = b.join(hit.select("ticker"), on="ticker").group_by("ticker").agg(pl.col("minute_of_day").alias("mins"))
    return hit.join(stats, on="ticker", how="left").join(prestats, on="ticker", how="left").join(mins, on="ticker", how="left") \
        .join(meta.select("ticker", "near_earnings"), on="ticker").with_columns(date=pl.lit(d))


def detect_all() -> pl.DataFrame:
    days = [date.fromisoformat(p.stem) for p in sorted((C.CLEAN_DIR / "bars_1m").glob("*.parquet"))]
    days = [d for d in days if PERIODS["explore"][0] <= d <= PERIODS["holdout"][1]]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        parts = [p for p in ex.map(detect_day, days, chunksize=4) if p is not None]
    ev = pl.concat(parts, how="diagonal_relaxed")
    ev.write_parquet(EVENTS)
    return ev


def get_once(url: str, params: dict):
    """Single page (no next_url pagination), cached on disk."""
    key = hashlib.sha1((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    f = O.CACHE / f"q_{key}.json"
    if f.exists():
        return orjson.loads(f.read_bytes())
    res = O.api.get(url, params).get("results") or []
    f.write_bytes(orjson.dumps(res))
    return res


def float_of(tk, d):
    try:
        res = get_once(f"/v3/reference/tickers/{tk}", {"date": str(d)})
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(res, dict):
        return None
    return res.get("weighted_shares_outstanding") or res.get("share_class_shares_outstanding")


def nbbo(tk: str, d: date, minute: int, sec: int = 0):
    ts = datetime.combine(d, time(minute // 60, minute % 60, sec), O.NY)
    ns = int(ts.timestamp() * 1e9)
    try:
        r = get_once(f"/v3/quotes/{tk}", {"timestamp.lte": ns, "order": "desc", "sort": "timestamp", "limit": 1})
    except Exception:  # noqa: BLE001
        return None
    if not r:
        return None
    q = r[0]
    b, a = q.get("bid_price"), q.get("ask_price")
    if not b or not a or a < b or (ns - q["sip_timestamp"]) > 15 * 60 * 1e9:
        return None
    return b, a


def priced(ev: dict) -> dict:
    tk, d, mins = ev["ticker"], ev["date"], set(ev["mins"] or [])

    def fill_at(m, sec=0):
        # halts: first minute >= m with a trade, within 30 minutes
        for k in range(0, 31):
            if (m + k) in mins:
                return nbbo(tk, d, m + k, sec if k == 0 else 5)
        return None

    out = {"ticker": tk, "date": d, "float": float_of(tk, d)}
    q = {"trig": nbbo(tk, d, ev["trig_m"] + 1, 5), "open": fill_at(TIMES["open"], 10)}
    for k in ("t0945", "t1030", "t1555"):
        q[k] = fill_at(TIMES[k])
    for k, v in q.items():
        out[f"{k}_bid"], out[f"{k}_ask"] = (v if v else (None, None))
    return out


def trades(e: pl.DataFrame) -> pl.DataFrame:
    def mid(k):
        return (pl.col(f"{k}_bid") + pl.col(f"{k}_ask")) / 2
    defs = {"L_TRIG": ("long", "trig", "open"), "L_OPEN_45": ("long", "open", "t0945"), "L_OPEN_1030": ("long", "open", "t1030"),
            "L_OPEN_CLOSE": ("long", "open", "t1555"), "S_OPEN_1030": ("short", "open", "t1030"), "S_OPEN_CLOSE": ("short", "open", "t1555")}
    rows = []
    for name, (side, a, b) in defs.items():
        if side == "long":
            net = pl.col(f"{b}_bid") / pl.col(f"{a}_ask") - 1
        else:
            net = (pl.col(f"{a}_bid") - pl.col(f"{b}_ask")) / pl.col(f"{a}_bid")
        gross = (mid(b) / mid(a) - 1) * (1 if side == "long" else -1)
        rows.append(e.select("ticker", "date", "period", "fbucket", "near_earnings", pl.lit(name).alias("trade"),
                             net.alias("net"), gross.alias("mid"), ((pl.col(f"{a}_ask") - pl.col(f"{a}_bid")) / mid(a)).alias("entry_spread")))
    return pl.concat(rows).filter(pl.col("net").is_not_null(), pl.col("net").is_finite())


def summarize(t: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for k, g in t.group_by("period", "fbucket", "trade", maintain_order=True):
        dm = g.group_by("date").agg(pl.col("net").mean())
        rows.append(dict(zip(("period", "float", "trade"), k)) | {
            "n": g.height, "days": dm.height, "net_mean_%": round(g["net"].mean() * 100, 2), "net_median_%": round(g["net"].median() * 100, 2),
            "mid_mean_%": round(g["mid"].mean() * 100, 2), "win": round((g["net"] > 0).mean(), 3),
            "worst1%_%": round(g["net"].quantile(0.01) * 100, 1), "best1%_%": round(g["net"].quantile(0.99) * 100, 1),
            "t_daily": O.tstat(dm["net"]), "med_entry_spread_%": round(g["entry_spread"].median() * 100, 2)})
    return pl.DataFrame(rows).sort("period", "float", "trade")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    ev = pl.read_parquet(EVENTS) if EVENTS.exists() else detect_all()
    ev = ev.with_columns(period=pl.when(pl.col("date") <= PERIODS["explore"][1]).then(pl.lit("explore"))
                         .when(pl.col("date") <= PERIODS["validate"][1]).then(pl.lit("validate")).otherwise(pl.lit("holdout")))
    if not a.holdout:
        ev = ev.filter(pl.col("period") != "holdout")
    else:
        common.confirm_holdout()
        ev = ev.filter(pl.col("period") == "holdout")
    print("events", ev.height, ev.group_by("period").len().rows(), flush=True)
    with ThreadPoolExecutor(32) as ex:
        px = list(ex.map(priced, ev.iter_rows(named=True)))
    p = pl.DataFrame(px, infer_schema_length=None)
    e = ev.drop("mins").join(p, on=["ticker", "date"]).with_columns(
        fbucket=pl.when(pl.col("float").is_null()).then(pl.lit("unknown")).when(pl.col("float") <= 5e6).then(pl.lit("<=5M"))
        .when(pl.col("float") <= 2e7).then(pl.lit("5-20M")).otherwise(pl.lit(">20M")))
    tag = "holdout" if a.holdout else "ev"
    e.write_parquet(common.RESULTS_DIR / f"runners_events_{tag}.parquet")
    t = trades(e)
    t20 = t.filter(pl.col("fbucket").is_in(["<=5M", "5-20M"])).with_columns(fbucket=pl.lit("<=20M (primary)"))
    s = summarize(pl.concat([t, t20]))
    # descriptive (bars only)
    d = e.filter(pl.col("rth_open").is_not_null()).with_columns(
        oc=pl.col("rth_close") / pl.col("rth_open") - 1, gap=pl.col("rth_open") / pl.col("prev_close_raw_today") - 1,
        hod_before_10=pl.col("hod_m") < 600, pm_high_held=pl.col("hod") < pl.col("pm_high"))
    desc = d.group_by("period", "fbucket").agg(
        pl.len().alias("events"), (pl.col("gap").median() * 100).round(1).alias("median_gap_%"),
        (pl.col("oc").median() * 100).round(1).alias("median_open_to_close_%"), (pl.col("oc") < 0).mean().round(3).alias("closed_below_open"),
        pl.col("hod_before_10").mean().round(3).alias("high_of_day_before_10am"),
        pl.col("pm_high_held").mean().round(3).alias("never_beat_premarket_high")).sort("period", "fbucket")
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(desc)
    print(s.filter(pl.col("float") == "<=20M (primary)"))
    print(s.filter(pl.col("float") != "<=20M (primary)"))
    (common.RESULTS_DIR / f"runners_{'holdout' if a.holdout else 'explore_validate'}.md").write_text(
        "# Low-float premarket runners\n\n## What happens\n\n" + common.to_markdown(desc) + "\n\n## Trades (net of NBBO spread)\n\n" + common.to_markdown(s))


if __name__ == "__main__":
    main()
