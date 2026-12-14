"""Earnings IV crush on minute option bars (results/opt_plan.md, study 1).

python -m mdata.studies.opt_earnings
"""
from __future__ import annotations

import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np
import polars as pl
import requests

from .. import config as C
from . import common
from . import optlib as O

SEC_UA = {"User-Agent": "mdata-research-client admin@example.com"}
ACC = C.REF_DIR / "earnings_acceptance.parquet"
ENTRY_M, X1_M, X2_M = 15 * 60 + 45, 10 * 60, 15 * 60 + 45


def fetch_acceptance(ciks: list[str]) -> pl.DataFrame:
    rows, s = [], requests.Session()
    s.headers.update(SEC_UA)
    for i, cik in enumerate(ciks):
        for attempt in range(4):
            try:
                r = s.get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", timeout=30)
                if r.status_code == 200:
                    f = r.json()["filings"]["recent"]
                    for fm, it, acc, an in zip(f["form"], f["items"], f["acceptanceDateTime"], f["accessionNumber"]):
                        if fm == "8-K" and "2.02" in it:
                            rows.append({"cik": cik, "accession_number": an, "accepted": acc})
                    break
                if r.status_code == 404:
                    break
            except requests.RequestException:
                pass
            time.sleep(1 + attempt)
        time.sleep(0.12)  # SEC fair-access: <= 10 req/s
        if i % 200 == 0:
            print(" sec", i, len(ciks), flush=True)
    return pl.DataFrame(rows)


def events() -> pl.DataFrame:
    e = pl.read_parquet(C.REF_DIR / "earnings.parquet").filter(pl.col("filing_date").is_between(O.START, O.END))
    dly = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date", "ticker", "type", "prev_close_raw_today", "adv20"]) \
        .sort("ticker", "date").with_columns(adv=pl.col("adv20").shift(1).over("ticker"))
    if not ACC.exists():
        ACC.write_bytes(b"")
        fetch_acceptance(e["cik"].unique().to_list()).write_parquet(ACC)
    acc = pl.read_parquet(ACC).with_columns(
        ts=pl.col("accepted").str.to_datetime("%Y-%m-%dT%H:%M:%S%.3fZ", time_zone="UTC").dt.convert_time_zone("America/New_York"))
    e = e.join(acc.select("accession_number", "ts"), on="accession_number", how="inner")
    cal = sorted(dly.filter(pl.col("ticker") == "SPY")["date"].to_list())
    nxt = {d: cal[i + 1] for i, d in enumerate(cal[:-1])}
    prv = {d: cal[i - 1] for i, d in enumerate(cal[1:], 1)}
    out = []
    for tk, ts in e.select("ticker", "ts").iter_rows():
        d, m = ts.date(), ts.hour * 60 + ts.minute
        if d not in prv and d not in nxt:
            # filed on a non-trading day: reaction = next trading day
            nd = min((c for c in cal if c > d), default=None)
            if nd is None:
                continue
            react = nd
        elif m < 9 * 60 + 30:
            react = d if d in prv or d in nxt else None
        elif m >= 16 * 60:
            react = nxt.get(d)
        else:
            continue
        if react is None or react not in prv:
            continue
        out.append({"ticker": tk, "accepted": ts, "react": react, "entry": prv[react]})
    ev = pl.DataFrame(out).unique(["ticker", "react"])
    ev = ev.join(dly.select("ticker", pl.col("date").alias("entry"), "type", "prev_close_raw_today", "adv"), on=["ticker", "entry"])
    return ev.filter(pl.col("type") == "CS", pl.col("prev_close_raw_today") >= 20, pl.col("adv") >= 1e8,
                     pl.col("entry") >= O.START, pl.col("react") <= O.END)


_DAY: dict = {}
NEED: dict = {}
_LOCK = threading.Lock()


def _day(d):
    with _LOCK:
        if d not in _DAY:
            f = C.CLEAN_DIR / "bars_1m" / f"{d}.parquet"
            mins = [m for t in (ENTRY_M, X1_M, X2_M) for m in range(t - 20, t + 1)]
            x = pl.read_parquet(f, columns=["ticker", "minute_of_day", "close"]).filter(
                pl.col("minute_of_day").is_in(mins), pl.col("ticker").is_in(list(NEED.get(d, ())))) if f.exists() else pl.DataFrame()
            _DAY[d] = {(a, b): c for a, b, c in x.iter_rows()} if x.height else {}
        return _DAY[d]


def under_px(tk, d, m):
    dd = _day(d)
    for k in range(21):
        v = dd.get((tk, m - k))
        if v:
            return v
    return None


def one(ev: dict, rf: dict) -> dict | None:
    tk, d0, d1 = ev["ticker"], ev["entry"], ev["react"]
    S0 = under_px(tk, d0, ENTRY_M)
    if not S0:
        return None
    ch = O.chain(tk, d0, d1, d1 + timedelta(10), k_lo=S0 * 0.5, k_hi=S0 * 1.5)
    if not ch:
        return {"ticker": tk, "skip": "no_chain"}
    exp = min(c["expiration_date"] for c in ch)
    ch = [c for c in ch if c["expiration_date"] == exp]
    calls = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "call"}
    puts = {c["strike_price"]: c["ticker"] for c in ch if c["contract_type"] == "put"}
    ks = sorted(set(calls) & set(puts))
    if not ks:
        return {"ticker": tk, "skip": "no_strikes"}
    katm = min(ks, key=lambda k: abs(k - S0))
    mb = {}

    def bars(t):
        if t not in mb:
            mb[t] = O.minute_bars(t, d0, d1)
        return mb[t]

    pc, pp = O.px_at(bars(calls[katm]), d0, ENTRY_M), O.px_at(bars(puts[katm]), d0, ENTRY_M)
    if not pc or not pp:
        return {"ticker": tk, "skip": "no_atm_print"}
    move = pc + pp
    kp_s = max([k for k in puts if k <= S0 - move] or [None], key=lambda k: k if k is not None else -1)
    kc_s = min([k for k in calls if k >= S0 + move] or [None], key=lambda k: k if k is not None else 1e18)
    kp_l = max([k for k in puts if k <= S0 - 2 * move] or [None], key=lambda k: k if k is not None else -1)
    kc_l = min([k for k in calls if k >= S0 + 2 * move] or [None], key=lambda k: k if k is not None else 1e18)
    S_x1, S_x2 = under_px(tk, d1, X1_M), under_px(tk, d1, X2_M)
    T = max((date.fromisoformat(exp) - d0).days, 0.5) / 365
    out = {"ticker": tk, "entry": d0, "react": d1, "exp": exp, "S0": S0, "move_pct": move / S0, "S_x1": S_x1, "S_x2": S_x2,
           "iv_atm": O.iv(S0, katm, T, rf.get(d0, 0.04), pc, "call"), "skip": None}
    kinfo = {v: (k, "call") for k, v in calls.items()} | {v: (k, "put") for k, v in puts.items()}

    def intr(t, sx):
        k, cp = kinfo[t]
        return max(sx - k, 0) if cp == "call" else max(k - sx, 0)

    legs = {"E1": [(-1, calls[katm]), (-1, puts[katm])]}
    if kp_s and kc_s:
        legs["E2"] = [(-1, calls[kc_s]), (-1, puts[kp_s])]
        if kp_l and kc_l and kp_l < kp_s and kc_l > kc_s:
            legs["E3"] = legs["E2"] + [(1, calls[kc_l]), (1, puts[kp_l])]
            out["E3_width"] = max(kc_l - kc_s, kp_s - kp_l)
    for name, lg in legs.items():
        e_px = [O.px_at(bars(t), d0, ENTRY_M) for _, t in lg]
        if not all(e_px):
            continue
        for xn, xm, sx in (("X1", X1_M, S_x1), ("X2", X2_M, S_x2)):
            if not sx:
                continue
            # no print near the exit: value the leg at intrinsic (stock at that minute) instead of dropping the event,
            # which would bias toward quiet outcomes (big moves leave legs deep ITM/OTM and thinly traded)
            x_px = [O.px_at(bars(t), d1, xm, back=15, fwd=15) or max(intr(t, sx), 0.01) for _, t in lg]
            out[f"{name}_{xn}_filled"] = sum(1 for _, t in lg if O.px_at(bars(t), d1, xm, back=15, fwd=15) is None)
            for slip in (0.0, 0.03, 0.06):
                # sell (side -1) at entry for shorts -> cash in; buy back at exit
                cash = sum(-sd * O.fill(p, sd, slip) for (sd, _), p in zip(lg, e_px)) \
                    + sum(sd * O.fill(p, -sd, slip) for (sd, _), p in zip(lg, x_px)) - 2 * 0.0065 * len(lg)
                out[f"{name}_{xn}_s{int(slip * 100)}"] = cash
        out[f"{name}_credit"] = sum(-sd * p for (sd, _), p in zip(lg, e_px))
    return out


def summarize(r: pl.DataFrame) -> pl.DataFrame:
    rows = []
    r = r.with_columns(half=pl.col("entry").map_elements(O.half, return_dtype=pl.String), wk=pl.col("entry").dt.truncate("1w"))
    for st in ("E1", "E2", "E3"):
        for xn in ("X1", "X2"):
            for s in (0, 3, 6):
                c = f"{st}_{xn}_s{s}"
                if c not in r.columns:
                    continue
                if st == "E3":
                    risk = (pl.col("E3_width") - pl.col("E3_credit")).clip(0.01)
                    x = r.filter(pl.col(c).is_not_null()).with_columns(ret=pl.col(c) / risk * 100)
                else:
                    x = r.filter(pl.col(c).is_not_null()).with_columns(ret=pl.col(c) / pl.col("S0") * 100)
                row = {"structure": st, "exit": xn, "slip_%": s, "n": x.height, "mean_%": round(x["ret"].mean(), 3),
                       "median_%": round(x["ret"].median(), 3), "win": round((x["ret"] > 0).mean(), 3),
                       "worst1%_%": round(x["ret"].quantile(0.01), 2),
                       "t": O.tstat(x.group_by("wk").agg(pl.col("ret").mean())["ret"])}
                for h in ("H1", "H2"):
                    xh = x.filter(pl.col("half") == h)
                    row[f"{h}_mean_%"] = round(xh["ret"].mean(), 3) if xh.height else None
                    row[f"{h}_t"] = O.tstat(xh.group_by("wk").agg(pl.col("ret").mean())["ret"])
                rows.append(row)
    return pl.DataFrame(rows)


def main():
    ev = events()
    print("events", ev.height, flush=True)
    for tk, a, b in ev.select("ticker", "entry", "react").iter_rows():
        NEED.setdefault(a, set()).add(tk)
        NEED.setdefault(b, set()).add(tk)
    rf = O.rf_daily()
    with ThreadPoolExecutor(24) as ex:
        res = [x for x in ex.map(lambda e: one(e, rf), ev.iter_rows(named=True)) if x]
    raw = pl.DataFrame(res, infer_schema_length=None)
    print(raw.group_by("skip").len())
    r = raw.filter(pl.col("skip").is_null())
    r.write_parquet(common.RESULTS_DIR / "opt_earnings_trades.parquet")
    s = summarize(r)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(250)
    print(s)
    # implied vs realised move
    rm = r.with_columns(real=(pl.col("S_x2") / pl.col("S0") - 1).abs())
    print("implied move", round(rm["move_pct"].median() * 100, 2), "% | realised move to reaction close",
          round(rm["real"].median() * 100, 2), "% | realised > implied:", round((rm["real"] > rm["move_pct"]).mean(), 3))
    (common.RESULTS_DIR / "opt_earnings.md").write_text("# Earnings IV crush\n\n" + common.to_markdown(s))


if __name__ == "__main__":
    main()
