"""Tests for ``splunk_uc.audits.splunk_cloud_compat``.

The audit surfaces SPL patterns known to fail Splunk Cloud vetting.

This file walks a representative cross-section of the rule catalogue
end-to-end against a hermetic ``tmp_path`` ``catalog.json``, asserts
severity tallies surface correctly, and exercises every documented
exit-code branch.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from splunk_uc.audits import splunk_cloud_compat as audit


# --------------------------------------------------------------------- #
# rule-catalog sanity
# --------------------------------------------------------------------- #


def test_spl_rules_have_unique_ids() -> None:
    ids = [r.id for r in audit.SPL_RULES]
    assert len(set(ids)) == len(ids), f"duplicate SPL rule ids: {ids}"


def test_spl_rule_severities_are_known() -> None:
    for r in audit.SPL_RULES:
        assert r.severity in {"fail", "warn", "info"}, r


@pytest.mark.parametrize(
    "rule_id,sample_spl,should_match",
    [
        ("CLOUD-SPL-001", "search foo | runshellscript x", True),
        ("CLOUD-SPL-001", "search foo | rest x", False),
        ("CLOUD-SPL-002", "search foo | script bar", True),
        ("CLOUD-SPL-003", "search foo | crawl /etc", True),
        ("CLOUD-SPL-004", "search foo | dbxquery x", True),
        ("CLOUD-SPL-005", "search foo | sendemail x", True),
        ("CLOUD-SPL-006", "search foo | rest http://x", True),
        ("CLOUD-SPL-006", "search foo | rest /services/x", False),
        ("CLOUD-SPL-007", "search foo | collect index=summary", True),
        ("CLOUD-SPL-008", "search foo | loadjob 1234", True),
        ("CLOUD-SPL-009", "search foo | map search='bar'", True),
        (
            "CLOUD-SPL-009",
            "search foo | map maxsearches=10 search='bar'",
            False,
        ),
        ("CLOUD-SPL-010", "search foo | multisearch", True),
        ("CLOUD-SPL-011", "search foo | outputcsv ../escape.csv", True),
        ("CLOUD-SPL-011", "search foo | outputcsv safe.csv", False),
    ],
)
def test_spl_rule_patterns_match_documented_examples(
    rule_id: str, sample_spl: str, should_match: bool
) -> None:
    rule = next(r for r in audit.SPL_RULES if r.id == rule_id)
    hits = list(rule.pattern.finditer(sample_spl))
    if should_match:
        assert hits, f"{rule_id} did not match: {sample_spl!r}"
    else:
        assert not hits, f"{rule_id} false-positive on: {sample_spl!r}"


# --------------------------------------------------------------------- #
# hermetic catalog fixture
# --------------------------------------------------------------------- #


@pytest.fixture
def hermetic_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Path]:
    """Point the audit at a hermetic catalogue.

    Returns the rooted paths that tests need to seed.
    """

    repo = tmp_path
    dist = repo / "dist"
    docs = repo / "docs"
    test_results = repo / "test-results"
    for d in (dist, docs, test_results):
        d.mkdir(parents=True)

    monkeypatch.setattr(audit, "REPO_ROOT", repo)
    monkeypatch.setattr(audit, "CATALOG_PATH_PRIMARY", dist / "catalog.json")
    monkeypatch.setattr(audit, "CATALOG_PATH_LEGACY", repo / "catalog.json")
    monkeypatch.setattr(audit, "DOC_OUT", docs / "splunk-cloud-compat.md")
    monkeypatch.setattr(
        audit, "JSON_OUT", test_results / "splunk-cloud-compat.json"
    )
    return {
        "repo": repo,
        "dist": dist,
        "docs": docs,
        "test_results": test_results,
    }


def _write_catalog(env: dict[str, Path], ucs: list[dict]) -> Path:
    """Write a minimal catalog.json with the given UC entries.

    Each UC dict needs keys ``i``, ``q``, ``qs`` (any may be omitted /
    blank).
    """

    payload = {
        "DATA": [
            {
                "s": [
                    {"u": ucs},
                ]
            }
        ]
    }
    path = env["dist"] / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# --------------------------------------------------------------------- #
# _resolve_catalog_path
# --------------------------------------------------------------------- #


def test_resolve_catalog_prefers_primary(hermetic_env: dict[str, Path]) -> None:
    primary = hermetic_env["dist"] / "catalog.json"
    primary.write_text("{}", encoding="utf-8")
    legacy = hermetic_env["repo"] / "catalog.json"
    legacy.write_text("{}", encoding="utf-8")
    assert audit._resolve_catalog_path() == primary


def test_resolve_catalog_falls_back_to_legacy(
    hermetic_env: dict[str, Path],
) -> None:
    legacy = hermetic_env["repo"] / "catalog.json"
    legacy.write_text("{}", encoding="utf-8")
    assert audit._resolve_catalog_path() == legacy


def test_resolve_catalog_returns_none_when_neither_exists(
    hermetic_env: dict[str, Path],
) -> None:
    assert audit._resolve_catalog_path() is None


# --------------------------------------------------------------------- #
# audit_spl
# --------------------------------------------------------------------- #


def test_audit_spl_raises_when_catalog_missing(
    hermetic_env: dict[str, Path],
) -> None:
    with pytest.raises(FileNotFoundError):
        audit.audit_spl()


def test_audit_spl_returns_no_findings_for_clean_catalog(
    hermetic_env: dict[str, Path],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[
            {"i": "1.1.1", "q": "index=os | stats count", "qs": ""},
            {"i": "1.1.2", "q": "search _internal | head 10", "qs": ""},
        ],
    )
    findings, total = audit.audit_spl()
    assert total == 2
    assert findings == []


def test_audit_spl_surfaces_fail_rule(
    hermetic_env: dict[str, Path],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[
            {
                "i": "9.9.9",
                "q": "search foo | runshellscript bad.sh",
                "qs": "",
            }
        ],
    )
    findings, total = audit.audit_spl()
    assert total == 1
    assert len(findings) == 1
    assert findings[0].rule_id == "CLOUD-SPL-001"
    assert findings[0].severity == "fail"
    assert findings[0].location == "UC-9.9.9 (q)"
    assert "runshellscript" in findings[0].context.lower()


def test_audit_spl_scans_both_q_and_qs_fields(
    hermetic_env: dict[str, Path],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[
            {
                "i": "1.1.1",
                "q": "| crawl /etc",
                "qs": "| dbxquery x",
            }
        ],
    )
    findings, _ = audit.audit_spl()
    locations = {f.location for f in findings}
    assert "UC-1.1.1 (q)" in locations
    assert "UC-1.1.1 (qs)" in locations


# --------------------------------------------------------------------- #
# render_report
# --------------------------------------------------------------------- #


def test_render_report_summary_includes_counts() -> None:
    spl = [
        audit.Finding(
            rule_id="CLOUD-SPL-001",
            severity="fail",
            location="UC-1.1.1 (q)",
            context="runshellscript",
            message="msg",
            remediation="rem",
        ),
        audit.Finding(
            rule_id="CLOUD-SPL-007",
            severity="info",
            location="UC-1.1.2 (q)",
            context="collect",
            message="msg",
            remediation="rem",
        ),
    ]
    out = audit.render_report(spl, total_ucs=5)
    assert "UCs audited: **5**" in out
    assert "SPL findings" in out
    assert "Severity legend" in out
    assert "Rule catalog" in out


def test_render_report_handles_empty_inputs() -> None:
    out = audit.render_report([], total_ucs=0)
    assert "UCs audited: **0**" in out
    assert "_No SPL-level findings._" in out


def test_render_report_truncates_spl_findings_above_50() -> None:
    spl = [
        audit.Finding(
            rule_id="CLOUD-SPL-007",
            severity="info",
            location=f"UC-1.{i:03d}.1 (q)",
            context="collect",
            message="msg",
            remediation="rem",
        )
        for i in range(60)
    ]
    out = audit.render_report(spl, total_ucs=60)
    assert "…and 10 more" in out


def test_render_report_escapes_pipe_in_context() -> None:
    """GitHub-flavoured-markdown tables require ``|`` escape inside
    backticks. The audit must turn raw ``|`` into ``&#124;``."""

    finding = audit.Finding(
        rule_id="CLOUD-SPL-001",
        severity="fail",
        location="UC-9.9.9 (q)",
        context="[a] | b | c",
        message="msg",
        remediation="rem",
    )
    out = audit.render_report([finding], total_ucs=1)
    assert "&#124;" in out
    # The raw '|' inside the context must be gone (after substitution).
    # We allow other '|' in the markdown table machinery itself.
    table_line = next(
        (line for line in out.splitlines() if "UC-9.9.9" in line), None
    )
    assert table_line is not None
    # Drop the markdown column separators by splitting on them
    cells = table_line.split("|")
    context_cell = cells[-2]  # second-to-last cell holds the context
    assert "|" not in context_cell.replace("`", "")


# --------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------- #


def test_main_returns_two_when_catalog_missing(
    hermetic_env: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = audit.main([])
    err = capsys.readouterr().err
    assert rc == 2
    assert "catalog.json missing" in err


def test_main_returns_zero_for_clean_catalog_and_writes_outputs(
    hermetic_env: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[{"i": "1.1.1", "q": "index=os | stats count"}],
    )
    rc = audit.main([])
    out = capsys.readouterr().out
    assert rc == 0
    assert audit.DOC_OUT.exists()
    assert audit.JSON_OUT.exists()
    assert "Findings: fail=0, warn=0, info=0" in out


def test_main_returns_one_when_fail_finding_present(
    hermetic_env: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[{"i": "1.1.1", "q": "| runshellscript x"}],
    )
    rc = audit.main([])
    assert rc == 1


def test_main_strict_returns_one_on_warn_only(
    hermetic_env: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[{"i": "1.1.1", "q": "| dbxquery foo"}],  # severity=warn
    )
    rc_default = audit.main([])
    capsys.readouterr()
    rc_strict = audit.main(["--strict"])
    assert rc_default == 0
    assert rc_strict == 1


def test_main_no_write_does_not_create_outputs(
    hermetic_env: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_catalog(
        hermetic_env,
        ucs=[{"i": "1.1.1", "q": "index=os | stats count"}],
    )
    rc = audit.main(["--no-write"])
    assert rc == 0
    assert not audit.DOC_OUT.exists()
    assert not audit.JSON_OUT.exists()
