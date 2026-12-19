#!/usr/bin/env python3
"""Honesty report: how much of what a use case claims has been checked.

Read-only. Counts, from ``content/`` and ``samples/``:

* template text in ``description``, ``value``, ``evidence``, ``exclusions``
  and ``controlTest``, by pattern family, plus opening sentences shared by
  many use cases that no named pattern catches;
* stock ``grandmaExplanation`` sentences (shared endings, common openers);
* ``status`` and ``reviewer`` distribution, ``verified`` without a named
  person and a date, and reviewers that are not a person;
* use cases with ``samples/UC-*/positive.log``;
* use cases whose SPL uses Splunk Security Content (ESCU) macros;
* the true use-case count against the counts stated in public docs.

Category 25 (personal / hobbyist) is counted on its own and never mixed into
the main figures.

Usage::

    PYTHONPATH=src python3 -m splunk_uc honesty-report
    PYTHONPATH=src python3 -m splunk_uc honesty-report --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from splunk_uc._sample_results import tested_ids
from splunk_uc.audits import trust_markers
from splunk_uc.audits._template_fingerprints import (
    DI_MIN_REPEATS,
    FIELD_TEMPLATE_PATTERNS,
    GE_MIN_REPEATS,
    di_repeated_skeletons,
    di_template_units,
    field_template_families,
    ge_ending,
    kfp_template_families,
)
from splunk_uc.audits._uc_walk import REPO, iter_uc_sidecars
from splunk_uc.audits.text_quality import sentence_skeleton

SAMPLES = REPO / "samples"
CAT25_PREFIX = "cat-25-"
SKELETON_MIN = 50
TOP_REVIEWERS = 12

TEMPLATE_FIELDS = tuple(FIELD_TEMPLATE_PATTERNS)
SKELETON_FIELDS = {
    "description": ("description",),
    "value": ("value",),
    "evidence": ("evidence",),
    "exclusions": ("exclusions",),
    "controlTest": ("controlTest.positiveScenario", "controlTest.negativeScenario"),
}
GE_OPENERS = {
    "We watch cloud …": "We watch cloud ",
    "We use endpoint …": "We use endpoint ",
    "We help you …": "We help you ",
    "We add these signals …": "We add these signals ",
    "The following analytic … (ESCU wording)": "The following analytic ",
}

GITHUB_HANDLE_RE = re.compile(r"^@?[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
NON_PERSON_REVIEWER_RE = re.compile(
    r"panel|team|maintainers|stewardship|handcraft|agent|catalog|"
    r"splunk-monitoring-use-cases|platform-monitoring",
    re.IGNORECASE,
)

ESCU_MACROS = {
    "security_content_summariesonly": re.compile(r"`security_content_summariesonly`"),
    "security_content_ctime": re.compile(r"`security_content_ctime\("),
    "*_filter": re.compile(r"`[A-Za-z0-9_]+_filter`"),
}
ESCU_RESEARCH_URL = "research.splunk.com"


def classify_reviewer(value: Any) -> str:
    """``absent``, ``person`` (a GitHub-handle-shaped name) or ``non_person``."""
    if not isinstance(value, str) or not value.strip():
        return "absent"
    text = value.strip()
    if GITHUB_HANDLE_RE.match(text) and not NON_PERSON_REVIEWER_RE.search(text):
        return "person"
    return "non_person"


def _field_text(uc: dict[str, Any], dotted: str) -> str:
    node: Any = uc
    for part in dotted.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node if isinstance(node, str) else ""


def _has_field(uc: dict[str, Any], field: str) -> bool:
    return any(_field_text(uc, f).strip() for f in SKELETON_FIELDS.get(field, (field,)))


def _spl_texts(uc: dict[str, Any]) -> str:
    parts = [_field_text(uc, "spl"), _field_text(uc, "cimSpl")]
    for variant in uc.get("splVariants") or []:
        if isinstance(variant, dict):
            parts.append(_field_text(variant, "spl"))
    return "\n".join(parts)


def _references_text(uc: dict[str, Any]) -> str:
    refs = uc.get("references")
    return json.dumps(refs) if refs else ""


def _new_bucket() -> dict[str, Any]:
    return {
        "ucs": 0,
        "fields": {
            f: {"present": 0, "template": 0, "families": Counter(), "skeleton_only": 0}
            for f in TEMPLATE_FIELDS
        },
        "any_template_field": 0,
        "ge": {"present": 0, "stock_ending": 0, "openers": Counter()},
        "kfp": {"present": 0, "template": 0},
        "di": {"present": 0, "template": 0},
        "status": Counter(),
        "reviewer_class": Counter(),
        "reviewers": Counter(),
        "verified": {"total": 0, "person_and_date": 0},
        "samples": 0,
        "tested": 0,
        "escu": {"any_macro": 0, "macros": Counter(), "research_reference": 0},
    }


def collect(
    records: list[tuple[Path, dict[str, Any]]],
    sampled: set[str],
    tested: set[str] | None = None,
) -> dict[str, Any]:
    skeletons: dict[str, Counter[str]] = {f: Counter() for f in TEMPLATE_FIELDS}
    endings: Counter[str] = Counter()
    main_ucs = [uc for path, uc in records if not path.parent.name.startswith(CAT25_PREFIX)]
    for _, uc in records:
        for field, paths in SKELETON_FIELDS.items():
            for p in paths:
                sk = sentence_skeleton(_field_text(uc, p))
                if sk:
                    skeletons[field][sk] += 1
    for uc in main_ucs:
        ending = ge_ending(_field_text(uc, "grandmaExplanation"))
        if ending:
            endings[ending] += 1
    di_repeated = di_repeated_skeletons(main_ucs)

    buckets = {"main": _new_bucket(), "cat25": _new_bucket()}
    for path, uc in records:
        b = buckets["cat25" if path.parent.name.startswith(CAT25_PREFIX) else "main"]
        b["ucs"] += 1
        families = field_template_families(uc)
        if families:
            b["any_template_field"] += 1
        for field in TEMPLATE_FIELDS:
            if not _has_field(uc, field):
                continue
            fb = b["fields"][field]
            fb["present"] += 1
            if field in families:
                fb["template"] += 1
                fb["families"].update(families[field])
            elif any(
                skeletons[field][sentence_skeleton(_field_text(uc, p))] >= SKELETON_MIN
                for p in SKELETON_FIELDS[field]
                if sentence_skeleton(_field_text(uc, p))
            ):
                fb["skeleton_only"] += 1

        ge = _field_text(uc, "grandmaExplanation").strip()
        if ge:
            b["ge"]["present"] += 1
            if endings.get(ge_ending(ge), 0) >= GE_MIN_REPEATS:
                b["ge"]["stock_ending"] += 1
            for label, prefix in GE_OPENERS.items():
                if ge.startswith(prefix):
                    b["ge"]["openers"][label] += 1

        if _field_text(uc, "knownFalsePositives").strip():
            b["kfp"]["present"] += 1
            if kfp_template_families(uc):
                b["kfp"]["template"] += 1
        if _field_text(uc, "detailedImplementation").strip():
            b["di"]["present"] += 1
            if di_template_units(uc, di_repeated):
                b["di"]["template"] += 1

        status = uc.get("status") or "(absent)"
        b["status"][status] += 1
        reviewer_class = classify_reviewer(uc.get("reviewer"))
        b["reviewer_class"][reviewer_class] += 1
        if reviewer_class != "absent":
            b["reviewers"][str(uc["reviewer"]).strip()] += 1
        if status == "verified":
            b["verified"]["total"] += 1
            if reviewer_class == "person" and uc.get("lastReviewed"):
                b["verified"]["person_and_date"] += 1

        if f"UC-{uc.get('id')}" in sampled:
            b["samples"] += 1
        if str(uc.get("id")) in (tested or set()):
            b["tested"] += 1

        spl = _spl_texts(uc)
        hits = [name for name, pat in ESCU_MACROS.items() if pat.search(spl)]
        if hits:
            b["escu"]["any_macro"] += 1
            b["escu"]["macros"].update(hits)
        if ESCU_RESEARCH_URL in _references_text(uc):
            b["escu"]["research_reference"] += 1
    return buckets


def sampled_uc_ids() -> set[str]:
    if not SAMPLES.is_dir():
        return set()
    return {p.parent.name for p in SAMPLES.glob("UC-*/positive.log")}


def _message_stats() -> dict[str, Any]:
    root = REPO / "content" / "messages"
    if not root.is_dir():
        return {"count": 0, "byRung": {}, "bySourceKind": {}, "byComponent": {}}
    by_rung: Counter[str] = Counter()
    by_kind: Counter[str] = Counter()
    by_comp: Counter[str] = Counter()
    n = 0
    for path in root.rglob("*.json"):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        n += 1
        by_rung[str(doc.get("verificationRung", "(missing)"))] += 1
        by_kind[str(doc.get("sourceKind", "(missing)"))] += 1
        comp = (doc.get("source") or {}).get("component", "(missing)")
        by_comp[str(comp)] += 1
    return {
        "count": n,
        "byRung": dict(by_rung),
        "bySourceKind": dict(by_kind),
        "byComponent": dict(by_comp),
    }


def build_report() -> dict[str, Any]:
    records = list(iter_uc_sidecars())
    sampled = sampled_uc_ids()
    spl_by_id = {str(uc.get("id")): str(uc.get("spl") or uc.get("cimSpl") or "") for _, uc in records}
    buckets = collect(records, sampled, tested_ids(REPO, spl_by_id))
    known = {f"UC-{uc.get('id')}" for _, uc in records}
    total = len(records)
    return {
        "ucs": {
            "total": total,
            "main": buckets["main"]["ucs"],
            "cat25": buckets["cat25"]["ucs"],
        },
        "main": buckets["main"],
        "cat25": buckets["cat25"],
        "messages": _message_stats(),
        "sample_dirs": {
            "with_positive_log": len(sampled),
            "without_matching_uc": sorted(sampled - known),
        },
        "trust_marker_findings": trust_markers.find_findings(),
    }


def _pct(n: int, d: int) -> str:
    return f"{n:,} / {d:,} ({100 * n / d:.1f} %)" if d else f"{n:,} / 0"


def render(report: dict[str, Any]) -> str:
    m, c = report["main"], report["cat25"]
    n = m["ucs"]
    lines = [
        "Honesty report",
        "==============",
        f"Use cases: {report['ucs']['total']:,} files "
        f"({n:,} main catalogue + {report['ucs']['cat25']:,} in category 25).",
        "All figures below are for the main catalogue; category 25 is on its own line at the end.",
        "",
        "Template text (generated wording, not a description of this search)",
    ]
    for field in TEMPLATE_FIELDS:
        fb = m["fields"][field]
        lines.append(
            f"  {field:<12} template {_pct(fb['template'], fb['present'])} of UCs with the field; "
            f"field present on {fb['present']:,}"
        )
        fams = sorted(fb["families"].items(), key=lambda kv: (-kv[1], kv[0]))
        lines.append("               by pattern: " + ", ".join(f"{k} {v:,}" for k, v in fams))
        if fb["skeleton_only"]:
            lines.append(
                f"               not counted: {fb['skeleton_only']:,} more whose opening sentence is "
                f"shared by {SKELETON_MIN}+ UCs (no named pattern; needs a look)"
            )
    lines.append(f"  any of the five fields templated: {_pct(m['any_template_field'], n)}")

    ge = m["ge"]
    lines += [
        "",
        "Other generated text",
        f"  grandmaExplanation ending shared by {GE_MIN_REPEATS}+ UCs: "
        f"{_pct(ge['stock_ending'], ge['present'])}",
        "    openers: " + ", ".join(f"{k} {v:,}" for k, v in ge["openers"].items()),
        f"  knownFalsePositives with generated items: "
        f"{_pct(m['kfp']['template'], m['kfp']['present'])}",
        f"  detailedImplementation with text repeated in {DI_MIN_REPEATS}+ UCs: "
        f"{_pct(m['di']['template'], m['di']['present'])}",
        "",
        "Status and reviewer",
        "  status: "
        + ", ".join(f"{k} {v:,}" for k, v in sorted(m["status"].items(), key=lambda kv: -kv[1])),
        f"  verified: {m['verified']['total']:,}; with a person's GitHub handle and a date: "
        f"{m['verified']['person_and_date']:,}",
        "  reviewer: "
        + ", ".join(
            f"{k} {m['reviewer_class'].get(k, 0):,}" for k in ("absent", "person", "non_person")
        ),
        f"  most common reviewer values ({len(m['reviewers']):,} distinct):",
    ]
    for value, count in sorted(m["reviewers"].items(), key=lambda kv: (-kv[1], kv[0]))[
        :TOP_REVIEWERS
    ]:
        lines.append(f"    {count:>6,}  {value}")

    lines += [
        "",
        "Tested against data",
        f"  UCs with samples/UC-*/positive.log: {_pct(m['samples'], n)}",
        f"  UCs tested against sample data (sourced sample passed in a current recorded run): "
        f"{_pct(m['tested'], n)}",
    ]
    orphans = report["sample_dirs"]["without_matching_uc"]
    if orphans:
        lines.append(f"  sample dirs with no matching UC: {', '.join(orphans)}")

    escu = m["escu"]
    lines += [
        "",
        "Splunk Security Content (ESCU)",
        f"  UCs whose SPL uses an ESCU macro: {_pct(escu['any_macro'], n)}",
        "    " + ", ".join(f"{k} {v:,}" for k, v in sorted(escu["macros"].items())),
        f"  UCs with a research.splunk.com reference: {escu['research_reference']:,}",
        "",
        "Public text (hard-coded use-case counts, 'curated' / 'production-ready' wording)",
    ]
    findings = report["trust_marker_findings"]
    for f in findings:
        lines.append(f"  {f['file']}:{f['line']}  {f['kind']}: {f['text']!r}")
    if not findings:
        lines.append("  none")

    msg = report.get("messages") or {}
    lines += [
        "",
        "Troubleshooting messages",
        f"  total message sidecars: {msg.get('count', 0):,}",
    ]
    if msg.get("byRung"):
        lines.append(
            "  by verification rung: "
            + ", ".join(f"{k} {v:,}" for k, v in sorted(msg["byRung"].items()))
        )
    c_any = c["any_template_field"]
    lines += [
        "",
        "Category 25 (personal / hobbyist easter egg; reported only, never changed)",
        f"  {c['ucs']:,} UCs; any template field {_pct(c_any, c['ucs'])}; "
        f"verified {c['verified']['total']:,}; samples {c['samples']:,}; tested {c['tested']:,}",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m splunk_uc honesty-report",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    args = parser.parse_args(argv)
    report = build_report()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        sys.stdout.write(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
