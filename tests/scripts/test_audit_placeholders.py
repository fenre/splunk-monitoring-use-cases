"""Unit tests for ``src/splunk_uc/audits/placeholders.py``.

The placeholder audit is a content-quality gate that flags TBD/FIXME
markers, bracketed ``<YOUR_...>`` placeholders, ``example.com`` docs
URLs, and templated stub titles like ``"control theme N"`` inside the
JSON SSOT.

One regression guard rail is pinned here: earlier revisions of the audit
matched ``XX:XXXX`` IPv6 multicast notation and ``CHG-XXXX`` ticket
placeholders as ``literal-tbd`` findings, which is wrong; both are
real operational notation. The tightened regex must not match these
patterns. Conversely, a bare ``TBD`` token in prose must still be caught.

The tests work directly against the module's helper functions and the
in-process ``main()`` entry point — no subprocess overhead needed.
"""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

import pytest

from splunk_uc.audits import placeholders as audit


def test_literal_tbd_regex_rejects_ipv6_multicast() -> None:
    """``ff02::1:ffXX:XXXX`` is real IPv6 notation, not a placeholder.

    Earlier revisions of the audit matched any ``\\bXXX+\\b`` token,
    which fired on Solicited-Node multicast addresses and EUI-64
    patterns inside cat-5 IPv6 use cases. The tightened regex uses
    negative look-around to require non-alphanumeric / non-``: # -``
    surroundings, so address fragments no longer trip the gate.
    """
    samples = [
        "ff02::1:ffXX:XXXX should not match",
        "EUI-64 pattern ::ffXX:XXXX:XXXX is documented",
        "joined ff02::1:ffXX:XXXX from solicited-node multicast",
    ]
    for s in samples:
        assert audit._LITERAL_TBD.search(s) is None, (
            f"audit literal-tbd regex incorrectly matched IPv6 sample: {s!r}"
        )


def test_literal_tbd_regex_rejects_ticket_placeholders() -> None:
    """``CHG-XXXX`` and ``#XXX`` are change-management ticket templates.

    These are the conventional way to refer to "the change ticket the
    operator should fill in" in implementation runbooks. They are
    documented placeholders, not unfinished content, and must not
    fire the audit.
    """
    samples = [
        "annotate as 'expected — CHG-XXXX.' No further action.",
        "approved emergency, ticket #XXX.",
        "raise CHG-XXXX in ServiceNow",
    ]
    for s in samples:
        assert audit._LITERAL_TBD.search(s) is None, (
            f"audit literal-tbd regex incorrectly matched ticket sample: {s!r}"
        )


def test_literal_tbd_regex_still_catches_real_placeholders() -> None:
    """The tightened regex must still flag real ``TBD`` / ``FIXME``."""
    samples = [
        "value: TBD",
        "Status: FIXME",
        "field XXX needs population",
        '"IPv6 management transport readiness","TBD",fail,2026-05-01',
    ]
    for s in samples:
        m = audit._LITERAL_TBD.search(s)
        assert m is not None, f"regex missed real placeholder in: {s!r}"
        assert re.match(r"TBD|FIXME|XXX+", m.group(0))


_CORPUS = [
    {"id": "22.17.1", "title": "Access control — control theme 3", "description": "Tracks access."},
    {"id": "1.1.1", "title": "CPU saturation", "description": "Alerts when CPU stays above 90%."},
]


@pytest.fixture()
def corpus(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Two sidecars: one carries a ``control theme N`` title, one is clean."""

    def fake_iter() -> list[tuple[Path, dict[str, object]]]:
        return [(tmp_path / f"UC-{uc['id']}.json", dict(uc)) for uc in _CORPUS]

    monkeypatch.setattr(audit, "iter_uc_sidecars", fake_iter)


def _run(argv: list[str]) -> tuple[int, str]:
    buf_out = io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(io.StringIO()):
        rc = audit.main(argv)
    return rc, buf_out.getvalue()


def test_check_fails_on_a_templated_title(corpus: None) -> None:
    rc, out = _run(["--check"])
    assert rc == 1, out
    assert "control-theme-n" in out


def test_without_check_the_findings_are_reported_but_do_not_fail(corpus: None) -> None:
    rc, out = _run([])
    assert rc == 0
    assert "control-theme-n" in out


@pytest.mark.parametrize(
    "category, expected_severity",
    [
        ("literal-tbd", "HIGH"),
        ("literal-todo", "HIGH"),
        ("calculated-value", "HIGH"),
        ("control-theme-n", "HIGH"),
        # angle-placeholder + example-com were demoted from HIGH to MED:
        # they are RFC 2606 / docs convention patterns that are legitimate
        # in implementation guides; we still surface them in reports but
        # don't fail CI by default.
        ("angle-placeholder", "MED"),
        ("example-com", "MED"),
    ],
)
def test_marker_severities_pinned(category: str, expected_severity: str) -> None:
    """Pin the severity assignment for each placeholder rule."""
    matches = [m for m in audit._MARKERS if m[0] == category]
    assert matches, f"marker {category!r} missing from _MARKERS table"
    assert matches[0][2] == expected_severity, (
        f"marker {category!r} severity changed from {expected_severity!r} "
        f"to {matches[0][2]!r}; update tests if intentional"
    )
