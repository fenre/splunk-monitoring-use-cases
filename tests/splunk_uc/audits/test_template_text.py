"""``audit-template-text`` fails on generator wording and passes hand-written text."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from splunk_uc.audits import _template_fingerprints as tf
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


GENERATED_KFP = (
    "1. **Maintenance window on `containers` (UC-3.4.2)** — Planned work for 'Scan' shifts counts.\n\n"
    "2. **Shift handover bursts** — Operator shift changes produce short session spikes.\n\n"
    "3. **Onboarding burst for `trivy:scan`** — First 48h baseline is unstable.\n\n"
    "**Suppression mechanism:** `ops_exception_register.csv` keyed on `host`, `valid_until`."
)


def test_generated_kfp_items_fail_and_strip_keeps_real_items(content: Path) -> None:
    uc = {"id": "3.4.2", "title": "Scan", "knownFalsePositives": GENERATED_KFP}
    _write(content, "cat-03-containers", uc)
    findings = template_text.find_findings()
    assert [f["field"] for f in findings] == ["knownFalsePositives"]
    assert findings[0]["families"] == ["ops_skeleton", "suppression_register"]
    assert tf.strip_kfp_template(uc) == (
        "1. **Shift handover bursts** — Operator shift changes produce short session spikes."
    )


def test_kfp_item_quoting_its_own_title_is_generated() -> None:
    uc = {
        "id": "17.1.1",
        "title": "NAC Authentication Trending",
        "knownFalsePositives": "1. **Rollout** — Clients fail during deployment for "
        "'NAC Authentication Trending'.",
    }
    assert tf.kfp_template_families(uc) == ["quotes_own_title"]


def test_hand_written_suppression_line_passes() -> None:
    uc = {
        "id": "2.3.9",
        "knownFalsePositives": "**Suppression mechanism:** `qemu_process_exceptions.csv` is "
        "exact on `host,entity_key,alert_reason` and requires an approved ticket.",
    }
    assert tf.kfp_template_families(uc) == []


def _di(uc_id: str, extra: str) -> dict[str, object]:
    return {
        "id": uc_id,
        "spl": "index=os | stats count by host",
        "detailedImplementation": "Step 1 — Configure data collection\n"
        "Document the use case in your runbook and assign an owner. "
        f"{extra}\n\n"
        "Step 2 — Create the search\n```spl\nindex=os | stats count by host\n```\n\n"
        "Step 3 — Validate\nVerify field extractions and index permissions.",
    }


def test_repeated_di_sentences_are_found_and_stripped(content: Path) -> None:
    names = [f"{a}{b}" for a in "abcdefghij" for b in "klmnopqrst"]
    ucs = [_di(f"1.1.{n}", f"Collect the {name} counter.") for n, name in enumerate(names, 1)]
    repeated = tf.di_repeated_skeletons(ucs)
    assert tf.di_template_units(ucs[0], repeated) == 2
    assert tf.strip_di_template(ucs[0], repeated) == (
        "Step 1 — Configure data collection\nCollect the ak counter.\n\n"
        "Step 2 — Create the search\n```spl\nindex=os | stats count by host\n```"
    )
    assert template_text.find_findings(ucs[:99]) == []
    assert len(template_text.find_findings(ucs)) == 100


def test_grandma_explanation_ending_shared_by_five_fails() -> None:
    stock = "We keep an eye on it and raise the alarm before real outages start."
    ucs = [{"id": f"1.1.{n}", "grandmaExplanation": f"Thing {n}. {stock}"} for n in range(1, 6)]
    assert template_text.find_findings(ucs[:4]) == []
    findings = template_text.find_findings(ucs)
    assert {f["field"] for f in findings} == {"grandmaExplanation"}
    assert len(findings) == 5


def test_category_25_is_not_checked(content: Path) -> None:
    _write(
        content,
        "cat-25-personal-hobbyist-monitoring",
        {"id": "25.1.1", "description": "Monitors UC-25.1.1 over `the scheduled window`."},
    )
    assert template_text.find_findings() == []
