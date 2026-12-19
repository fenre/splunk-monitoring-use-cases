#!/usr/bin/env python3
"""Trust-marker checks: public text must not claim more than has been checked.

* a use-case count typed into a public file (it goes stale; the build writes
  the real count from the catalogue);
* wording that calls the whole catalogue curated or production-ready.

Usage::

    PYTHONPATH=src python3 -m splunk_uc audit-trust-markers --check
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Any

from splunk_uc.audits._uc_walk import REPO

PUBLIC_FILES = (
    "README.md",
    "AGENTS.md",
    "ai.txt",
    "index.html",
    "api-docs.html",
    "scorecard.html",
    "openapi.yaml",
    "docs/DESIGN.md",
)

COUNT_CLAIM_RE = re.compile(
    r"(\d{1,3}(?:,\d{3})+\+?)(?:\s|\*|<[^>]*>)*"
    r"(?:(?:curated|IT|infrastructure|monitoring|Splunk)\s+)*(?:use[- ]cases|UCs)\b",
    re.IGNORECASE,
)
WORDING_RE = re.compile(
    r"\b(?:vendor-)?curated\s+(?:collection|catalog(?:ue)?|corpus|path|set)\b"
    r"|\bvendor-curated\b"
    r"|\bproduction-ready\s+(?:SPL|use|detection|search|monitoring)",
    re.IGNORECASE,
)


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def find_findings() -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for rel in PUBLIC_FILES:
        path = REPO / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for m in COUNT_CLAIM_RE.finditer(text):
            findings.append(
                {
                    "file": rel,
                    "line": _line(text, m.start()),
                    "kind": "hard-coded use-case count",
                    "text": m.group(0).strip(),
                }
            )
        for m in WORDING_RE.finditer(text):
            findings.append(
                {
                    "file": rel,
                    "line": _line(text, m.start()),
                    "kind": "unchecked quality wording",
                    "text": m.group(0).strip(),
                }
            )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m splunk_uc audit-trust-markers",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--check", action="store_true", help="Exit 1 when anything is found")
    args = parser.parse_args(argv)
    findings = find_findings()
    for f in findings:
        print(f"{f['file']}:{f['line']}: {f['kind']}: {f['text']!r}", file=sys.stderr)
    print(f"audit-trust-markers: {len(findings)} finding(s)")
    return 1 if (args.check and findings) else 0


if __name__ == "__main__":
    sys.exit(main())
