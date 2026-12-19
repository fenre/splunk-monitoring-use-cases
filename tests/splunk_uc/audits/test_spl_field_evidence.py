"""splStatus=verified evidence: the SPL field walk and the add-on vocabulary."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from splunk_uc.audits import spl_field_evidence as audit
from splunk_uc.audits._spl_fields import walk_spl
from splunk_uc.audits.spl_field_evidence import (
    Definition,
    Vocabulary,
    assess,
    load_vocabulary,
    with_spl_status,
)


def _vocab() -> Vocabulary:
    return Vocabulary(
        sourcetypes={
            "demo:events": [
                Definition("TA-demo", "demo:events", frozenset({"user", "action", "bytes"}))
            ],
            "demo:legacy": [
                Definition("TA-demo", "demo:legacy", frozenset({"user"}), "demo:events")
            ],
            "syslog": [Definition("TA-demo", "syslog", frozenset({"user"}))],
        },
        sources={"demo:audit": [Definition("TA-demo", "demo:audit", frozenset({"actor"}))]},
        apps=1,
    )


class TestWalk:
    def test_fields_created_by_eval_are_not_raw(self) -> None:
        walk = walk_spl(
            "index=x sourcetype=demo:events\n| eval mb=bytes/1024\n| where mb > 5\n| stats sum(mb) by user"
        )
        assert walk.refs == {"bytes", "user"}
        assert not walk.opaque

    def test_rename_and_lookup_outputs(self) -> None:
        walk = walk_spl(
            "sourcetype=a\n| rename src_ip AS src\n| lookup assets ip AS src OUTPUT owner\n"
            "| stats count by owner"
        )
        assert walk.refs == {"src_ip"}

    def test_base_search_terms(self) -> None:
        walk = walk_spl("index=x sourcetype=a action=blocked user IN (a, b)\n| stats count")
        assert walk.refs == {"action", "user"}

    def test_chart_over_and_by(self) -> None:
        assert walk_spl("sourcetype=a\n| chart count over host by status").refs == {
            "host",
            "status",
        }

    def test_stops_at_first_transforming_command(self) -> None:
        walk = walk_spl("sourcetype=a\n| stats count by user\n| where count > 5\n| eval x=nothing")
        assert walk.refs == {"user"}

    @pytest.mark.parametrize(
        ("spl", "reason"),
        [
            ("`demo_index` sourcetype=a\n| stats count by user", "macro"),
            ("| tstats count where index=x by host", "generating:tstats"),
            ("sourcetype=a [search sourcetype=b | fields user]\n| stats count", "subsearch"),
            ("sourcetype=a\n| join user [search sourcetype=b]\n| stats count", "subsearch"),
            ("sourcetype=a\n| foreach * [eval x=1]\n| stats count", "subsearch"),
            ("sourcetype=a\n| kv\n| stats count", "command:kv"),
        ],
    )
    def test_constructs_it_does_not_follow_are_opaque(self, spl: str, reason: str) -> None:
        assert reason in walk_spl(spl).opaque


class TestAssess:
    def test_verified_when_every_field_is_defined(self) -> None:
        verdict = assess(
            {"spl": 'index=x sourcetype="demo:events" action=blocked\n| stats count by user'},
            _vocab(),
        )
        assert verdict.status == "verified"
        assert verdict.apps == ["TA-demo"]
        assert verdict.fields == ["action", "user"]

    def test_missing_field(self) -> None:
        verdict = assess({"spl": "sourcetype=demo:events\n| stats count by dest"}, _vocab())
        assert verdict.status == "missing"
        assert verdict.missing == ["dest"]

    def test_source_stanza_adds_fields(self) -> None:
        spl = 'sourcetype=demo:events source="demo:audit"\n| stats count by actor, user'
        assert assess({"spl": spl}, _vocab()).status == "verified"

    def test_renamed_sourcetype_never_verifies(self) -> None:
        verdict = assess({"spl": "sourcetype=demo:legacy\n| stats count by user"}, _vocab())
        assert verdict.status == "uncovered"
        assert "renames demo:legacy to demo:events" in verdict.detail

    def test_generic_sourcetype_never_counts(self) -> None:
        verdict = assess({"spl": "sourcetype=syslog\n| stats count by user"}, _vocab())
        assert verdict.status == "uncovered"
        assert "no add-on defines syslog" in verdict.detail

    def test_only_builtin_fields(self) -> None:
        assert (
            assess({"spl": "sourcetype=demo:events\n| stats count by host"}, _vocab()).status
            == "no-fields"
        )

    def test_opaque(self) -> None:
        verdict = assess(
            {"spl": "sourcetype=demo:events `filter`\n| stats count by user"}, _vocab()
        )
        assert verdict.status == "opaque"
        assert verdict.detail == "macro"

    def test_not_assessed(self) -> None:
        assert assess({}, _vocab()).status == "not-assessed"
        assert assess({"spl": "index=x\n| stats count by user"}, _vocab()).status == "not-assessed"


class TestWithSplStatus:
    def test_placed_before_wave(self) -> None:
        out = with_spl_status({"id": "1.1.1", "title": "T", "wave": "crawl"}, "verified")
        assert list(out) == ["id", "title", "splStatus", "wave"]

    def test_appended_without_wave_and_replaced_in_place(self) -> None:
        assert list(with_spl_status({"id": "1.1.1"}, "verified")) == ["id", "splStatus"]
        out = with_spl_status({"id": "1.1.1", "splStatus": "example", "wave": "walk"}, "verified")
        assert list(out) == ["id", "splStatus", "wave"]
        assert out["splStatus"] == "verified"


class TestLoadVocabulary:
    def test_source_patterns_are_skipped(self, tmp_path: Path) -> None:
        path = tmp_path / "vocab.json"
        app = {
            "app": "TA-demo",
            "sourcetypes": {"Demo:Events": {"fields": {"user": ["extract"]}, "renamedTo": "demo"}},
            "sources": {
                "/var/log/demo.log": {"fields": {"a": ["extract"]}},
                "...demo*": {"fields": {}},
            },
        }
        path.write_text(json.dumps({"apps": [app]}), encoding="utf-8")
        vocab = load_vocabulary(path)
        assert vocab.sourcetypes["demo:events"][0].renamed_to == "demo"
        assert list(vocab.sources) == ["/var/log/demo.log"]

    def test_empty_vocabulary_is_an_error(self, tmp_path: Path) -> None:
        path = tmp_path / "vocab.json"
        path.write_text(json.dumps({"apps": []}), encoding="utf-8")
        with pytest.raises(ValueError):
            load_vocabulary(path)

    def test_committed_vocabulary_records_windows_renames(self) -> None:
        vocab = load_vocabulary()
        assert vocab.apps >= 20
        renames = {d.renamed_to for d in vocab.sourcetypes["wineventlog:security"]}
        assert renames == {"WinEventLog"}


class TestMain:
    def _run(
        self,
        monkeypatch: pytest.MonkeyPatch,
        sidecars: list[tuple[Path, dict[str, Any]]],
        *argv: str,
    ) -> int:
        def _iter() -> Iterator[tuple[Path, dict[str, Any]]]:
            yield from sidecars

        monkeypatch.setattr(audit, "load_vocabulary", _vocab)
        monkeypatch.setattr(audit, "iter_uc_sidecars", _iter)
        return audit.main(list(argv))

    def test_check_fails_on_a_stale_verified_mark(self, monkeypatch: pytest.MonkeyPatch) -> None:
        good = {
            "id": "1.1.1",
            "splStatus": "verified",
            "spl": "sourcetype=demo:events\n| stats count by user",
        }
        stale = {
            "id": "1.1.2",
            "splStatus": "verified",
            "spl": "sourcetype=demo:events\n| stats count by dest",
        }
        assert self._run(monkeypatch, [(Path("a.json"), good)], "--check") == 0
        assert (
            self._run(monkeypatch, [(Path("a.json"), good), (Path("b.json"), stale)], "--check")
            == 1
        )

    def test_write_marks_new_verified_searches(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        sidecar = {
            "id": "1.1.3",
            "spl": "sourcetype=demo:events\n| stats count by user",
            "wave": "crawl",
        }
        path = tmp_path / "UC-1.1.3.json"
        assert self._run(monkeypatch, [(path, sidecar)], "--write") == 0
        written = json.loads(path.read_text(encoding="utf-8"))
        assert list(written) == ["id", "spl", "splStatus", "wave"]
        assert written["splStatus"] == "verified"
