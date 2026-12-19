"""Map messages against Splunk_TA_nix in external/ without copying add-on regex."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any


def _find_nix_ta(repo_root: Path) -> Path | None:
    ext = repo_root / "external"
    if not ext.is_dir():
        return None
    for candidate in ext.iterdir():
        if not candidate.is_dir():
            continue
        name = candidate.name
        if name.startswith("Splunk_TA_nix") or name == "Splunk_TA_nix":
            return candidate
    return None


def _read_conf_snippets(app_root: Path, *names: str) -> str:
    chunks: list[str] = []
    default = app_root / "default"
    for name in names:
        path = default / name
        if path.is_file():
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks)


def try_map_nix_ta(messages_root: Path, *, repo_root: Path) -> int:
    app = _find_nix_ta(repo_root)
    if app is None:
        print("Splunk_TA_nix not found under external/ — skipping ta-mapped updates.")
        return 0
    version = "unknown"
    for part in app.name.split("-"):
        if re.match(r"^\d", part):
            version = part
            break
    props = _read_conf_snippets(app, "props.conf")
    transforms = _read_conf_snippets(app, "transforms.conf")
    eventtypes = _read_conf_snippets(app, "eventtypes.conf")
    tags = _read_conf_snippets(app, "tags.conf")
    accepts_sshd_session = "sshd-session" in transforms or "sshd-session" in props
    today = date.today().isoformat()
    updated = 0
    for path in messages_root.rglob("*.json"):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("source", {}).get("service") != "sshd":
            continue
        source_ref = {
            "repository": "file://external/Splunk_TA_nix",
            "file": "default/transforms.conf",
            "retrieved": today,
        }
        evidence = {
            "addon": {
                "name": "Splunk_TA_nix",
                "splunkbaseId": 833,
                "version": version,
            },
            "distributionFamily": "debian-ubuntu-authlog",
            "recorded": today,
            "sourceRef": source_ref,
            "notes": (
                "Static review of add-on conf names only; no regex copied. "
                f"sshd-session referenced: {accepts_sshd_session}."
            ),
        }
        if accepts_sshd_session:
            doc["verificationRung"] = "ta-mapped"
            re_obj = doc.setdefault("rungEvidence", {})
            re_obj["ta-mapped"] = [evidence]
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        updated += 1
    return updated