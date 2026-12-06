"""SEC EDGAR XBRL company facts for every issuer in the speculative universe,
including companies that later delisted. Massive's financials cover ~92% of
survivors but only ~35% of later-delisted issuers, which biases any filter that
requires fundamentals. Each fact keeps its `filed` date, so features use only
values public before the formation date.

  python -m mdata.microcap.edgar     # ~3k issuers, SEC fair-access rate (< 10 req/s)

Output: data/microcap/edgar_facts.parquet (cik, concept, start, end, val, filed, form)
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import orjson
import polars as pl
import requests

from .panel import MC

# SEC asks automated clients to identify themselves; generic research client string.
UA = {"User-Agent": "microcap-research-script research@example.com"}
CONCEPTS = {
    "us-gaap": ["CashAndCashEquivalentsAtCarryingValue",
                "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash",
                "ShortTermInvestments", "MarketableSecuritiesCurrent",
                "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AssetsCurrent", "Liabilities",
                "LiabilitiesAndStockholdersEquity", "StockholdersEquity",
                "NetCashProvidedByUsedInOperatingActivities",
                "NetCashProvidedByUsedInFinancingActivities"],
    "dei": ["EntityCommonStockSharesOutstanding"],
}
_lock = threading.Lock()
_last = [0.0]


def _throttle(rate: float = 8.0) -> None:
    with _lock:
        wait = _last[0] + 1 / rate - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()


def fetch(cik: str, s: requests.Session) -> list[dict]:
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"
    for attempt in range(5):
        _throttle()
        try:
            r = s.get(url, headers=UA, timeout=60)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return []
        if r.status_code in (429, 503):
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code != 200:
            return []
        facts = orjson.loads(r.content).get("facts", {})
        out = []
        for ns, names in CONCEPTS.items():
            for nm in names:
                for rows in (facts.get(ns, {}).get(nm, {}).get("units") or {}).values():
                    for x in rows:
                        out.append({"cik": cik, "concept": nm, "start": x.get("start"), "end": x.get("end"),
                                    "val": float(x["val"]), "filed": x.get("filed"), "form": x.get("form")})
        return out
    return []


def run(ciks: list[str]) -> None:
    s = requests.Session()
    rows: list[dict] = []
    with ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(lambda c: fetch(c, s), ciks)):
            rows += r
            if i % 500 == 0:
                print(i, len(rows), flush=True)
    df = pl.DataFrame(rows, schema={"cik": pl.Utf8, "concept": pl.Utf8, "start": pl.Utf8, "end": pl.Utf8,
                                    "val": pl.Float64, "filed": pl.Utf8, "form": pl.Utf8})
    df = df.with_columns([pl.col(c).str.to_date(strict=False) for c in ("start", "end", "filed")])
    df.write_parquet(MC / "edgar_facts.parquet")
    print("facts", df.height, "ciks with data", df["cik"].n_unique(), "of", len(ciks))


if __name__ == "__main__":
    ev = pl.read_parquet(MC / "events.parquet", columns=["key", "vol30", "adv20"])
    ev = ev.filter((pl.col("vol30") >= 0.6) & (pl.col("adv20") >= 1e5))
    c = ev.select(pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik")).unique()
    run(sorted(x for x in c["cik"].to_list() if not x.startswith("T:")))
