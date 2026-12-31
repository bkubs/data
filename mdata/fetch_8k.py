"""All 8-K filings with item codes and a few text flags (no full text stored).

python -m mdata.fetch_8k --start 2017-11-01 --end 2026-12-11
-> data/ref/8k/<date>.parquet (resumable) and data/ref/8k_items.parquet
"""
from __future__ import annotations

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import polars as pl

from . import config as C
from .rest import MassiveREST

OUT = C.REF_DIR / "8k"
ITEM = re.compile(r"Item\s+(\d\.\d\d)", re.I)
CFO = re.compile(r"chief\s+financial\s+officer", re.I)
LEAVE = re.compile(r"resign|depart|terminat|retire|step(?:ping|s)?\s+down", re.I)
REPO = re.compile(r"repurchase", re.I)
AUTH = re.compile(r"authori[sz]", re.I)
api = MassiveREST()


def one(d: date) -> int:
    f = OUT / f"{d}.parquet"
    if f.exists():
        return -1
    rows = []
    for r in api.paginate("/stocks/filings/8-K/vX/text", {"filing_date": str(d), "limit": 1000}):
        txt = r.get("items_text") or ""
        items = sorted(set(ITEM.findall(txt)))
        rows.append({"cik": r.get("cik"), "accession_number": r.get("accession_number"), "form_type": r.get("form_type"),
                     "filing_date": d, "items": ",".join(items),
                     "cfo_out": bool("5.02" in items and CFO.search(txt) and LEAVE.search(txt)),
                     "buyback": bool(("8.01" in items or "7.01" in items) and REPO.search(txt) and AUTH.search(txt))})
    df = pl.DataFrame(rows, schema={"cik": pl.Utf8, "accession_number": pl.Utf8, "form_type": pl.Utf8, "filing_date": pl.Date,
                                    "items": pl.Utf8, "cfo_out": pl.Boolean, "buyback": pl.Boolean})
    df.write_parquet(f)
    return df.height


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=date(2017, 11, 1))
    ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 11))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    days = [a.start + timedelta(i) for i in range((a.end - a.start).days + 1)]
    days = [d for d in days if d.weekday() < 5]
    n = 0
    with ThreadPoolExecutor(8) as ex:
        for i, k in enumerate(ex.map(one, days)):
            n += max(k, 0)
            if i % 200 == 0:
                print(f"  {i}/{len(days)} days, {n} filings", flush=True)
    pl.concat([pl.read_parquet(f) for f in sorted(OUT.glob("*.parquet"))]).write_parquet(C.REF_DIR / "8k_items.parquet")
    print("done", flush=True)


if __name__ == "__main__":
    main()
