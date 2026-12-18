"""Tests for ``tools/build/release_notes.py`` (the SPA release-notes modal)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

from build import release_notes as rn  # noqa: E402

CHANGELOG = """# Changelog

## [Unreleased]

### Added

- Not released yet.

## [2.0.0] - 2026-12-18

### Removed

- **The old tool.** Moved to [FOCUS](https://example.com/focus) and
  documented in [`docs/x.md`](docs/x.md).
  - First sub-point with `code`.
  - Second sub-point that wraps
    onto a second line.
- Plain item with <tags> & ampersands.

### Fixed

A short paragraph.

## [1.1.0] - 2026-07-04

### Added

- Feature.

## [1.0.1] - 2026-07-01

### Fixed

- Bug.

## [1.0.0] - 2026-06-01

### Added

- First.
"""


def test_render_marks_major_minor_and_patch_and_formats_dates() -> None:
    out = rn.render(CHANGELOG)
    assert (
        '<span class="rn-version-tag major">2.0.0</span><span class="rn-version-date">December 18, 2026</span>'
        in out
    )
    assert '<span class="rn-version-tag minor">1.1.0</span>' in out
    assert '<span class="rn-version-tag patch">1.0.1</span>' in out
    assert '<span class="rn-version-tag major">1.0.0</span>' in out
    assert "Not released yet" not in out


def test_render_converts_inline_markdown_and_nested_items() -> None:
    out = rn.render(CHANGELOG)
    assert (
        '<li><strong>The old tool.</strong> Moved to <a href="https://example.com/focus" '
        'target="_blank" rel="noopener">FOCUS</a> and documented in <code>docs/x.md</code>.'
        "<ul><li>First sub-point with <code>code</code>.</li>"
        "<li>Second sub-point that wraps onto a second line.</li></ul></li>"
    ) in out
    assert "<li>Plain item with &lt;tags&gt; &amp; ampersands.</li>" in out
    assert '<h3 class="rn-section-title">Fixed</h3>\n<p>A short paragraph.</p>' in out
    assert out.rstrip().endswith("Full history in CHANGELOG.md</a></p>")


def test_render_keeps_only_the_latest_releases() -> None:
    out = rn.render(CHANGELOG, limit=2)
    assert "2.0.0" in out and "1.1.0" in out
    assert "1.0.1" not in out


def test_inject_replaces_only_the_marked_block() -> None:
    page = f"<html>{rn.BEGIN}\nSTALE-BLOCK\n{rn.END}</html>"
    out = rn.inject(page, CHANGELOG, limit=1)
    assert out.startswith(f'<html>{rn.BEGIN}\n    <div class="rn-version">')
    assert out.endswith(f"\n{rn.END}</html>")
    assert "STALE-BLOCK" not in out
    assert rn.inject("<html></html>", CHANGELOG) == "<html></html>"


def test_the_real_changelog_leads_with_the_current_version() -> None:
    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    out = rn.render((REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert (
        out.startswith('    <div class="rn-version"><span class="rn-version-tag ')
        and f">{version}</span>" in out.splitlines()[0]
    )
