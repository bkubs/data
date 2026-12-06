"""SEC EDGAR filing index (form type, filing date, acceptance time) for every issuer in
the event universe, from data.sec.gov/submissions. Used to date share offerings
(424B prospectuses) point-in-time.

  python -m mdata.microcap.edgar_filings    # ~4.3k issuers at SEC fair-access rate

Output: data/microcap/edgar_filings.parquet (cik, form, filing_date, accepted)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import orjson
import polars as pl
import requests

from .edgar import UA, _throttle
from .panel import MC

KEEP = ("424B1", "424B2", "424B3", "424B4", "424B5", "424B7", "S-1", "S-3", "8-K", "10-Q", "10-K", "S-1/A")


def _get(url: str, s: requests.Session):
    for attempt in range(5):
        _throttle()
        try:
            r = s.get(url, headers=UA, timeout=60)
        except requests.RequestException:
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200:
            return orjson.loads(r.content)
    return None


def _rows(cik: str, block: dict) -> list[dict]:
    out = []
    for f, d, a in zip(block.get("form", []), block.get("filingDate", []), block.get("acceptanceDateTime", [])):
        if f in KEEP:
            out.append({"cik": cik, "form": f, "filing_date": d, "accepted": a})
    return out


def fetch(cik: str, s: requests.Session) -> list[dict]:
    j = _get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", s)
    if not j:
        return []
    rows = _rows(cik, j.get("filings", {}).get("recent", {}))
    for extra in j.get("filings", {}).get("files", []):
        k = _get(f"https://data.sec.gov/submissions/{extra['name']}", s)
        if k:
            rows += _rows(cik, k)
    return rows


def run(ciks: list[str]) -> None:
    s = requests.Session()
    rows: list[dict] = []
    with ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(lambda c: fetch(c, s), ciks)):
            rows += r
            if i % 1000 == 0:
                print(i, len(rows), flush=True)
    df = pl.DataFrame(rows, schema={"cik": pl.Utf8, "form": pl.Utf8, "filing_date": pl.Utf8, "accepted": pl.Utf8})
    df = df.with_columns(pl.col("filing_date").str.to_date(strict=False),
                         pl.col("accepted").str.slice(0, 19).str.to_datetime("%Y-%m-%dT%H:%M:%S", strict=False))
    df.unique().write_parquet(MC / "edgar_filings.parquet")
    print("filings", df.height, "ciks", df["cik"].n_unique(), "of", len(ciks))


if __name__ == "__main__":
    ev = pl.read_parquet(MC / "events.parquet", columns=["key"])
    c = ev.select(pl.col("key").str.split("#").list.first().str.split("|").list.first().alias("cik")).unique()
    run(sorted(x for x in c["cik"].to_list() if not x.startswith("T:")))
