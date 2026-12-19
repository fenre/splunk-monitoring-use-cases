#!/usr/bin/env python3
"""Template-text gate: description, value, evidence, exclusions and controlTest
must not carry wording that a retired generator wrote.

The families are in ``FIELD_TEMPLATE_PATTERNS`` (``_template_fingerprints.py``),
plus a ``description`` or ``value`` that cites its own UC id. Category 25 is
not checked.

Usage::

    PYTHONPATH=src python3 -m splunk_uc audit-template-text --check
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from splunk_uc.audits._template_fingerprints import field_template_families
from splunk_uc.audits._uc_walk import REPO

CONTENT = REPO / "content"
SKIPPED_CATEGORY = "cat-25-"


def find_findings() -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in sorted(CONTENT.glob("cat-*/UC-*.json")):
        if path.parent.name.startswith(SKIPPED_CATEGORY):
            continue
        uc = json.loads(path.read_text(encoding="utf-8"))
        for field, families in field_template_families(uc).items():
            findings.append(
                {"id": f"UC-{uc.get('id', path.stem)}", "field": field, "families": families}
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
