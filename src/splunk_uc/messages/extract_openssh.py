"""Extract OpenSSH log format strings from openssh-portable source tags."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from splunk_uc.messages._http import fetch_text

_OPENSSH_RAW = "https://raw.githubusercontent.com/openssh/openssh-portable/{tag}/{path}"
_TAGS = ("V_9_6_P1", "V_9_9_P1", "V_10_2_P1")
_SOURCE_FILES = (
    "auth.c",
    "session.c",
    "auth2.c",
    "auth2-chall.c",
    "auth2-passwd.c",
    "auth2-pubkey.c",
    "servconf.c",
    "sshd.c",
    "log.c",
)

_LOG_RE = re.compile(
    r"\b(?:logit|error|fatal|verbose|do_log2)\s*\(\s*"
    r'(?:"((?:[^"\\]|\\.)*)"|'
    r'level,\s*"(%[^"]*)"|'
    r'[^,]+,\s*"((?:[^"\\]|\\.)*)")',
)


def _format_to_match_pattern(fmt: str) -> str:
    out = []
    i = 0
    while i < len(fmt):
        if fmt[i : i + 2] == "%." and i + 2 < len(fmt) and fmt[i + 2].isdigit():
            j = i + 2
            while j < len(fmt) and fmt[j].isdigit():
                j += 1
            if j < len(fmt) and fmt[j] in "diouxX":
                out.append(r".+?")
                i = j + 1
                continue
        if fmt[i] == "%" and i + 1 < len(fmt):
            spec = fmt[i + 1]
            if spec in "diouxX":
                out.append(r"\d+")
            elif spec in "s":
                out.append(r".+?")
            elif spec == "%":
                out.append("%")
            else:
                out.append(re.escape("%" + spec))
            i += 2
            continue
        out.append(re.escape(fmt[i]))
        i += 1
    return "".join(out)[:2000]


def _stable_id(tag: str, path: str, line: int, fmt: str) -> str:
    tag_slug = re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")
    h = hashlib.sha256(f"{tag}:{path}:{line}:{fmt}".encode()).hexdigest()[:10]
    return f"openssh-{tag_slug}-{h}"


def _process_names_for_tag(tag: str) -> tuple[list[str], list[str], str]:
    """Return program names, aliases, versionNotes from release documentation."""
    notes = f"Portable OpenSSH tag {tag}."
    programs = ["sshd"]
    aliases: list[str] = []
    if tag >= "V_9_8":
        aliases.append("sshd-session")
    if tag >= "V_10_0":
        aliases.append("sshd-auth")
        notes += " 10.0+ may tag some auth-phase messages as sshd-auth."
    return programs, aliases, notes


def extract_strings(tag: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for path in _SOURCE_FILES:
        try:
            text = fetch_text(_OPENSSH_RAW.format(tag=tag, path=path))
        except Exception:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if "logit" not in line and "error" not in line and "fatal" not in line:
                if "do_log2" not in line and "verbose" not in line:
                    continue
            for m in _LOG_RE.finditer(line):
                fmt = next(g for g in m.groups() if g)
                fmt = fmt.encode().decode("unicode_escape") if "\\" in fmt else fmt
                if len(fmt) < 8 or fmt.endswith(("because ", "because not ")):
                    continue
                found.append(
                    {
                        "format": fmt,
                        "file": path,
                        "line": lineno,
                        "tag": tag,
                    }
                )
    return found


def message_from_string(hit: dict[str, Any], *, today: str) -> dict[str, Any]:
    tag = hit["tag"]
    fmt = hit["format"]
    programs, aliases, version_notes = _process_names_for_tag(tag)
    stable = _stable_id(tag, hit["file"], hit["line"], fmt)
    source_ref = {
        "repository": "https://github.com/openssh/openssh-portable",
        "tag": tag,
        "file": hit["file"],
        "line": hit["line"],
        "url": "https://man.openbsd.org/sshd.8",
        "retrieved": today,
    }
    return {
        "id": stable,
        "source": {
            "product": "linux",
            "service": "sshd",
            "vendor": "OpenBSD",
            "component": "openssh",
            "programNames": programs,
            "aliases": aliases,
        },
        "sourceKind": "upstream-source",
        "sourceVersion": tag.replace("_", ".").strip("V").replace("P", "p"),
        "versionNotes": version_notes,
        "sourceRef": source_ref,
        "messageFormat": fmt,
        "matchPattern": _format_to_match_pattern(fmt),
        "meaning": f"OpenSSH server log format: {fmt}",
        "normalOperation": {"value": "unknown"},
        "impact": "Depends on surrounding auth or session context; see OpenSSH documentation.",
        "textSource": "sourced",
        "possibleCauses": [],
        "vendorGuidance": [
            {
                "summary": "See the sshd manual for authentication and logging behaviour.",
                "sourceRef": {
                    "url": "https://man.openbsd.org/sshd.8",
                    "retrieved": today,
                },
            }
        ],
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


def write_openssh_messages(out_root: Path) -> int:
    today = date.today().isoformat()
    component_dir = out_root / "linux" / "openssh"
    component_dir.mkdir(parents=True, exist_ok=True)
    seen_ids: set[str] = set()
    count = 0
    for tag in _TAGS:
        for hit in extract_strings(tag):
            doc = message_from_string(hit, today=today)
            if doc["id"] in seen_ids:
                continue
            seen_ids.add(doc["id"])
            path = component_dir / f"{doc['id']}.json"
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            count += 1
    return count