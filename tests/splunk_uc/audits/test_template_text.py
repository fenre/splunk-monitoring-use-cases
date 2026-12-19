"""``audit-template-text`` fails on generator wording and passes hand-written text."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from splunk_uc.audits import template_text


def _write(root: Path, category: str, uc: dict[str, object]) -> None:
    folder = root / category
    folder.mkdir(parents=True)
    (folder / f"UC-{uc['id']}.json").write_text(json.dumps(uc), encoding="utf-8")


@pytest.fixture
def content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(template_text, "CONTENT", tmp_path)
    return tmp_path


def test_hand_written_text_passes(content: Path) -> None:
    _write(
        content,
        "cat-01-server-compute",
        {
            "id": "1.1.1",
            "description": "Finds Linux hosts whose CPU averaged above 90 percent for an hour.",
            "evidence": "After deployment, retain the saved-search definition.",
        },
    )
    assert template_text.find_findings() == []
    assert template_text.main(["--check"]) == 0


def test_generator_text_fails(content: Path) -> None:
    _write(
        content,
        "cat-01-server-compute",
        {
            "id": "1.1.2",
            "exclusions": "Covers the detection logic documented for 'Thing' only.",
            "description": "Monitors UC-1.1.2 over `the scheduled window`.",
        },
    )
    fields = {f["field"] for f in template_text.find_findings()}
    assert fields == {"exclusions", "description"}
    assert template_text.main(["--check"]) == 1
    assert template_text.main([]) == 0


def test_category_25_is_not_checked(content: Path) -> None:
    _write(
        content,
        "cat-25-personal-hobbyist-monitoring",
        {"id": "25.1.1", "description": "Monitors UC-25.1.1 over `the scheduled window`."},
    )
    assert template_text.find_findings() == []
