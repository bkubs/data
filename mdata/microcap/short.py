"""Short side of the microcap study, with an emphasis on CAPPING the loss.

  python -m mdata.microcap.short      ->  results/microcap_short.md

Protocol (written before any result of this script was seen):
  * Candidates = month-end formations (same events as the long study), entry SHORT at the
    next session's open. Screens:
      S0  base universe of filters.py (Nasdaq/NYSE American, $0.20-5, ADV >= $100k,
          30-day vol >= 80%, known mcap, no data break in 12m)
      C   the long study's "microcap spec, biotech" screen (the user's original screen)
      SP  S0 + largest one-day spike in the prior 12m >= 2x. NOTE: earlier full-sample
          regressions showed prior spikes predict poor returns, so this screen is informed
          by data from every period; only HOLDOUT is a semi-clean test of it.
      RS  S0 + reverse split in the prior 12m
  * Short P&L per $1 of notional: (1 - entry cost) - V_exit * (1 + exit cost) - borrow fees,
    where V is the split-adjusted value path (events.py) and fees accrue daily on the
    position's market value: fee/252 * V_close.
  * Loss caps tested:
      - buy-stop at +50/+100/+200% of entry. Gap above the stop -> filled at the open.
        Intraday touch -> filled at stop x 1.05 ("normal") or at the day's HIGH
        ("pessimistic": e.g. a halt that reopens far above the stop). Truth is between.
      - position size (fraction of equity per name) and diversification
      - FINRA Rule 4210 margin on the daily mark: shorts under $5 need equity of
        max($2.50/share, 100% of value); $5+ need max($5/share, 30%). If equity falls
        below the requirement, the largest positions are bought in at the close + 2%.
      - buying puts instead of shorting (defined risk), on the options history that
        Massive's plan covers (Dec-2024 onward).
  * Delisted while short: covered at the last close (no credit for a further fall) plus
    six more months of borrow fees (shorts in delisted names can stay open for months).
    Data break (unrecorded reverse split / relisting): covered at the prior close.
  * Borrow fees are NOT in the data. Scenarios 0/15/30/60/100% a year; the break-even fee
    is reported. Availability of borrow is not modelled (see the report).
  * Periods as in filters.py: TRAIN 2012-01..2019-06, VALIDATE 2019-07..2021-12,
    HOLDOUT 2022-01..2025-10.
  * Primary specification (fixed now): screen SP, 1-year hold, buy-stop +100% normal fill,
    30% fee, 2% of equity per name, at most 25 names.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl

from . import portfolio as P
from .analysis import md, mask, nw_t
from .filters import PERIODS, period_of
from .filters import build as build_base
from .panel import MC
from .sim import Data, cost_per_side
from .split_audit import apply_to_paths

OUT = Path(__file__).resolve().parents[2] / "results" / "microcap_short.md"
FEES = [0.0, 0.15, 0.30, 0.60, 1.00]
DELIST_EXTRA = 126


# ---------------------------------------------------------------- per-position simulation
def short_sim(d: Data, stop: float | None, hold: int = 252, fee: float = 0.30,
              cover: float | None = None, fill: str = "normal", buf: float = 0.05):
    """Returns (V_exit, fee_paid, exit_k, reason). reason: 0 time, 1 cover target,
    2 stop (intraday), 3 stop (gapped through), 4 delisted, 5 break, 6 censored."""
    E = len(d.meta)
    H = min(hold, d.c.shape[1])
    end_k = d.meta["end_k"].to_numpy()
    end_type = d.meta["end_type"].to_numpy()
    alive = np.ones(E, bool)
    vx = np.full(E, np.nan)
    fees = np.zeros(E)
    exit_k = np.full(E, -1)
    reason = np.zeros(E, np.int8)
    lvl = None if stop is None else 1 + stop
    lo = None if cover is None else 1 - cover
    for k in range(H):
        o, h, l, c = d.o[:, k], d.h[:, k], d.l[:, k], d.c[:, k]
        live = alive & ~np.isnan(c)
        if lvl is not None:
            gap = live & (o >= lvl) & (k > 0)
            vx[gap] = o[gap]; reason[gap] = 3
            intr = live & ~gap & (h >= lvl)
            px = np.full(E, lvl * (1 + buf)) if fill == "normal" else np.maximum(h, lvl * (1 + buf))
            vx[intr] = px[intr]
            reason[intr] = 2
            hit = gap | intr
            alive[hit] = False; exit_k[hit] = k; live &= ~hit
        if lo is not None:
            hit = live & ((o <= lo) | (l <= lo * (1 - 0.02)))
            vx[hit] = np.where(o[hit] <= lo, o[hit], lo); reason[hit] = 1
            alive[hit] = False; exit_k[hit] = k; live &= ~hit
        fees[live] += fee / 252 * c[live]
        ends = live & (end_k == k) & (k < H - 1)
        if ends.any():
            vx[ends] = c[ends]
            dl = ends & (end_type == 1)
            fees[dl] += fee / 252 * c[dl] * DELIST_EXTRA
            alive[ends] = False; exit_k[ends] = k
            reason[ends] = np.select([end_type[ends] == 1, end_type[ends] == 2, end_type[ends] == 3], [4, 5, 6], 0)
    left = alive
    if left.any():
        kk = np.minimum(end_k, H - 1).clip(min=0)
        vx[left] = d.c[np.arange(E), kk][left]
        exit_k[left] = kk[left]
        dl = left & (end_type == 1) & (end_k <= H - 1)
        fees[dl] += fee / 252 * vx[dl] * DELIST_EXTRA
        reason[left] = np.where(dl[left], 4, np.where((end_type[left] == 3) & (end_k[left] < H - 1), 6, 0))
    return vx, fees, exit_k, reason


def short_net(d: Data, vx, fees, size_usd=260.0):
    cps = cost_per_side(d, 1.0, size_usd)
    return (1 - cps) - vx * (1 + cps) - fees


def mae(d: Data, hold: int = 252) -> np.ndarray:
    """Worst adverse excursion for an unprotected short: max high / entry within `hold`."""
    return np.nanmax(np.fmax(d.h[:, :hold], d.o[:, :hold]), axis=1)


# ---------------------------------------------------------------- features
def attach_si(m: pl.DataFrame) -> pl.DataFrame:
    si = pl.read_parquet(MC / "short_interest.parquet").sort("avail")
    x = m.with_row_index("_i").select("_i", "ticker", "date").sort("date")
    x = x.join_asof(si.select("ticker", "avail", "short_interest", "days_to_cover"),
                    left_on="date", right_on="avail", by="ticker", strategy="backward",
                    tolerance=timedelta(days=45))
    return m.with_row_index("_i").join(x.select("_i", "short_interest", "days_to_cover"), on="_i").sort("_i") \
        .drop("_i").with_columns((pl.col("short_interest") / pl.col("shares")).alias("si_pct"))


def screens() -> dict[str, pl.Expr]:
    from .analysis import universes
    return {
        "S0 base": pl.lit(True),
        "C your screen (biotech spec)": universes(pl.DataFrame())["C microcap spec, biotech"],
        "SP prior 1-day spike >= 2x": pl.col("max_spike_12m") >= 2.0,
        "RS reverse split in 12m": pl.col("rs_12m") > 0,
    }


# ---------------------------------------------------------------- portfolio (daily, margin-aware)
def split_index(d: Data) -> np.ndarray:
    """Cumulative share multiplier along each path (to recover the raw price for the
    $2.50/share margin rule): price_k = entry_open * V_k / sh_k."""
    pan = pl.read_parquet(MC / "panel.parquet", columns=["key", "date", "share_mult"])
    cal = pl.read_parquet(MC / "calendar.parquet")
    pan = pan.join(cal, on="date").filter(pl.col("key").is_in(d.meta["key"].unique().to_list()))
    pan = pan.sort("key", "g").with_columns(pl.col("share_mult").log().cum_sum().over("key").alias("ls"))
    lut = {k: (g.to_numpy(), s.to_numpy()) for (k,), g, s in
           ((kk, grp["g"], grp["ls"]) for kk, grp in pan.group_by(["key"]))}
    sh = np.ones(d.c.shape, np.float32)
    keys = d.meta["key"].to_list()
    for i, k in enumerate(keys):
        g, ls = lut[k]
        gi = d.gidx[i]
        v = gi >= 0
        pos = np.searchsorted(g, gi[v])
        pos = pos.clip(max=len(g) - 1)
        base = ls[pos[0]] if len(pos) else 0.0
        sh[i, v] = np.exp(ls[pos] - base)
    return sh


def run_short_pf(d: Data, sims, fee: float, capital=13_000.0, max_pos=25, pos_frac=0.02,
                 start="2012-01-01", end="2025-10-31", seed=0, sh=None, use_margin=True):
    vx, fpaid, exit_k, _ = sims
    rng = np.random.default_rng(seed)
    E = len(vx)
    cal = pl.read_parquet(MC / "calendar.parquet")
    gdate = cal.sort("g")["date"].to_list()
    bil = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "BIL").join(cal, on="date")
    btr = np.full(len(gdate), np.nan)
    btr[bil["g"].to_numpy()] = bil["tr"].to_numpy()
    btr = pl.Series(btr).fill_null(strategy="forward").fill_null(strategy="backward").to_numpy()
    entry_g = d.meta["entry_g"].to_numpy()
    exit_g = d.gidx[np.arange(E), exit_k]
    eo = d.meta["entry_open"].to_numpy()
    spread = d.meta["spread_ar"].to_numpy()
    dates = d.meta["date"].to_numpy()
    keys = d.meta["key"].to_numpy()
    fdates = np.unique(dates)
    fdates = fdates[(fdates >= np.datetime64(start)) & (fdates <= np.datetime64(end))]
    fd_g = {int(cal.filter(pl.col("date") == f.astype("datetime64[D]").item())["g"][0]): f for f in fdates}
    g0 = min(fd_g)
    g_end = max(fd_g) + 260
    g_end = min(g_end, len(gdate) - 1)
    cumc = np.nancumsum(d.c, axis=1)
    realized = capital
    pos: dict[int, dict] = {}
    curve, calls, worst_loss = [], 0, 0.0
    ruined = False
    for g in range(g0, g_end + 1):
        if g > g0:
            realized *= btr[g] / btr[g - 1]
        # exits
        for e in [e for e, p in pos.items() if exit_g[e] <= g]:
            p = pos.pop(e)
            pnl = p["n"] * ((1 - p["c"]) - vx[e] * (1 + p["c"]) - fpaid[e])
            realized += pnl
            worst_loss = min(worst_loss, pnl / max(p["eq0"], 1))
        # mark
        unreal, req = 0.0, 0.0
        marks = {}
        for e, p in pos.items():
            if g < entry_g[e]:
                continue
            gi = d.gidx[e]
            k = int(np.searchsorted(gi[: exit_k[e] + 1], g, side="right") - 1)
            if k < 0:
                continue
            v = float(d.c[e, k])
            fee_to_date = fee / 252 * float(cumc[e, k])
            u = p["n"] * ((1 - p["c"]) - v * (1 + p["c"]) - fee_to_date)
            unreal += u
            mv = p["n"] * v
            px = eo[e] * v / (sh[e, k] if sh is not None else 1.0)
            r = mv * (max(1.0, 2.5 / px) if px < 5 else max(0.3, 5 / px))
            req += r
            marks[e] = (u, v, fee_to_date, r)
        equity = realized + unreal
        if equity <= 0:
            ruined = True
            curve.append((gdate[g], 0.0)); break
        if use_margin and req > equity:
            calls += 1
            for e in sorted(marks, key=lambda x: -marks[x][3]):
                if req <= equity:
                    break
                u, v, ftd, r = marks[e]
                p = pos.pop(e)
                pnl = p["n"] * ((1 - p["c"]) - v * 1.02 * (1 + p["c"]) - ftd)
                realized += pnl
                equity += pnl - u
                req -= r
                worst_loss = min(worst_loss, pnl / max(p["eq0"], 1))
        curve.append((gdate[g], equity))
        # new entries at month-end formation (enter next open)
        if g in fd_g:
            fd = fd_g[g]
            slots = max_pos - len(pos)
            if slots > 0:
                held = {keys[e] for e in pos}
                cand = np.nonzero(dates == fd)[0]
                cand = [e for e in rng.permutation(cand) if keys[e] not in held][:slots]
                for e in cand:
                    n = pos_frac * equity
                    r_new = n * (max(1.0, 2.5 / eo[e]) if eo[e] < 5 else max(0.3, 5 / eo[e]))
                    if use_margin and req + r_new > 0.9 * equity:
                        continue
                    req += r_new
                    pos[e] = {"n": n, "c": float(P._cost(spread[e], eo[e], n)), "eq0": equity}
    eq = pl.DataFrame({"date": [c[0] for c in curve], "equity": [c[1] for c in curve]})
    v = eq["equity"].to_numpy()
    dd = float((v / np.maximum.accumulate(v) - 1).min()) if len(v) else -1
    me = eq.group_by_dynamic("date", every="1mo").agg(pl.col("equity").last()).with_columns(
        pl.lit(0).alias("n_open"), pl.lit(0.0).alias("invested_frac"))
    s = P.stats(me) if not ruined else {"CAGR %": -100.0}
    s = {k: s.get(k) for k in ("CAGR %", "final x", "Sharpe")}
    s.update({"daily MaxDD %": round(100 * dd, 1), "margin-call days": calls,
              "worst single loss % equity": round(100 * worst_loss, 1), "ruined": ruined})
    return s


# ---------------------------------------------------------------- puts (defined risk)
def puts_study(m: pl.DataFrame, d: Data, sel: np.ndarray) -> pl.DataFrame:
    """Buy a ~3-6 month put near the money at entry instead of shorting, Dec-2024 onward.
    Premium = the HIGH of the first day the contract trades within 5 sessions of entry
    (conservative), commission $0.65/contract. Payoff = intrinsic at expiry in
    original-share terms: max(K - entry_open * V_T, 0)."""
    from ..rest import MassiveREST
    api = MassiveREST()
    cal = pl.read_parquet(MC / "calendar.parquet").sort("g")
    gdate = cal["date"].to_list()
    gmax_ = len(gdate) - 1
    idx = np.nonzero(sel & (m["date"].to_numpy() >= np.datetime64("2024-11-29"))
                     & (m["date"].to_numpy() <= np.datetime64("2026-05-29")))[0]
    eo = m["entry_open"].to_numpy()
    eg = m["entry_g"].to_numpy()

    def one(i):
        t, ed = m["ticker"][int(i)], gdate[eg[i]]
        try:
            cs = list(api.paginate("/v3/reference/options/contracts", {
                "underlying_ticker": t, "contract_type": "put", "as_of": str(ed),
                "expiration_date.gte": str(ed + timedelta(days=75)),
                "expiration_date.lte": str(ed + timedelta(days=200)), "limit": 1000}))
        except Exception:
            return None
        cs = [c for c in cs if c.get("shares_per_contract") == 100 and c["strike_price"] <= eo[i] * 1.05]
        if not cs:
            return {"i": int(i), "status": "no listed put"}
        best = max(cs, key=lambda c: (c["strike_price"], -abs((pl.Series([c["expiration_date"]]).str.to_date()[0] - ed).days - 120)))
        K = best["strike_price"]
        exp = pl.Series([best["expiration_date"]]).str.to_date()[0]
        try:
            bars = api.get(f"/v2/aggs/ticker/{best['ticker']}/range/1/day/{ed}/{ed + timedelta(days=8)}",
                           {"adjusted": "false"}).get("results") or []
        except Exception:
            bars = []
        if not bars:
            return {"i": int(i), "status": "no trade in 5 sessions"}
        prem = bars[0]["h"]
        # expiry value: underlying close at expiry (or last close if path ended)
        gexp = int(cal.filter(pl.col("date") <= exp)["g"].max())
        if gexp > gmax_ or exp > gdate[-1]:
            return {"i": int(i), "status": "not expired"}
        gi = d.gidx[i]
        kk = np.nonzero((gi >= 0) & (gi <= gexp))[0]
        vT = float(d.c[i, kk[-1]]) if len(kk) else 1.0
        payoff = max(K - eo[i] * vT, 0.0)
        cost = prem + 0.0065
        return {"i": int(i), "status": "traded", "ticker": t, "date": m["date"][int(i)], "K/S": round(K / eo[i], 2),
                "days": (exp - ed).days, "premium % of stock": round(100 * prem / eo[i], 1),
                "contracts traded day1": bars[0]["v"], "ret": payoff / cost - 1}

    with ThreadPoolExecutor(8) as ex:
        rows = [r for r in ex.map(one, idx) if r is not None]
    return pl.DataFrame(rows, infer_schema_length=None)


# ---------------------------------------------------------------- report
VERDICT = """## Verdict (2026-12 run, after the reverse-split audit)

**Shorting these names also loses money over the full period after realistic costs.** Losses
can be capped, but every cap tested costs about as much as the short earns.

* **Why both sides lose.** The typical name falls (the median short wins), but the average
  short loses because a minority explode: about 15-19% traded at 3x entry or more within a
  year, and about 2-3% at 10x or more (real cases: QMMM 394x, MARA 128x, OCGN 85x). Long
  holders are hurt by compounding losses; short sellers by those tails plus borrow fees.
* **Buy-stops cap most losses but not all.** A +100% stop fires on 27-53% of positions, so
  shorts get stopped out of the very spikes that later fade. 4-12% gap straight past the stop
  (worst fill about 7x entry). The mean net is negative in every screen and period at a 30%
  fee. The break-even borrow fee is 0-20% a year, at or below what these names usually cost.
* **Small positions are what actually prevent ruin.** At 2% of equity per name with a stop,
  the worst single loss was about 10-30% of equity. With no stop, single losses reached
  20-51% of equity at 2% per name and over 100% at 10% per name; 3 of the 120 no-stop runs
  were wiped out.
* **$13k portfolio, primary setup** (spike screen, stop +100%, 2% per name, 30% fee): -11.6%
  a year over 2012-2025 with an 87% drawdown, and +2.1% a year in 2022-25. The best variant
  (15% fee, 2022-25) made +5.2% a year: about T-bills (3.9%), below XBI (6.6%) and SPY (11.4%).
* **Neither crowding nor a hedge rescues it.** Avoiding crowded shorts (by short interest)
  changes nothing. An XBI hedge helps only in 2022-25.
* **Puts give a true maximum loss, but rarely exist and are priced for the fall.** 87% of
  candidate names had no listed put. Where puts traded, the premium was about 23% of the stock
  price for about four months, and buyers lost 40% on average (55% expired worthless).
"""



def per_position_table(m, d, per, rules, fee_list=(0.30,)) -> pl.DataFrame:
    rows = []
    for rn, kw in rules.items():
        for fee in fee_list:
            vx, fp, ek, rs = short_sim(d, fee=fee, **kw)
            net = short_net(d, vx, fp)
            for p in PERIODS:
                s = per == p
                if s.sum() < 50:
                    continue
                coh = pl.DataFrame({"date": m["date"].to_numpy()[s], "net": net[s]}).group_by("date") \
                    .agg(pl.col("net").mean()).sort("date")["net"].to_numpy()
                x = net[s]
                rows.append({"rule": rn, "fee %": int(fee * 100), "period": p, "positions": int(s.sum()),
                             "mean %": round(100 * x.mean(), 1), "median %": round(100 * np.median(x), 1),
                             "win %": round(100 * (x > 0).mean(), 0), "t (NW)": round(nw_t(coh, 12), 2),
                             "1st pct %": round(100 * np.percentile(x, 1), 0), "worst %": round(100 * x.min(), 0),
                             "loss >100% of notional, %": round(100 * (x < -1).mean(), 2),
                             "stopped %": round(100 * np.isin(rs[s], [2, 3]).mean(), 0),
                             "gapped past stop %": round(100 * (rs[s] == 3).mean(), 1)})
    return pl.DataFrame(rows)


def main() -> None:
    d = build_base()
    d, n_fixed = apply_to_paths(d)
    d.meta = attach_si(d.meta)
    m = d.meta
    per = period_of(m)
    out = ["# Shorting the microcap lottery tickets, and capping the loss\n",
           "Generated by `python -m mdata.microcap.short`. Protocol in the module docstring. "
           "All returns are per $1 of short notional (a -100% loss = you lost the whole position size again).\n",
           VERDICT, f"Unrecorded reverse splits (split_audit.py) truncated {n_fixed} paths before simulation.\n"]

    sc = screens()
    sel = {n: mask(d, e) for n, e in sc.items()}

    # 1. what an unprotected short faces
    mx = mae(d)
    rows = []
    for n, s in sel.items():
        x = mx[s]
        x = x[~np.isnan(x)]
        rows.append({"screen": n, "positions": len(x), "names/mo": round(len(x) / len(np.unique(m['date'].to_numpy()[s])), 0),
                     **{f"price ever >= {k}x entry within 1y, %": round(100 * (x >= k).mean(), 2) for k in (1.5, 2, 3, 5, 10)},
                     "max seen": f"{x.max():.0f}x"})
    out.append("## 1. The squeeze risk of an unprotected short (all periods)\n\n"
               "Share of positions whose price at some point in the year after entry traded at least k times "
               "the entry price. Without a stop, a 3x move costs 200% of the position.\n\n" + md(pl.DataFrame(rows)))

    # 2. per-position returns by stop rule, screen SP and C
    rules = {"no stop, hold 1y": dict(stop=None),
             "stop +50%": dict(stop=0.5), "stop +100%": dict(stop=1.0), "stop +200%": dict(stop=2.0),
             "stop +100%, pessimistic fill": dict(stop=1.0, fill="pessimistic"),
             "stop +100%, cover at -80%": dict(stop=1.0, cover=0.8),
             "stop +100%, hold 6m": dict(stop=1.0, hold=126)}
    for n in sc:
        s = sel[n]
        ds, ms = d.subset(s), m.filter(pl.Series(s))
        t = per_position_table(ms, ds, per[s], rules)
        out.append(f"\n## 2{'abcd'[list(sc).index(n)]}. Per-position net returns, screen {n}, borrow fee 30%/yr\n\n" + md(t))

    # 3. fee sensitivity + break-even fee (primary rule, all screens)
    rows = []
    for n, s in sel.items():
        ds, ms = d.subset(s), m.filter(pl.Series(s))
        ps = per[s]
        vx0, fp0, ek, _ = short_sim(ds, stop=1.0, fee=1.0)  # fee paid per 100%/yr
        for p in PERIODS:
            q = ps == p
            r = {"screen": n, "period": p}
            for f in FEES:
                r[f"fee {int(f*100)}%"] = round(100 * float(short_net(ds, vx0, fp0 * f)[q].mean()), 1)
            gross = short_net(ds, vx0, fp0 * 0)[q].mean()
            r["break-even fee %/yr"] = round(100 * gross / fp0[q].mean(), 0) if gross > 0 else 0
            rows.append(r)
    out.append("\n## 3. Borrow fee sensitivity (stop +100%, 1-year hold): mean net % per position\n\n"
               "Hard-to-borrow microcaps commonly cost 20-100%+ a year, and the fee rises when a squeeze starts.\n\n"
               + md(pl.DataFrame(rows)))

    # 4. hedge with XBI: shorting small biotechs is partly a short on the sector
    cal = pl.read_parquet(MC / "calendar.parquet")
    x = pl.read_parquet(MC / "bench.parquet").filter(pl.col("ticker") == "XBI").join(cal, on="date")
    xtr = np.full(int(cal["g"].max()) + 1, np.nan)
    xtr[x["g"].to_numpy()] = x["tr"].to_numpy()
    xtr = pl.Series(xtr).fill_null(strategy="forward").to_numpy()
    rows = []
    for n in ("C your screen (biotech spec)", "SP prior 1-day spike >= 2x"):
        s = sel[n]
        ds = d.subset(s)
        vx, fp, ek, _ = short_sim(ds, stop=1.0, fee=0.30)
        net = short_net(ds, vx, fp)
        xr = xtr[ds.gidx[np.arange(len(ek)), ek]] / xtr[ds.meta["entry_g"].to_numpy()] - 1
        for p in PERIODS:
            q = per[s] == p
            rows.append({"screen": n, "period": p, "short net %": round(100 * net[q].mean(), 1),
                         "XBI same window %": round(100 * xr[q].mean(), 1),
                         "short + long XBI (hedged) %": round(100 * (net[q] + xr[q]).mean(), 1)})
    out.append("\n## 4. Sector hedge: short the names, buy the same dollars of XBI (stop +100%, fee 30%)\n\n" + md(pl.DataFrame(rows)))

    # 5. squeeze filter from short interest (2018+)
    rows = []
    for n in ("S0 base", "SP prior 1-day spike >= 2x"):
        s0 = sel[n] & (m["date"].to_numpy() >= np.datetime64("2018-02-01"))
        si = m["si_pct"].to_numpy()
        dtc = m["days_to_cover"].to_numpy()
        crowd = {"all with SI data": ~np.isnan(si),
                 "crowded: SI >= 20% of shares or days-to-cover >= 5": (si >= 0.2) | (dtc >= 5),
                 "uncrowded: SI < 10% and days-to-cover < 3": (si < 0.1) & (dtc < 3)}
        for cn, cm in crowd.items():
            s = s0 & np.nan_to_num(cm, nan=0).astype(bool)
            ds = d.subset(s)
            vx, fp, ek, rs = short_sim(ds, stop=1.0, fee=0.30)
            net = short_net(ds, vx, fp)
            mxx = mae(ds)
            for p in ("validate", "holdout"):
                q = per[s] == p
                if q.sum() < 30:
                    continue
                rows.append({"screen": n, "group": cn, "period": p, "positions": int(q.sum()),
                             "mean net %": round(100 * net[q].mean(), 1),
                             "stopped %": round(100 * np.isin(rs[q], [2, 3]).mean(), 0),
                             "ever >= 3x, %": round(100 * (mxx[q] >= 3).mean(), 1)})
    out.append("\n## 5. Avoiding crowded shorts (FINRA short interest, lagged 12 days to publication)\n\n"
               "Short interest exists from Dec-2017, so only VALIDATE and HOLDOUT are shown. Stop +100%, fee 30%.\n\n"
               + md(pl.DataFrame(rows)))

    # 6. portfolios
    rows = []
    for n in ("SP prior 1-day spike >= 2x", "C your screen (biotech spec)", "S0 base"):
        s = sel[n]
        ds = d.subset(s)
        sh = split_index(ds)
        for label, kw, fee, pf, mp, marg in [
            ("PRIMARY stop +100%, 2%/name, 25 names", dict(stop=1.0), 0.30, 0.02, 25, True),
            ("no stop, 2%/name", dict(stop=None), 0.30, 0.02, 25, True),
            ("no stop, 10%/name (concentrated)", dict(stop=None), 0.30, 0.10, 8, True),
            ("stop +100%, pessimistic fill", dict(stop=1.0, fill="pessimistic"), 0.30, 0.02, 25, True),
            ("stop +100%, fee 60%", dict(stop=1.0), 0.60, 0.02, 25, True),
            ("stop +100%, fee 15%", dict(stop=1.0), 0.15, 0.02, 25, True),
            ("stop +50%, 4%/name", dict(stop=0.5), 0.30, 0.04, 25, True)]:
            sims = short_sim(ds, fee=fee, **kw)
            for wnd, (a, b) in {"2012-2025": ("2012-01-01", "2025-10-31"), "holdout 2022-25": ("2022-01-01", "2025-10-31")}.items():
                res = [run_short_pf(ds, sims, fee, pos_frac=pf, max_pos=mp, seed=sd, start=a, end=b, sh=sh) for sd in range(10)]
                r = pl.DataFrame(res)
                rows.append({"screen": n, "setup": label, "window": wnd,
                             "CAGR % (median)": r["CAGR %"].median(), "CAGR % (worst seed)": r["CAGR %"].min(),
                             "daily MaxDD % (median)": r["daily MaxDD %"].median(),
                             "daily MaxDD % (worst)": r["daily MaxDD %"].min(),
                             "worst single loss % equity": r["worst single loss % equity"].min(),
                             "margin-call days (median)": r["margin-call days"].median(),
                             "ruined seeds": int(r["ruined"].sum())})
            print(n, label, flush=True)
    out.append("\n## 6. $13k short portfolios (daily marks, FINRA margin, forced buy-ins; 10 random seeds)\n\n"
               "Idle equity earns BIL. Entries each month-end, random among the screen's names, "
               "skipped if the margin requirement would exceed 90% of equity. Window = formation dates; "
               "positions run up to a year after the last one.\n\n" + md(pl.DataFrame(rows)))
    bench = pl.read_parquet(MC / "bench.parquet")
    def cagr(t, a, b):
        x = bench.filter((pl.col("ticker") == t) & pl.col("date").is_between(pl.date(*a), pl.date(*b))).sort("date")["tr"]
        if not len(x):
            return None
        dd = bench.filter((pl.col("ticker") == t) & pl.col("date").is_between(pl.date(*a), pl.date(*b))).sort("date")["date"]
        return round(100 * ((x[-1] / x[0]) ** (365.25 / (dd[-1] - dd[0]).days) - 1), 1)
    out.append("\nBenchmarks (CAGR, same windows incl. the trailing year): "
               + ", ".join(f"{t} {cagr(t,(2012,1,1),(2026,10,31))}% / {cagr(t,(2022,1,1),(2026,10,31))}%"
                           for t in ("SPY", "XBI", "BIL")) + "\n")

    # 7. puts
    pt = puts_study(m, d, sel["SP prior 1-day spike >= 2x"] | sel["C your screen (biotech spec)"])
    st = pt.group_by("status").len().sort("len", descending=True)
    out.append("\n## 7. Defined risk: buying puts instead of shorting (screens SP or C, formations Dec-2024 to May-2026)\n\n"
               "Near-the-money put, 75-200 days, bought at the HIGH of its first trading day; held to expiry. "
               "The most you can lose is the premium.\n\nContract availability:\n\n" + md(st))
    tr = pt.filter(pl.col("status") == "traded")
    if tr.height:
        r = tr["ret"].to_numpy()
        out.append("\n\n" + md(pl.DataFrame([{
            "puts bought": tr.height, "mean return on premium %": round(100 * r.mean(), 1),
            "median %": round(100 * np.median(r), 1), "expired worthless %": round(100 * (r <= -0.99).mean(), 0),
            "made money %": round(100 * (r > 0).mean(), 0),
            "median premium % of stock": tr["premium % of stock"].median(),
            "median contracts traded that day": tr["contracts traded day1"].median()}])))
        tr.write_csv(OUT.parent / "microcap" / "puts_trades.csv")
    OUT.write_text("\n".join(out) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
