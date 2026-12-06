"""Paths, credentials and constants shared by every pipeline step."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Minimal .env loader (KEY=VALUE lines); real env vars win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

DATA_DIR = Path(os.environ.get("DATA_DIR", "./data")).resolve()

# Raw mirror of Massive flat files (same key layout as the bucket).
RAW_DIR = DATA_DIR / "raw"
# Reference tables pulled from the REST API.
REF_DIR = DATA_DIR / "ref"
# Cleaned outputs.
CLEAN_DIR = DATA_DIR / "clean"
BARS_1M_DIR = CLEAN_DIR / "bars_1m"        # one file per day: YYYY-MM-DD.parquet
BARS_5M_DIR = CLEAN_DIR / "bars_5m"        # one file per day: YYYY-MM-DD.parquet
DAILY_PARTS_DIR = CLEAN_DIR / "daily_parts"  # per-day summaries -> build_daily
DAILY_PATH = CLEAN_DIR / "daily.parquet"   # final daily reference table
CALENDAR_PATH = CLEAN_DIR / "calendar.parquet"

# --- Massive endpoints -------------------------------------------------------
API_BASE = "https://api.massive.com"
S3_ENDPOINT = "https://files.massive.com"
S3_BUCKET = "flatfiles"
MINUTE_PREFIX = "us_stocks_sip/minute_aggs_v1"
DAY_PREFIX = "us_stocks_sip/day_aggs_v1"


def api_key() -> str:
    return os.environ.get("MASSIVE_API_KEY", "")


def s3_keys() -> tuple[str, str]:
    a = os.environ.get("MASSIVE_S3_ACCESS_KEY", "")
    s = os.environ.get("MASSIVE_S3_SECRET_KEY", "")
    if not a or not s:
        raise SystemExit(
            "Set MASSIVE_S3_ACCESS_KEY and MASSIVE_S3_SECRET_KEY (Flat Files "
            "credentials from https://massive.com/dashboard/keys) in .env or env."
        )
    return a, s


# --- Date range --------------------------------------------------------------
# The study window is ~2 years; START includes ~2 months of warm-up so that
# 20-day rolling features (ADV, volatility) are populated from day one.
DEFAULT_START = date(2024, 10, 1)
DEFAULT_END = None  # None = latest file available

# --- Sessions (ET clock, minutes since midnight) ------------------------------
TZ = "America/New_York"
PRE_START = 4 * 60          # 04:00
RTH_START = 9 * 60 + 30     # 09:30
RTH_END = 16 * 60           # 16:00 (13:00 on early-close days)
EARLY_CLOSE_END = 13 * 60
POST_END = 20 * 60          # 20:00; 20:00-04:00 = overnight session

# Exchange test symbols that print real-looking trades.
TEST_TICKERS = {
    "ZVZZT", "ZWZZT", "ZXZZT", "ZJZZT", "ZBZZT", "ZAZZT", "ZCZZT", "ZEXIT",
    "ZIEXT", "ZTEST", "NTEST", "ATEST", "PTEST", "CTEST", "ZVV", "ZXIET",
}

# Ticker types treated as operating-company equity for the default universe.
EQUITY_TYPES = {"CS", "ADRC", "OS", "NYRS", "GDR"}
ETF_TYPES = {"ETF", "ETN", "ETV", "ETS", "FUND"}
