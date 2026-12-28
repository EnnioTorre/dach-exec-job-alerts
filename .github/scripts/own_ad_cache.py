"""Fresh, run-local own-page evidence shared between scrape and publication."""

import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from job_identity import posting_identity


def _key(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("Own-ad evidence requires HTTPS without credentials")
    guest = re.fullmatch(r"/jobs-guest/jobs/api/jobPosting/(\d+)", parsed.path)
    if guest and parsed.hostname == "www.linkedin.com":
        return f"linkedin:{guest.group(1)}"
    return posting_identity({"application_url": url})


def _path(url: str) -> Path | None:
    directory = os.getenv("OWN_AD_CACHE_DIR")
    if not directory:
        return None
    return Path(directory) / (hashlib.sha256(_key(url).encode()).hexdigest() + ".json")


def save_own_page(url: str, html: str) -> None:
    path = _path(url)
    if path is None or not html:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"url": url, "fetched_at": time.time(), "html": html}), encoding="utf-8")


def load_own_page(url: str) -> str | None:
    path = _path(url)
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if _key(data["url"]) != _key(url):
        raise RuntimeError("Mismatched cached own-ad identity")
    if not 0 <= time.time() - data["fetched_at"] <= 7200:
        print("Own-ad evidence cache expired; fresh fetch required")
        return None
    return data["html"]
