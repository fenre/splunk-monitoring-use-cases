"""Write ``non-technical-view.js`` from ``data/non-technical-view.json``.

The JSON file is the authoring surface for the non-technical view: per
category, the plain-language outcomes and the "areas of monitoring" with
their representative use cases. ``index.html`` loads the generated script,
which assigns the same data to ``window.NON_TECHNICAL``. The script is
gitignored; the build rollups write it before the site build copies it.

Area field order (when present): name, description, whatItIs,
whoItAffects, splunkValue, primer, evidencePack, ucs.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "data" / "non-technical-view.json"
JS_PATH = REPO_ROOT / "non-technical-view.js"

HEADER = (
    "/**\n"
    ' * Non-technical view: plain-language outcomes and "areas of monitoring" per category.\n'
    ' * Used when the user selects "Non-technical" in the header.\n'
    " */\n"
)
_OPTIONAL_AREA_FIELDS = ("whatItIs", "whoItAffects", "splunkValue", "primer", "evidencePack")


def _js(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _render_area(area: dict[str, Any], is_last: bool) -> str:
    fields = [f"name: {_js(area['name'])}", f"description: {_js(area['description'])}"]
    fields += [f"{key}: {_js(area[key])}" for key in _OPTIONAL_AREA_FIELDS if key in area]
    fields.append("ucs: [")
    ucs = ",\n".join(
        f"        {{ id: {_js(uc['id'])}, why: {_js(uc['why'])} }}" for uc in area["ucs"]
    )
    return f"      {{ {', '.join(fields)}\n{ucs}\n      ]}}{'' if is_last else ','}"


def _render_category(cat: dict[str, Any]) -> str:
    outcomes = ",\n".join(f"      {_js(o)}" for o in cat["outcomes"])
    areas = "\n".join(
        _render_area(area, i == len(cat["areas"]) - 1) for i, area in enumerate(cat["areas"])
    )
    return f"    outcomes: [\n{outcomes}\n    ],\n    areas: [\n{areas}\n    ]"


def render(catalog: dict[str, Any]) -> str:
    """Render the catalogue as the ``window.NON_TECHNICAL`` script."""
    keys = sorted(catalog, key=int)
    blocks = [
        f"  {_js(key)}: {{\n{_render_category(catalog[key])}\n  }}{'' if i == len(keys) - 1 else ','}"
        for i, key in enumerate(keys)
    ]
    return f"{HEADER}window.NON_TECHNICAL = {{\n" + "\n".join(blocks) + "\n};\n"


def load(path: pathlib.Path | None = None) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((path or DATA_PATH).read_text(encoding="utf-8"))
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=pathlib.Path, default=JS_PATH, help="output path")
    args = parser.parse_args(argv)
    text = render(load())
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out.name} ({len(text.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
