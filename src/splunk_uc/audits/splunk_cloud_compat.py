#!/usr/bin/env python3
"""Audit catalog SPL for Splunk Cloud (Victoria / Classic) compatibility.

The audit scans every UC ``q`` / ``qs`` field in ``catalog.json`` for
patterns known to fail Splunk Cloud vetting. Most are warnings; SPL can
often be rewritten, but sometimes represents an intentional on-prem
pattern.

Exit status
-----------
- 0 — no fail-level findings (warnings allowed unless ``--strict``)
- 1 — a fail-level finding, or ``--strict`` + any warning
- 2 — unexpected error

Output
------
Always writes ``docs/splunk-cloud-compat.md``. CI can also upload
``test-results/splunk-cloud-compat.json`` as a machine-readable artefact.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
# Per ADR-0009, dist/catalog.json is the SSOT-authoritative copy. The
# legacy project-root catalog.json is being retired in P1 step 5c. We
# read from dist/ and fall back to the project-root copy only while
# the legacy artefact is still in the tree (one transition release).
CATALOG_PATH_PRIMARY = REPO_ROOT / "dist" / "catalog.json"
CATALOG_PATH_LEGACY = REPO_ROOT / "catalog.json"


def _resolve_catalog_path() -> Path | None:
    """Pick the SSOT catalog if present, else fall back to legacy."""
    if CATALOG_PATH_PRIMARY.exists():
        return CATALOG_PATH_PRIMARY
    if CATALOG_PATH_LEGACY.exists():
        return CATALOG_PATH_LEGACY
    return None


DOC_OUT = REPO_ROOT / "docs" / "splunk-cloud-compat.md"
JSON_OUT = REPO_ROOT / "test-results" / "splunk-cloud-compat.json"


# ---------------------------------------------------------------------- SPL rules
@dataclass(frozen=True)
class SplRule:
    id: str
    severity: str  # "fail" | "warn" | "info"
    pattern: re.Pattern[str]
    description: str
    remediation: str


SPL_RULES: list[SplRule] = [
    SplRule(
        id="CLOUD-SPL-001",
        severity="fail",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*runshellscript\b"),
        description="`| runshellscript` is an internal command not allowed in Splunk Cloud.",
        remediation="Move shell logic to a scripted input or an alert action.",
    ),
    SplRule(
        id="CLOUD-SPL-002",
        severity="fail",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*script\b"),
        description="`| script` invokes scripted lookups; Cloud requires the lookup to be allow-listed.",
        remediation="Replace with a KV-store lookup or a vendor-provided TA that ships the scripted lookup.",
    ),
    SplRule(
        id="CLOUD-SPL-003",
        severity="fail",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*crawl\b"),
        description="`| crawl` has been removed from Splunk Enterprise and is not available in Cloud.",
        remediation="Enumerate sources via ``| metadata type=sourcetypes`` / ``type=hosts`` instead.",
    ),
    SplRule(
        id="CLOUD-SPL-004",
        severity="warn",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*dbxquery\b"),
        description="`| dbxquery` requires Splunk DB Connect, which may not be present in every Cloud tenant.",
        remediation="Gate with a feature check, or pre-index the data via DB Connect inputs.",
    ),
    SplRule(
        id="CLOUD-SPL-005",
        severity="warn",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*sendemail\b"),
        description="`| sendemail` is deprecated; Cloud admins should use the built-in email alert action instead.",
        remediation="Configure the email action in `alert_actions.conf` (or the UI) rather than in SPL.",
    ),
    SplRule(
        id="CLOUD-SPL-006",
        severity="warn",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*rest\s+[^|]*(?:http|splunk_server_group)"),
        description="`| rest` to external URIs or non-standard server groups can be blocked by Cloud egress controls.",
        remediation="Query only local REST endpoints (no `http*` arg) or use a federated search head.",
    ),
    SplRule(
        id="CLOUD-SPL-007",
        severity="info",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*collect\b"),
        description="`| collect` writes to a summary index. Cloud allows it, but the target index must be provisioned.",
        remediation="Ensure the summary index referenced by `index=` is created in the tenant.",
    ),
    SplRule(
        id="CLOUD-SPL-008",
        severity="warn",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*loadjob\b"),
        description="`| loadjob` with a hardcoded sid is not portable across Cloud shards.",
        remediation='Use saved-search scheduling + `| loadjob savedsearch="app:user:name"` or summary indexing.',
    ),
    SplRule(
        id="CLOUD-SPL-009",
        severity="warn",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*map\b(?![^|]*\bmaxsearches\s*=)"),
        description="`| map` fans out subsearches without a `maxsearches=` cap; Cloud enforces tight subsearch quotas.",
        remediation="Rewrite using `stats` or `mvexpand` when possible, or add `maxsearches=N` to the map command.",
    ),
    SplRule(
        id="CLOUD-SPL-010",
        severity="info",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*multisearch\b"),
        description="`| multisearch` is supported but can be rewritten to `| union` for clarity.",
        remediation="Prefer `| union` unless you specifically need the multisearch scheduler behaviour.",
    ),
    SplRule(
        id="CLOUD-SPL-011",
        severity="fail",
        pattern=re.compile(r"(?i)(?<![a-z_])\|\s*outputcsv\s+[^|]*\.\./"),
        description="`| outputcsv` pointing outside the app's lookups/ directory is blocked in Cloud.",
        remediation="Write only to plain filenames; Splunk resolves them under `$SPLUNK_HOME/etc/apps/<app>/lookups/`.",
    ),
]


# ---------------------------------------------------------------------- findings
@dataclass
class Finding:
    rule_id: str
    severity: str
    location: str  # "UC-1.1.1" or "splunk-apps/app/default/inputs.conf:14"
    context: str
    message: str
    remediation: str


# ---------------------------------------------------------------------- SPL scan
def audit_spl() -> tuple[list[Finding], int]:
    catalog_path = _resolve_catalog_path()
    if catalog_path is None:
        raise FileNotFoundError(
            "Cannot find catalog.json in dist/ or project root. "
            "Run `make build` (or `python3 tools/build/build.py --out dist`) first."
        )
    with catalog_path.open("r", encoding="utf-8") as fh:
        cat = json.load(fh)
    findings: list[Finding] = []
    total_ucs = 0
    for cat_entry in cat.get("DATA", []):
        for sc in cat_entry.get("s", []):
            for uc in sc.get("u", []):
                total_ucs += 1
                uc_id = uc.get("i") or ""
                for field in ("q", "qs"):
                    spl = uc.get(field) or ""
                    if not spl:
                        continue
                    for rule in SPL_RULES:
                        for m in rule.pattern.finditer(spl):
                            ctx = spl[max(0, m.start() - 20) : m.end() + 20].replace("\n", " ")
                            findings.append(
                                Finding(
                                    rule_id=rule.id,
                                    severity=rule.severity,
                                    location=f"UC-{uc_id} ({field})",
                                    context=ctx.strip(),
                                    message=rule.description,
                                    remediation=rule.remediation,
                                )
                            )
    return findings, total_ucs


# ---------------------------------------------------------------------- report
def render_report(spl_findings: list[Finding], total_ucs: int) -> str:
    def count_by_sev(findings: list[Finding]) -> dict[str, int]:
        out = {"fail": 0, "warn": 0, "info": 0}
        for f in findings:
            out[f.severity] = out.get(f.severity, 0) + 1
        return out

    spl_by_sev = count_by_sev(spl_findings)
    uc_with_any = len({f.location.split(" ")[0] for f in spl_findings})

    lines = [
        "# Splunk Cloud compatibility audit",
        "",
        "Auto-generated by `python3 -m splunk_uc audit-splunk-cloud-compat`. Do not edit by hand.",
        "",
        "## Summary",
        "",
        f"- UCs audited: **{total_ucs:,}**",
        f"- UCs with at least one finding: **{uc_with_any}**  "
        f"(fail={spl_by_sev['fail']}, warn={spl_by_sev['warn']}, info={spl_by_sev['info']})",
        "",
        "## Severity legend",
        "",
        "| Severity | Meaning |",
        "| -------- | ------- |",
        "| **fail** | Will be rejected by AppInspect / Splunk Cloud vetting. Must be fixed before ship. |",
        "| **warn** | May be rejected depending on tenant policy; likely needs remediation. |",
        "| **info** | Works in Cloud but has operational caveats (e.g. requires pre-provisioned index). |",
        "",
        "## Rule catalog",
        "",
        "| Rule | Severity | Description |",
        "| ---- | -------- | ----------- |",
    ]
    for spl_rule in SPL_RULES:
        lines.append(f"| {spl_rule.id} | {spl_rule.severity} | {spl_rule.description} |")

    def _fmt_ctx(s: str) -> str:
        # GitHub-flavoured markdown: inside a table cell, literal `|` must be
        # escaped even when wrapped in backticks. `&#124;` renders cleanly.
        return s.replace("|", "&#124;")[:80]

    if spl_findings:
        lines.extend(
            [
                "",
                "## SPL findings (top 50 by UC ID)",
                "",
                "| UC | Rule | Severity | Context |",
                "| -- | ---- | -------- | ------- |",
            ]
        )
        shown = sorted(spl_findings, key=lambda f: f.location)[:50]
        for f in shown:
            lines.append(f"| {f.location} | {f.rule_id} | {f.severity} | `{_fmt_ctx(f.context)}` |")
        if len(spl_findings) > 50:
            lines.append(
                f"\n_…and {len(spl_findings) - 50} more. See `test-results/splunk-cloud-compat.json` for the full set._"
            )
    else:
        lines.append("\n_No SPL-level findings._\n")
    return "\n".join(lines)


# ---------------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict", action="store_true", help="Exit non-zero on warnings (fail-level always fails)."
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Do not write the markdown/json outputs (CI dry-run).",
    )
    args = parser.parse_args(argv)

    if _resolve_catalog_path() is None:
        print(
            "catalog.json missing in dist/ and project root — "
            "run `make build` (or `python3 tools/build/build.py --out dist`) first.",
            file=sys.stderr,
        )
        return 2

    spl_findings, total_ucs = audit_spl()

    if not args.no_write:
        DOC_OUT.parent.mkdir(parents=True, exist_ok=True)
        DOC_OUT.write_text(render_report(spl_findings, total_ucs), "utf-8")
        print(f"Wrote {DOC_OUT}")

        JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
        with JSON_OUT.open("w", encoding="utf-8") as fh:
            json.dump(
                {
                    "total_ucs": total_ucs,
                    "spl_findings": [f.__dict__ for f in spl_findings],
                },
                fh,
                indent=2,
            )
        print(f"Wrote {JSON_OUT}")

    fails = sum(1 for f in spl_findings if f.severity == "fail")
    warns = sum(1 for f in spl_findings if f.severity == "warn")
    infos = sum(1 for f in spl_findings if f.severity == "info")
    print(f"Findings: fail={fails}, warn={warns}, info={infos}")

    if fails > 0:
        return 1
    if args.strict and warns > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
