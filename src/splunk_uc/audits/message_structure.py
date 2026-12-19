#!/usr/bin/env python3
"""Validate troubleshooting message sidecars against schemas/message.schema.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from splunk_uc.audits._uc_walk import REPO

try:
    import jsonschema
except ImportError:
    jsonschema = None  # type: ignore[assignment]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Exit 1 on validation errors")
    args = parser.parse_args(argv)
    if jsonschema is None:
        print("jsonschema not installed", file=sys.stderr)
        return 1
    schema = json.loads((REPO / "schemas" / "message.schema.json").read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    root = REPO / "content" / "messages"
    errors: list[str] = []
    count = 0
    for path in sorted(root.rglob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        count += 1
        for err in validator.iter_errors(doc):
            errors.append(f"{path.relative_to(REPO)}: {err.message}")
    print(f"messages validated: {count}; errors: {len(errors)}")
    for line in errors[:30]:
        print(line)
    if errors and args.check:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())