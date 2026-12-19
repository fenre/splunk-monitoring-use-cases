"""Emit /message/<id>/ pages and /api/v1/messages/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .parse_content import Catalog
from .templates import _helpers as h
from .templates import message as t_message


def _write_json(path: Path, obj: Any, *, reproducible: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        obj,
        indent=2,
        ensure_ascii=False,
        sort_keys=reproducible,
        separators=(",", ": ") if reproducible else None,
    )
    path.write_text(text + "\n", encoding="utf-8")


def render(catalog: Catalog, out_dir: Path, *, reproducible: bool = False) -> None:
    messages = getattr(catalog, "messages", None) or []
    if not messages:
        return
    version_path = catalog.project_root / "VERSION"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else "0.0.0"
    ctx = h.RenderContext(version=version)
    if reproducible:
        messages = sorted(messages, key=lambda m: m.get("id", ""))

    api_dir = out_dir / "api" / "v1" / "messages"
    api_dir.mkdir(parents=True, exist_ok=True)
    index_list: list[dict[str, Any]] = []
    lookup: list[dict[str, Any]] = []

    for msg in messages:
        mid = str(msg.get("id", ""))
        if not mid:
            continue
        msg_dir = out_dir / "message" / mid
        msg_dir.mkdir(parents=True, exist_ok=True)
        (msg_dir / "index.html").write_text(
            t_message.render_html(msg, ctx=ctx),
            encoding="utf-8",
        )
        twin = t_message.render_index_json(msg, ctx=ctx)
        _write_json(msg_dir / "index.json", twin, reproducible=reproducible)
        (msg_dir / "message.md").write_text(
            t_message.render_markdown_twin(msg, ctx=ctx),
            encoding="utf-8",
        )
        index_list.append(
            {
                "id": mid,
                "component": msg.get("source", {}).get("component"),
                "verificationRung": msg.get("verificationRung"),
                "json": f"/message/{mid}/index.json",
                "html": f"/message/{mid}/index.html",
            }
        )
        src = msg.get("source") or {}
        lookup.append(
            {
                "id": mid,
                "matchPattern": msg.get("matchPattern"),
                "programNames": src.get("programNames") or [],
                "aliases": src.get("aliases") or [],
                "verificationRung": msg.get("verificationRung"),
                "sourceKind": msg.get("sourceKind"),
            }
        )

    _write_json(api_dir / "index.json", {"messages": index_list, "count": len(index_list)}, reproducible=reproducible)
    _write_json(api_dir / "lookup-patterns.json", {"patterns": lookup}, reproducible=reproducible)