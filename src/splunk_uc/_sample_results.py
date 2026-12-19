"""Which use cases are tested against sample data.

``scripts/run_uc_tests.py --results`` runs each use case's SPL against its
``samples/UC-<id>/`` fixtures in Splunk Enterprise and records the outcome in
``data/sample-test-results.json``. A use case counts as tested only when its
recorded run passed, the SPL and fixture files have not changed since (the
recorded fingerprint must equal the current one), and the sample's ``origin``
is one a person can check: events captured from a real system or copied from
vendor documentation. Events written to fit the search only show that it runs.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

RESULTS_RELPATH = Path("data") / "sample-test-results.json"
_FIXTURE_FILES = ("manifest.yaml", "positive.log", "negative.log")
TESTABLE_ORIGINS = frozenset({"captured", "vendor-doc"})
_ORIGIN_RE = re.compile(r'^origin:\s*"?([A-Za-z-]+)"?\s*$', re.MULTILINE)


def fingerprint(spl: str, sample_dir: Path) -> str:
    h = hashlib.sha256(spl.encode("utf-8"))
    for name in _FIXTURE_FILES:
        path = sample_dir / name
        h.update(b"\0" + name.encode() + b"\0")
        if path.is_file():
            h.update(path.read_bytes())
    return h.hexdigest()


def sample_origin(sample_dir: Path) -> str:
    manifest = sample_dir / "manifest.yaml"
    if not manifest.is_file():
        return ""
    m = _ORIGIN_RE.search(manifest.read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def load_results(project_root: Path) -> dict[str, Any]:
    path = project_root / RESULTS_RELPATH
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def tested_ids(project_root: Path, spl_by_id: Mapping[str, str]) -> set[str]:
    """Bare ids (``X.Y.Z``) whose sourced sample passed in a still-current run."""
    results = load_results(project_root).get("results") or {}
    out: set[str] = set()
    for key, rec in results.items():
        uc_id = str(key).removeprefix("UC-")
        spl = spl_by_id.get(uc_id)
        if not spl or not isinstance(rec, dict) or rec.get("passed") is not True:
            continue
        sample_dir = project_root / "samples" / f"UC-{uc_id}"
        if sample_origin(sample_dir) not in TESTABLE_ORIGINS:
            continue
        if rec.get("fingerprint") == fingerprint(spl, sample_dir):
            out.add(uc_id)
    return out
