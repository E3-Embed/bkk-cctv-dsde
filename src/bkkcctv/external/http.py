"""Small HTTP layer: polite GET with retries and a file cache of raw responses."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

USER_AGENT = "bkk-cctv-dsde/1.0 (Chulalongkorn DSDE 2110403 student project)"


def build_url(base: str, params: dict[str, Any] | None = None) -> str:
    """Build a URL with a stable query string (keys in the given order, commas kept)."""
    if not params:
        return base
    return f"{base}?{urlencode(params, safe=',:/')}"


def cache_key(url: str, body: str | None = None) -> str:
    """Stable file name for a request (same request -> same file)."""
    h = hashlib.sha1((url + "\n" + (body or "")).encode("utf-8")).hexdigest()
    return h[:16]


class CachedClient:
    """GET/POST JSON with on-disk cache.

    ``offline=True`` never touches the network: a missing cache file raises
    ``FileNotFoundError`` so you know which request still has to be fetched.
    """

    def __init__(self, cache_dir: Path, offline: bool = False, pause_s: float = 1.0,
                 retries: int = 4, timeout_s: float = 90.0):
        self.cache_dir = Path(cache_dir)
        self.offline = offline
        self.pause_s = pause_s
        self.retries = retries
        self.timeout_s = timeout_s
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT

    def path_for(self, source: str, url: str, body: str | None = None) -> Path:
        return self.cache_dir / source / f"{cache_key(url, body)}.json"

    def get_json(self, source: str, url: str, body: str | None = None) -> Any:
        path = self.path_for(source, url, body)
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["response"]
        if self.offline:
            raise FileNotFoundError(f"[offline] no cached response for {source}: {url}")

        last_err: Exception | None = None
        for attempt in range(self.retries):
            try:
                if body is None:
                    r = self._session.get(url, timeout=self.timeout_s)
                else:
                    r = self._session.post(url, data={"data": body}, timeout=self.timeout_s)
                if r.status_code in (429, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
                r.raise_for_status()
                data = r.json()
                break
            except (requests.RequestException, ValueError) as err:  # ValueError = bad JSON
                last_err = err
                time.sleep(self.pause_s * (2 ** attempt))
        else:
            raise RuntimeError(f"{source}: giving up on {url}") from last_err

        path.parent.mkdir(parents=True, exist_ok=True)
        record = {"source": source, "url": url, "body": body,
                  "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "response": data}
        path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        time.sleep(self.pause_s)
        return data
