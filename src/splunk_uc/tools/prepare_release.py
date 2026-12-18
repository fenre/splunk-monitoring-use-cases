"""Release preparation -- set or check the version in every file that carries it.

``VERSION`` is the single source of truth. A release also needs the
matching ``## [X.Y.Z]`` heading in ``CHANGELOG.md`` (written by hand; the
site's release notes are built from it), and the version in
``CITATION.cff``, ``openapi.yaml`` and the footer of ``regulations.html``,
which ``--version`` writes.

Usage::

    python -m splunk_uc prepare-release --check            # exit 1 on drift (CI gate)
    python -m splunk_uc prepare-release --version 9.0.0    # write the version everywhere
"""

from __future__ import annotations

import argparse
import datetime as _dt
import pathlib
import re
import sys

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[3]

VERSION_FILE = PROJECT_ROOT / "VERSION"
CHANGELOG = PROJECT_ROOT / "CHANGELOG.md"
CITATION = PROJECT_ROOT / "CITATION.cff"
OPENAPI = PROJECT_ROOT / "openapi.yaml"
REGULATIONS_HTML = PROJECT_ROOT / "regulations.html"

_CITATION_VERSION = re.compile(r'^(\s*version: )"[^"]*"', re.MULTILINE)
_CITATION_DATE = re.compile(r'^(date-released: )"[^"]*"', re.MULTILINE)
_OPENAPI_VERSION = re.compile(r'^(  version: )"[^"]*"', re.MULTILINE)
_REGULATIONS_LABEL = re.compile(r"<span>Catalogue [0-9][^<]*</span>")


def read_version() -> str:
    """Return the trimmed contents of the ``VERSION`` file."""
    return VERSION_FILE.read_text(encoding="utf-8").strip()


def check_changelog(version: str) -> str | None:
    """Return an error message unless the newest numbered CHANGELOG heading is ``version``."""
    text = CHANGELOG.read_text(encoding="utf-8")
    top = re.search(r"^## \[(\d[^\]]*)\]", text, re.MULTILINE)
    if top is None or top.group(1) != version:
        return f"CHANGELOG.md: missing ## [{version}] header as the newest release"
    return None


def check_citation(version: str) -> str | None:
    """Return an error message unless every ``version:`` in ``CITATION.cff`` is ``version``."""
    text = CITATION.read_text(encoding="utf-8")
    found = re.findall(r'^\s*version: "([^"]*)"', text, re.MULTILINE)
    if not found or any(v != version for v in found):
        return f"CITATION.cff: version field does not match {version}"
    return None


def check_openapi(version: str) -> str | None:
    """Return an error message if ``openapi.yaml`` ``info.version`` does not start with ``version``."""
    if f'version: "{version}' not in OPENAPI.read_text(encoding="utf-8"):
        return f"openapi.yaml: info.version does not start with {version}"
    return None


def check_regulations_html(version: str) -> str | None:
    """Return an error message if the ``regulations.html`` footer shows another version."""
    if f"<span>Catalogue {version}</span>" not in REGULATIONS_HTML.read_text(encoding="utf-8"):
        return f"regulations.html: footer does not show Catalogue {version}"
    return None


def write_version(version: str, *, released: str) -> None:
    """Write ``version`` to VERSION, CITATION.cff, openapi.yaml and regulations.html."""
    VERSION_FILE.write_text(version + "\n", encoding="utf-8")
    citation = CITATION.read_text(encoding="utf-8")
    citation = _CITATION_VERSION.sub(rf'\g<1>"{version}"', citation)
    citation = _CITATION_DATE.sub(rf'\g<1>"{released}"', citation)
    CITATION.write_text(citation, encoding="utf-8")
    OPENAPI.write_text(
        _OPENAPI_VERSION.sub(rf'\g<1>"{version}"', OPENAPI.read_text(encoding="utf-8"), count=1),
        encoding="utf-8",
    )
    REGULATIONS_HTML.write_text(
        _REGULATIONS_LABEL.sub(
            f"<span>Catalogue {version}</span>", REGULATIONS_HTML.read_text(encoding="utf-8")
        ),
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    """Dispatcher entry-point. ``argv`` is consumed via argparse."""
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0] if __doc__ else None,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--check", action="store_true", help="Check mode — exit 1 on drift")
    parser.add_argument("--version", type=str, help="Write this version to every file")
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Release date for CITATION.cff (YYYY-MM-DD; default: today, UTC)",
    )
    args = parser.parse_args(argv)

    if args.version:
        released = args.date or _dt.datetime.now(_dt.UTC).date().isoformat()
        write_version(args.version, released=released)
        print(
            f"Version set to {args.version} in VERSION, CITATION.cff, openapi.yaml and regulations.html."
        )
        if check_changelog(args.version):
            print(
                f"Rename the CHANGELOG.md [Unreleased] heading to ## [{args.version}] - {released}."
            )
        print("Run python -m splunk_uc generate-id-ledger to record the version in data/id-ledger.json.")
        return 0

    version = read_version()
    checks = [
        check_changelog(version),
        check_citation(version),
        check_openapi(version),
        check_regulations_html(version),
    ]
    errors = [c for c in checks if c is not None]
    if errors:
        print(f"Release check FAILED for version {version}:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1 if args.check else 0
    print(f"Release check PASSED: all files reference version {version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
