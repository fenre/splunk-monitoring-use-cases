#!/usr/bin/env python3
"""Extract sourcetype, field and tag names from Splunk app packages.

Reads Splunk app packages (``.spl``, ``.tgz``, ``.tar.gz``, ``.tar``,
``.zip``) and unpacked app folders, and writes one JSON manifest that
records, per app and per sourcetype, the names the package defines:

* sourcetypes declared in ``props.conf``, ``inputs.conf``, index-time
  sourcetype rewrites in ``transforms.conf``, ``eventgen.conf``, the UCC
  ``globalConfig.json``, and ``sourcetype=`` literals in ``bin/`` code,
  with the new name of each sourcetype a ``rename`` setting replaces;
* search-time field names: ``EXTRACT-`` and ``REPORT-`` named groups,
  ``FORMAT`` and ``FIELDS`` names, ``FIELDALIAS-`` inputs and outputs,
  ``EVAL-`` outputs and the fields their expressions read, ``LOOKUP-``
  inputs and outputs, and index-time ``FIELD_NAMES`` / ``WRITE_META``;
* field names seen in the package's sample events: JSON keys in Splunk
  ``spath`` notation (``a.b{}.c``) and ``key=value`` pairs;
* eventtypes, the tags ``tags.conf`` enables on them, and therefore the
  tags each sourcetype carries;
* macro, lookup (with columns) and datamodel names.

Splunkbase packages fall under the Splunk General Terms and are not
redistributable. The manifest holds names only: it never copies SPL,
regular expressions, sample events, descriptions or code.

A package is written only when one of its top-level apps is a Splunkbase
app: its folder name is in ``data/splunkbase-catalog.json`` or, with
``--splunkbase-api``, the public Splunkbase API knows it (archived apps
included). Every top-level app of such a package is written, so bundles
such as Enterprise Security keep their ``SA-*`` and ``DA-*`` apps. Private
or customer apps that sit next to Splunkbase downloads are named on stderr
and left out of the manifest; ``--include-unlisted`` writes them too.

``--addons-only`` keeps only add-ons with their own Splunkbase id, which
is how ``data/evidence/splunk-app-vocabulary.json`` is written.

Usage::

    python3 tools/research/extract_app_vocabulary.py ~/Downloads \\
        --splunkbase-api --addons-only --out data/evidence/splunk-app-vocabulary.json
"""

from __future__ import annotations

import argparse
import csv
import datetime
import fnmatch
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
SPLUNKBASE_CATALOG = _REPO / "data" / "splunkbase-catalog.json"
SPLUNKBASE_OVERRIDES = _REPO / "data" / "splunkbase-catalog-overrides.json"

ARCHIVE_SUFFIXES = (".spl", ".tgz", ".tar.gz", ".tar", ".zip")
SKIP_DIRS = {".git", "node_modules", "__MACOSX", "__pycache__", "$RECYCLE.BIN"}

# Third-party libraries vendored under bin/ never declare the app's sourcetypes.
VENDORED_DIRS = {
    "3rdparty",
    "aob_py2",
    "aob_py3",
    "lib",
    "libs",
    "packages",
    "site-packages",
    "splunklib",
    "solnlib",
    "splunktaucclib",
    "vendor",
}

MAX_CONF_BYTES = 20 * 1024 * 1024
MAX_SAMPLE_BYTES = 5 * 1024 * 1024
MAX_CODE_BYTES = 1024 * 1024
MAX_LOOKUP_HEAD_BYTES = 64 * 1024
MAX_NESTED_ARCHIVE_BYTES = 800 * 1024 * 1024
MAX_NESTING = 2
MAX_SAMPLE_EVENTS = 2000

_CONF_RE = re.compile(r"(?:^|/)default/[^/]+\.conf$")
_MANIFEST_RE = re.compile(r"(?:^|/)app\.manifest$")
_MODEL_RE = re.compile(r"(?:^|/)default/data/models/[^/]+\.json$")
_SAMPLE_RE = re.compile(r"(?:^|/)samples/(?:[^/]+/)?[^/]+$")
_LOOKUP_RE = re.compile(r"(?:^|/)lookups/[^/]+\.csv$", re.IGNORECASE)
_CODE_RE = re.compile(r"(?:^|/)bin/(?:([^/]+)/)?[^/]+\.py$")
_UCC_RE = re.compile(r"(?:^|/)globalConfig\.json$")

_NAMED_GROUP_RE = re.compile(
    r"(?<!\\)\(\?(?:P?<(?![=!])([A-Za-z_][A-Za-z0-9_]*)>|'([A-Za-z_][A-Za-z0-9_]*)')"
)
_FORMAT_FIELD_RE = re.compile(r"(?:^|\s)([A-Za-z_][A-Za-z0-9_.{}]*)::")
_ALIAS_RE = re.compile(
    r"(\"[^\"]+\"|'[^']+'|[^\s,]+)\s+(?:AS|ASNEW)\s+(\"[^\"]+\"|'[^']+'|[^\s,]+)",
    re.IGNORECASE,
)
_EVAL_STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')
_EVAL_QUOTED_FIELD_RE = re.compile(r"'([^']+)'")
_EVAL_TOKEN_RE = re.compile(r"(?<![\w.'$])([A-Za-z_][A-Za-z0-9_]*)\b(?!\s*\()")
_EVAL_KEYWORDS = {
    "AND",
    "OR",
    "NOT",
    "XOR",
    "LIKE",
    "IN",
    "true",
    "false",
    "null",
    "TRUE",
    "FALSE",
    "NULL",
}
_MACRO_CALL_RE = re.compile(r"`([^`(]+)(?:\(([^`]*)\))?`")
_CODE_ST_RE = re.compile(
    r"""(?:\bsourcetype\b|["']sourcetype["'])\s*[=:]\s*[rbu]?(["'])([A-Za-z0-9_][A-Za-z0-9_:.\-/]*)\1"""
)
_SOURCETYPE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_:.\-/*]{0,99}$")
_KV_PAIR_RE = re.compile(r"(?:^|[\s,;|\[{(])([A-Za-z_][A-Za-z0-9_]*)=(?=[^=\s]|\"|$)")
_GLOB_STANZA_PREFIX = "(?::){0}"


# ---------------------------------------------------------------------------
# .conf parsing
# ---------------------------------------------------------------------------


def parse_conf(text: str) -> dict[str, dict[str, str]]:
    """Parse Splunk ``.conf`` text into ``{stanza: {key: value}}``.

    Follows Splunk's rules: comments are whole lines starting with ``#``,
    a trailing backslash continues the value on the next line, keys set
    before the first stanza belong to ``default``, and a stanza repeated
    later in the file is merged with later keys winning.
    """
    text = text.lstrip("\ufeff")
    stanzas: dict[str, dict[str, str]] = {}
    current = stanzas.setdefault("default", {})
    pending = ""
    for raw_line in text.splitlines():
        line = pending + raw_line
        if line.endswith("\\") and not line.endswith("\\\\"):
            pending = line[:-1] + "\n"
            continue
        pending = ""
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stanzas.setdefault(stripped[1:-1].strip(), {})
            continue
        key, sep, value = line.partition("=")
        if sep:
            current[key.strip()] = value.strip()
    return {name: kv for name, kv in stanzas.items() if kv or name != "default"}


def _unquote(token: str) -> str:
    token = token.strip()
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    return token


def _split_list(value: str) -> list[str]:
    return [_unquote(v) for v in re.split(r"[,\s]+", value) if _unquote(v)]


def regex_field_names(pattern: str) -> tuple[set[str], bool]:
    """Return the named capture groups of a regex and whether it emits dynamic names."""
    names: set[str] = set()
    dynamic = False
    for m in _NAMED_GROUP_RE.finditer(pattern):
        name = m.group(1) or m.group(2)
        if name.startswith(("_KEY_", "_VAL_")):
            dynamic = True
        else:
            names.add(name)
    return names, dynamic


def eval_source_fields(expression: str) -> set[str]:
    """Return the field names an eval expression reads.

    Single-quoted names are always fields in eval. Bare identifiers count
    when they are not inside a double-quoted string, not a function call
    and not an operator keyword.
    """
    fields = {
        m.group(1) for m in _EVAL_QUOTED_FIELD_RE.finditer(_EVAL_STRING_RE.sub('""', expression))
    }
    bare = _EVAL_QUOTED_FIELD_RE.sub(" ", _EVAL_STRING_RE.sub('""', expression))
    for m in _EVAL_TOKEN_RE.finditer(bare):
        token = m.group(1)
        if token not in _EVAL_KEYWORDS:
            fields.add(token)
    return fields


def parse_fieldalias(value: str) -> list[tuple[str, str]]:
    return [(_unquote(a), _unquote(b)) for a, b in _ALIAS_RE.findall(value)]


def parse_lookup_directive(value: str) -> tuple[str, list[str], list[str] | None]:
    """Parse ``LOOKUP-x = table in [AS ev] ... OUTPUT|OUTPUTNEW out [AS ev] ...``.

    Returns ``(table, event_input_fields, event_output_fields)``; outputs
    are ``None`` when the directive has no OUTPUT clause, which means
    every lookup column except the inputs.
    """
    tokens = [t for t in re.split(r"[\s,]+", value.strip()) if t]
    if not tokens:
        return "", [], None
    table, rest = tokens[0], tokens[1:]
    split = next((i for i, t in enumerate(rest) if t.upper() in ("OUTPUT", "OUTPUTNEW")), None)
    inputs_part = rest if split is None else rest[:split]
    outputs_part = None if split is None else rest[split + 1 :]

    def _event_names(part: list[str]) -> list[str]:
        names: list[str] = []
        i = 0
        while i < len(part):
            name = _unquote(part[i])
            if i + 2 < len(part) and part[i + 1].upper() == "AS":
                name = _unquote(part[i + 2])
                i += 3
            else:
                i += 1
            names.append(name)
        return names

    return (
        table,
        _event_names(inputs_part),
        None if outputs_part is None else _event_names(outputs_part),
    )


def expand_macros(search: str, macros: dict[str, str], depth: int = 0) -> str:
    """Inline the app's own macro definitions into a search, four levels deep."""
    if depth >= 4:
        return search

    def _body(m: re.Match[str]) -> str:
        name = m.group(1).strip()
        arity = (
            len([a for a in m.group(2).split(",") if a.strip()]) if m.group(2) is not None else 0
        )
        body = macros.get(f"{name}({arity})") if arity else None
        body = body if body is not None else macros.get(name)
        return f" {expand_macros(body, macros, depth + 1)} " if body else m.group(0)

    return _MACRO_CALL_RE.sub(_body, search)


def search_values(search: str, key: str) -> set[str]:
    """Return the literal values a search compares ``key`` to (``key=v`` and ``key IN (...)``)."""
    found: set[str] = set()
    for m in re.finditer(rf"\b{key}\s*=\s*(\"[^\"]+\"|'[^']+'|[^\s()]+)", search, re.IGNORECASE):
        found.add(_unquote(m.group(1)))
    for m in re.finditer(rf"\b{key}\s+IN\s*\(([^)]*)\)", search, re.IGNORECASE):
        found.update(_split_list(m.group(1)))
    if key == "sourcetype":
        return {s for s in found if s and _SOURCETYPE_RE.match(s) and "$" not in s}
    return {s for s in found if s and "$" not in s}


def source_pattern_regex(pattern: str) -> re.Pattern[str]:
    """Compile a props.conf ``source::`` pattern: ``...`` spans path separators, ``*`` does not."""
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("...", i):
            out.append(".*")
            i += 3
        elif pattern[i] == "*":
            out.append(r"[^/\\]*")
            i += 1
        elif pattern[i] in "(|)":
            out.append(pattern[i])
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    try:
        return re.compile("".join(out), re.IGNORECASE)
    except re.error:
        return re.compile(re.escape(pattern), re.IGNORECASE)


def source_matches(pattern: str, value: str) -> bool:
    """True when a search's ``source=`` value (which may itself hold ``*``) names events of a source stanza."""
    if "*" not in value:
        return bool(source_pattern_regex(pattern).fullmatch(value))
    simple = pattern.replace("...", "*").lower()
    return fnmatch.fnmatchcase(simple, value.lower()) or fnmatch.fnmatchcase(value.lower(), simple)


# ---------------------------------------------------------------------------
# Sample events
# ---------------------------------------------------------------------------


def json_field_names(value: Any, prefix: str = "") -> set[str]:
    """Flatten a JSON value into Splunk ``spath`` field names."""
    names: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(child, dict | list) and child:
                names |= json_field_names(child, path)
            else:
                names.add(path)
    elif isinstance(value, list):
        path = f"{prefix}{{}}"
        scalars = False
        for child in value:
            if isinstance(child, dict | list) and child:
                names |= json_field_names(child, path)
            else:
                scalars = True
        if scalars and prefix:
            names.add(path)
    return names


def _json_payload(line: str) -> Any:
    start = line.find("{")
    if start < 0:
        return None
    try:
        return json.loads(line[start:])
    except ValueError:
        return None


def sample_field_names(text: str, kv_mode: str, auto_json: bool) -> tuple[set[str], int]:
    """Return the field names Splunk would extract from sample events, and the event count."""
    allow_json = kv_mode == "json" or (kv_mode in ("auto", "auto_escaped") and auto_json)
    allow_kv = kv_mode in ("auto", "auto_escaped")
    names: set[str] = set()
    stripped = text.strip()
    if allow_json and stripped[:1] in "[{":
        try:
            whole = json.loads(stripped)
        except ValueError:
            whole = None
        if whole is not None:
            events = whole if isinstance(whole, list) else [whole]
            for event in events[:MAX_SAMPLE_EVENTS]:
                names |= json_field_names(event)
            return names, min(len(events), MAX_SAMPLE_EVENTS)
    count = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        count += 1
        if count > MAX_SAMPLE_EVENTS:
            break
        payload = _json_payload(line) if allow_json else None
        if isinstance(payload, dict | list):
            names |= json_field_names(payload)
        elif allow_kv:
            names |= set(_KV_PAIR_RE.findall(line))
    return names, min(count, MAX_SAMPLE_EVENTS)


# ---------------------------------------------------------------------------
# Package walking
# ---------------------------------------------------------------------------


def _wanted(path: str) -> int:
    """Return the byte cap for a package member worth reading, or 0 to skip it."""
    if _CONF_RE.search(path) or _MANIFEST_RE.search(path) or _MODEL_RE.search(path):
        return MAX_CONF_BYTES
    if _UCC_RE.search(path):
        return MAX_CONF_BYTES
    if _SAMPLE_RE.search(path):
        return MAX_SAMPLE_BYTES
    if _LOOKUP_RE.search(path):
        return MAX_LOOKUP_HEAD_BYTES
    m = _CODE_RE.search(path)
    if m and (m.group(1) or "") not in VENDORED_DIRS:
        return MAX_CODE_BYTES
    if path.lower().endswith(ARCHIVE_SUFFIXES):
        return MAX_NESTED_ARCHIVE_BYTES
    return 0


@dataclass
class Package:
    """One package file or folder, flattened to the members worth reading."""

    label: str
    sha256: str | None
    files: dict[str, bytes] = field(default_factory=dict)
    truncated: set[str] = field(default_factory=set)


def _read_tar(fileobj: Any) -> Iterator[tuple[str, int, Callable[[int], bytes]]]:
    with tarfile.open(fileobj=fileobj, mode="r|*") as tar:
        for member in tar:
            if not member.isfile():
                continue
            name = member.name.lstrip("./")
            cap = _wanted(name)
            if not cap:
                continue
            handle = tar.extractfile(member)
            if handle is None:
                continue
            yield name, member.size, handle.read


def _read_zip(data: Any) -> Iterator[tuple[str, int, Callable[[int], bytes]]]:
    with zipfile.ZipFile(data) as zf:
        for info in zf.infolist():
            if info.is_dir() or not _wanted(info.filename):
                continue
            with zf.open(info) as handle:
                yield info.filename, info.file_size, handle.read


def _collect(
    entries: Iterator[tuple[str, int, Callable[[int], bytes]]], pkg: Package, depth: int
) -> None:
    for name, size, read in entries:
        cap = _wanted(name)
        if name.lower().endswith(ARCHIVE_SUFFIXES):
            if depth >= MAX_NESTING or size > cap:
                continue
            nested = read(size)
            _collect_archive_bytes(nested, name, pkg, depth + 1)
            continue
        data = read(cap)
        if size > cap:
            pkg.truncated.add(name)
        pkg.files[name] = data


def _collect_archive_bytes(data: bytes, name: str, pkg: Package, depth: int) -> None:
    prefix = f"{name}!/"
    sub = Package(label=pkg.label, sha256=None)
    try:
        if name.lower().endswith(".zip"):
            _collect(_read_zip(io.BytesIO(data)), sub, depth)
        else:
            _collect(_read_tar(io.BytesIO(data)), sub, depth)
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError):
        return
    for path, content in sub.files.items():
        pkg.files[prefix + path] = content
    pkg.truncated |= {prefix + p for p in sub.truncated}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_archive(path: Path) -> Package | None:
    pkg = Package(label=path.name, sha256=_sha256(path))
    try:
        if path.name.lower().endswith(".zip"):
            with path.open("rb") as fh:
                _collect(_read_zip(fh), pkg, 0)
        else:
            with path.open("rb") as fh:
                _collect(_read_tar(fh), pkg, 0)
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError):
        return None
    return pkg


def read_app_dir(path: Path) -> Package:
    pkg = Package(label=path.name, sha256=None)

    def _entries() -> Iterator[tuple[str, int, Callable[[int], bytes]]]:
        for root, dirs, files in os.walk(path):
            dirs[:] = sorted(
                d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") and d != "local"
            )
            for fname in sorted(files):
                full = Path(root) / fname
                rel = f"{path.name}/{full.relative_to(path).as_posix()}"
                if not _wanted(rel) or full.is_symlink():
                    continue
                size = full.stat().st_size

                def _read(n: int, _full: Path = full) -> bytes:
                    with _full.open("rb") as fh:
                        return fh.read(n)

                yield rel, size, _read

    _collect(_entries(), pkg, 0)
    return pkg


def discover(paths: list[Path]) -> Iterator[Path]:
    """Yield archive files and app folders under the given paths."""
    for base in paths:
        if base.is_file():
            if base.name.lower().endswith(ARCHIVE_SUFFIXES):
                yield base
            continue
        if (base / "default" / "app.conf").is_file():
            yield base
            continue
        for root, dirs, files in os.walk(base):
            keep = []
            for d in sorted(dirs):
                if d in SKIP_DIRS or d.startswith("."):
                    continue
                candidate = Path(root) / d
                if (candidate / "default" / "app.conf").is_file():
                    yield candidate
                else:
                    keep.append(d)
            dirs[:] = keep
            for fname in sorted(files):
                if fname.lower().endswith(ARCHIVE_SUFFIXES) and not fname.startswith("."):
                    yield Path(root) / fname


# ---------------------------------------------------------------------------
# App extraction
# ---------------------------------------------------------------------------


def app_roots(files: dict[str, bytes]) -> list[str]:
    """Return the path prefix of every app inside a package, longest first."""
    roots = set()
    for path in files:
        if path.endswith("default/app.conf"):
            roots.add(path[: -len("default/app.conf")])
        elif path.endswith("app.manifest"):
            prefix = path[: -len("app.manifest")]
            if any(p.startswith(prefix + "default/") for p in files):
                roots.add(prefix)
    return sorted(roots, key=len, reverse=True)


def is_top_level(root: str) -> bool:
    """True for an app at the top of a package or of an archive nested in it.

    Apps deeper in a folder tree are test fixtures or source checkouts,
    not installable packages.
    """
    return root.rsplit("!/", 1)[-1].count("/") == 1


def _app_name(root: str, app_conf: dict[str, dict[str, str]], manifest: dict[str, Any]) -> str:
    folder = root.rstrip("/").split("!/")[-1].split("/")[-1]
    if folder:
        return folder
    package_id = app_conf.get("package", {}).get("id")
    if package_id:
        return package_id
    return str(manifest.get("info", {}).get("id", {}).get("name") or "")


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", version)[:4])


@dataclass
class _Sourcetype:
    declared_by: set[str] = field(default_factory=set)
    fields: dict[str, set[str]] = field(default_factory=dict)
    kv_mode: str | None = None
    indexed_extractions: str | None = None
    renamed_to: str | None = None
    auto_json: bool = True
    dynamic: bool = False
    eventtypes: set[str] = field(default_factory=set)
    tags: set[str] = field(default_factory=set)
    lookups: set[str] = field(default_factory=set)
    sample_files: int = 0
    sample_events: int = 0

    def add(self, names: set[str] | list[str], kind: str) -> None:
        for name in names:
            name = name.strip()
            if name and not name.startswith("$"):
                self.fields.setdefault(name, set()).add(kind)


def _decode(data: bytes) -> str:
    return data.decode("utf-8-sig", errors="replace")


class AppExtractor:
    """Turn the files of one app into its vocabulary record."""

    def __init__(self, root: str, files: dict[str, bytes]) -> None:
        self.root = root
        self.files = files
        self.sourcetypes: dict[str, _Sourcetype] = {}
        self.globs: dict[str, _Sourcetype] = {}
        self.sources: dict[str, _Sourcetype] = {}

    def conf(self, name: str) -> dict[str, dict[str, str]]:
        data = self.files.get(f"{self.root}default/{name}.conf")
        return parse_conf(_decode(data)) if data is not None else {}

    def st(self, name: str, kind: str) -> _Sourcetype:
        if name.startswith(_GLOB_STANZA_PREFIX):
            name = name[len(_GLOB_STANZA_PREFIX) :]
        bucket = self.globs if any(c in name for c in "*?") else self.sourcetypes
        entry = bucket.setdefault(name, _Sourcetype())
        entry.declared_by.add(kind)
        return entry

    def run(self) -> dict[str, Any]:
        app_conf = self.conf("app")
        manifest: dict[str, Any] = {}
        raw_manifest = self.files.get(f"{self.root}app.manifest")
        if raw_manifest is not None:
            try:
                manifest = json.loads(_decode(raw_manifest))
            except ValueError:
                manifest = {}
        info = manifest.get("info", {}) if isinstance(manifest, dict) else {}
        version = (
            app_conf.get("launcher", {}).get("version")
            or app_conf.get("id", {}).get("version")
            or str((info.get("id") or {}).get("version") or "")
        )
        label = app_conf.get("ui", {}).get("label") or str(info.get("title") or "")

        macros = {
            name: kv.get("definition", "")
            for name, kv in self.conf("macros").items()
            if name != "default"
        }
        transforms = self.conf("transforms")
        lookups = self._lookups(transforms)
        self._props(transforms, lookups)
        self._inputs()
        self._ucc()
        self._code()
        eventtypes = self._eventtypes(macros)
        self._samples()

        record: dict[str, Any] = {
            "app": _app_name(self.root, app_conf, manifest),
            "label": label,
            "version": version,
            "sourcetypes": {
                name: self._render(st) for name, st in sorted(self.sourcetypes.items())
            },
        }
        if self.globs:
            record["sourcetypeGlobs"] = {
                name: self._render(st) for name, st in sorted(self.globs.items())
            }
        if self.sources:
            record["sources"] = {
                name: self._render(st) for name, st in sorted(self.sources.items())
            }
        if eventtypes:
            record["eventtypes"] = eventtypes
        if macros:
            record["macros"] = sorted(macros)
        if lookups:
            record["lookups"] = dict(sorted(lookups.items()))
        models = self._datamodels()
        if models:
            record["datamodels"] = models
        return record

    @staticmethod
    def _render(st: _Sourcetype) -> dict[str, Any]:
        out: dict[str, Any] = {"declaredBy": sorted(st.declared_by)}
        if st.renamed_to:
            out["renamedTo"] = st.renamed_to
        if st.kv_mode:
            out["kvMode"] = st.kv_mode
        if st.indexed_extractions:
            out["indexedExtractions"] = st.indexed_extractions
        if not st.auto_json:
            out["autoKvJson"] = False
        if st.dynamic:
            out["dynamicFields"] = True
        out["fields"] = {name: sorted(kinds) for name, kinds in sorted(st.fields.items())}
        if st.eventtypes:
            out["eventtypes"] = sorted(st.eventtypes)
        if st.tags:
            out["tags"] = sorted(st.tags)
        if st.lookups:
            out["lookups"] = sorted(st.lookups)
        if st.sample_files:
            out["samples"] = {"files": st.sample_files, "events": st.sample_events}
        return out

    # -- lookups ----------------------------------------------------------

    def _csv_header(self, filename: str) -> list[str]:
        data = self.files.get(f"{self.root}lookups/{filename}")
        if data is None:
            return []
        first = _decode(data).splitlines()[:1]
        if not first:
            return []
        try:
            return [c.strip() for c in next(csv.reader(first)) if c.strip()]
        except (csv.Error, StopIteration):
            return []

    def _lookups(self, transforms: dict[str, dict[str, str]]) -> dict[str, list[str]]:
        collections = {
            name: sorted(k[len("field.") :] for k in kv if k.startswith("field."))
            for name, kv in self.conf("collections").items()
        }
        lookups: dict[str, list[str]] = {}
        for name, kv in transforms.items():
            if "filename" in kv:
                lookups[name] = self._csv_header(kv["filename"].strip())
            elif "collection" in kv or "external_cmd" in kv or kv.get("external_type"):
                cols = _split_list(kv.get("fields_list", ""))
                if not cols and "collection" in kv:
                    cols = collections.get(kv["collection"].strip(), [])
                lookups[name] = [c for c in cols if c != "_key"]
        return lookups

    # -- props / transforms --------------------------------------------------

    def _transform_fields(
        self, transforms: dict[str, dict[str, str]], name: str
    ) -> tuple[set[str], bool]:
        kv = transforms.get(name.strip())
        if not kv:
            return set(), False
        names, dynamic = regex_field_names(kv.get("REGEX", ""))
        fmt = kv.get("FORMAT", "")
        if fmt:
            if re.search(r"\$\d+::", fmt):
                dynamic = True
            names |= set(_FORMAT_FIELD_RE.findall(fmt))
        if kv.get("FIELDS"):
            names |= set(_split_list(kv["FIELDS"]))
        elif kv.get("DELIMS") and not kv.get("FIELDS"):
            dynamic = True
        return names, dynamic

    def _props(self, transforms: dict[str, dict[str, str]], lookups: dict[str, list[str]]) -> None:
        for stanza, kv in self.conf("props").items():
            if stanza == "default" or stanza.startswith("host::"):
                continue
            target = kv.get("sourcetype", "").strip()
            if stanza.startswith("source::") and not target:
                st = self.sources.setdefault(stanza[len("source::") :], _Sourcetype())
                st.declared_by.add("props")
            elif stanza.startswith(("source::", "rule::", "delayedrule::")):
                if not target:
                    continue
                st = self.st(target, "props")
            else:
                st = self.st(stanza, "props")
            self._apply_props(st, kv, transforms, lookups)
            rename = kv.get("rename", "").strip()
            if rename:
                # Splunk applies only the target's search-time settings to
                # renamed data, so the stanza's own fields do not carry over.
                st.renamed_to = rename
                self.st(rename, "rename")

    def _apply_props(
        self,
        st: _Sourcetype,
        kv: dict[str, str],
        transforms: dict[str, dict[str, str]],
        lookups: dict[str, list[str]],
    ) -> None:
        if kv.get("KV_MODE"):
            st.kv_mode = kv["KV_MODE"].strip().lower()
        if kv.get("AUTO_KV_JSON", "").strip().lower() in ("false", "0"):
            st.auto_json = False
        if kv.get("INDEXED_EXTRACTIONS"):
            st.indexed_extractions = kv["INDEXED_EXTRACTIONS"].strip().lower()
        if kv.get("FIELD_NAMES"):
            st.add(_split_list(kv["FIELD_NAMES"]), "indexed")
        for key, value in kv.items():
            prefix, _, _cls = key.partition("-")
            prefix = prefix.upper()
            if prefix == "EXTRACT":
                pattern = re.split(r"\s+in\s+\S+\s*$", value)[0]
                names, dynamic = regex_field_names(pattern)
                st.add(names, "extract")
                st.dynamic |= dynamic
            elif prefix == "REPORT":
                for tname in value.split(","):
                    names, dynamic = self._transform_fields(transforms, tname)
                    st.add(names, "report")
                    st.dynamic |= dynamic
            elif prefix == "FIELDALIAS":
                for src, dst in parse_fieldalias(value):
                    st.add([src], "alias-source")
                    st.add([dst], "alias")
            elif prefix == "EVAL" and _cls:
                st.add([_cls], "eval")
                st.add(eval_source_fields(value) - {_cls}, "eval-source")
            elif prefix == "LOOKUP":
                table, inputs, outputs = parse_lookup_directive(value)
                if not table:
                    continue
                st.lookups.add(table)
                st.add(inputs, "lookup-source")
                if outputs is None:
                    outputs = [c for c in lookups.get(table, []) if c not in inputs]
                st.add(outputs, "lookup")
            elif prefix == "TRANSFORMS":
                for tname in value.split(","):
                    tkv = transforms.get(tname.strip(), {})
                    dest = tkv.get("DEST_KEY", "").strip()
                    fmt = tkv.get("FORMAT", "").strip()
                    if dest == "MetaData:Sourcetype" and fmt.startswith("sourcetype::"):
                        derived = fmt[len("sourcetype::") :].strip()
                        if derived and _SOURCETYPE_RE.match(derived) and "$" not in derived:
                            self.st(derived, "transforms")
                    elif tkv.get("WRITE_META", "").strip().lower() in ("true", "1"):
                        st.add(set(_FORMAT_FIELD_RE.findall(fmt)), "indexed")

    # -- inputs / UCC / code ----------------------------------------------------

    def _inputs(self) -> None:
        for kv in self.conf("inputs").values():
            value = kv.get("sourcetype", "").strip()
            if value and _SOURCETYPE_RE.match(value) and "$" not in value:
                self.st(value, "inputs")

    def _ucc(self) -> None:
        for path, data in self.files.items():
            if not path.startswith(self.root) or not _UCC_RE.search(path):
                continue
            try:
                config = json.loads(_decode(data))
            except ValueError:
                continue
            for value in _ucc_sourcetypes(config):
                self.st(value, "ucc")

    def _code(self) -> None:
        for path, data in self.files.items():
            if not path.startswith(self.root + "bin/") or not path.endswith(".py"):
                continue
            for m in _CODE_ST_RE.finditer(_decode(data)):
                value = m.group(2)
                if _SOURCETYPE_RE.match(value) and ":" in value:
                    self.st(value, "code")

    # -- eventtypes / tags -------------------------------------------------------

    def _eventtypes(self, macros: dict[str, str]) -> dict[str, dict[str, list[str]]]:
        tags_conf = self.conf("tags")
        result: dict[str, dict[str, list[str]]] = {}
        for name, kv in self.conf("eventtypes").items():
            if name == "default":
                continue
            search = expand_macros(kv.get("search", ""), macros)
            sourcetypes = search_values(search, "sourcetype")
            sources = search_values(search, "source")
            tags = set(_split_list(kv.get("tags", "")))
            tags |= {
                t
                for t, v in tags_conf.get(f"eventtype={name}", {}).items()
                if v.strip().lower() == "enabled"
            }
            entry: dict[str, list[str]] = {}
            if sourcetypes:
                entry["sourcetypes"] = sorted(sourcetypes)
            if sources:
                entry["sources"] = sorted(sources)
            if tags:
                entry["tags"] = sorted(tags)
            result[name] = entry
            targets = [t for value in sourcetypes for t in self._matching(value)]
            targets += [
                st
                for pattern, st in self.sources.items()
                for value in sources
                if source_matches(pattern, value)
            ]
            for target in targets:
                target.eventtypes.add(name)
                target.tags |= tags
        for stanza, kv in tags_conf.items():
            tags = {t for t, v in kv.items() if v.strip().lower() == "enabled"}
            if stanza.startswith("sourcetype="):
                for target in self._matching(_unquote(stanza[len("sourcetype=") :])):
                    target.tags |= tags
            elif stanza.startswith("source="):
                value = _unquote(stanza[len("source=") :])
                for pattern, target in self.sources.items():
                    if source_matches(pattern, value):
                        target.tags |= tags
        return result

    def _matching(self, value: str) -> list[_Sourcetype]:
        if any(c in value for c in "*?"):
            return [
                st for name, st in self.sourcetypes.items() if fnmatch.fnmatchcase(name, value)
            ] + ([self.globs[value]] if value in self.globs else [])
        entry = self.sourcetypes.get(value)
        if entry is not None:
            return [entry]
        return [st for pattern, st in self.globs.items() if fnmatch.fnmatchcase(value, pattern)]

    # -- samples -----------------------------------------------------------------

    def _samples(self) -> None:
        eventgen = self.conf("eventgen")
        sample_paths = sorted(
            p
            for p in self.files
            if p.startswith(self.root + "samples/") and "!/" not in p[len(self.root) :]
        )
        for path in sample_paths:
            fname = path.rsplit("/", 1)[-1]
            target = self._sample_sourcetype(fname, eventgen)
            if target is None:
                continue
            st = self.sourcetypes.get(target) or self.st(target, "eventgen")
            names, events = sample_field_names(
                _decode(self.files[path]), st.kv_mode or "auto", st.auto_json
            )
            if events:
                st.sample_files += 1
                st.sample_events += events
                st.add(names, "sample")

    def _sample_sourcetype(self, fname: str, eventgen: dict[str, dict[str, str]]) -> str | None:
        for stanza, kv in eventgen.items():
            value = kv.get("sourcetype", "").strip()
            if not value or stanza == "default":
                continue
            if stanza == fname:
                return value
            try:
                if re.fullmatch(stanza, fname):
                    return value
            except re.error:
                continue
        norm = re.sub(r"[^a-z0-9]", "", fname.split(".", 1)[0].lower())
        for name in self.sourcetypes:
            if norm and re.sub(r"[^a-z0-9]", "", name.lower()) == norm:
                return name
        return None

    # -- datamodels ----------------------------------------------------------------

    def _datamodels(self) -> dict[str, dict[str, list[str]]]:
        models: dict[str, dict[str, list[str]]] = {}
        prefix = self.root + "default/data/models/"
        for path, data in sorted(self.files.items()):
            if (
                not path.startswith(prefix)
                or "/" in path[len(prefix) :]
                or not path.endswith(".json")
            ):
                continue
            try:
                payload = json.loads(_decode(data))
            except ValueError:
                continue
            if not isinstance(payload, dict):
                continue
            name = str(payload.get("modelName") or path.rsplit("/", 1)[-1][:-5])
            datasets: set[str] = set()
            fields: set[str] = set()
            for obj in payload.get("objects") or []:
                if not isinstance(obj, dict):
                    continue
                if obj.get("objectName"):
                    datasets.add(str(obj["objectName"]))
                outputs = [
                    f
                    for calc in obj.get("calculations") or []
                    for f in (calc or {}).get("outputFields") or []
                ]
                for f in [*(obj.get("fields") or []), *outputs]:
                    if isinstance(f, dict) and f.get("fieldName"):
                        fields.add(str(f["fieldName"]))
            models[name] = {"datasets": sorted(datasets), "fields": sorted(fields)}
        return models


def _ucc_sourcetypes(config: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(config, dict):
        if config.get("field") == "sourcetype" and isinstance(config.get("defaultValue"), str):
            found.add(config["defaultValue"].strip())
        for key, value in config.items():
            if key == "sourcetype" and isinstance(value, str):
                found.add(value.strip())
            else:
                found |= _ucc_sourcetypes(value)
    elif isinstance(config, list):
        for item in config:
            found |= _ucc_sourcetypes(item)
    return {v for v in found if v and _SOURCETYPE_RE.match(v) and "$" not in v}


def extract_package(pkg: Package) -> list[dict[str, Any]]:
    """Return one vocabulary record per app inside a package."""
    roots = app_roots(pkg.files)
    owned: dict[str, dict[str, bytes]] = {root: {} for root in roots}
    for path, data in pkg.files.items():
        owner = next((r for r in roots if path.startswith(r)), None)
        if owner is not None:
            owned[owner][path] = data
    top_level = sorted(r for r in roots if is_top_level(r))
    if not top_level:
        return []
    by_root = {root: AppExtractor(root, owned[root]).run() for root in top_level}
    depth = min(r.count("!/") for r in top_level)
    outer = [r for r in top_level if r.count("!/") == depth]
    records = []
    for root, record in by_root.items():
        if not record["app"]:
            continue
        record["package"] = pkg.label
        if pkg.sha256:
            record["packageSha256"] = pkg.sha256
        if len(outer) == 1 and root != outer[0] and by_root[outer[0]]["app"]:
            record["bundledIn"] = by_root[outer[0]]["app"]
        records.append(record)
    return records


# ---------------------------------------------------------------------------
# Splunkbase resolution and driver
# ---------------------------------------------------------------------------


def _catalog_apps(catalog: Path = SPLUNKBASE_CATALOG) -> dict[str, Any]:
    try:
        apps = json.loads(catalog.read_text(encoding="utf-8")).get("apps", {})
    except (OSError, ValueError):
        return {}
    return apps if isinstance(apps, dict) else {}


def load_splunkbase_ids(catalog: Path = SPLUNKBASE_CATALOG) -> dict[str, int]:
    """Map lower-cased app folder names to Splunkbase ids."""
    ids: dict[str, int] = {}
    for app_id, meta in _catalog_apps(catalog).items():
        name = str((meta or {}).get("name") or "").strip()
        if name and str(app_id).isdigit():
            ids.setdefault(name.lower(), int(app_id))
    return ids


_ADDON_NAME_RE = re.compile(r"^(?:splunk_ta_|ta[-_])", re.IGNORECASE)
_FRAMEWORK_NAME_RE = re.compile(r"^(?:splunk_)?(?:sa|da)[-_]", re.IGNORECASE)


def is_addon(record: dict[str, Any], categories: dict[int, str]) -> bool:
    """True for a data add-on with its own Splunkbase id.

    Bundled apps without their own id, supporting and domain add-ons
    (``SA-``, ``DA-``, ``Splunk_SA_``) and apps that declare no sourcetype
    are left out: they ship framework or content, not data.
    """
    sb_id = record.get("splunkbaseId")
    if sb_id is None or "bundledIn" in record or _FRAMEWORK_NAME_RE.match(record["app"]):
        return False
    if not record.get("sourcetypes") and not record.get("sources"):
        return False
    return categories.get(sb_id) == "addon" or bool(_ADDON_NAME_RE.match(record["app"]))


SPLUNKBASE_API = "https://splunkbase.splunk.com/api/v1/app/"


def splunkbase_api_lookup(app: str) -> int | None:
    """Return the Splunkbase id of an app folder name, including archived apps."""
    for extra in ("", "&archive=true"):
        url = f"{SPLUNKBASE_API}?appid={urllib.parse.quote(app)}&limit=1{extra}"
        time.sleep(1)
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                payload = json.load(resp)
        except (OSError, ValueError):
            return None
        for result in payload.get("results") or []:
            if str(result.get("appid", "")).lower() == app.lower() and result.get("uid"):
                return int(result["uid"])
    return None


class SplunkbaseResolver:
    """Resolve app folder names to Splunkbase ids from the local catalog, then the API."""

    def __init__(self, ids: dict[str, int], api: Callable[[str], int | None] | None = None) -> None:
        self.ids = dict(ids)
        self.api = api
        self.asked: set[str] = set()

    def __call__(self, app: str) -> int | None:
        key = app.lower()
        if key not in self.ids and self.api is not None and key not in self.asked:
            self.asked.add(key)
            found = self.api(app)
            if found is not None:
                self.ids[key] = found
        return self.ids.get(key)


def build_manifest(
    paths: list[Path],
    include_unlisted: bool = False,
    resolve: Callable[[str], int | None] | None = None,
    log: Callable[[str], None] = lambda _m: None,
    addons_only: bool = False,
) -> dict[str, Any]:
    resolve = resolve or SplunkbaseResolver(load_splunkbase_ids())
    categories = {
        int(k): str((v or {}).get("category") or "")
        for k, v in _catalog_apps().items()
        if str(k).isdigit()
    }
    best: dict[str, dict[str, Any]] = {}
    older: dict[str, set[str]] = {}
    skipped: set[str] = set()
    for location in discover(paths):
        pkg = read_archive(location) if location.is_file() else read_app_dir(location)
        if pkg is None:
            log(f"unreadable: {location.name}")
            continue
        records = extract_package(pkg)
        if not records:
            continue
        for record in records:
            sb_id = resolve(record["app"])
            if sb_id is not None:
                record["splunkbaseId"] = sb_id
        listed_package = any("splunkbaseId" in r for r in records)
        anchors = [r["app"] for r in records if "splunkbaseId" in r and "bundledIn" not in r]
        for record in records:
            if "splunkbaseId" not in record and "bundledIn" not in record and len(anchors) == 1:
                record["bundledIn"] = anchors[0]
        for record in records:
            app = record["app"]
            if not listed_package and not include_unlisted:
                skipped.add(f"{app} ({pkg.label})")
                continue
            if addons_only and not is_addon(record, categories):
                skipped.add(f"{app} ({pkg.label}, not an add-on)")
                continue
            current = best.get(app)
            if current is None or _version_key(record["version"]) > _version_key(
                current["version"]
            ):
                if current is not None:
                    older.setdefault(app, set()).add(current["version"])
                best[app] = record
            elif record["version"] != current["version"]:
                older.setdefault(app, set()).add(record["version"])
            log(f"read {app} {record['version']} from {pkg.label}")
    apps = []
    for app in sorted(best, key=str.lower):
        record = best[app]
        if app in older:
            record["olderVersionsSeen"] = sorted(older[app] - {record["version"]}, key=_version_key)
        apps.append(_ordered(record))
    for name in sorted(skipped):
        log(f"skipped: {name}")
    return {
        "schemaVersion": 1,
        "generatedAt": datetime.date.today().isoformat(),
        "generator": "tools/research/extract_app_vocabulary.py",
        "license": (
            "Names only: sourcetypes, fields, tags, eventtypes, macros, lookups and datamodels read from "
            "Splunk app packages. No SPL, regular expressions, sample events, descriptions or code."
        ),
        "apps": apps,
    }


_KEY_ORDER = [
    "app",
    "label",
    "version",
    "splunkbaseId",
    "package",
    "packageSha256",
    "bundledIn",
    "olderVersionsSeen",
    "sourcetypes",
    "sourcetypeGlobs",
    "sources",
    "eventtypes",
    "macros",
    "lookups",
    "datamodels",
]


def _ordered(record: dict[str, Any]) -> dict[str, Any]:
    return {k: record[k] for k in _KEY_ORDER if k in record and record[k] not in (None, "", [], {})}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "paths", nargs="+", type=Path, help="Package files, app folders, or folders to scan."
    )
    parser.add_argument("--out", type=Path, required=True, help="Output JSON path.")
    parser.add_argument(
        "--include-unlisted",
        action="store_true",
        help="Also write apps that are not in data/splunkbase-catalog.json.",
    )
    parser.add_argument(
        "--splunkbase-api",
        action="store_true",
        help=(
            "Look up app folder names missing from data/splunkbase-catalog.json on the public "
            "Splunkbase API (one request per second; sends only the folder name)."
        ),
    )
    parser.add_argument(
        "--addons-only",
        action="store_true",
        help=(
            "Write only Splunkbase add-ons: apps with their own Splunkbase id whose catalog category "
            "is addon or whose folder name starts with TA- or Splunk_TA_."
        ),
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress per-package progress on stderr."
    )
    args = parser.parse_args(argv)

    log: Callable[[str], None] = (
        (lambda _m: None) if args.quiet else (lambda m: print(m, file=sys.stderr))
    )
    resolver = SplunkbaseResolver(
        load_splunkbase_ids(), splunkbase_api_lookup if args.splunkbase_api else None
    )
    manifest = build_manifest(
        [p.expanduser() for p in args.paths],
        args.include_unlisted,
        resolver,
        log=log,
        addons_only=args.addons_only,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    sourcetypes = sum(len(a.get("sourcetypes", {})) for a in manifest["apps"])
    print(
        f"Wrote {args.out}: {len(manifest['apps'])} apps, {sourcetypes} sourcetypes",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
