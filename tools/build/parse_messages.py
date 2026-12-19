"""Load and validate troubleshooting message sidecars."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import jsonschema
    from jsonschema import ValidationError as _SchemaValidationError
except ImportError:
    jsonschema = None  # type: ignore[assignment]
    _SchemaValidationError = Exception  # type: ignore[assignment,misc]

_MESSAGE_SCHEMA: dict[str, Any] | None = None


def _schema(project_root: Path) -> dict[str, Any]:
    global _MESSAGE_SCHEMA
    if _MESSAGE_SCHEMA is None:
        _MESSAGE_SCHEMA = json.loads(
            (project_root / "schemas" / "message.schema.json").read_text(encoding="utf-8")
        )
    return _MESSAGE_SCHEMA


def load_messages(project_root: Path, *, reproducible: bool = False) -> list[dict[str, Any]]:
    root = project_root / "content" / "messages"
    if not root.is_dir():
        return []
    paths = sorted(root.rglob("*.json"))
    if not paths:
        return []
    schema = _schema(project_root)
    messages: list[dict[str, Any]] = []
    errors: list[str] = []
    for path in paths:
        if path.name == "manifest.json":
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        if jsonschema is not None:
            try:
                jsonschema.Draft202012Validator(schema).validate(doc)
            except _SchemaValidationError as exc:
                errors.append(f"{path.relative_to(project_root)}: {exc.message}")
                continue
        doc["_path"] = str(path.relative_to(project_root))
        messages.append(doc)
    if errors:
        raise SystemExit("message schema validation failed:\n  " + "\n  ".join(errors[:20]))
    if reproducible:
        messages.sort(key=lambda m: m.get("id", ""))
    return messages