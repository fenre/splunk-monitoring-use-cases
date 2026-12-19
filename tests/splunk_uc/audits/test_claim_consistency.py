"""``audit-claim-consistency`` lists claims the SPL or sources do not support, and never fails."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from splunk_uc.audits import claim_consistency as cc


def test_threshold_claim_without_spl_logic_is_listed() -> None:
    uc = {
        "spl": "index=net | timechart span=1h sum(changes) by prefix",
        "implementation": "Alert when changes exceed 3x the weekly baseline.",
    }
    finding = cc.threshold_finding(uc)
    assert finding is not None
    assert finding["field"] == "implementation"


def test_threshold_claim_with_where_is_not_listed() -> None:
    uc = {
        "spl": "index=net | stats count by host | where count > 10",
        "description": "Lists hosts above the threshold.",
    }
    assert cc.threshold_finding(uc) is None


def test_alert_on_any_match_is_not_a_threshold_claim() -> None:
    uc = {
        "spl": 'index=aws eventName="DeleteTable"',
        "implementation": "Save as a real-time alert on matching events.",
    }
    assert cc.threshold_finding(uc) is None


def test_reference_on_unnamed_domain_is_listed() -> None:
    uc = {
        "title": "BGP path change trending",
        "app": "Cisco ThousandEyes App for Splunk",
        "references": [
            {"url": "https://docs.thousandeyes.com/x"},
            {"url": "https://docs.splunk.com/Documentation"},
            {"url": "https://www.ripe.net/analyse"},
            {"url": "https://learn.microsoft.com/windows"},
        ],
    }
    domains = [f["domain"] for f in cc.reference_findings(uc)]
    assert domains == ["www.ripe.net", "learn.microsoft.com"]


def test_product_alias_counts_as_related() -> None:
    uc = {
        "title": "Windows logon failures",
        "references": [{"url": "https://learn.microsoft.com/x"}],
    }
    assert cc.reference_findings(uc) == []


def test_main_writes_lists_and_exits_zero(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "cat-05-network"
    folder.mkdir()
    (folder / "UC-5.9.9.json").write_text(
        json.dumps(
            {
                "id": "5.9.9",
                "spl": "index=net | timechart count",
                "implementation": "Alert when the count exceeds 10.",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("splunk_uc.audits._uc_walk.CONTENT", tmp_path)
    out = tmp_path / "report.json"
    assert cc.main(["--out", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert [f["id"] for f in report["threshold_without_logic"]] == ["UC-5.9.9"]


def test_negated_threshold_is_not_a_claim() -> None:
    uc = {
        "spl": "index=net | timechart count",
        "description": "Shows the trend and applies no threshold.",
    }
    assert cc.threshold_finding(uc) is None
