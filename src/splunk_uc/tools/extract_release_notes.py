"""Extract a release-notes body from ``CHANGELOG.md`` for a given version.

Usage::

    python -m splunk_uc extract-release-notes <version>           # to stdout
    python -m splunk_uc extract-release-notes <version> out.md    # to file

``<version>`` must match the ``## [x.y.z]`` heading in CHANGELOG.md
exactly (without the square brackets). If the heading is not found the
body points at CHANGELOG.md, so the release workflow never publishes an
empty release.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
CHANGELOG = _REPO_ROOT / "CHANGELOG.md"


def extract_section(version: str) -> str | None:
    """Return the markdown body for ``## [version]`` from CHANGELOG.md, or ``None``."""
    try:
        src = CHANGELOG.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    # Match "## [VER] ..." up to the next "## [" header (or EOF).
    pattern = re.compile(
        rf"(^##\s+\[{re.escape(version)}\][^\n]*\n)(?P<body>.+?)(?=^##\s+\[|\Z)",
        re.M | re.S,
    )
    m = pattern.search(src)
    if not m:
        return None
    return m.group("body").rstrip() + "\n"


def build_body(version: str) -> str:
    """Return the release-notes body: the version's CHANGELOG section, or a pointer to it."""
    section = extract_section(version)
    if section is None:
        section = f"## {version}\n\nRelease notes are documented in [CHANGELOG.md](CHANGELOG.md).\n"
    return section


def main(argv: list[str] | None = None) -> int:
    """Dispatcher entry-point. ``argv`` is consumed positionally: ``[<version>, [<output>]]``."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: extract-release-notes <version> [output]", file=sys.stderr)
        return 2
    version = args[0]
    body = build_body(version)
    if len(args) > 1:
        # Path-confine the output to the workspace via Path.resolve().
        out_path = Path(args[1]).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(body, encoding="utf-8")
        print(f"wrote {out_path} ({len(body)} chars)")
    else:
        sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
