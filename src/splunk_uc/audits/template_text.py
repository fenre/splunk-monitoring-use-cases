#!/usr/bin/env python3
"""Template-text gate: narrative UC fields must not carry wording that a
retired generator wrote.

* description, value, evidence, exclusions and controlTest: the families in
  ``FIELD_TEMPLATE_PATTERNS`` (``_template_fingerprints.py``), plus a
  ``description`` or ``value`` that cites its own UC id.
* knownFalsePositives: generated list items and suppression lines
  (``KFP_TITLE_PATTERNS``, ``KFP_SUPPRESSION_RE``).
* detailedImplementation: a sentence or non-SPL code block whose skeleton
  appears in ``DI_MIN_REPEATS`` or more use cases.
* grandmaExplanation: an ending shared by ``GE_MIN_REPEATS`` or more use cases.

Category 25 is not checked.

Usage::

    PYTHONPATH=src python3 -m splunk_uc audit-template-text --check
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from splunk_uc.audits._template_fingerprints import (
    di_repeated_skeletons,
    di_template_units,
    field_template_families,
    ge_ending,
    ge_shared_endings,
    kfp_template_families,
)
from splunk_uc.audits._uc_walk import REPO

CONTENT = REPO / "content"
SKIPPED_CATEGORY = "cat-25-"


def _load() -> list[dict[str, Any]]:
    ucs: list[dict[str, Any]] = []
    for path in sorted(CONTENT.glob("cat-*/UC-*.json")):
        if path.parent.name.startswith(SKIPPED_CATEGORY):
            continue
        uc = json.loads(path.read_text(encoding="utf-8"))
        uc.setdefault("id", path.stem.removeprefix("UC-"))
        ucs.append(uc)
    return ucs


def find_findings(ucs: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    ucs = _load() if ucs is None else ucs
    repeated = di_repeated_skeletons(ucs)
    shared_endings = ge_shared_endings(ucs)
    findings: list[dict[str, Any]] = []
    for uc in ucs:
        uc_id = f"UC-{uc['id']}"
        for field, families in field_template_families(uc).items():
            findings.append({"id": uc_id, "field": field, "families": families})
        kfp = kfp_template_families(uc)
        if kfp:
            findings.append({"id": uc_id, "field": "knownFalsePositives", "families": kfp})
        repeats = di_template_units(uc, repeated)
        if repeats:
            findings.append(
                {
                    "id": uc_id,
                    "field": "detailedImplementation",
                    "families": [f"repeated_text x{repeats}"],
                }
            )
        if ge_ending(str(uc.get("grandmaExplanation") or "")) in shared_endings:
            findings.append(
                {"id": uc_id, "field": "grandmaExplanation", "families": ["shared_ending"]}
            )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m splunk_uc audit-template-text",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--check", action="store_true", help="Exit 1 when anything is found")
    args = parser.parse_args(argv)
    findings = find_findings()
    for f in findings[:50]:
        print(f"{f['id']}: {f['field']}: {', '.join(f['families'])}", file=sys.stderr)
    if len(findings) > 50:
        print(f"... and {len(findings) - 50} more", file=sys.stderr)
    print(f"audit-template-text: {len(findings)} templated field(s)")
    return 1 if (args.check and findings) else 0


if __name__ == "__main__":
    sys.exit(main())
