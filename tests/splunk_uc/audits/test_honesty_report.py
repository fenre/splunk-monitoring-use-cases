"""Tests for ``python -m splunk_uc honesty-report``."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from splunk_uc.audits import honesty_report  # noqa: E402
from splunk_uc.audits._template_fingerprints import field_template_families  # noqa: E402


def test_classify_reviewer() -> None:
    assert honesty_report.classify_reviewer(None) == "absent"
    assert honesty_report.classify_reviewer("  ") == "absent"
    assert honesty_report.classify_reviewer("@fenre") == "person"
    assert honesty_report.classify_reviewer("fenre") == "person"
    for fake in (
        "Compliance SME Panel",
        "catalog-team",
        "@splunk-monitoring-use-cases",
        "N/A",
        "agent-handcraft-2026-04-29",
        "@nis2-evidence-pack-maintainers",
        "Claude (anthropic)",
    ):
        assert honesty_report.classify_reviewer(fake) == "non_person", fake


def test_template_families_flag_generated_text() -> None:
    uc = {
        "id": "5.14.1",
        "description": (
            "Monitors Check Failures anomalies for UC-5.14.1 with window `the scheduled window` "
            "on `index=proxy` sourcetype `haproxy:http`. Mapped to keywords HAProxy, Backend "
            "for dashboard routing."
        ),
        "evidence": (
            'Saved search `operations_haproxy` (UC-5.14.1), SOC dashboard panel "Ops", and '
            "weekly export to `index=audit_evidence` sourcetype=csv:ops_controls."
        ),
        "exclusions": "Covers the detection logic documented for 'HAProxy' only.",
        "controlTest": {
            "positiveScenario": "UC-5.14.1 positive (HAProxy, Backend): ingest synthetic events.",
            "negativeScenario": "Variant 6 confirms zero alert rows.",
        },
    }
    families = field_template_families(uc)
    assert set(families) == {"description", "evidence", "exclusions", "controlTest"}
    assert {"self_ref", "scheduled_window", "keyword_routing"} <= set(families["description"])
    assert {"uc_skeleton", "variant_n"} <= set(families["controlTest"])


def test_controltest_citing_its_own_id_is_not_flagged_by_itself() -> None:
    hand_written = {
        "id": "21.3.33",
        "controlTest": {
            "positiveScenario": "In an isolated index, ingest six HL7 messages and confirm UC-21.3.33 alerts.",
            "negativeScenario": "Ingest one message and confirm no alert.",
        },
    }
    replay = {
        "id": "21.3.34",
        "controlTest": {
            "positiveScenario": "Replay sample `hl7:message` events matching `*` into `index=healthcare`.",
            "negativeScenario": "Replay benign `hl7:message` traffic.",
        },
    }
    assert field_template_families(hand_written) == {}
    assert field_template_families(replay) == {"controlTest": ["replay_sample"]}


def test_hand_written_text_is_not_flagged() -> None:
    uc = {
        "id": "1.1.1",
        "description": (
            "Finds Linux hosts whose CPU averaged above 90 percent for 60 minutes, "
            "unlike the related UC-1.1.10 which watches load average."
        ),
        "evidence": "After deployment, retain the saved-search definition and dispatch history.",
        "controlTest": {
            "positiveScenario": "Place six cpu events at 91-96 percent.",
            "negativeScenario": "",
        },
    }
    assert field_template_families(uc) == {}


def test_report_counts_every_sidecar() -> None:
    report = honesty_report.build_report()
    files = len(list((REPO_ROOT / "content").glob("cat-*/UC-*.json")))
    assert report["ucs"]["total"] == files
    assert report["ucs"]["main"] + report["ucs"]["cat25"] == files
    assert "Honesty report" in honesty_report.render(report)
