"""Thin Massive REST client: auth, retries, next_url pagination."""
from __future__ import annotations

import time
from typing import Iterator

import orjson
import requests
from requests.adapters import HTTPAdapter

from . import config


class MassiveREST:
    def __init__(self, key: str | None = None, timeout: int = 60):
        self.s = requests.Session()
        self.s.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=64))
        key = key if key is not None else config.api_key()
        if key:
            self.s.headers["Authorization"] = f"Bearer {key}"
        self.timeout = timeout

    def get(self, url: str, params: dict | None = None, retries: int = 6) -> dict:
        if url.startswith("/"):
            url = config.API_BASE + url
        for attempt in range(retries):
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
            except requests.RequestException:
                if attempt == retries - 1:
                    raise
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(60, 2 ** attempt))
                continue
            if r.status_code in (401, 403):
                raise SystemExit(f"Massive auth error {r.status_code}: {r.text[:300]}. "
                                 "Check MASSIVE_API_KEY.")
            r.raise_for_status()
            return orjson.loads(r.content)
        raise RuntimeError(f"Giving up on {url}")

    def paginate(self, url: str, params: dict | None = None) -> Iterator[dict]:
        """Yield every result across pages (follows next_url)."""
        page = self.get(url, params)
        while True:
            yield from page.get("results") or []
            nxt = page.get("next_url")
            if not nxt:
                return
            page = self.get(nxt)
