"""Render the release-notes modal of the catalog SPA from ``CHANGELOG.md``.

The SPA's ``index.html`` carries an empty block between
``<!-- BEGIN RELEASE_NOTES -->`` and ``<!-- END RELEASE_NOTES -->``; the
build fills it with the latest released versions, so ``VERSION`` and
``CHANGELOG.md`` are the only files a release edits.
"""

from __future__ import annotations

import datetime as _dt
import html
import re

BEGIN = "<!-- BEGIN RELEASE_NOTES -->"
END = "<!-- END RELEASE_NOTES -->"
CHANGELOG_URL = "https://github.com/fenre/splunk-monitoring-use-cases/blob/main/CHANGELOG.md"

_VERSION_RE = re.compile(r"^## \[(\d+)\.(\d+)\.(\d+)\] - (\d{4}-\d{2}-\d{2})\s*$")
_INLINE_RE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)")


def _inline(text: str) -> str:
    out: list[str] = []
    pos = 0
    for m in _INLINE_RE.finditer(text):
        out.append(html.escape(text[pos : m.start()], quote=False))
        code, bold, label, href = m.groups()
        if code is not None:
            out.append(f"<code>{html.escape(code, quote=False)}</code>")
        elif bold is not None:
            out.append(f"<strong>{_inline(bold)}</strong>")
        elif href.startswith(("https://", "http://")):
            out.append(
                f'<a href="{html.escape(href)}" target="_blank" rel="noopener">{_inline(label)}</a>'
            )
        else:
            out.append(_inline(label))
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "".join(out)


def _items(lines: list[str]) -> str:
    """Render a section body: ``- `` items with ``  - `` sub-items and wrapped lines."""
    items: list[tuple[list[str], list[list[str]]]] = []
    paragraphs: list[str] = []
    for line in lines:
        if line.startswith("- "):
            items.append(([line[2:]], []))
        elif line.startswith("  - ") and items:
            items[-1][1].append([line[4:]])
        elif line.startswith("  ") and items:
            target = items[-1][1][-1] if items[-1][1] and line.startswith("    ") else items[-1][0]
            target.append(line.strip())
        elif line.strip():
            paragraphs.append(line.strip())
    parts = [f"<p>{_inline(' '.join(paragraphs))}</p>"] if paragraphs else []
    if items:
        lis = []
        for text, subs in items:
            sub = ""
            if subs:
                sub = "<ul>" + "".join(f"<li>{_inline(' '.join(s))}</li>" for s in subs) + "</ul>"
            lis.append(f"        <li>{_inline(' '.join(text))}{sub}</li>")
        parts.append('      <ul class="rn-list">\n' + "\n".join(lis) + "\n      </ul>")
    return "\n".join(parts)


def _releases(changelog: str) -> list[tuple[tuple[int, int, int], str, list[str]]]:
    releases: list[tuple[tuple[int, int, int], str, list[str]]] = []
    current: list[str] | None = None
    for line in changelog.splitlines():
        m = _VERSION_RE.match(line)
        if m:
            current = []
            version = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            releases.append((version, m.group(4), current))
        elif line.startswith("## "):
            current = None
        elif current is not None:
            current.append(line)
    return releases


def render(changelog: str, *, limit: int = 10) -> str:
    """Return the HTML for the latest ``limit`` released versions."""
    releases = _releases(changelog)
    blocks: list[str] = []
    for i, (version, date, body) in enumerate(releases[:limit]):
        previous = releases[i + 1][0] if i + 1 < len(releases) else (0, 0, 0)
        kind = (
            "major"
            if version[0] != previous[0]
            else "minor"
            if version[1] != previous[1]
            else "patch"
        )
        when = _dt.date.fromisoformat(date)
        label = f"{when:%B} {when.day}, {when.year}"
        blocks.append(
            f'    <div class="rn-version"><span class="rn-version-tag {kind}">'
            f"{'.'.join(map(str, version))}</span>"
            f'<span class="rn-version-date">{label}</span></div>'
        )
        sections: list[tuple[str, list[str]]] = []
        for line in body:
            if line.startswith("### "):
                sections.append((line[4:].strip(), []))
            elif sections:
                sections[-1][1].append(line)
        for title, lines in sections:
            content = _items(lines)
            if content:
                blocks.append(
                    '    <div class="rn-section">\n'
                    f'      <h3 class="rn-section-title">{_inline(title)}</h3>\n'
                    f"{content}\n    </div>"
                )
    blocks.append(
        f'    <p class="rn-more"><a href="{CHANGELOG_URL}" target="_blank" rel="noopener">'
        "Full history in CHANGELOG.md</a></p>"
    )
    return "\n".join(blocks)


def inject(page: str, changelog: str, *, limit: int = 10) -> str:
    """Replace the release-notes block of ``page``; pages without the markers are unchanged."""
    start = page.find(BEGIN)
    end = page.find(END, start)
    if start == -1 or end == -1:
        return page
    return page[: start + len(BEGIN)] + "\n" + render(changelog, limit=limit) + "\n" + page[end:]
