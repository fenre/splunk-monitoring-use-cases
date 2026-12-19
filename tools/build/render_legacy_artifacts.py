"""tools.build.render_legacy_artifacts — emit catalog.json and llms*.txt.

``render(catalog, out_dir, *, reproducible)`` writes ``catalog.json``,
``llms.txt``, ``llm.txt`` and ``llms-full.txt`` into ``out_dir`` (``dist/``)
from the in-memory ``Catalog`` produced by ``parse_content.load()``. When
``reproducible`` is True, timestamps are pinned to the catalog's
``last_modified`` so the same commit produces the same bytes. The shape of
``catalog.json`` is described in ``docs/catalog-schema.md``.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .parse_content import Catalog
from build import enrichment as _enrichment  # type: ignore[import-not-found]
from splunk_uc.id_ledger import identity_guarantee_metadata

SITE_BASE_URL = _enrichment.SITE_BASE_URL
# Public entrypoint
# ---------------------------------------------------------------------------


def render(catalog: Catalog, out_dir: Path, *, reproducible: bool = False) -> None:
    """Emit catalog.json + llms.txt + llm.txt + llms-full.txt.

    Parameters
    ----------
    catalog
        The in-memory catalog produced by ``parse_content.load()``. Carries
        the v6 short-key shape that downstream consumers (the SPA, MCP
        server, Splunk app readers) depend on.
    out_dir
        Output directory. Files are written under ``out_dir`` directly:
        ``catalog.json``, ``llms.txt``, ``llm.txt``, ``llms-full.txt``.
    reproducible
        If True, embeds the catalog's ``last_modified`` timestamp instead
        of ``datetime.utcnow()``. Required for the determinism gate
        (``audit-reproducibility``).
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = catalog.categories
    cat_meta = catalog.cat_meta
    cat_groups = catalog.cat_groups
    equipment = catalog.equipment
    files = catalog.files
    total_uc = sum(
        len(s.get("u", []))
        for cat in data
        for s in cat.get("s", [])
    )
    last_modified = _last_modified_iso(reproducible=reproducible)
    version = _read_version()
    roadmap = _enrichment.compute_implementation_roadmap(data)

    # catalog.json
    catalog_dict = _build_catalog_dict(
        data=data,
        cat_meta=cat_meta,
        cat_groups=cat_groups,
        equipment=equipment,
        roadmap=roadmap,
        version=version,
        last_modified=last_modified,
    )
    catalog_path = out_dir / "catalog.json"
    _atomic_write(
        catalog_path,
        json.dumps(catalog_dict, ensure_ascii=False, indent=2),
    )

    # llms.txt + llm.txt + llms-full.txt — temporarily flip into the writer's
    # output dir so we don't pollute the project root. The enrichment
    # writers hard-code the project root in their constants; we shim the
    # paths via the OUTPUT_* module-level globals.
    _write_llms_artefacts(
        out_dir,
        data=data,
        cat_meta=cat_meta,
        files=files,
        total_uc=total_uc,
        tested_count=catalog.tested_count,
    )


# ---------------------------------------------------------------------------
# Catalog dict construction (lifted from legacy build.py:3984-4020)
# ---------------------------------------------------------------------------

_CATALOG_README = (
    "Splunk monitoring use case catalog. Keys are abbreviated — see "
    "_schema_url for full field reference. DATA contains categories with "
    "subcategories and use cases. CAT_META has per-category metadata. "
    "CAT_GROUPS maps domain groups to category IDs. EQUIPMENT lists "
    "technology/TA filter definitions. implementationRoadmap groups UC ids "
    "into crawl / walk / run / unassigned buckets per category for the "
    "'where do I start?' planner view."
)

_CATALOG_FIELD_MAP = {
    "_about": (
        "Abbreviated key → full field name. Category: i=id, n=name, "
        "s=subcategories. Subcategory: i=id, n=name, u=use_cases. Use case "
        "fields below."
    ),
    "i": "id", "n": "title", "c": "criticality", "f": "difficulty",
    "v": "value", "ge": "grandmaExplanation", "t": "app_ta",
    "d": "dataSources", "q": "spl", "qs": "cimSpl", "qv": "splVariants",
    "m": "implementation",
    "md": "detailedImplementation", "z": "visualization", "a": "cimModels",
    "dma": "dataModelAcceleration", "schema": "schema",
    "mtype": "monitoringType", "kfp": "knownFalsePositives",
    "refs": "references", "mitre": "mitreAttack",
    "dtype": "detectionType", "sdomain": "securityDomain",
    "reqf": "requiredFields", "script": "scriptExample",
    "premium": "premiumApps",
    "pk": "premiumAppKeys",
    "hw": "equipmentModels",
    "e": "equipmentIds", "em": "equipmentModelIds", "status": "status",
    "reviewed": "lastReviewed", "sver": "splunkVersions", "rby": "reviewer",
    "wv": "wave", "pre": "prerequisiteUseCases",
    "gf": "generatedFields",
    "ts": "testedAgainstSampleData",
}


def _build_catalog_dict(
    *,
    data: list,
    cat_meta: dict,
    cat_groups: dict,
    equipment: list,
    roadmap: Any,
    version: str,
    last_modified: str,
) -> dict[str, Any]:
    return {
        "_schema_url": f"{SITE_BASE_URL}/docs/catalog-schema.md",
        "_agents_url": f"{SITE_BASE_URL}/AGENTS.md",
        "_agents_examples_url": f"{SITE_BASE_URL}/AGENTS-EXAMPLES.md",
        "_ai_policy_url": f"{SITE_BASE_URL}/ai.txt",
        "version": version,
        "lastModified": last_modified,
        **identity_guarantee_metadata(),
        "_readme": _CATALOG_README,
        "_field_map": _CATALOG_FIELD_MAP,
        "DATA": data,
        "CAT_META": cat_meta,
        "CAT_GROUPS": cat_groups,
        "EQUIPMENT": equipment,
        "implementationRoadmap": roadmap,
    }


# ---------------------------------------------------------------------------
# llms.txt / llm.txt / llms-full.txt
# ---------------------------------------------------------------------------


def _write_llms_artefacts(
    out_dir: Path,
    *,
    data: list,
    cat_meta: dict,
    files: list,
    total_uc: int,
    tested_count: int = 0,
) -> None:
    """Emit the three llms.txt-family files into ``out_dir``.

    The enrichment writers hard-code the repo-root output paths via
    ``OUTPUT_LLMS_TXT`` / ``OUTPUT_LLMS_FULL_TXT`` globals. We monkey-patch
    them for the duration of the call so the files land in ``dist/``
    without us having to fork the writer bodies. After P1 step 5 deletes
    the legacy build.py, the writers themselves move to take an ``out_dir``
    argument and this shim is removed.
    """
    llms_path = out_dir / "llms.txt"
    llm_path = out_dir / "llm.txt"
    llms_full_path = out_dir / "llms-full.txt"

    saved = {
        "OUTPUT_LLMS_TXT": getattr(_enrichment, "OUTPUT_LLMS_TXT", None),
        "OUTPUT_LLM_TXT": getattr(_enrichment, "OUTPUT_LLM_TXT", None),
        "OUTPUT_LLMS_FULL_TXT": getattr(
            _enrichment, "OUTPUT_LLMS_FULL_TXT", None
        ),
    }
    try:
        _enrichment.OUTPUT_LLMS_TXT = str(llms_path)
        _enrichment.OUTPUT_LLM_TXT = str(llm_path)
        _enrichment.OUTPUT_LLMS_FULL_TXT = str(llms_full_path)
        _enrichment.write_llms_txt(data, cat_meta, files, total_uc, tested_count)
        if llms_path.exists():
            shutil.copy2(llms_path, llm_path)
        _enrichment.write_llms_full_txt(data, cat_meta, files, total_uc)
    finally:
        for k, v in saved.items():
            if v is None:
                if hasattr(_enrichment, k):
                    delattr(_enrichment, k)
            else:
                setattr(_enrichment, k, v)


# ---------------------------------------------------------------------------
# Helpers (small enough to keep here rather than import from legacy build.py)
# ---------------------------------------------------------------------------


def _read_version() -> str:
    """Read VERSION as the catalogue version label.

    Falls back to ``"0.0.0"`` if the file is missing — the build pipeline
    should never reach this branch on a checked-in tree.
    """
    repo_root = Path(__file__).resolve().parent.parent.parent
    version_path = repo_root / "VERSION"
    if version_path.exists():
        return version_path.read_text(encoding="utf-8").strip() or "0.0.0"
    return "0.0.0"


def _generated_at_iso() -> str:
    """Produce a UTC ISO-8601 timestamp for non-reproducible builds."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _last_modified_iso(*, reproducible: bool) -> str:
    """Resolve the ``lastModified`` field for catalog.json.

    When ``reproducible`` is True, prefer ``SOURCE_DATE_EPOCH`` (set by
    ``tools/build/build.py`` from ``git log -1 --format=%ct HEAD``) so two
    builds at the same commit produce byte-identical catalog.json. When
    ``SOURCE_DATE_EPOCH`` is unset or 0, fall back to the Unix epoch — the
    same convention ``render_meta`` uses for sitemap timestamps.

    When ``reproducible`` is False (the default for ``make build`` on a
    developer's machine), return the wall-clock UTC timestamp so the SPA's
    "last refreshed" badge stays useful.
    """
    if not reproducible:
        return _generated_at_iso()
    epoch_str = os.environ.get("SOURCE_DATE_EPOCH", "0")
    try:
        epoch = int(epoch_str)
    except (TypeError, ValueError):
        epoch = 0
    if epoch <= 0:
        return "1970-01-01T00:00:00Z"
    return (
        datetime.fromtimestamp(epoch, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _atomic_write(path: Path, content: str, *, encoding: str = "utf-8") -> None:
    """Write ``content`` to ``path`` atomically using a tempfile-rename.

    Lifted from ``build.py:_atomic_write`` so this module does not need to
    import the legacy script. Trailing newline is preserved as written by
    the caller; we never strip or add one ourselves.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(tmp_fd, "w", encoding=encoding) as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


__all__ = ["render"]
