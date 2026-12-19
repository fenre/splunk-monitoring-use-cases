#!/usr/bin/env python3
"""Claim consistency report (never fails): two cheap checks that list use
cases whose text may claim more than the SPL or the sources support.

* ``threshold_without_logic``: ``description`` or ``implementation`` mentions
  a threshold or an alert, but the SPL has no ``where``, no comparison and no
  anomaly or outlier command.
* ``unrelated_reference``: a reference whose domain names nothing the use
  case is about. A domain counts as related when its name (or a known product
  alias) appears in the title, app, data sources, SPL, description or
  implementation or compliance mappings, or when it is a Splunk, standards,
  regulator, government, code-hosting or well-known threat-research site.

Both are heuristics for a person to review; nothing is changed. Category 25
is not checked. The lists go to ``reports/claim-consistency.json``.

Usage::

    PYTHONPATH=src python3 -m splunk_uc audit-claim-consistency
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from splunk_uc.audits._uc_walk import REPO, iter_uc_sidecars

OUT = REPO / "reports" / "claim-consistency.json"
SKIPPED_CATEGORY = "cat-25-"

CLAIM_RE = re.compile(
    r"\b(?:thresholds?|exceed(?:s|ed|ing)?|crosses|breach(?:es)?|alert(?:s|ing)? (?:when|if)"
    r"|(?:above|below|more than|less than|over|under) \d)",
    re.IGNORECASE,
)
SPL_LOGIC_RE = re.compile(
    r"\|\s*where\b|[<>]=?|!=|\b(?:anomalydetection|anomalousvalue|outlier|predict|"
    r"apply|detect\w*|threshold\w*)\b",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(r"\b(?:no|not|without|never)\b", re.IGNORECASE)
SPLUNK_FILTER_MACRO_RE = re.compile(r"`[A-Za-z0-9_]+_filter`")

GENERIC_DOMAIN_SUFFIXES = (
    "splunk.com",
    "splunkbase.com",
    "mitre.org",
    "nist.gov",
    "iso.org",
    "ietf.org",
    "rfc-editor.org",
    "cisecurity.org",
    "owasp.org",
    "first.org",
    "cve.org",
    "europa.eu",
    "legislation.gov.uk",
    ".gov",
    ".mil",
    "github.com",
    "github.io",
    "pcisecuritystandards.org",
    "nerc.com",
    "aicpa-cima.com",
    "isa.org",
    "iec.ch",
    "ico.org.uk",
    "legislation.gov.au",
    "thedfirreport.com",
    "mandiant.com",
    "redcanary.com",
    "any.run",
    "malpedia.caad.fkie.fraunhofer.de",
    "web.archive.org",
)
GOVERNMENT_HOST_RE = re.compile(r"\.(?:gov|gob|gouv|govt|gv)\.[a-z]{2}$")
#: Domain name -> words that also mean the use case is about that vendor.
DOMAIN_ALIASES: dict[str, tuple[str, ...]] = {
    "microsoft": (
        "windows",
        "azure",
        "entra",
        "defender",
        "sysmon",
        "office 365",
        "o365",
        "m365",
        "sentinel",
        "exchange",
        "sharepoint",
        "teams",
        "intune",
        "active directory",
        "hyper-v",
        "sql server",
        "powershell",
        "wineventlog",
        "iis",
    ),
    "amazon": ("aws", "cloudtrail", "guardduty"),
    "google": ("gcp", "google", "workspace", "chrome", "kubernetes"),
    "cisco": (
        "meraki",
        "umbrella",
        "duo",
        "thousandeyes",
        "webex",
        "ise",
        "asa",
        "firepower",
        "appdynamics",
        "catalyst",
        "nexus",
        "ios",
        "secure",
        "talos",
    ),
    "redhat": ("red hat", "rhel", "openshift", "linux"),
    "kernel": ("linux",),
    "vmware": ("vsphere", "esxi", "vcenter", "nsx", "horizon"),
    "broadcom": ("vmware", "vsphere", "esxi", "symantec"),
    "elastic": ("elasticsearch", "kibana"),
    "atlassian": ("jira", "confluence", "bitbucket"),
    "man7": ("linux",),
    "freedesktop": ("linux", "systemd", "journald"),
    "goharbor": ("harbor",),
}


def _uc_text(uc: dict[str, Any]) -> str:
    parts = [
        str(uc.get(k) or "")
        for k in ("title", "app", "dataSources", "spl", "description", "implementation")
    ]
    for entry in uc.get("compliance") or []:
        if isinstance(entry, dict):
            parts.append(str(entry.get("regulation") or ""))
    return re.sub(r"[^a-z0-9 ]+", "", " ".join(parts).lower())


def _spl_texts(uc: dict[str, Any]) -> str:
    parts = [str(uc.get("spl") or ""), str(uc.get("cimSpl") or "")]
    for variant in uc.get("splVariants") or []:
        if isinstance(variant, dict):
            parts.append(str(variant.get("spl") or ""))
    return "\n".join(parts)


def threshold_finding(uc: dict[str, Any]) -> dict[str, str] | None:
    spl = _spl_texts(uc)
    if not spl.strip() or SPL_LOGIC_RE.search(spl) or SPLUNK_FILTER_MACRO_RE.search(spl):
        return None
    for field in ("description", "implementation"):
        text = str(uc.get(field) or "")
        for m in CLAIM_RE.finditer(text):
            if NEGATION_RE.search(text[max(0, m.start() - 20) : m.start()]):
                continue
            start = max(0, m.start() - 60)
            return {"field": field, "phrase": text[start : m.end() + 60].strip()}
    return None


def _domain_label(host: str) -> str:
    parts = [p for p in host.lower().split(".") if p]
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "gov", "ac", "net"):
        return parts[-3]
    return parts[-2] if len(parts) >= 2 else host


def reference_findings(uc: dict[str, Any]) -> list[dict[str, str]]:
    text = _uc_text(uc)
    compact = text.replace(" ", "")
    out: list[dict[str, str]] = []
    for ref in uc.get("references") or []:
        url = ref.get("url") if isinstance(ref, dict) else None
        if not isinstance(url, str) or not url.startswith("http"):
            continue
        host = (urlparse(url).hostname or "").lower()
        if (
            not host
            or GOVERNMENT_HOST_RE.search(host)
            or any(
                host == s.lstrip(".") or host.endswith(s if s.startswith(".") else f".{s}")
                for s in GENERIC_DOMAIN_SUFFIXES
            )
        ):
            continue
        label = _domain_label(host)
        words = (label, *DOMAIN_ALIASES.get(label, ()))
        if any(w.replace(" ", "") in compact for w in words if len(w) >= 3):
            continue
        out.append({"url": url, "domain": host})
    return out


def collect() -> dict[str, Any]:
    threshold: list[dict[str, str]] = []
    references: list[dict[str, str]] = []
    checked = 0
    for path, uc in iter_uc_sidecars():
        if path.parent.name.startswith(SKIPPED_CATEGORY):
            continue
        checked += 1
        uc_id = f"UC-{uc.get('id', path.stem.removeprefix('UC-'))}"
        t = threshold_finding(uc)
        if t:
            threshold.append({"id": uc_id, **t})
        for r in reference_findings(uc):
            references.append({"id": uc_id, **r})
    return {
        "checked": checked,
        "threshold_without_logic": threshold,
        "unrelated_reference": references,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m splunk_uc audit-claim-consistency",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--out", type=Path, default=OUT, help="Where to write the lists")
    parser.add_argument("--no-write", action="store_true", help="Print counts only")
    args = parser.parse_args(argv)
    report = collect()
    if not args.no_write:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    refs = report["unrelated_reference"]
    print(
        f"audit-claim-consistency (report only): {report['checked']:,} use cases; "
        f"{len(report['threshold_without_logic']):,} mention a threshold or alert with no "
        f"threshold logic in the SPL; {len(refs):,} references "
        f"({len({r['id'] for r in refs}):,} use cases) on a domain the use case does not name"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
