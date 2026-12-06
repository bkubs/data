#!/usr/bin/env bash
# Full data build from the REST API only (no S3 credentials). Resumable.
#   bash scripts/run_all_rest.sh [START] [END]
set -euo pipefail
cd "$(dirname "$0")/.."
START="${1:-2024-10-01}"
END="${2:-$(date -d yesterday +%F)}"
mkdir -p data/logs
python -m mdata.fetch_reference --since "$START"
python -u -m mdata.rest_ingest all --start "$START" --end "$END" --workers "${WORKERS:-16}"
python -m mdata.build_daily
python -m mdata.validate --rest-check "$(python -c "import polars as pl,mdata.config as C;print(pl.read_parquet(C.CALENDAR_PATH)['date'][-5])")"
