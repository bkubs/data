#!/usr/bin/env bash
# Full data build. Every step is resumable: re-run after any failure.
#   bash scripts/run_all.sh [START] [END]      e.g. bash scripts/run_all.sh 2024-10-01 2026-12-04
set -euo pipefail
cd "$(dirname "$0")/.."
START="${1:-2024-10-01}"
END_ARG=(); [[ -n "${2:-}" ]] && END_ARG=(--end "$2")

python -m mdata.fetch_reference --since "$START"
python -m mdata.download --start "$START" "${END_ARG[@]}" --datasets minute
python -m mdata.clean    --start "$START" "${END_ARG[@]}" --workers "${WORKERS:-2}"
python -m mdata.build_daily
python -m mdata.validate --rest-check "$(python -c "import polars as pl,mdata.config as C;print(pl.read_parquet(C.CALENDAR_PATH)['date'][-5])")"
