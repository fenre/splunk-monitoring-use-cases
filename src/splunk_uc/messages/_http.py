"""Small HTTP fetch helper for upstream source extraction."""

from __future__ import annotations

import urllib.error
import urllib.request


def fetch_text(url: str, *, timeout: int = 120) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "splunk-uc-message-extract/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")