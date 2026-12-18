#!/usr/bin/env python3
"""Keep ``splStatus: verified`` backed by the add-on vocabulary.

``data/evidence/splunk-app-vocabulary.json`` lists, per Splunkbase add-on
and sourcetype, the field names the add-on package defines: keys in its
sample events, search-time extractions, field aliases, calculated fields
and lookup outputs. ``tools/research/extract_app_vocabulary.py`` writes it
from downloaded packages.

A use case's ``spl`` verifies when:

* it names at least one sourcetype, and an add-on in the vocabulary
  defines every sourcetype it names (generic sourcetypes such as
  ``syslog``, ``json`` or ``stash`` never count);
* up to its first transforming command it uses no macro, subsearch or
  command this audit does not model;
* it reads at least one event field besides the fields every event
  carries; and
* an add-on defines every field it reads for one of those sourcetypes.

Run::

    PYTHONPATH=src python3 -m splunk_uc audit-spl-field-evidence
    PYTHONPATH=src python3 -m splunk_uc audit-spl-field-evidence --check
    PYTHONPATH=src python3 -m splunk_uc audit-spl-field-evidence --write
    PYTHONPATH=src python3 -m splunk_uc audit-spl-field-evidence --uc UC-1.1.4

``--check`` fails when a use case marked ``verified`` no longer verifies.
``--write`` marks the use cases that verify and carry no ``splStatus``.
``--uc`` prints the verdict for one use case.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from splunk_uc.audits._spl_fields import BUILTIN_FIELDS, walk_spl
from splunk_uc.audits._uc_walk import iter_uc_sidecars
from splunk_uc.audits.spl_grammar import _strip_comments
from splunk_uc.equipment_evidence import extract_spl_evidence, is_neutral_sourcetype

REPO_ROOT = Path(__file__).resolve().parents[3]
VOCABULARY = REPO_ROOT / "data" / "evidence" / "splunk-app-vocabulary.json"

VERIFIED = "verified"

_SOURCE_RE = re.compile(r"\bsource\s*=(?!=)\s*(\"[^\"]*\"|'[^']*'|[^\s|()\],`]+)", re.IGNORECASE)
_SOURCE_IN_RE = re.compile(r"\bsource\s+IN\s*\(([^)]*)\)", re.IGNORECASE)
_PATTERN_CHARS = re.compile(r"[*(\[]|\.\.\.")


@dataclass(frozen=True)
class Definition:
    """The fields one add-on defines for one sourcetype or source."""

    app: str
    name: str
    fields: frozenset[str]
    renamed_to: str = ""


@dataclass
class Vocabulary:
    sourcetypes: dict[str, list[Definition]] = field(default_factory=dict)
    sources: dict[str, list[Definition]] = field(default_factory=dict)
    apps: int = 0


@dataclass
class Verdict:
    status: str
    detail: str = ""
    sourcetypes: list[str] = field(default_factory=list)
    apps: list[str] = field(default_factory=list)
    fields: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def _definitions(app: str, block: Any, *, literal_only: bool) -> dict[str, list[Definition]]:
    if not isinstance(block, dict):
        raise ValueError(f"{app}: sourcetype and source blocks must be objects")
    out: dict[str, list[Definition]] = {}
    for name, entry in block.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("fields", {}), dict):
            raise ValueError(f"{app}: entry {name!r} has no fields object")
        if literal_only and _PATTERN_CHARS.search(name):
            continue
        fields = frozenset(str(f) for f in entry.get("fields", {}))
        renamed_to = str(entry.get("renamedTo") or "")
        out.setdefault(name.lower(), []).append(Definition(app, name, fields, renamed_to))
    return out


def load_vocabulary(path: Path | None = None) -> Vocabulary:
    payload = json.loads((path or VOCABULARY).read_text(encoding="utf-8"))
    apps = payload.get("apps")
    if not isinstance(apps, list) or not apps:
        raise ValueError(f"{path or VOCABULARY} lists no apps")
    vocab = Vocabulary(apps=len(apps))
    for app in apps:
        if not isinstance(app, dict) or not isinstance(app.get("app"), str):
            raise ValueError("app entries need an app name")
        name = app["app"]
        for key, defs in _definitions(name, app.get("sourcetypes", {}), literal_only=False).items():
            vocab.sourcetypes.setdefault(key, []).extend(defs)
        for key, defs in _definitions(name, app.get("sources", {}), literal_only=True).items():
            vocab.sources.setdefault(key, []).extend(defs)
    return vocab


def literal_sources(spl: str) -> set[str]:
    """Lower-cased ``source=`` and ``source IN (...)`` values without wildcards."""
    clean = _strip_comments(spl)
    values = {m.group(1).strip("\"'") for m in _SOURCE_RE.finditer(clean)}
    for match in _SOURCE_IN_RE.finditer(clean):
        values.update(v.strip().strip("\"'") for v in match.group(1).split(","))
    return {v.lower() for v in values if v and "*" not in v and "$" not in v}


def assess(sidecar: dict[str, Any], vocab: Vocabulary) -> Verdict:
    """Return whether the use case's ``spl`` verifies against the vocabulary."""
    spl = sidecar.get("spl")
    if not isinstance(spl, str) or not spl.strip():
        return Verdict("not-assessed", "no spl")
    named = sorted(
        s for s in extract_spl_evidence(spl).sourcetypes if "*" not in s and "$" not in s
    )
    if not named:
        return Verdict("not-assessed", "names no literal sourcetype")
    defs: list[Definition] = []
    uncovered: list[str] = []
    for sourcetype in named:
        hits = [] if is_neutral_sourcetype(sourcetype) else vocab.sourcetypes.get(sourcetype, [])
        renames = sorted({d.renamed_to for d in hits if d.renamed_to})
        if renames:
            # A renamed sourcetype is searchable only under its new name.
            uncovered.append(f"the add-on renames {sourcetype} to {', '.join(renames)}")
        elif hits:
            defs += hits
        else:
            uncovered.append(f"no add-on defines {sourcetype}")
    for source in literal_sources(spl):
        defs += vocab.sources.get(source, [])
    verdict = Verdict(
        "uncovered",
        sourcetypes=named,
        apps=sorted({d.app for d in defs}),
    )
    if uncovered:
        verdict.detail = "; ".join(uncovered)
        return verdict
    walk = walk_spl(spl)
    verdict.fields = sorted(walk.refs - BUILTIN_FIELDS)
    if walk.opaque:
        verdict.status, verdict.detail = "opaque", ", ".join(dict.fromkeys(walk.opaque))
        return verdict
    if not verdict.fields:
        verdict.status, verdict.detail = "no-fields", "reads only fields every event carries"
        return verdict
    known: set[str] = set()
    for definition in defs:
        known |= definition.fields
    verdict.missing = [f for f in verdict.fields if f not in known]
    if verdict.missing:
        verdict.status = "missing"
        verdict.detail = "not defined by the add-on: " + ", ".join(verdict.missing)
        return verdict
    verdict.status = VERIFIED
    return verdict


def with_spl_status(sidecar: dict[str, Any], value: str) -> dict[str, Any]:
    """Return the sidecar with ``splStatus`` set, placed before ``wave``."""
    if "splStatus" in sidecar:
        return {**sidecar, "splStatus": value}
    out: dict[str, Any] = {}
    for key, item in sidecar.items():
        if key == "wave":
            out["splStatus"] = value
        out[key] = item
    out.setdefault("splStatus", value)
    return out


def _explain(uc_id: str, sidecar: dict[str, Any], verdict: Verdict) -> None:
    print(f"UC-{uc_id}: {verdict.status}" + (f" ({verdict.detail})" if verdict.detail else ""))
    print(f"  splStatus: {sidecar.get('splStatus', '-')}")
    print(f"  sourcetypes: {', '.join(verdict.sourcetypes) or '-'}")
    print(f"  add-ons: {', '.join(verdict.apps) or '-'}")
    print(f"  fields read: {', '.join(verdict.fields) or '-'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="Fail when a verified use case no longer verifies."
    )
    mode.add_argument(
        "--write", action="store_true", help="Mark use cases that verify and have no splStatus."
    )
    parser.add_argument(
        "--uc", action="append", default=[], help="Explain one use case (repeatable)."
    )
    args = parser.parse_args(argv)
    try:
        vocab = load_vocabulary()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"SPL field evidence: {exc}", file=sys.stderr)
        return 1

    wanted = {u.removeprefix("UC-") for u in args.uc}
    counts: Counter[str] = Counter()
    stale: list[tuple[str, Verdict]] = []
    written = 0
    for path, sidecar in iter_uc_sidecars():
        uc_id = str(sidecar.get("id"))
        if wanted and uc_id not in wanted:
            continue
        verdict = assess(sidecar, vocab)
        if wanted:
            _explain(uc_id, sidecar, verdict)
            continue
        counts[verdict.status] += 1
        status = sidecar.get("splStatus")
        if status == VERIFIED and verdict.status != VERIFIED:
            stale.append((uc_id, verdict))
        elif args.write and status is None and verdict.status == VERIFIED:
            body = json.dumps(with_spl_status(sidecar, VERIFIED), indent=2, ensure_ascii=False)
            path.write_text(body + "\n", encoding="utf-8")
            written += 1
    if wanted:
        return 0

    covered = sum(
        n for status, n in counts.items() if status != "not-assessed" and status != "uncovered"
    )
    print(
        f"SPL field evidence: {vocab.apps} add-ons, {len(vocab.sourcetypes)} sourcetypes. "
        f"{covered} use cases search only add-on sourcetypes; {counts[VERIFIED]} verify, "
        f"{counts['missing']} read a field the add-on does not define, "
        f"{counts['opaque']} use a construct this audit does not follow, "
        f"{counts['no-fields']} read no event field."
    )
    if args.write:
        print(f"  marked {written} use cases splStatus=verified")
    for uc_id, verdict in stale[:40]:
        print(f"  STALE UC-{uc_id}: {verdict.status} ({verdict.detail})")
    if args.check and stale:
        print(
            "FAIL: a use case marked splStatus=verified no longer verifies against "
            f"{VOCABULARY.relative_to(REPO_ROOT)}. Fix the search or drop the mark; "
            "--uc UC-X.Y.Z explains one verdict."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
