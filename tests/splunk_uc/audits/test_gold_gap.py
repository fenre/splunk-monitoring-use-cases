"""Unit tests for ``splunk_uc.audits.gold_gap``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from splunk_uc.audits import gold_gap, gold_profile, gold_profile_v2

EXEMPLAR = gold_gap.CONTENT_DIR / "cat-01-server-compute" / "UC-1.1.1.json"


def _exemplar() -> dict[str, Any]:
    return json.loads(EXEMPLAR.read_text(encoding="utf-8"))


@pytest.fixture
def fake_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    content = tmp_path / "content"
    for mod in (gold_gap, gold_profile, gold_profile_v2):
        monkeypatch.setattr(mod, "REPO_ROOT", tmp_path)
        monkeypatch.setattr(mod, "CONTENT_DIR", content)
    return content


def _write(content: Path, cat: str, uc: dict[str, Any]) -> Path:
    d = content / cat
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"UC-{uc['id']}.json"
    p.write_text(json.dumps(uc), encoding="utf-8")
    return p


class TestGapKind:
    def test_numbers_collapse_and_prefix_survives(self) -> None:
        assert gold_gap.gap_kind("v2: references has 2 entries (need >= 4)") == (
            "v2: references has N entries"
        )

    def test_no_prefix(self) -> None:
        assert gold_gap.gap_kind("evidence < 30 chars") == "evidence < N chars"


class TestResolveTags:
    def test_models_not_applicable_when_registry_has_none(self) -> None:
        resolved, models_na = gold_gap.resolve_tags(_exemplar())
        assert resolved["equipment"] == ["linux"]
        assert models_na is True
        assert resolved["equipmentModels"] == []

    def test_no_equipment_is_not_waived(self) -> None:
        uc = {"id": "99.1.1", "title": "x", "spl": "| makeresults"}
        resolved, models_na = gold_gap.resolve_tags(uc)
        assert models_na is False
        assert "equipmentModels" not in resolved


class TestAuditFile:
    def test_exemplar_is_full_gold(self) -> None:
        r = gold_gap.audit_file(EXEMPLAR)
        assert r["fullGold"] is True
        assert r["v1Tier"] == "gold"
        assert r["v2Pass"] is True
        assert not [g for g in r["gaps"] if g.startswith("v1:")]

    def test_stripped_exemplar_lists_missing_fields(self, fake_repo: Path) -> None:
        uc = _exemplar()
        for key in ("description", "value", "controlTest", "evidence", "exclusions"):
            uc.pop(key)
        p = _write(fake_repo, "cat-01-server-compute", uc)
        r = gold_gap.audit_file(p)
        assert r["fullGold"] is False
        assert r["v1Tier"] == "none"
        assert "v1: Missing field: description" in r["gaps"]
        assert "v1: Missing field: value" in r["gaps"]
        assert any("controlTest" in g for g in r["gaps"])


class TestMain:
    def test_check_passes_on_exemplar(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert gold_gap.main(["--files", str(EXEMPLAR), "--check"]) == 0
        assert "1 full Gold" in capsys.readouterr().out

    def test_check_fails_and_lists_gaps(
        self, fake_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        uc = _exemplar()
        uc.pop("value")
        _write(fake_repo, "cat-01-server-compute", uc)
        assert gold_gap.main(["--category", "cat-01", "--list", "--check"]) == 1
        out = capsys.readouterr().out
        assert "UC-1.1.1" in out
        assert "Missing field: value" in out

    def test_json_out(self, tmp_path: Path) -> None:
        out = tmp_path / "gap.json"
        assert gold_gap.main(["--files", str(EXEMPLAR), "--out", str(out)]) == 0
        payload = json.loads(out.read_text(encoding="utf-8"))
        assert payload["summary"]["fullGold"] == 1
        assert payload["ucs"][0]["id"] == "1.1.1"

    def test_no_files(self, fake_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        fake_repo.mkdir()
        assert gold_gap.main(["--category", "cat-99"]) == 1
