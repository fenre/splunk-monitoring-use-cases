"""Tests for ``splunk_uc.gates`` — the CI gate list and its runner."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from splunk_uc import _registry, gates

REPO_ROOT = Path(__file__).resolve().parents[2]


def _all_scripts() -> str:
    return "\n".join(gate.script for group in gates.GATES.values() for gate in group)


def test_every_splunk_uc_verb_in_a_gate_is_registered() -> None:
    verbs = set(re.findall(r"python3 -m splunk_uc ([a-z][a-z0-9-]+)", _all_scripts()))
    assert verbs
    missing = sorted(v for v in verbs if _registry.resolve(v) is None)
    assert not missing


def test_every_repo_file_a_gate_runs_exists() -> None:
    paths = set(
        re.findall(r"\b((?:scripts|tools|tests)/[\w./-]+\.(?:py|js|mjs|sh))", _all_scripts())
    )
    assert paths
    missing = sorted(p for p in paths if not (REPO_ROOT / p).is_file())
    assert not missing


def test_ci_runs_every_group() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8"))
    runs = "\n".join(
        step.get("run", "") or "" for job in workflow["jobs"].values() for step in job["steps"]
    )
    for group in gates.GATES:
        assert f"PYTHONPATH=src python3 -m splunk_uc run-gates {group}" in runs, group


def test_gate_names_are_unique() -> None:
    names = [gate.name for group in gates.GATES.values() for gate in group]
    assert len(names) == len(set(names))


def test_runner_runs_every_gate_and_fails_at_the_end(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    marker = tmp_path / "ran"
    monkeypatch.setattr(
        gates,
        "GATES",
        {
            "demo": (
                gates.Gate("first fails", "exit 3"),
                gates.Gate("second still runs", f"touch {marker}"),
            )
        },
    )
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert gates.main(["demo"]) == 1
    assert marker.exists()
    out = capsys.readouterr().out
    assert "::group::first fails" in out
    assert "::error title=first fails::gate failed (exit 3)" in out
    assert "1 of 2 gates failed: first fails" in out
    assert "| second still runs | ok |" in summary.read_text("utf-8")


def test_runner_passes_with_src_on_the_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(
        gates,
        "GATES",
        {"demo": (gates.Gate("imports splunk_uc", "python3 -c 'import splunk_uc.gates'"),)},
    )
    assert gates.main(["demo"]) == 0
    assert "All 1 gates passed." in capsys.readouterr().out


def test_list_prints_the_gates(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(gates, "GATES", {"demo": (gates.Gate("one", "true"),)})
    assert gates.main(["--list"]) == 0
    assert capsys.readouterr().out == "demo:\n  one\n"
