"""A use case is tested against sample data only while its recorded passing
run still matches the current SPL and fixture files."""

from __future__ import annotations

import json
from pathlib import Path

from splunk_uc import _sample_results as sr


def _setup(root: Path, passed: bool = True, origin: str = "captured") -> str:
    sample = root / "samples" / "UC-1.1.1"
    sample.mkdir(parents=True)
    (sample / "manifest.yaml").write_text(f'uc_id: "1.1.1"\norigin: "{origin}"\n')
    (sample / "positive.log").write_text("event\n")
    spl = "index=os sourcetype=syslog"
    rec = {"passed": passed, "fingerprint": sr.fingerprint(spl, sample)}
    (root / "data").mkdir()
    (root / "data" / "sample-test-results.json").write_text(json.dumps({"results": {"UC-1.1.1": rec}}))
    return spl


def test_current_passing_run_counts(tmp_path: Path) -> None:
    spl = _setup(tmp_path)
    assert sr.tested_ids(tmp_path, {"1.1.1": spl}) == {"1.1.1"}


def test_failed_run_does_not_count(tmp_path: Path) -> None:
    spl = _setup(tmp_path, passed=False)
    assert sr.tested_ids(tmp_path, {"1.1.1": spl}) == set()


def test_changed_spl_or_sample_clears_the_claim(tmp_path: Path) -> None:
    spl = _setup(tmp_path)
    assert sr.tested_ids(tmp_path, {"1.1.1": spl + " | head 1"}) == set()
    (tmp_path / "samples" / "UC-1.1.1" / "negative.log").write_text("other\n")
    assert sr.tested_ids(tmp_path, {"1.1.1": spl}) == set()


def test_missing_results_file_means_nothing_tested(tmp_path: Path) -> None:
    assert sr.tested_ids(tmp_path, {"1.1.1": "x"}) == set()


def test_written_sample_does_not_count(tmp_path: Path) -> None:
    spl = _setup(tmp_path, origin="synthetic")
    assert sr.tested_ids(tmp_path, {"1.1.1": spl}) == set()
