"""tools.build.parse_content — load source-of-truth into an in-memory Catalog.

This module owns the **read** side of the build. Every subsequent
``render_*`` module consumes a single ``Catalog`` object so they can run
in parallel CI jobs without re-reading the filesystem.

The single loader walks ``content/cat-NN-slug/UC-X.Y.Z.json`` — the
per-UC canonical files validated against ``schemas/uc.schema.json``.
JSON keys are converted back to the v6 short-key form on the way out so
downstream renderers (``render_api``, ``render_html``,
``templates/uc.py`` …) keep working without knowing the on-disk shape.

Repo-overhaul plan §P1 step 5a (2026-05-08): the legacy
``SPLUNK_UC_LOADER=legacy`` markdown loader was deleted. The legacy
``use-cases/cat-*.md`` corpus itself was retired in v8.2.0 and the
root-level ``build.py`` is now a thin shim that delegates to
``tools/build/build.py``.

The Catalog object is intentionally minimal — it carries the same shape
the v6 site uses (see docs/catalog-schema.md):

* ``categories``  list of category dicts ({"i", "n", "s": [...]}; "s" is
                  list of subcategory dicts each with "u" list of UC dicts)
* ``cat_meta``    {str(cat_id): {desc, quick, icon, ...}}
* ``cat_groups``  high-level domain groupings (infra, security, ...)
* ``equipment``   list of equipment definitions
* ``regulations`` regulation_id -> regulation dict (loaded from data/regulations.json)
* ``recently_added`` list of UC IDs added since the previous catalog
* ``files``       list of source markdown filenames (legacy; empty post P1 step 5a)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Repo-overhaul plan §P1 step 1: ``tools.build.enrichment`` is the canonical
# source for EQUIPMENT, CAT_GROUPS, SPLUNK_APPS, and every helper this loader
# post-processes UCs with. The legacy root ``build.py`` and its parity
# tests were retired in v8.2.0; this module is now the only enrichment
# surface.
from build import enrichment as _enrichment
from build.models import (
    CatalogCategory,
    CatalogSubcategory,
    CatalogUC,
    CategoryMeta,
    RegulationFramework,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from splunk_uc import products as _products
from splunk_uc.audits._template_fingerprints import generated_fields as _generated_fields

try:
    from splunk_uc.audits.gold_profile import audit_uc as _audit_uc_gold_v1
    from splunk_uc.audits.gold_profile_v2 import audit_uc_v2 as _audit_uc_gold_v2
except ImportError:  # pragma: no cover
    _audit_uc_gold_v1 = None  # type: ignore[assignment,misc]
    _audit_uc_gold_v2 = None  # type: ignore[assignment,misc]

try:
    import jsonschema
    from jsonschema import ValidationError as _SchemaValidationError
except ImportError:  # pragma: no cover - jsonschema is a hard requirement
    # of the build pipeline (declared in ``pyproject.toml``'s base
    # dependencies and the ``requirements.txt`` produced by it) and
    # is always installed in test/CI/dev environments. This try/except
    # is preserved so a future deployment that strips ``jsonschema``
    # (e.g. an air-gapped install that uses a different validator)
    # degrades gracefully — every call site below defends with
    # ``if jsonschema is None``.
    jsonschema = None  # type: ignore[assignment]
    _SchemaValidationError = Exception  # type: ignore[assignment,misc]


# ---------------------------------------------------------------------------
# JSON Schema validation helpers
# ---------------------------------------------------------------------------

_UC_SCHEMA: dict[str, Any] | None = None
_UC_SCHEMA_LOADED = False


def _get_uc_schema(project_root: Path) -> dict[str, Any] | None:
    """Lazy-load and cache the UC JSON schema from schemas/uc.schema.json."""
    global _UC_SCHEMA, _UC_SCHEMA_LOADED
    if _UC_SCHEMA_LOADED:
        return _UC_SCHEMA
    _UC_SCHEMA_LOADED = True
    schema_path = project_root / "schemas" / "uc.schema.json"
    if not schema_path.exists():
        print(
            f"WARNING: UC schema not found at {schema_path}; skipping validation", file=sys.stderr
        )
        return None
    try:
        with schema_path.open(encoding="utf-8") as f:
            _UC_SCHEMA = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(
            f"WARNING: could not load UC schema {schema_path}: {exc}; skipping validation",
            file=sys.stderr,
        )
    return _UC_SCHEMA


def _validate_uc_json(
    canonical: dict[str, Any],
    uc_path: Path,
    schema: dict[str, Any],
) -> list[str]:
    """Validate a canonical UC dict against the JSON schema.

    Returns a list of human-readable error messages (empty if valid).
    """
    if jsonschema is None:
        return []
    errors: list[str] = []
    validator = jsonschema.Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(canonical), key=lambda e: list(e.path)):
        path = ".".join(str(p) for p in err.absolute_path) or "(root)"
        errors.append(f"  {uc_path}: {path}: {err.message}")
    return errors


# ---------------------------------------------------------------------------
# Loader selection
# ---------------------------------------------------------------------------

_LOADER_ENV = "SPLUNK_UC_LOADER"
_LOADER_CONTENT = "content"
_LOADER_DEFAULT = _LOADER_CONTENT


def _resolve_loader_kind() -> str:
    """Always return ``"content"``.

    Repo-overhaul plan §P1 step 5a (2026-05-08) removed the
    markdown-corpus loader. The function and the ``SPLUNK_UC_LOADER``
    env var are kept for backward compatibility — any value (or none)
    resolves to the JSON-corpus loader. A non-default value emits a
    one-line stderr deprecation notice so legacy CI invocations show up
    in the logs.
    """
    raw = (os.environ.get(_LOADER_ENV) or "").strip().lower()
    if raw and raw != _LOADER_CONTENT:
        print(
            f"WARNING: SPLUNK_UC_LOADER={raw!r} is deprecated; the JSON "
            "corpus loader is the only supported backend. Continuing with "
            "the JSON loader. Unset the env var to silence this warning.",
            file=sys.stderr,
        )
    return _LOADER_DEFAULT


@dataclass
class Catalog:
    """In-memory snapshot of every data source the renderers consume.

    Field types use the wire-format TypedDicts from ``build.models`` so
    every render_* consumer gets autocomplete + mypy field-access
    checking. Equipment is the lone exception: ``EquipmentEntry``
    cannot accurately model the ``models`` field today (it nests
    full equipment-shaped dicts, not strings) and the loose
    ``list[dict[str, Any]]`` annotation is preserved so the build
    keeps round-tripping. Tightening that is tracked under the P4
    consumer-migration burndown.
    """

    project_root: Path
    categories: list[CatalogCategory] = field(default_factory=list)
    cat_meta: dict[str, CategoryMeta] = field(default_factory=dict)
    cat_groups: dict[str, list[int]] = field(default_factory=dict)
    equipment: list[dict[str, Any]] = field(default_factory=list)
    regulations: dict[str, RegulationFramework] = field(default_factory=dict)
    recently_added: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    facets: dict[str, Any] = field(default_factory=dict)
    loader: str = _LOADER_DEFAULT
    # Populated by render_assets so later stages (html_rewrite, integrity)
    # can resolve the fingerprinted bundle filenames + critical-CSS payload.
    asset_hashes: dict[str, str] = field(default_factory=dict)
    critical_css: str = ""

    @property
    def uc_count(self) -> int:
        return sum(len(sub.get("u", [])) for cat in self.categories for sub in cat.get("s", []))

    @property
    def tested_count(self) -> int:
        """Use cases with sample events to test against (``samples/UC-*/positive.log``)."""
        return sum(1 for _ in (self.project_root / "samples").glob("UC-*/positive.log"))

    def iter_ucs(
        self,
    ) -> Iterator[tuple[CatalogCategory, CatalogSubcategory, CatalogUC]]:
        """Iterate every (cat, sub, uc) triple in declared order.

        Returns the wire-format TypedDicts (``CatalogCategory`` /
        ``CatalogSubcategory`` / ``CatalogUC``) so render_* consumers
        get autocomplete + mypy field-access checking without having to
        import the types themselves. The runtime objects are still
        plain dicts (TypedDict is purely a static-typing construct);
        nothing in render_* knows or cares.
        """
        for cat in self.categories:
            for sub in cat.get("s", []):
                for uc in sub.get("u", []):
                    yield cat, sub, uc  # type: ignore[misc]

    def uc_by_id(self, uc_id: str) -> CatalogUC | None:
        for _cat, _sub, uc in self.iter_ucs():
            if uc.get("i") == uc_id:
                return uc
        return None


def empty(project_root: Path | None = None) -> Catalog:
    """Return an empty Catalog (used when stages run with --only)."""
    return Catalog(project_root=project_root or Path.cwd())


def load(project_root: Path, *, reproducible: bool = False) -> Catalog:
    """Load every source-of-truth artefact into a single Catalog."""
    cat = Catalog(project_root=project_root, loader=_resolve_loader_kind())
    _load_categories(cat, project_root, reproducible=reproducible)
    _load_cat_meta(cat, project_root)
    _load_cat_groups(cat)
    _load_equipment(cat)
    _load_regulations(cat, project_root)
    _load_recently_added(cat, project_root)
    _load_facets(cat)
    return cat


# ---------------------------------------------------------------------------
# Category loaders
# ---------------------------------------------------------------------------


def _load_categories(cat: Catalog, project_root: Path, *, reproducible: bool) -> None:
    """Walk ``content/`` and populate ``cat.categories``.

    Repo-overhaul plan §P1 step 5a (2026-05-08): only the JSON-corpus
    loader survives. The previous markdown-corpus loader was a parity
    aid for the v6 → v7 migration and was never the default; it was
    removed once the SSOT became authoritative, and the parity tests
    that once validated it independently were retired in v8.2.0
    alongside the rest of the legacy ``build.py`` infrastructure.
    """
    _load_categories_from_content(cat, project_root, reproducible=reproducible)


def _load_categories_from_content(cat: Catalog, project_root: Path, *, reproducible: bool) -> None:
    """Walk content/cat-NN-slug/ → emit short-key category records.

    Behaviour parity with ``_load_categories_from_legacy``:

    * The category record schema is identical
      ({"i", "n", "s": [{"i", "n", "u": [...]}]}).
    * Every UC dict is initialised with the same default short-keys
      ``parse_category_file`` produces, so consumers calling
      ``uc.get("kfp", "")`` etc. see the same shape.
    * The same post-processor block runs at the end of each category
      (``is_escu_detection`` → ``escu`` / ``escu_rba`` / regenerated
      ``md``; equipment tagging from sidecar or TA string; ``sapp``;
      ``ta_link``; ``pillar``; ``premium``; ``regs``).
    """
    content_dir = project_root / "content"
    if not content_dir.exists():
        # Defensive: never explode in CI when the migration hasn't run.
        return
    cat_dirs = sorted(d for d in content_dir.iterdir() if d.is_dir())
    # Post-processor source: enrichment reads UC payloads from the JSON
    # SSOT (``content/cat-*/UC-*.json``). The legacy ``use-cases/``
    # markdown corpus was retired in v8.2.0; the equipment-sidecar
    # fallback that used to read from there has been removed. We still
    # keep the alias ``legacy`` in scope because ``_post_process_category``
    # consumes a handful of helper functions that live in the
    # ``enrichment`` module.
    legacy = _enrichment
    cat.files = []
    score_cache = _QualityScoreCache()
    score_pool = _QualityPool()
    for cat_dir in cat_dirs:
        meta_path = cat_dir / "_category.json"
        if not meta_path.exists():
            continue
        try:
            with meta_path.open(encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"WARNING: skipping {meta_path}: {exc}", file=sys.stderr)
            continue
        cat_id = meta.get("id")
        if cat_id is None:
            continue
        try:
            cat_id_int = int(cat_id)
        except (TypeError, ValueError):
            continue

        record: dict[str, Any] = {
            "i": cat_id_int,
            "n": meta.get("name", ""),
            "s": [],
        }
        # ``cat.files`` historically held legacy markdown basenames
        # (``cat-NN-<slug>.md``). Post-v8.2.0 the JSON SSOT directory
        # *is* the source of truth, so we now populate ``cat.files``
        # with the SSOT directory name (``cat-NN-<slug>``). Downstream
        # writers (e.g. ``write_llms_txt``) have been updated to emit
        # links into ``content/<slug>/`` instead of ``use-cases/<file>``.
        slug = meta.get("slug") or cat_dir.name
        if slug:  # pragma: no branch - False arm unreachable.
            # ``cat_dir`` is a ``Path`` produced by ``iterdir()`` on
            # the ``content/`` directory, so ``cat_dir.name`` is the
            # filesystem entry's basename — always a non-empty
            # string. ``slug`` is therefore always truthy and the
            # False arm cannot fire. The guard is preserved so a
            # future change that lets ``cat_dir`` come from an
            # alternate source (e.g. an in-memory virtual filesystem
            # with empty-string entries) still skips the append
            # cleanly instead of writing an empty slug into
            # ``cat.files``.
            cat.files.append(slug)
            # ``record["src"]`` is what the SPA's
            # ``githubIssueUrlForEntry`` reads to build per-UC GitHub
            # source-file links. Pre-v8.2.0 it was the legacy markdown
            # basename (``cat-NN-<slug>.md``); now it is the SSOT
            # directory name (``cat-NN-<slug>``). The SPA has been
            # updated to interpret the bare slug as a directory under
            # ``content/`` and link straight at the per-UC sidecar.
            record["src"] = slug

        # Build subcategory shells in the order ``_category.json``
        # advertises them. A handful of legacy categories (notably
        # cat-22) have two markdown sections sharing the same numerical
        # id (e.g. '### 22.3 DORA' and '### 22.3 — DORA (extended
        # clauses)'). We disambiguate them via an optional ``bucketKey``
        # field on each sub entry (format ``"<id>#<n>"``, 1-indexed for
        # the second and later occurrences). The sub record's public
        # ``"i"`` always remains the bare public id so downstream
        # renderers / schema validators see the same shape they did
        # under the legacy loader.
        sub_buckets: dict[str, dict[str, Any]] = {}
        for sub in meta.get("subcategories", []) or []:
            sub_id = sub.get("id")
            if not sub_id:
                continue
            bucket_key = sub.get("bucketKey") or sub_id
            sub_record: dict[str, Any] = {
                "i": sub_id,
                "n": sub.get("name", ""),
                "u": [],
            }
            if sub.get("guide"):
                sub_record["g"] = sub["guide"]
            if sub.get("description"):
                sub_record["desc"] = sub["description"]
            if sub.get("links"):
                sub_record["links"] = sub["links"]
            sub_buckets[bucket_key] = sub_record
            record["s"].append(sub_record)

        # Read every UC-X.Y.Z.json under this category and place it in
        # the matching subcategory bucket. The bucket key is determined
        # by ``canonical["subcategory"]`` when present (UC explicitly
        # cross-listed — e.g. UC-4.4.32 → '4.5' — or filed under a
        # disambiguated duplicate id — e.g. '22.3#1'); otherwise we
        # fall back to the natural id prefix. UCs whose bucket isn't
        # declared in _category.json get an auto-stub bucket so the
        # build never silently drops a UC. The stub's public ``"i"``
        # has any ``#<n>`` disambiguator stripped so it stays a valid
        # ``^\d+\.\d+$`` id.
        uc_files = sorted(cat_dir.glob("UC-*.json"))
        score_misses: list[tuple[dict[str, Any], Path]] = []
        for uc_path in uc_files:
            try:
                raw = uc_path.read_bytes()
                canonical = json.loads(raw)
            except (OSError, json.JSONDecodeError) as exc:
                print(f"WARNING: skipping {uc_path}: {exc}", file=sys.stderr)
                continue
            uc_id = canonical.get("id") or ""
            if not uc_id:
                continue
            explicit_sub = canonical.get("subcategory")
            if isinstance(explicit_sub, str) and explicit_sub.strip():
                bucket_key = explicit_sub.strip()
            else:
                bucket_key = ".".join(uc_id.split(".")[:2])
            sub_record = sub_buckets.get(bucket_key)
            if sub_record is None:
                public_sub_id = bucket_key.split("#", 1)[0]
                sub_record = {"i": public_sub_id, "n": "", "u": []}
                sub_buckets[bucket_key] = sub_record
                record["s"].append(sub_record)
            uc_short = _canonical_uc_to_legacy(canonical)
            if score_cache.covers(uc_path):
                hit = score_cache.lookup(raw)
                if hit is None:
                    score_misses.append((uc_short, uc_path))
                else:
                    _apply_quality(uc_short, hit)
            else:
                scored = _score_canonical(canonical, uc_path)
                if scored:
                    _apply_quality(uc_short, scored)
            sub_record["u"].append(uc_short)

        for uc_short, scored in score_pool.score(score_misses):
            if scored:
                score_cache.store(scored)
                _apply_quality(uc_short, scored)

        # Re-derive every field the legacy post-processor block sets.
        _post_process_category(record, legacy)

        # Compute quality scores and inject into UC + subcategory dicts.
        _inject_quality_scores(record)

        # Cast: ``record`` is built from the CatalogCategory wire shape
        # (i, n, s) plus auxiliary fields the post-processor adds. The
        # TypedDict can't express the dynamically-extended shape, but
        # it's structurally compatible — every key with a known
        # CatalogCategory annotation has the right type at runtime.
        cat.categories.append(record)  # type: ignore[arg-type]

    if reproducible:
        cat.categories.sort(key=lambda c: c.get("i", 0))
    score_pool.close()
    score_cache.save()


# ---------------------------------------------------------------------------
# Canonical → short-key conversion
# ---------------------------------------------------------------------------

# Empty-string defaults that ``parse_category_file`` initialises on every
# UC dict. We mirror them so downstream code calling ``uc.get("v")``
# (no default) continues to get ``""`` instead of ``None``.
_LEGACY_STRING_DEFAULTS = (
    "c",
    "f",
    "v",
    "t",
    "d",
    "q",
    "m",
    "z",
    "kfp",
    "refs",
    "dtype",
    "sdomain",
    "reqf",
    "md",
    "script",
    "premium",
    "hw",
    "dma",
    "schema",
    "status",
    "reviewed",
    "sver",
    "rby",
    "ge",  # grandmaExplanation — plain-language summary
)
_LEGACY_LIST_DEFAULTS = ("mitre",)


def _legacy_default_uc() -> dict[str, Any]:
    """Return the same UC skeleton ``parse_category_file`` initialises."""
    out: dict[str, Any] = dict.fromkeys(_LEGACY_STRING_DEFAULTS, "")
    for key in _LEGACY_LIST_DEFAULTS:
        out[key] = []
    return out


def _premium_to_legacy(value: Any) -> str:
    """Flatten canonical premiumApps (list of str / object) → legacy string.

    The canonical schema lets curators record the same parenthetical
    qualifier in two places: as a trailing ``(…)`` baked into
    ``displayName`` *and* as a structured ``note`` field. Without
    de-duplication that round-trips to the legacy renderer as
    ``"X (note) (note)"`` (see UC-22.1.6 regression). When ``displayName``
    already carries the note, drop the structured copy. When only one of
    the two is present, render that one.
    """
    if not isinstance(value, list):
        return ""
    parts: list[str] = []
    for item in value:
        if isinstance(item, str):
            parts.append(item.strip())
            continue
        if not isinstance(item, dict):
            continue
        display = (item.get("displayName") or item.get("name") or "").strip()
        if not display:
            continue
        note = (item.get("note") or "").strip()
        if note and f"({note})" not in display:
            parts.append(f"{display} ({note})")
        else:
            parts.append(display)
    return ", ".join(p for p in parts if p)


def _references_to_legacy(value: Any) -> str:
    """Flatten canonical references (list of objects) → legacy string."""
    if not isinstance(value, list):
        return ""
    parts: list[str] = []
    for ref in value:
        if not isinstance(ref, dict):
            continue
        url = (ref.get("url") or "").strip()
        if not url:
            continue
        title = (ref.get("title") or "").strip()
        parts.append(f"[{title}]({url})" if title else url)
    return ", ".join(parts)


def _spl_variants_to_legacy(value: Any) -> list[dict[str, Any]]:
    """Project sidecar ``splVariants[]`` onto the abbreviated catalogue form.

    ``spl`` and ``cimSpl`` become ``q`` and ``qs``, matching the use case
    fields. Other keys keep their sidecar names. Items that are missing a
    required key are dropped; schema validation rejects them earlier.
    """
    if not isinstance(value, list):
        return []
    out: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        model = item.get("model")
        spl = item.get("spl")
        sourcetypes = item.get("sourcetypes")
        app_id = item.get("splunkbaseAppId")
        if not (
            isinstance(model, str) and model
            and isinstance(spl, str) and spl.strip()
            and isinstance(sourcetypes, list) and sourcetypes
            and isinstance(app_id, int) and app_id > 0
        ):
            continue
        row: dict[str, Any] = {
            "model": model,
            "sourcetypes": [str(s) for s in sourcetypes if str(s).strip()],
            "splunkbaseAppId": app_id,
            "q": spl,
        }
        cim = item.get("cimSpl")
        if isinstance(cim, str) and cim.strip():
            row["qs"] = cim
        notes = item.get("notes")
        if isinstance(notes, str) and notes.strip():
            row["notes"] = notes
        status = item.get("status")
        if isinstance(status, str) and status.strip():
            row["status"] = status
        if item.get("requiresSmeReview") is True:
            row["requiresSmeReview"] = True
        out.append(row)
    return out


def _list_to_csv(value: Any) -> str:
    if not isinstance(value, list):
        return ""
    return ", ".join(str(v).strip() for v in value if str(v).strip())


def _canonical_uc_to_legacy(canonical: dict[str, Any]) -> dict[str, Any]:
    """Convert a canonical UC dict back to the v6 short-key shape.

    Lossy fields (``references``, ``premiumApps``, ``splunkVersions``,
    ``requiredFields``) are flattened to the comma-separated string form
    the legacy parser produced — this is the form every downstream
    renderer expects. The post-processor block replaces ``pillar`` and
    ``premium`` if it can derive better values from the apps registry.
    """
    uc = _legacy_default_uc()
    uc["i"] = str(canonical.get("id") or "")
    uc["n"] = str(canonical.get("title") or "").strip()

    # Direct string passthroughs (canonical key → short key)
    str_passthroughs = (
        ("criticality", "c"),
        ("difficulty", "f"),
        ("value", "v"),
        ("app", "t"),
        ("dataSources", "d"),
        ("spl", "q"),
        ("implementation", "m"),
        ("detailedImplementation", "md"),
        ("scriptExample", "script"),
        ("visualization", "z"),
        ("knownFalsePositives", "kfp"),
        ("detectionType", "dtype"),
        ("securityDomain", "sdomain"),
        ("dataModelAcceleration", "dma"),
        ("schema", "schema"),
        ("status", "status"),
        ("lastReviewed", "reviewed"),
        ("reviewer", "rby"),
        ("industry", "ind"),
        ("hardware", "hw"),
        ("telcoUseCase", "tuc"),
        ("wave", "wv"),
        ("grandmaExplanation", "ge"),
    )
    for canonical_key, short_key in str_passthroughs:
        v = canonical.get(canonical_key)
        if isinstance(v, str) and v != "":
            uc[short_key] = v

    # NOTE: ``splunkPillar`` is intentionally *not* propagated to
    # ``uc["pillar"]`` here. The legacy post-processor's
    # ``assign_pillar`` returns early if ``uc.get("pillar")`` already
    # holds a value, which would short-circuit the v6-equivalent
    # category-aware derivation and leave 345 UCs with a different
    # pillar than the legacy build produces. We let assign_pillar
    # always recompute from cat_id + sub_id + app + dataSources.

    # Lists that legacy stores as lists.
    if isinstance(canonical.get("monitoringType"), list):
        mtypes = [str(m).strip() for m in canonical["monitoringType"] if str(m).strip()]
        if mtypes:
            uc["mtype"] = mtypes
    if isinstance(canonical.get("cimModels"), list):
        models = [str(m).strip() for m in canonical["cimModels"] if str(m).strip()]
        if models:
            uc["a"] = models
    if isinstance(canonical.get("mitreAttack"), list):
        ids = [str(m).strip() for m in canonical["mitreAttack"] if str(m).strip()]
        if ids:
            uc["mitre"] = ids
    # Equipment tags are computed here. Stored sidecar arrays are ignored.
    # Only non-empty lists are inserted at this point. ``_post_process_category``
    # writes the empty partner (and both keys, when both are empty) at the
    # same later position the file cache used to, so catalog key order holds.
    from splunk_uc.generators.equipment_tags import tags_for_sidecar

    eq, em = tags_for_sidecar(canonical)
    uc["_eq_computed"] = True
    if eq:
        uc["e"] = eq
    if em:
        uc["em"] = em

    # ``gf`` lists the narrative fields whose text is machine-templated. It
    # is computed here, never stored in the sidecar, and emitted only when
    # non-empty.
    gf = _generated_fields(canonical)
    if gf:
        uc["gf"] = gf

    # prerequisiteUseCases → sorted, deduped list stored as "pre".
    # Normalised to the canonical "UC-X.Y.Z" form. Validation (unknown
    # ids, cycles) happens later in build.py::validate_prerequisites.
    if isinstance(canonical.get("prerequisiteUseCases"), list):
        pre = sorted(
            {
                str(p).strip()
                for p in canonical["prerequisiteUseCases"]
                if isinstance(p, str) and str(p).strip()
            }
        )
        if pre:
            uc["pre"] = pre

    prd = _products.non_default_products(canonical)
    if prd:
        uc["prd"] = prd
        uc["prdn"] = [_products.display_name(p) for p in prd]
    pra = _products.artifacts_of(canonical)
    if pra:
        uc["pra"] = [dict(a) for a in pra]

    # cimSpl
    cim_spl = canonical.get("cimSpl")
    if isinstance(cim_spl, str) and cim_spl.strip():
        uc["qs"] = cim_spl

    # splVariants → qv. Inner spl/cimSpl follow the catalogue abbreviations
    # q/qs; every other key keeps its sidecar name.
    variants = _spl_variants_to_legacy(canonical.get("splVariants"))
    if variants:
        uc["qv"] = variants

    # premiumApps → legacy string
    premium_str = _premium_to_legacy(canonical.get("premiumApps"))
    if premium_str:
        uc["premium"] = premium_str

    # references → legacy "[Title](url), ..." string
    refs_str = _references_to_legacy(canonical.get("references"))
    if refs_str:
        uc["refs"] = refs_str

    # requiredFields list → legacy comma string
    req_str = _list_to_csv(canonical.get("requiredFields"))
    if req_str:
        uc["reqf"] = req_str

    # splunkVersions list → legacy string ("9.2+, Cloud").
    sver_str = _list_to_csv(canonical.get("splunkVersions"))
    if sver_str:
        uc["sver"] = sver_str

    # ``regs``: legacy populates this from the markdown line; in canonical
    # we materialised it via the ``compliance`` array. Pull both back so
    # the post-processor's ``manual_regs ∪ auto_regs`` union behaves the
    # same as v6.
    manual_regs: list[str] = []
    seen_regs: set[str] = set()
    if isinstance(canonical.get("compliance"), list):
        for entry in canonical["compliance"]:
            if not isinstance(entry, dict):
                continue
            reg = entry.get("regulation")
            if isinstance(reg, str) and reg and reg not in seen_regs:
                manual_regs.append(reg)
                seen_regs.add(reg)
    # An optional ``regs`` field on the canonical (sidecar-merged) UC
    # always wins — it's the curator-facing list rendered on the card.
    if isinstance(canonical.get("regs"), list):
        for raw in canonical["regs"]:
            if isinstance(raw, str) and raw and raw not in seen_regs:
                manual_regs.append(raw)
                seen_regs.add(raw)
    if manual_regs:
        uc["regs"] = manual_regs

    # ``cmp``: compact projection of the canonical ``compliance[]`` array
    # for the Phase 3a clause-level implementer UI. We only forward the
    # fields the detail panel and the two-level filter actually need so
    # ``data.js`` does not bloat the initial bundle. The full record
    # (assurance rationale, provenance, legal caveat, obligationRef,
    # etc.) stays in ``api/v1/compliance/clauses/*.json`` and is pulled
    # on demand when a user opens the panel. Keys used here match the
    # Phase 1 schema v1.6.0 fields: ``regulation`` / ``version`` /
    # ``clause`` / ``mode`` / ``assurance`` / ``controlObjective`` /
    # ``evidenceArtifact`` / ``clauseUrl``. Entries without
    # regulation+version+clause are dropped because they can't be
    # deep-linked in the clause filter.
    raw_compliance = canonical.get("compliance")
    if isinstance(raw_compliance, list):
        cmp_rows: list[dict[str, Any]] = []
        for entry in raw_compliance:
            if not isinstance(entry, dict):
                continue
            reg = entry.get("regulation")
            ver = entry.get("version")
            clause = entry.get("clause")
            if not (
                isinstance(reg, str)
                and reg
                and isinstance(ver, str)
                and ver
                and isinstance(clause, str)
                and clause
            ):
                continue
            row: dict[str, Any] = {
                "r": reg.strip(),
                "v": ver.strip(),
                "cl": clause.strip(),
            }
            mode = entry.get("mode")
            if isinstance(mode, str) and mode.strip():
                row["m"] = mode.strip()
            assurance = entry.get("assurance")
            if isinstance(assurance, str) and assurance.strip():
                row["a"] = assurance.strip()
            co = entry.get("controlObjective")
            if isinstance(co, str) and co.strip():
                row["co"] = co.strip()
            ea = entry.get("evidenceArtifact")
            if isinstance(ea, str) and ea.strip():
                row["ea"] = ea.strip()
            url = entry.get("clauseUrl")
            if isinstance(url, str) and url.strip():
                row["u"] = url.strip()
            cmp_rows.append(row)
        if cmp_rows:
            cmp_rows.sort(key=lambda x: (x["r"], x["v"], x["cl"]))
            uc["cmp"] = cmp_rows

    return uc


# ---------------------------------------------------------------------------
# Post-processor (shared by both loaders)
# ---------------------------------------------------------------------------


def _post_process_category(record: dict[str, Any], legacy) -> None:
    """Re-run the v6 build.py post-processor block on a category record.

    Mirrors lines 2231-2287 of build.py exactly so the resulting UC
    dicts are byte-identical to the legacy build's output.
    """
    cat_id = record.get("i", 0)
    for sub in record.get("s", []):
        sub_id = sub.get("i", "")
        for uc in sub.get("u", []):
            if legacy.is_escu_detection(uc):
                uc["escu"] = True
                uc["escu_rba"] = legacy._escu_is_rba(uc)
                uc["md"] = legacy.generate_escu_detailed_impl(uc)
                m_text = (uc.get("m") or "").lower()
                if m_text.startswith(legacy.ESCU_GENERIC_IMPL_PREFIX) or not m_text.strip():
                    uc["m"] = legacy.generate_escu_short_impl(uc)
            elif not (uc.get("md") or "").strip() and _products.applies(uc, "spl"):
                # The generated guide tells the reader to run the SPL;
                # only products that implement the UC in SPL get it.
                uc["md"] = legacy.generate_detailed_impl(uc)

            # Computed tags: re-assign both lists. An existing key keeps its
            # position; a missing one (the empty list) is appended here,
            # which is where the sidecar cache used to write it.
            if uc.pop("_eq_computed", False):
                uc["e"] = uc["e"] if "e" in uc else []
                uc["em"] = uc["em"] if "em" in uc else []
            else:
                sidecar_eq, sidecar_models = legacy._sidecar_equipment_tags(cat_id, uc.get("i"))
                if sidecar_eq is not None:
                    uc["e"] = sidecar_eq
                    uc["em"] = sidecar_models
                elif not uc.get("e"):
                    eq_ids, model_ids = legacy.equipment_ids_for_ta_string(uc.get("t"))
                    uc["e"] = eq_ids
                    uc["em"] = model_ids
                elif uc.get("em") is None:
                    # Content-loader path: ``e`` arrived from canonical (the
                    # legacy build had already derived it from the TA string
                    # at migration time and we round-tripped it), but
                    # ``em`` was dropped because it was an empty list (the
                    # migration script only emits non-empty fields). The
                    # legacy build always sets ``em`` to *some* list value
                    # — never leaves it ``None`` — so re-derive from the
                    # TA string here to restore byte-identical output.
                    _, model_ids = legacy.equipment_ids_for_ta_string(uc.get("t"))
                    uc["em"] = model_ids

            matched_apps = legacy.apps_for_ta_string(uc.get("t"))
            if matched_apps:
                uc["sapp"] = matched_apps
            ta_link = legacy.ta_link_for_ta_string(uc.get("t"))
            if ta_link:
                uc["ta_link"] = ta_link
            uc["pillar"] = legacy.assign_pillar(uc, cat_id)

            if not uc.get("premium"):
                auto_premium = legacy.assign_premium(uc)
                if auto_premium:
                    uc["premium"] = auto_premium

            manual_regs = set(uc.get("regs", []))
            auto_regs = set(legacy.assign_regulations(uc, cat_id, sub_id))
            final_regs = sorted(manual_regs | auto_regs)
            if final_regs:
                uc["regs"] = final_regs


# ---------------------------------------------------------------------------
# Quality score computation (Gold Standard)
# ---------------------------------------------------------------------------

_QUALITY_BRONZE_FIELDS = {"i", "n", "c", "f", "q", "v", "d", "t", "m"}
_QUALITY_SILVER_EXTRA = {"mtype", "md", "refs", "e", "ge", "wv"}
# Implementation fields (canonical name → short key). ``_QUALITY_BRONZE_FIELDS``
# carries the Splunk-platform one; other products swap in their ``requires``.
_QUALITY_IMPLEMENTATION_KEYS = {"spl": "q", "productArtifacts": "pra"}


def _quality_bronze_fields(uc: dict[str, Any]) -> set[str]:
    required = set(_products.requires(uc))
    wanted = {short for canon, short in _QUALITY_IMPLEMENTATION_KEYS.items() if canon in required}
    if wanted == {"q"}:
        return _QUALITY_BRONZE_FIELDS
    return (_QUALITY_BRONZE_FIELDS - set(_QUALITY_IMPLEMENTATION_KEYS.values())) | wanted
_QUALITY_GOLD_EXTRA = {"z", "em"}

_QS_BOILERPLATE_RE = re.compile(
    r"install the (?:ta|add-on|app) and (?:configure|enable)|"
    r"check (?:splunkd\.log|the logs|your data)|"
    r"ensure (?:the|your) (?:ta|add-on|app) is (?:installed|configured)",
    re.IGNORECASE,
)
_QS_PRODUCT_RE = re.compile(
    r"sourcetype\s*[=:\"]\s*\S+|index\s*=\s*\S+|"
    r"/(?:api|dna|v[12]|rest)/|inputs\.conf|modular\s+input|"
    r"(?:GET|POST|PUT)\s+/|\d+\s*(?:seconds?|minutes?|hours?)\b|"
    r"(?:RBAC|role|permission|SUPER-ADMIN|NETWORK-ADMIN)|"
    r"(?:Splunkbase|splunkbase)\s+\d{3,}",
    re.IGNORECASE,
)
_QS_SECTION_PATTERNS = [
    re.compile(r"(?:prerequisite|step\s*0|before\s+you\s+begin)", re.IGNORECASE),
    re.compile(r"(?:step\s*1|configure\s+data|data\s+collection)", re.IGNORECASE),
    re.compile(r"(?:step\s*2|create\s+the\s+search|understanding\s+this\s+spl)", re.IGNORECASE),
    re.compile(r"(?:step\s*3|validat)", re.IGNORECASE),
    re.compile(r"(?:step\s*4|step\s*5|operationaliz|troubleshoot)", re.IGNORECASE),
]


def _compute_quality(uc: dict[str, Any]) -> tuple[str, int, list[str]]:
    """Return (tier, depth_score, gaps) for a legacy-keyed UC dict."""

    def _present(key: str) -> bool:
        v = uc.get(key)
        if v is None:
            return False
        if isinstance(v, str):
            return len(v.strip()) > 0
        return True

    gaps: list[str] = []

    bronze_fields = _quality_bronze_fields(uc)

    # Bronze
    bronze = all(_present(k) for k in bronze_fields)
    if not bronze:
        missing = [k for k in bronze_fields if not _present(k)]
        return ("none", max(0, 10 - len(missing) * 2), [f"missing: {k}" for k in missing])

    depth = 25

    # Silver
    silver_missing = [k for k in _QUALITY_SILVER_EXTRA if not _present(k)]
    silver = not silver_missing
    md_text = uc.get("md", "") or ""
    sections_matched = 0
    if isinstance(md_text, str):
        sections_matched = sum(1 for p in _QS_SECTION_PATTERNS if p.search(md_text))
    if silver and isinstance(md_text, str):
        if sections_matched < 3:
            silver = False
            gaps.append(
                "detailedImplementation needs at least 3 named sections (has %d)" % sections_matched
            )
        if len(md_text) < 200:
            silver = False
            gaps.append(
                "detailedImplementation is too short for Silver (%d chars, need 200+)"
                % len(md_text)
            )
    if silver_missing:
        for k in silver_missing:
            _FIELD_LABELS = {
                "mtype": "monitoring type",
                "md": "detailed implementation",
                "refs": "references",
                "e": "equipment",
                "ge": "plain-language explanation",
                "wv": "wave",
            }
            gaps.append("add %s for Silver tier" % _FIELD_LABELS.get(k, k))
    if silver:
        depth = 50

    # Gold
    gold_missing = [k for k in _QUALITY_GOLD_EXTRA if not _present(k)]
    gold = silver and not gold_missing
    if gold and isinstance(md_text, str):
        if sections_matched < 4:
            gold = False
            gaps.append(
                "detailedImplementation needs at least 4 named sections for Gold (has %d)"
                % sections_matched
            )
        if len(md_text) < 500:
            gold = False
            gaps.append(
                "detailedImplementation is too short for Gold (%d chars, need 500+)" % len(md_text)
            )
        refs = uc.get("refs", "")
        if isinstance(refs, str):
            ref_count = len([u for u in refs.split("),") if u.strip()])
        else:
            ref_count = 0
        if ref_count < 2:
            gold = False
            gaps.append("add at least 2 references for Gold tier")
    elif silver and gold_missing:
        _GOLD_LABELS = {"z": "visualization guidance", "em": "equipment models"}
        for k in gold_missing:
            gaps.append("add %s for Gold tier" % _GOLD_LABELS.get(k, k))
    if gold:
        depth = 75

    # Depth bonuses/penalties with gap tracking
    has_specificity_bonus = False
    has_vendor_ui = False
    has_troubleshooting = False

    if isinstance(md_text, str) and md_text:
        specificity = len(_QS_PRODUCT_RE.findall(md_text))
        if specificity >= 5:
            depth += 10
            has_specificity_bonus = True
        elif specificity >= 3:
            depth += 5
            has_specificity_bonus = True
        elif specificity < 2 and len(md_text) > 300:
            gaps.append(
                "implementation lacks product-specific terms (sourcetypes, API paths, field names)"
            )

        sentences = [s.strip() for s in re.split(r"[.!?\n]", md_text) if len(s.strip()) > 15]
        if sentences:
            generic = sum(1 for s in sentences if _QS_BOILERPLATE_RE.search(s))
            if generic / len(sentences) > 0.5:
                depth -= 15
                gaps.append("implementation is >50%% generic boilerplate")

        md_lower = md_text.lower()
        has_vendor_ui = bool(
            re.search(
                r"vendor\s+(?:ui|dashboard|console|portal|gui)|compare\s+(?:to|with|against)\s+(?:the\s+)?(?:vendor|native)|"
                r"(?:assurance|dashboard|portal|console)\s*(?:>|›|→|page)|cross.?reference|verify\s+(?:in|against)\s+(?:the\s+)?(?:vendor|native)",
                md_lower,
            )
        )
        if has_vendor_ui:
            depth += 5
        elif gold:
            gaps.append("validation step should reference vendor UI for comparison")

        has_troubleshooting = bool(
            re.search(
                r"(?:no\s+events?\s+appear|events?\s+(?:are\s+)?missing|data\s+(?:is\s+)?not\s+(?:arriving|flowing|appearing))|"
                r"(?:permission\s+denied|access\s+denied|unauthorized|403|401)|"
                r"(?:timeout|connection\s+refused|unreachable|dns\s+resolution)|"
                r"(?:check\s+(?:that|whether|if)\s+the\s+(?:input|modular\s+input|scripted\s+input))",
                md_lower,
            )
        )
        if has_troubleshooting:
            depth += 5
        elif gold or silver:
            gaps.append("troubleshooting should mention product-specific failure modes")

    tier = "gold" if gold else ("silver" if silver else "bronze")
    return (tier, max(0, min(100, depth)), gaps)


_QUALITY_CACHE_PATH = _REPO_ROOT / ".cache" / "sidecar-quality-scores.json"
_RUBRIC_FILES = (
    _REPO_ROOT / "src" / "splunk_uc" / "audits" / "gold_profile.py",
    _REPO_ROOT / "src" / "splunk_uc" / "audits" / "gold_profile_v2.py",
    _REPO_ROOT / "src" / "splunk_uc" / "audits" / "_template_fingerprints.py",
)


def _rubric_stamp() -> str:
    digest = hashlib.sha256()
    for path in _RUBRIC_FILES:
        try:
            digest.update(path.read_bytes())
        except OSError:
            digest.update(b"missing")
    return digest.hexdigest()[:16]


_GENERATED_FIELD_SIDECAR_NAMES = {
    "v": "value",
    "ge": "grandmaExplanation",
    "description": "description",
}


def _scoring_view(canonical: dict[str, Any]) -> dict[str, Any]:
    """Sidecar the gold audit scores.

    Equipment tags are the computed ones. Empty lists are omitted. A
    stored empty list does not occur: the tag generator elides them.
    Non-empty computed lists match the lists the file used to store, so the
    depth score does not move when the keys leave the sidecar.

    A field listed in ``gf`` is machine-templated text and counts as absent,
    so a template never raises a tier.
    """
    from splunk_uc.generators.equipment_tags import tags_for_sidecar

    equipment, equipment_models = tags_for_sidecar(canonical)
    stored_eq = canonical.get("equipment") if isinstance(canonical.get("equipment"), list) else None
    stored_em = (
        canonical.get("equipmentModels")
        if isinstance(canonical.get("equipmentModels"), list)
        else None
    )
    same_eq = (stored_eq or None) == (equipment or None)
    same_em = (stored_em or None) == (equipment_models or None)
    generated = [
        _GENERATED_FIELD_SIDECAR_NAMES[key]
        for key in _generated_fields(canonical)
        if _GENERATED_FIELD_SIDECAR_NAMES[key] in canonical
    ]
    if same_eq and same_em and not generated:
        return canonical
    view = dict(canonical)
    for name in generated:
        view.pop(name, None)
    view.pop("equipment", None)
    view.pop("equipmentModels", None)
    if equipment:
        view["equipment"] = equipment
    if equipment_models:
        view["equipmentModels"] = equipment_models
    return view


def _score_canonical(canonical: dict[str, Any], uc_path: Path) -> dict[str, Any] | None:
    """Gold v1 + v2 depth fields for one sidecar. None when scoring is unavailable."""
    if _audit_uc_gold_v1 is None or _audit_uc_gold_v2 is None:
        return None
    audit_path = uc_path
    try:
        audit_path.relative_to(_REPO_ROOT)
    except ValueError:
        audit_path = _REPO_ROOT / uc_path.name
    canonical = _scoring_view(canonical)
    try:
        v1 = _audit_uc_gold_v1(canonical, audit_path)
        v2 = _audit_uc_gold_v2(canonical, audit_path)
    except ValueError:
        return None
    tier = v1["tier"]
    if v2["tier"] == "v2-pass":
        tier = "gold"
    gaps = list(v1.get("gaps") or [])
    if v2["tier"] != "v2-pass":
        gaps.extend(v2.get("gaps") or [])
    return {"_qs": v1["depth_score"], "_qt": tier, "_qg": gaps}


def _score_file(path_str: str) -> dict[str, Any] | None:
    """Worker entry: re-read one sidecar and score it. Returns the content digest."""
    path = Path(path_str)
    try:
        raw = path.read_bytes()
        canonical = json.loads(raw)
    except (OSError, json.JSONDecodeError, UnicodeError):
        return None
    scored = _score_canonical(canonical, path)
    if scored is None:
        return None
    scored["_digest"] = hashlib.sha256(raw).hexdigest()
    return scored


def _apply_quality(uc_short: dict[str, Any], scored: dict[str, Any]) -> None:
    uc_short["_qs"] = scored["_qs"]
    uc_short["_qt"] = scored["_qt"]
    if scored.get("_qg"):
        uc_short["_qg"] = list(scored["_qg"])


class _QualityScoreCache:
    """Content-hash cache of sidecar quality scores. A rubric change drops it."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _QUALITY_CACHE_PATH
        self.scores: dict[str, dict[str, Any]] = {}
        self.seen: set[str] = set()
        self._stamp = _rubric_stamp()
        self._dirty = False
        if self.path.is_file():
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                payload = {}
            if payload.get("rubric") == self._stamp and isinstance(payload.get("scores"), dict):
                self.scores = payload["scores"]

    def covers(self, uc_path: Path) -> bool:
        try:
            uc_path.resolve().relative_to((_REPO_ROOT / "content").resolve())
        except ValueError:
            return False
        return os.environ.get("SPLUNK_UC_QUALITY_CACHE", "1") != "0"

    def lookup(self, raw: bytes) -> dict[str, Any] | None:
        digest = hashlib.sha256(raw).hexdigest()
        self.seen.add(digest)
        return self.scores.get(digest)

    def store(self, scored: dict[str, Any]) -> None:
        digest = scored.get("_digest")
        if not digest:
            return
        self.scores[digest] = {
            "_qs": scored["_qs"],
            "_qt": scored["_qt"],
            "_qg": list(scored.get("_qg") or []),
        }
        self.seen.add(digest)
        self._dirty = True

    def save(self) -> None:
        if not self.seen:
            return
        kept = {digest: self.scores[digest] for digest in self.seen if digest in self.scores}
        if not self._dirty and set(kept) == set(self.scores):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"rubric": self._stamp, "scores": kept}
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        tmp.replace(self.path)


class _QualityPool:
    """Score cache misses across processes once a category has enough of them."""

    def __init__(self) -> None:
        self._pool: ProcessPoolExecutor | None = None

    def score(
        self, misses: list[tuple[dict[str, Any], Path]]
    ) -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
        if not misses:
            return []
        paths = [str(path) for _uc, path in misses]
        if len(paths) < 48:
            scored = [_score_file(path) for path in paths]
        else:
            if self._pool is None:
                workers = min(8, os.cpu_count() or 2)
                self._pool = ProcessPoolExecutor(max_workers=workers)
            scored = list(self._pool.map(_score_file, paths, chunksize=32))
        return list(zip((uc for uc, _path in misses), scored, strict=True))

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown()
            self._pool = None


def _attach_sidecar_quality_scores(
    uc_short: dict[str, Any],
    canonical: dict[str, Any],
    uc_path: Path,
) -> None:
    """Score from canonical sidecar truth (gold v1 + v2 audits)."""
    scored = _score_canonical(canonical, uc_path)
    if scored:
        _apply_quality(uc_short, scored)


def _inject_quality_scores(record: dict[str, Any]) -> None:
    """Add quality scores to each UC and aggregate per subcategory."""
    for sub in record.get("s", []):
        scores: list[int] = []
        tier_dist = {"gold": 0, "silver": 0, "bronze": 0, "none": 0}
        for uc in sub.get("u", []):
            if "_qt" in uc and "_qs" in uc:
                tier = uc["_qt"]
                depth = int(uc["_qs"])
            else:
                tier, depth, gaps = _compute_quality(uc)
                uc["_qs"] = depth
                uc["_qt"] = tier
                if gaps:
                    uc["_qg"] = gaps
            scores.append(depth)
            tier_dist[tier] = tier_dist.get(tier, 0) + 1
        if scores:
            sub["qa"] = round(sum(scores) / len(scores), 1)
            sub["qd"] = tier_dist


# ---------------------------------------------------------------------------
# Cat-meta loaders
# ---------------------------------------------------------------------------


def _load_cat_meta(cat: Catalog, project_root: Path) -> None:
    if cat.loader == _LOADER_CONTENT:
        _load_cat_meta_from_content(cat, project_root)
        return
    # Legacy markdown-only path is no longer reachable: the
    # ``use-cases/`` corpus was retired in v8.2.0 and the build now
    # always selects the SSOT (content/) loader. We keep this branch as
    # an explicit error so any future regression that re-enables the
    # legacy loader fails loudly instead of silently falling back to
    # the deleted markdown tree.
    raise RuntimeError(
        "Legacy markdown loader is no longer supported; build must run with "
        "the JSON SSOT (content/) loader.",
    )


def _load_cat_meta_from_content(cat: Catalog, project_root: Path) -> None:
    """Build ``cat_meta`` from per-category ``_category.json`` files.

    Mirrors what ``parse_index_metadata`` returns for the cat_meta half
    (icon/desc/quick). Quick-Start data is exposed via the per-category
    JSON's ``quickStart`` field; the renderers that need it should read
    it from there.
    """
    content_dir = project_root / "content"
    if not content_dir.exists():
        return
    out: dict[str, CategoryMeta] = {}
    for cat_dir in sorted(content_dir.iterdir()):
        if not cat_dir.is_dir():
            continue
        meta_path = cat_dir / "_category.json"
        if not meta_path.exists():
            continue
        try:
            with meta_path.open(encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        cid = meta.get("id")
        if cid is None:
            continue
        entry: CategoryMeta = {"icon": "", "desc": ""}
        if meta.get("icon"):
            entry["icon"] = meta["icon"]
        if meta.get("description"):
            entry["desc"] = meta["description"]
        if meta.get("plainLanguage"):
            entry["plain"] = meta["plainLanguage"]
        if meta.get("quickTip"):
            entry["quick"] = meta["quickTip"]
        out[str(cid)] = entry
    cat.cat_meta = out


def _load_cat_groups(cat: Catalog) -> None:
    """Read CAT_GROUPS from the canonical enrichment module (P1 step 1)."""
    cat.cat_groups = _enrichment.CAT_GROUPS


def _load_equipment(cat: Catalog) -> None:
    """Read EQUIPMENT from the canonical enrichment module (P1 step 1)."""
    cat.equipment = _enrichment.EQUIPMENT


def _load_regulations(cat: Catalog, project_root: Path) -> None:
    p = project_root / "data" / "regulations.json"
    if not p.exists():
        return
    try:
        with p.open(encoding="utf-8") as f:
            obj = json.load(f)
    except (OSError, json.JSONDecodeError):
        return

    candidates = []
    if isinstance(obj, dict):
        for key in ("frameworks", "regulations"):
            if isinstance(obj.get(key), list):
                candidates = obj[key]
                break
    elif isinstance(obj, list):
        candidates = obj

    for reg in candidates:
        if not isinstance(reg, dict):
            continue
        reg_id = reg.get("id") or reg.get("shortName") or reg.get("name")
        if not reg_id:
            continue
        # Cast: data/regulations.json is validated against the RegulationFramework
        # shape by audit_compliance_mappings.py at CI time; see types.py.
        cat.regulations[str(reg_id)] = reg  # type: ignore[assignment]


def _load_recently_added(cat: Catalog, project_root: Path) -> None:
    p = project_root / "recently-added.json"
    if not p.exists():
        return
    try:
        with p.open(encoding="utf-8") as f:
            cat.recently_added = json.load(f) or []
    except (OSError, json.JSONDecodeError, ValueError):
        cat.recently_added = []


def _load_facets(cat: Catalog) -> None:
    """Build filter facets from the canonical enrichment helper (P1 step 1)."""
    if hasattr(_enrichment, "extract_filter_facets"):
        cat.facets = _enrichment.extract_filter_facets(cat.categories)


# ---------------------------------------------------------------------------
# Diagnostics helpers (used by tests / CLI)
# ---------------------------------------------------------------------------


def loader_kind() -> str:
    """Public read of the active loader kind. Test-friendly."""
    return _resolve_loader_kind()


__all__ = [
    "Catalog",
    "empty",
    "load",
    "loader_kind",
]


# Internal: keep ``re`` import live (used inside helper hooks once
# ``_canonical_uc_to_legacy`` grows free-form parsing). Avoid the
# F401 lint warning explicitly.
_ = re
