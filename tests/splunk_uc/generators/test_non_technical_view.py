"""Tests for ``splunk_uc.generators.non_technical_view`` and its data file."""

from __future__ import annotations

import pathlib
import re
from typing import Any

import pytest

from splunk_uc.generators import non_technical_view as ntv

UC_ID = re.compile(r"^\d+\.\d+\.\d+$")

SAMPLE: dict[str, Any] = {
    "10": {
        "outcomes": ["Ten."],
        "areas": [{"name": "Z", "description": "z", "ucs": [{"id": "10.1.1", "why": "w"}]}],
    },
    "2": {
        "outcomes": ['Two "quoted".', "Café — ok"],
        "areas": [
            {
                "name": "A",
                "description": "a",
                "primer": "docs/regulatory-primer.md#x",
                "whatItIs": "w",
                "ucs": [{"id": "2.1.1", "why": "one"}, {"id": "2.1.2", "why": "two"}],
            },
            {"name": "B", "description": "b", "ucs": [{"id": "2.2.1", "why": "three"}]},
        ],
    },
}

EXPECTED = """/**
 * Non-technical view: plain-language outcomes and "areas of monitoring" per category.
 * Used when the user selects "Non-technical" in the header.
 */
window.NON_TECHNICAL = {
  "2": {
    outcomes: [
      "Two \\"quoted\\".",
      "Café — ok"
    ],
    areas: [
      { name: "A", description: "a", whatItIs: "w", primer: "docs/regulatory-primer.md#x", ucs: [
        { id: "2.1.1", why: "one" },
        { id: "2.1.2", why: "two" }
      ]},
      { name: "B", description: "b", ucs: [
        { id: "2.2.1", why: "three" }
      ]}
    ]
  },
  "10": {
    outcomes: [
      "Ten."
    ],
    areas: [
      { name: "Z", description: "z", ucs: [
        { id: "10.1.1", why: "w" }
      ]}
    ]
  }
};
"""


def test_render_orders_categories_and_area_fields() -> None:
    assert ntv.render(SAMPLE) == EXPECTED


def test_main_writes_the_script(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "ntv.json"
    data.write_text('{"1": {"outcomes": ["o"], "areas": []}}', encoding="utf-8")
    monkeypatch.setattr(ntv, "DATA_PATH", data)
    out = tmp_path / "out.js"
    assert ntv.main(["--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith(ntv.HEADER + "window.NON_TECHNICAL = {\n")
    assert text.endswith(
        '  "1": {\n    outcomes: [\n      "o"\n    ],\n    areas: [\n\n    ]\n  }\n};\n'
    )


@pytest.fixture(scope="module")
def catalog() -> dict[str, Any]:
    return ntv.load()


def test_covers_every_category(catalog: dict[str, Any]) -> None:
    assert sorted(catalog, key=int) == [str(n) for n in range(1, 26)]


def test_every_category_has_outcomes_and_areas(catalog: dict[str, Any]) -> None:
    for key, cat in catalog.items():
        assert cat["outcomes"] and all(o.strip() for o in cat["outcomes"]), key
        assert cat["areas"], key


def test_every_area_is_well_formed(catalog: dict[str, Any]) -> None:
    for key, cat in catalog.items():
        for area in cat["areas"]:
            assert area["name"].strip() and area["description"].strip(), (key, area)
            assert 1 <= len(area["ucs"]) <= 10, (key, area["name"])
            for uc in area["ucs"]:
                assert UC_ID.match(uc["id"]), (key, uc)
                assert uc["id"].split(".")[0] == key, (key, uc["id"])
                assert uc["why"].strip(), (key, uc["id"])


def test_cat22_compliance_areas_carry_the_elevation_fields(catalog: dict[str, Any]) -> None:
    areas = catalog["22"]["areas"]
    tier1 = [a for a in areas if a.get("evidencePack")]
    assert len(tier1) >= 12
    for area in tier1:
        for field in ("whatItIs", "whoItAffects", "splunkValue", "primer"):
            assert area.get(field), (area["name"], field)
    for area in areas:
        if "primer" in area:
            assert re.match(
                r"^(docs/regulatory-primer\.md|docs/guide-reader\.md|regulatory-primer\.html|guide-reader\.html)",
                area["primer"],
            ), area["name"]
        if "evidencePack" in area:
            assert re.match(r"^docs/evidence-packs/.+\.md$", area["evidencePack"]), area["name"]
