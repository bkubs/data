"""Short-side pre-market spike study, restricted by size of the move and by catalyst.
Appends to results/microcap_gapgo.md.   python -m mdata.microcap.gapgo_catalyst

Same entries, stops, targets and cost scenarios as gapgo_short.py (75 rules); only the set of spike
days changes. Size = spike price / previous close (the spike bar's close, known at the time):
>= 1.5x (up 50%), >= 2x (up 100%), >= 3x (up 200%).
Catalyst = any of these between the previous weekday's 16:00 and the spike minute (so only
information available before the entry counts):
  * a Massive news item for the ticker
  * an SEC 8-K, 424B*, S-1 or S-3 accepted (EDGAR times are UTC; converted to New York time)
"No catalyst" = neither. EDGAR acceptance times can lag the news itself and Massive news
coverage is thin before 2021, so "no catalyst" is only a proxy and is contaminated in early years.
"""
from __future__ import annotations

import itertools
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import polars as pl

from ..rest import MassiveREST
from .analysis import md
from .gapgo import GG, NY, OUT
from .gapgo_short import SCEN, account, cover, find_entry, net_r
from .gapgo_spike import add_shares, spike_days

UTC = ZoneInfo("UTC")


def prev_weekday(d):
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def fetch_news(s: pl.DataFrame) -> pl.DataFrame:
    f = GG / "news_spike.parquet"
    if f.exists():
        return pl.read_parquet(f)
    api = MassiveREST()

    def one(row):
        cid, t, d = row
        lo = datetime.combine(prev_weekday(d), datetime.min.time(), tzinfo=NY).replace(hour=16)
        hi = datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY)
        try:
            items = api.get("/v2/reference/news", {"ticker": t, "published_utc.gte": lo.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                   "published_utc.lte": hi.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                   "limit": 100}).get("results") or []
        except Exception:
            return [(cid, None, False)]
        return [(cid, x["published_utc"], True) for x in items] or [(cid, None, True)]
    with ThreadPoolExecutor(16) as ex:
        res = [r for rr in ex.map(one, zip(s["cid"].to_list(), s["ticker"].to_list(), s["date"].to_list())) for r in rr]
    df = pl.DataFrame(res, schema={"cid": pl.UInt32, "ts": pl.Utf8, "ok": pl.Boolean}, orient="row")
    df.write_parquet(f)
    return df


def catalyst_flags(s: pl.DataFrame, news: pl.DataFrame) -> pl.DataFrame:
    s = s.with_columns(
        pl.struct("date", "spike_mm").map_elements(
            lambda r: datetime(r["date"].year, r["date"].month, r["date"].day, r["spike_mm"] // 60, r["spike_mm"] % 60, tzinfo=NY)
            .astimezone(UTC).replace(tzinfo=None), return_dtype=pl.Datetime).alias("t_spike"),
        pl.col("date").map_elements(
            lambda d: datetime.combine(prev_weekday(d), datetime.min.time(), tzinfo=NY).replace(hour=16).astimezone(UTC).replace(tzinfo=None),
            return_dtype=pl.Datetime).alias("t_lo"))
    n = news.drop_nulls("ts").with_columns(pl.col("ts").str.to_datetime(strict=False, time_zone="UTC").dt.replace_time_zone(None).alias("tn"))
    nn = s.join(n.select("cid", "tn"), on="cid").filter((pl.col("tn") > pl.col("t_lo")) & (pl.col("tn") <= pl.col("t_spike"))) \
        .group_by("cid").agg(pl.len().alias("n_news"))
    f = pl.read_parquet(GG.parent / "edgar_filings.parquet").filter(
        pl.col("form").is_in(["8-K", "S-1", "S-3"]) | pl.col("form").str.starts_with("424B")).drop_nulls("accepted")
    s = s.with_columns(pl.col("key").str.split("#").list.first().alias("cik"))
    ff = s.join(f.select("cik", pl.col("accepted").alias("ta")), on="cik").filter(
        (pl.col("ta") > pl.col("t_lo")) & (pl.col("ta") <= pl.col("t_spike"))).group_by("cid").agg(pl.len().alias("n_fil"))
    ok = news.group_by("cid").agg(pl.col("ok").all().alias("news_ok"))
    return s.join(nn, on="cid", how="left").join(ff, on="cid", how="left").join(ok, on="cid", how="left") \
        .with_columns(pl.col("n_news").fill_null(0), pl.col("n_fil").fill_null(0)) \
        .with_columns(((pl.col("n_news") > 0) | (pl.col("n_fil") > 0)).alias("catalyst"))


def main() -> None:
    s, bars = spike_days()
    s = add_shares(s).with_columns(pl.col("date").dt.year().alias("y"), (pl.col("spike_px") / pl.col("prev_close")).alias("gapx"))
    c = pl.read_parquet(GG / "candidates.parquet").select("cid", "key").vstack(pl.read_parquet(GG / "candidates_x.parquet").select("cid", "key"))
    s = s.join(c.unique("cid"), on="cid", how="left")
    news = fetch_news(s)
    s = catalyst_flags(s, news)
    s.drop("t_spike", "t_lo").write_parquet(GG / "spikes_catalyst.parquet")

    sets = {}
    for fl, fexp in (("any float", pl.lit(True)), ("float < 20M", pl.col("shares") < 20e6)):
        for gl, gexp in (("all", pl.lit(True)), ("up >= 50%", pl.col("gapx") >= 1.5), ("up >= 100%", pl.col("gapx") >= 2), ("up >= 200%", pl.col("gapx") >= 3)):
            for cl, cexp in (("any", pl.lit(True)), ("no catalyst", ~pl.col("catalyst")), ("catalyst", pl.col("catalyst"))):
                sets[f"{fl} / {gl} / {cl}"] = s.filter(fexp & gexp & cexp)
    rows, counts = [], []
    entries = [("E1", 0.0), ("E2", 0.0), ("E3", 0.05), ("E3", 0.10), ("E3", 0.20)]
    stops = [("pct", 0.05), ("pct", 0.10), ("pct", 0.15), ("pct", 0.25), ("hod", 0.0)]
    for name, u in sets.items():
        counts.append({"set": name, "spike days": u.height, "2017-21": u.filter(pl.col("y") <= 2021).height, "2022-26": u.filter(pl.col("y") >= 2022).height})
        if u.height < 150:
            continue
        for ek, x in entries:
            ent = []
            for r in u.iter_rows(named=True):
                e = find_entry(bars[r["cid"]], r["i"], ek, x)
                if e:
                    ent.append((r, *e))
            for (sk, par), tg in itertools.product(stops, [0, 1, 2]):
                for r, k, fill, last in ent:
                    ex, why, risk, mx = cover(bars[r["cid"]], k, fill, last, sk, par, tg)
                    rows.append((name, f"{ek}{'' if not x else f' {x:.0%}'}", f"{sk} {par:.0%}" if sk == "pct" else "HOD+1%", tg,
                                 r["date"], r["y"], int(bars[r["cid"]][k, 0]), fill, ex, why, risk, mx))
        print(name, flush=True)
    T = pl.DataFrame(rows, schema=["universe", "entry", "stop", "tgt", "date", "y", "emm", "fill", "exit", "why", "risk", "mfe"], orient="row")
    T.write_parquet(GG / "trades_short_catalyst.parquet")

    L = ["\n## Follow-up: short-side spikes by size of the move and catalyst\n",
         "Rules and costs as in `gapgo_short.py`; spike-day subsets and the catalyst definition in `gapgo_catalyst.py`.\n",
         "### Spike days in each subset\n", md(pl.DataFrame(counts).filter(pl.col("set").str.contains(r"/ (all|up >= 100%|up >= 200%) /")))]
    keys = ["universe", "entry", "stop", "tgt"]
    summ = []
    for scen in SCEN:
        n = net_r(T, scen)
        g = n.group_by(keys).agg(pl.len().alias("trades"),
                                 pl.col("R").filter(pl.col("y") <= 2021).mean().alias("a"),
                                 pl.col("R").filter(pl.col("y") >= 2022).mean().alias("b"),
                                 pl.col("R").mean().alias("allR"), (100 * pl.col("net").mean()).alias("net"),
                                 (100 * (pl.col("why") == "stop").mean()).alias("stopped"),
                                 (100 * pl.col("net").min()).alias("worst"))
        for u, gg in g.group_by("universe", maintain_order=True):
            u = u[0]
            summ.append({"subset": u, "costs": scen, "rules": gg.height, "median trades / rule": int(gg["trades"].median()),
                         "mean R (all rules)": round(gg["allR"].mean(), 3),
                         "positive 2017-21": int((gg["a"] > 0).sum()), "positive 2022-26": int((gg["b"] > 0).sum()),
                         "positive in both": int(((gg["a"] > 0) & (gg["b"] > 0)).sum())})
    S = pl.DataFrame(summ)
    L += ["\n### How many of the 75 rules make money, by subset and cost scenario (net R per trade > 0)\n",
          md(S.filter(pl.col("costs") == "base")), "\nWorst costs (1% slippage, 1% locate fee):\n", md(S.filter(pl.col("costs") == "worst")),
          "\nBest costs (0.3% slippage, no locate fee):\n", md(S.filter(pl.col("costs") == "best"))]
    # pooled stop table for the two cleanest subsets
    for name in ("any float / up >= 100% / no catalyst", "any float / up >= 100% / any", "any float / all / no catalyst", "any float / all / catalyst"):
        if name not in T["universe"].unique().to_list():
            continue
        n = net_r(T.filter(pl.col("universe") == name), "base")
        t = n.group_by("stop").agg(pl.len().alias("n"), (100 * (pl.col("why") == "stop").mean()).round(1).alias("stopped %"),
                                   (100 * pl.col("gross").mean()).round(2).alias("gross %"), pl.col("R").mean().round(3).alias("net R"),
                                   pl.col("R").filter(pl.col("y") <= 2021).mean().round(3).alias("R 2017-21"),
                                   pl.col("R").filter(pl.col("y") >= 2022).mean().round(3).alias("R 2022-26")).sort("stop")
        L += [f"\n### Pooled by stop, {name}, base costs\n", md(t)]
    # best rules per subset on 2017-21, evaluated 2022-26
    picks = []
    n = net_r(T, "base")
    for u in sets:
        x = n.filter(pl.col("universe") == u)
        if x.height == 0:
            continue
        g = x.group_by(keys).agg(pl.col("R").filter(pl.col("y") <= 2021).mean().alias("a"), pl.col("R").filter(pl.col("y") <= 2021).len().alias("na"),
                                 pl.col("R").filter(pl.col("y") >= 2022).mean().alias("b"), pl.col("R").filter(pl.col("y") >= 2022).len().alias("nb")) \
            .filter(pl.col("na") >= 60).sort("a", descending=True)
        if g.height:
            r = g.row(0, named=True)
            picks.append({"subset": u, "picked on 2017-21": f"{r['entry']}, {r['stop']}, tgt {r['tgt'] or 'none'}", "R 2017-21": round(r["a"], 3),
                          "n 2017-21": r["na"], "R 2022-26": round(r["b"], 3) if r["b"] is not None else None, "n 2022-26": r["nb"]})
    L += ["\n### Best rule per subset picked on 2017-21 (base costs, >= 60 trades), then 2022-26\n", md(pl.DataFrame(picks))]
    # accounts for the cleanest big-move subsets (rules chosen from the table above, so optimistic)
    acc = []
    for name in ("any float / up >= 100% / no catalyst", "float < 20M / up >= 100% / no catalyst"):
        for rule in (("E2", "pct 15%", 2), ("E2", "pct 25%", 1), ("E3 5%", "pct 25%", 1), ("E3 20%", "HOD+1%", 1)):
            for scen in ("base", "worst"):
                x = net_r(T.filter((pl.col("universe") == name) & (pl.col("entry") == rule[0]) & (pl.col("stop") == rule[1]) & (pl.col("tgt") == rule[2])), scen)
                if x.height == 0:
                    continue
                dm = x.group_by("date").agg(pl.col("R").mean())["R"]
                tt = dm.mean() / (dm.std() / dm.len() ** 0.5)
                a = account(x.filter(pl.col("y") >= 2022), 5.0)
                acc.append({"subset": name, "rule": f"{rule[0]}, {rule[1]}, tgt {rule[2]}", "costs": scen, "trades 2022-26": x.filter(pl.col("y") >= 2022).height,
                            "R 2017-21": round(x.filter(pl.col("y") <= 2021)["R"].mean(), 3), "R 2022-26": round(x.filter(pl.col("y") >= 2022)["R"].mean(), 3),
                            "t (days, all years)": round(tt, 2), "win %": round(100 * (x["net"] > 0).mean(), 1), "worst trade %": round(100 * x["net"].min(), 1),
                            "acct CAGR 2022-26 %": a["CAGR %"], "acct MaxDD %": a["MaxDD %"]})
    L += ["\n### $13k account on the cleanest subsets, 1% risk per trade (rules chosen after seeing the tables, so optimistic)\n", md(pl.DataFrame(acc))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
