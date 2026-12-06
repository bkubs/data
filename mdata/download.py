"""Mirror Massive flat files (minute + day aggregates) for a date range.

Resumable: a file is skipped if it already exists locally with the same size.
Downloads go to a .part file and are renamed on completion.

Usage:
  python -m mdata.download                         # default range, minute + day
  python -m mdata.download --start 2024-10-01 --end 2026-12-04 --datasets minute
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
from datetime import date
from pathlib import Path

import boto3
from botocore.config import Config

from . import config

DATASETS = {"minute": config.MINUTE_PREFIX, "day": config.DAY_PREFIX}


def s3_client():
    a, s = config.s3_keys()
    return boto3.Session(aws_access_key_id=a, aws_secret_access_key=s).client(
        "s3", endpoint_url=config.S3_ENDPOINT,
        config=Config(signature_version="s3v4", retries={"max_attempts": 10, "mode": "adaptive"},
                      max_pool_connections=32))


def list_keys(s3, prefix: str, start: date, end: date | None) -> list[tuple[str, int, date]]:
    """Return (key, size, file_date) for files in [start, end]."""
    out = []
    last_year = (end or date.today()).year
    for year in range(start.year, last_year + 1):
        pag = s3.get_paginator("list_objects_v2")
        for page in pag.paginate(Bucket=config.S3_BUCKET, Prefix=f"{prefix}/{year}/"):
            for o in page.get("Contents", []):
                name = o["Key"].rsplit("/", 1)[-1]
                if not name.endswith(".csv.gz"):
                    continue
                d = date.fromisoformat(name[:10])
                if d >= start and (end is None or d <= end):
                    out.append((o["Key"], o["Size"], d))
    return sorted(out, key=lambda x: x[2])


def _download(s3, key: str, size: int) -> str:
    dest = config.RAW_DIR / key
    if dest.exists() and dest.stat().st_size == size:
        return "skip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    s3.download_file(config.S3_BUCKET, key, str(tmp))
    if tmp.stat().st_size != size:
        tmp.unlink(missing_ok=True)
        raise IOError(f"size mismatch for {key}")
    tmp.replace(dest)
    return "ok"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=date.fromisoformat, default=config.DEFAULT_START)
    ap.add_argument("--end", type=date.fromisoformat, default=config.DEFAULT_END)
    ap.add_argument("--datasets", nargs="+", default=["minute", "day"], choices=DATASETS)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    s3 = s3_client()
    for ds in a.datasets:
        keys = list_keys(s3, DATASETS[ds], a.start, a.end)
        total = sum(k[1] for k in keys) / 1e9
        print(f"[{ds}] {len(keys)} files, {total:.1f} GB "
              f"({keys[0][2] if keys else '-'} .. {keys[-1][2] if keys else '-'})")
        done = skipped = failed = 0
        with cf.ThreadPoolExecutor(a.workers) as ex:
            futs = {ex.submit(_download, s3, k, sz): k for k, sz, _ in keys}
            for f in cf.as_completed(futs):
                try:
                    r = f.result()
                    skipped += r == "skip"
                    done += r == "ok"
                except Exception as e:  # noqa: BLE001
                    failed += 1
                    print(f"  FAILED {futs[f]}: {e}")
                n = done + skipped + failed
                if n % 25 == 0 or n == len(keys):
                    print(f"  {n}/{len(keys)} (new {done}, skipped {skipped}, failed {failed})")
        if failed:
            print(f"[{ds}] {failed} failures - re-run the same command to retry them.")


if __name__ == "__main__":
    main()
