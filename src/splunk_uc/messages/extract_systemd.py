"""Extract systemd catalog entries into message JSON sidecars."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from splunk_uc.messages._http import fetch_text

_SYSTEMD_CATALOG_URL = (
    "https://raw.githubusercontent.com/systemd/systemd/{tag}/catalog/systemd.catalog.in"
)
_DEFAULT_TAG = "v257"


def _catalog_to_match_pattern(body: str) -> str:
    """Turn @FIELD@ placeholders into a loose regex for client matching."""
    parts: list[str] = []
    for chunk in re.split(r"(@[A-Z0-9_]+@)", body):
        if chunk.startswith("@") and chunk.endswith("@"):
            parts.append(r".+?")
        else:
            parts.append(re.escape(chunk))
    pat = "".join(parts).strip()
    pat = re.sub(r"\\\s+", r"\\s+", pat)
    return pat[:2000] if len(pat) > 2000 else pat


def parse_catalog(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    blocks = re.split(r"\n-- ([0-9a-f]{32})\n", text)
    if blocks and blocks[0].startswith("#"):
        blocks = blocks[1:]
    for i in range(0, len(blocks) - 1, 2):
        msg_id = blocks[i].strip()
        body = blocks[i + 1].strip()
        if not msg_id or not body:
            continue
        fields: dict[str, str] = {}
        lines = body.splitlines()
        idx = 0
        while idx < len(lines) and ":" in lines[idx] and not lines[idx].startswith(" "):
            key, _, val = lines[idx].partition(":")
            fields[key.strip()] = val.strip()
            idx += 1
        narrative = "\n".join(lines[idx:]).strip()
        subject = fields.get("Subject", "")
        entries.append(
            {
                "messageId": msg_id,
                "subject": subject,
                "definedBy": fields.get("Defined-By", ""),
                "documentation": fields.get("Documentation", ""),
                "body": narrative,
            }
        )
    return entries


def message_from_catalog_entry(
    entry: dict[str, Any],
    *,
    systemd_tag: str,
    today: str,
) -> dict[str, Any]:
    msg_id_hex = entry["messageId"]
    stable = f"systemd-{msg_id_hex[:8]}"
    subject = entry["subject"]
    body = entry["body"]
    format_line = subject or body.split("\n", 1)[0][:200]
    source_ref = {
        "repository": "https://github.com/systemd/systemd",
        "tag": systemd_tag,
        "file": "catalog/systemd.catalog.in",
        "catalogMessageId": msg_id_hex,
        "url": "https://systemd.io/CATALOG",
        "retrieved": today,
    }
    vendor_guidance: list[dict[str, Any]] = []
    if body:
        vendor_guidance.append(
            {
                "summary": body[:800],
                "sourceRef": {**source_ref},
            }
        )
    return {
        "id": stable,
        "source": {
            "product": "linux",
            "service": "systemd",
            "vendor": "systemd",
            "component": "systemd",
            "programNames": ["systemd", "systemd-journald", "(sd-daemon)"],
            "aliases": [],
        },
        "sourceKind": "upstream-source",
        "sourceVersion": systemd_tag.lstrip("v"),
        "versionNotes": f"MESSAGE_ID {msg_id_hex} in catalog at tag {systemd_tag}.",
        "sourceRef": source_ref,
        "messageFormat": format_line,
        "matchPattern": _catalog_to_match_pattern(format_line),
        "messageId": msg_id_hex,
        "ecsEventCode": msg_id_hex,
        "meaning": subject or format_line,
        "normalOperation": {"value": "unknown"},
        "impact": (
            "Journal catalog entry; impact depends on which unit logged this MESSAGE_ID."
        ),
        "textSource": "vendor-quote",
        "possibleCauses": [],
        "vendorGuidance": vendor_guidance,
        "actions": [],
        "splunkMappings": [],
        "verificationRung": "sourced",
        "rungEvidence": {
            "sourced": {"sourceRef": source_ref, "recorded": today},
        },
        "relatedUseCases": [],
        "relatedPaths": [],
        "lastChecked": today,
    }


def write_systemd_messages(
    out_root: Path,
    *,
    tag: str = _DEFAULT_TAG,
) -> int:
    today = date.today().isoformat()
    text = fetch_text(_SYSTEMD_CATALOG_URL.format(tag=tag))
    entries = parse_catalog(text)
    component_dir = out_root / "linux" / "systemd"
    component_dir.mkdir(parents=True, exist_ok=True)
    import json

    count = 0
    for entry in entries:
        doc = message_from_catalog_entry(entry, systemd_tag=tag, today=today)
        path = component_dir / f"{doc['id']}.json"
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        count += 1
    return count