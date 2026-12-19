"""Phase 6: sudo, pam_unix, kernel printk formats from upstream source."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from splunk_uc.messages._http import fetch_text

_SUDO_LOGGING = (
    "https://raw.githubusercontent.com/sudo-project/sudo/main/plugins/sudoers/logging.c"
)
_PAM_FILES = (
    "modules/pam_unix/support.c",
    "modules/pam_unix/pam_unix_sess.c",
    "modules/pam_unix/pam_unix_acct.c",
)
_PAM_RAW = "https://raw.githubusercontent.com/linux-pam/linux-pam/master/{path}"
_KERNEL_PRINTK_RE = re.compile(r'printk\s*\(\s*KERN_\w+\s*,\s*"((?:[^"\\]|\\.)*)"')


def _strings_from_c(text: str, pattern: re.Pattern[str]) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for m in pattern.finditer(line):
            out.append((m.group(1), lineno))
    return out


def _base_message(
    *,
    stable: str,
    component: str,
    service: str,
    fmt: str,
    source_ref: dict[str, Any],
    today: str,
    program_names: list[str],
) -> dict[str, Any]:
    return {
        "id": stable,
        "source": {
            "product": "linux",
            "service": service,
            "vendor": source_ref.get("repository", "upstream"),
            "component": component,
            "programNames": program_names,
            "aliases": [],
        },
        "sourceKind": "upstream-source",
        "sourceVersion": source_ref.get("tag", "main"),
        "sourceRef": source_ref,
        "messageFormat": fmt,
        "matchPattern": re.escape(fmt)[:500],
        "meaning": fmt,
        "normalOperation": {"value": "unknown"},
        "impact": "Depends on session and program context.",
        "textSource": "sourced",
        "possibleCauses": [],
        "vendorGuidance": [],
        "actions": [],
        "splunkMappings": [],
        "verificationRung": "sourced",
        "rungEvidence": {"sourced": {"sourceRef": source_ref, "recorded": today}},
        "relatedUseCases": [],
        "relatedPaths": [],
        "lastChecked": today,
    }


def write_optional_linux_messages(out_root: Path) -> int:
    today = date.today().isoformat()
    count = 0
    import hashlib

    # sudo
    sudo_text = fetch_text(_SUDO_LOGGING)
    sudo_dir = out_root / "linux" / "sudo"
    sudo_dir.mkdir(parents=True, exist_ok=True)
    for fmt, line in _strings_from_c(sudo_text, re.compile(r'"((?:DENIED|Sorry)[^"]*)"')):
        h = hashlib.sha256(f"sudo:{line}:{fmt}".encode()).hexdigest()[:10]
        doc = _base_message(
            stable=f"sudo-{h}",
            component="sudo",
            service="sudo",
            fmt=fmt,
            program_names=["sudo", "sudoedit"],
            today=today,
            source_ref={
                "repository": "https://github.com/sudo-project/sudo",
                "tag": "main",
                "file": "plugins/sudoers/logging.c",
                "line": line,
                "retrieved": today,
            },
        )
        (sudo_dir / f"{doc['id']}.json").write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        count += 1

    # pam_unix — strings containing pam or session in log-related calls
    pam_dir = out_root / "linux" / "pam_unix"
    pam_dir.mkdir(parents=True, exist_ok=True)
    pam_re = re.compile(r'(?:pam_syslog|_log_err|printf)\s*\([^"]*"([^"]{8,200})"')
    for rel in _PAM_FILES:
        text = fetch_text(_PAM_RAW.format(path=rel))
        for fmt, line in _strings_from_c(text, pam_re):
            h = hashlib.sha256(f"pam:{rel}:{line}:{fmt}".encode()).hexdigest()[:10]
            doc = _base_message(
                stable=f"pam-unix-{h}",
                component="pam_unix",
                service="auth",
                fmt=fmt,
                program_names=["pam_unix", "sshd", "su"],
                today=today,
                source_ref={
                    "repository": "https://github.com/linux-pam/linux-pam",
                    "tag": "master",
                    "file": rel,
                    "line": line,
                    "retrieved": today,
                },
            )
            (pam_dir / f"{doc['id']}.json").write_text(
                json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            count += 1

    # kernel — small scoped sample from kernel/printk/printk.c only
    k_text = fetch_text(
        "https://raw.githubusercontent.com/torvalds/linux/master/kernel/printk/printk.c"
    )
    k_dir = out_root / "linux" / "kernel"
    k_dir.mkdir(parents=True, exist_ok=True)
    seen = 0
    for fmt, line in _strings_from_c(k_text, _KERNEL_PRINTK_RE):
        if seen >= 15:
            break
        h = hashlib.sha256(f"k:{line}:{fmt}".encode()).hexdigest()[:10]
        doc = _base_message(
            stable=f"kernel-printk-{h}",
            component="kernel",
            service="syslog",
            fmt=fmt,
            program_names=["kernel"],
            today=today,
            source_ref={
                "repository": "https://github.com/torvalds/linux",
                "tag": "master",
                "file": "kernel/printk/printk.c",
                "line": line,
                "url": "https://docs.kernel.org/core-api/printk-index.html",
                "retrieved": today,
            },
        )
        doc["versionNotes"] = "Kernel printk strings are not KABI; see kernel documentation."
        (k_dir / f"{doc['id']}.json").write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        count += 1
        seen += 1
    return count