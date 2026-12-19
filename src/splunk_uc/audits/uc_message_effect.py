#!/usr/bin/env python3
"""Phase 4: report use cases that depend on sshd/auth log shape (read-only)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from splunk_uc.audits._uc_walk import REPO, iter_uc_sidecars

CAT25 = "cat-25-"

PATTERNS = [
    ("process_sshd", re.compile(r"\bprocess\s*=\s*sshd\b", re.I)),
    ("sshd_bracket", re.compile(r"sshd\[")),
    ("linux_secure", re.compile(r"sourcetype\s*=\s*linux_secure\b", re.I)),
    ("bare_sshd", re.compile(r'(?<![\w-])sshd(?![\w-])')),
    ("auth_datamodel", re.compile(r"datamodel=Authentication", re.I)),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO / "reports" / "troubleshooting" / "uc-message-effect.json",
    )
    args = parser.parse_args(argv)
    hits: list[dict] = []
    for path, uc in iter_uc_sidecars():
        if CAT25 in str(path):
            continue
        if not uc.get("id"):
            continue
        uc_id = "UC-" + str(uc["id"])
        spl = uc.get("spl") or ""
        matched = [name for name, rx in PATTERNS if rx.search(spl)]
        if matched:
            hits.append(
                {
                    "ucId": uc_id,
                    "title": uc.get("title", ""),
                    "patterns": matched,
                    "splExcerpt": spl[:240],
                }
            )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"matches": hits, "count": len(hits)}, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(hits, indent=2))
    else:
        print(f"Wrote {args.out} ({len(hits)} use cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())