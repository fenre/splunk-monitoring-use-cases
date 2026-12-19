"""Static templates for troubleshooting message pages."""

from __future__ import annotations

import json
from typing import Any

from . import _helpers as h


def render_html(msg: dict[str, Any], *, ctx: h.RenderContext) -> str:
    mid = h.escape(msg.get("id", ""))
    meaning = h.escape(msg.get("meaning", ""))
    impact = h.escape(msg.get("impact", ""))
    rung = h.escape(msg.get("verificationRung", ""))
    kind = h.escape(msg.get("sourceKind", ""))
    fmt = h.escape(msg.get("messageFormat", ""))
    css = h.escape(ctx.asset_styles or "assets/page.css")
    title = f"Message {mid}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{title} · {h.escape(ctx.site_short)}</title>
<link rel="stylesheet" href="/{css}"/>
<link rel="alternate" type="application/json" href="index.json"/>
<link rel="alternate" type="text/markdown" href="message.md"/>
</head>
<body>
<main>
<h1>{title}</h1>
<p class="meta">Verification: {rung} · Source kind: {kind}</p>
<h2>Log format</h2>
<pre>{fmt}</pre>
<h2>Meaning</h2>
<p>{meaning}</p>
<h2>Impact</h2>
<p>{impact}</p>
<p><a href="{h.escape(ctx.site_url)}/message-lookup.html">Paste another line</a></p>
</main>
</body>
</html>
"""


def render_index_json(msg: dict[str, Any], *, ctx: h.RenderContext) -> dict[str, Any]:
    mid = msg.get("id", "")
    return {
        "id": mid,
        "meaning": msg.get("meaning"),
        "impact": msg.get("impact"),
        "verificationRung": msg.get("verificationRung"),
        "sourceKind": msg.get("sourceKind"),
        "messageFormat": msg.get("messageFormat"),
        "matchPattern": msg.get("matchPattern"),
        "source": msg.get("source"),
        "splunkMappings": msg.get("splunkMappings"),
        "catalogueVersion": ctx.version,
        "markdown": f"/message/{mid}/message.md",
    }


def render_markdown_twin(msg: dict[str, Any], *, ctx: h.RenderContext) -> str:
    mid = msg.get("id", "")
    lines = [
        f"# Message {mid}",
        "",
        f"Catalogue-version: {ctx.version}",
        "",
        f"**Verification:** {msg.get('verificationRung')}  ",
        f"**Source kind:** {msg.get('sourceKind')}",
        "",
        "## Log format",
        "",
        "```text",
        msg.get("messageFormat", ""),
        "```",
        "",
        "## Meaning",
        "",
        msg.get("meaning", ""),
        "",
        "## Impact",
        "",
        msg.get("impact", ""),
        "",
    ]
    return "\n".join(lines) + "\n"