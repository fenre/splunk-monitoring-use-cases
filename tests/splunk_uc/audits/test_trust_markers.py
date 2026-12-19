"""Tests for ``python -m splunk_uc audit-trust-markers``."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from splunk_uc.audits import trust_markers  # noqa: E402


def test_count_claims_are_found() -> None:
    for text in (
        "A catalog of 16,644 IT infrastructure monitoring use cases",
        "**16,600+ IT infrastructure monitoring use cases**",
        "serving 6,300+ curated Splunk monitoring use cases",
        "(16,644 use cases rendered on demand)",
    ):
        assert trust_markers.COUNT_CLAIM_RE.search(text), text


def test_generated_counts_and_small_numbers_pass() -> None:
    for text in (
        "@@UC_COUNT@@ Splunk monitoring use cases",
        "the 40 use cases that apply to you",
        "25 technology domains",
    ):
        assert not trust_markers.COUNT_CLAIM_RE.search(text), text


def test_quality_wording_is_found() -> None:
    for text in (
        "A curated collection of use cases",
        "Vendor-curated catalog of Splunk monitoring use cases",
        "find production-ready SPL for your stack",
    ):
        assert trust_markers.WORDING_RE.search(text), text
    assert not trust_markers.WORDING_RE.search("against the curated vocabulary")


def test_public_files_are_clean() -> None:
    assert trust_markers.find_findings() == []
