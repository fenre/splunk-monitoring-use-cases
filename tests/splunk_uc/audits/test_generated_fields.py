"""``generated_fields`` flags machine-templated narrative text, and the build
publishes it as ``gf`` without letting it raise the quality tier."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
for _path in (_REPO_ROOT / "tools", _REPO_ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from build import parse_content as pc  # noqa: E402

from splunk_uc.audits._template_fingerprints import (  # noqa: E402
    generated_fields,
    removable_value_template,
)
from splunk_uc.generators import api_surface  # noqa: E402

UC = "UC-25.13.31"


def _sidecar(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "25.13.31",
        "title": "Obsidian Sync Latency Outlier",
        "value": "Sync stalls cost an hour of notes every time they go unnoticed on a travel day.",
        "description": "Flags the vault sync runs whose latency is far above the vault's own baseline.",
        "grandmaExplanation": "We notice when your notes take far longer than usual to sync.",
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize(
    ("value", "family"),
    [
        (f"For 'Obsidian Sync', {UC} converts latency into rows and reduces risk.", "V1"),
        (f"Operators running {UC} on `obsidian:sync` feeds shorten triage.", "V2"),
        (f"{UC} operationalises 'Obsidian Sync' against feeds so operators reduce risk.", "V3"),
        (f"{UC} accelerates insight into sync drift by tracking latency.", "V4"),
        (f"{UC} helps teams contain sync scenarios and reduce risk.", "V5"),
        (f"Tracking `latency` via {UC} on `obsidian:sync` improves response.", "V6"),
        (f"{UC} gives Personal teams earlier visibility into sync drift.", "V7"),
    ],
)
def test_removable_value_templates(value: str, family: str) -> None:
    assert removable_value_template(value) == family


def test_authored_value_is_not_removable() -> None:
    assert removable_value_template(_sidecar()["value"]) is None
    assert removable_value_template("") is None
    assert removable_value_template(None) is None


def test_clean_sidecar_has_no_generated_fields() -> None:
    assert generated_fields(_sidecar()) == []


def test_value_citing_its_own_id_is_flagged() -> None:
    uc = _sidecar(value=f"Without {UC} a late sync is only found when notes go missing.")
    assert generated_fields(uc) == ["v"]


def test_value_citing_another_id_is_not_flagged() -> None:
    uc = _sidecar(value="Builds on UC-25.13.2 so that late syncs are caught the same day.")
    assert generated_fields(uc) == []


@pytest.mark.parametrize(
    "value",
    [
        "Operations and risk leaders in retail use signals from till feeds to cut shrink.",
        "Alerting on sync latency through UC-1.1.1 reduces risk by surfacing rows early.",
    ],
)
def test_flagged_only_value_templates(value: str) -> None:
    assert generated_fields(_sidecar(value=value)) == ["v"]
    assert removable_value_template(value) is None


def test_description_templates_are_flagged() -> None:
    selfref = _sidecar(description=f"Detects {UC} using index=personal sourcetype obsidian:sync.")
    purpose = _sidecar(description="Flags slow syncs. Purpose-built for 'Obsidian Sync' workflows.")
    salad = _sidecar(description=f"Detects {UC} — Obsidian, Sync, Latency, Outlier — using index=x.")
    assert generated_fields(selfref) == ["description"]
    assert generated_fields(purpose) == ["description"]
    assert generated_fields(salad) == ["description"]


def test_grandma_explanation_templates_are_flagged() -> None:
    broken = _sidecar(grandmaExplanation="It turns how long sync takes into a calm answer.")
    tail = _sidecar(grandmaExplanation="We notice slow syncs — Obsidian Sync Latency Outlier")
    assert generated_fields(broken) == ["ge"]
    assert generated_fields(tail) == ["ge"]


def test_result_is_sorted_and_deduplicated() -> None:
    uc = _sidecar(
        value=f"{UC} accelerates insight into sync drift.",
        description=f"Detects {UC} with Purpose-built for sync.",
        grandmaExplanation="It turns slow sync into a calm answer.",
    )
    assert generated_fields(uc) == ["description", "ge", "v"]


def test_build_publishes_gf_only_when_non_empty() -> None:
    clean = pc._canonical_uc_to_legacy(_sidecar())
    assert "gf" not in clean
    flagged = pc._canonical_uc_to_legacy(_sidecar(value=f"{UC} accelerates insight into sync drift."))
    assert flagged["gf"] == ["v"]


def test_scoring_view_drops_generated_fields_only() -> None:
    uc = _sidecar(
        value=f"{UC} accelerates insight into sync drift.",
        description=f"Detects {UC} using index=personal.",
    )
    view = pc._scoring_view(uc)
    assert "value" not in view
    assert "description" not in view
    assert view["grandmaExplanation"] == uc["grandmaExplanation"]
    assert "value" in uc, "the sidecar itself is left untouched"


def test_scoring_view_keeps_authored_text() -> None:
    uc = _sidecar()
    view = pc._scoring_view(uc)
    assert view["value"] == uc["value"]
    assert view["description"] == uc["description"]


def test_uc_thin_carries_gf_only_when_non_empty() -> None:
    thin = api_surface._recommender_uc_thin({"i": "25.13.31", "gf": ["v", "description"]})
    assert thin["gf"] == ["description", "v"]
    bare = api_surface._recommender_uc_thin({"i": "1.1.1"})
    assert "gf" not in bare


def test_uc_thin_keeps_an_empty_value_key() -> None:
    thin = api_surface._recommender_uc_thin({"i": "25.13.31", "v": ""})
    assert thin["value"] == ""
