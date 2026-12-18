"""Detect bulk-enricher template fingerprints in UC sidecars.

Shared by ``audit-template-provenance`` and ``audit-text-quality``.
Fingerprints mirror strings emitted by:

* ``scripts/enrich_gold_v2_bulk.py`` (GENERIC_KFP, controlTest, exclusions, evidence)
* ``scripts/enrich_gold_v1_backfill.py`` (visualization stub, DEFAULT_REFS)
* ``scripts/uplift_remaining_compliance.py`` (compliance KFP skeleton)

The v2 families (``detect_template_flags_v2``) cover the later generation of
generated prose: self-referential UC IDs inside narrative fields, the
"Variant N confirms" control-test skeleton, title-token lists, and the
shared evidence / exclusions / value sentence skeletons. They are reported
separately from the v1 flags so existing ``--max-any`` caps keep their
meaning.
"""

from __future__ import annotations

import re
from typing import Any, Literal

Priority = Literal["P0", "P1", "P2", "P3", "P4"]

GENERIC_KFP_PREFIX = "1. **Scheduled maintenance windows**"
GENERIC_CONTROLTEST_PHRASE = "On a lab host or staging index"
GENERIC_EXCLUSIONS_PHRASE = "Does not replace enterprise SIEM correlation"
GENERIC_EVIDENCE_RE = re.compile(
    r"Saved search uc_\d+_\d+_\d+_.*, dashboard panel tied to this UC, "
    r"weekly CSV export archived to index=evidence",
    re.IGNORECASE,
)
VISUALIZATION_STUB_RE = re.compile(
    r"top row single-value tiles for alert count",
    re.IGNORECASE,
)
BANNED_LOOKUP_NAMES = (
    "operational_exceptions.csv",
    "monitoring_exceptions.csv",
)

GENERIC_REF_URLS = (
    "https://docs.splunk.com/Documentation/Splunk",
    "https://docs.splunk.com/Documentation/Splunk/latest/SearchReference/What'sInThisManual",
    "https://docs.splunk.com/Documentation/CIM",
    "https://splunkbase.splunk.com/app/617",
)

INDEX_TOKEN_RE = re.compile(r"index\s*=\s*([a-zA-Z0-9_\-]+)", re.IGNORECASE)
SOURCETYPE_TOKEN_RE = re.compile(
    r"sourcetype\s*[=:]\s*['\"]?([a-zA-Z0-9_:\-\.]+)", re.IGNORECASE
)
SPLUNKBASE_TOKEN_RE = re.compile(
    r"(?:Splunkbase\s+(\d{2,5})|splunkbase\.splunk\.com/app/(\d+))",
    re.IGNORECASE,
)
TITLE_WORD_RE = re.compile(r"\b[a-zA-Z]{4,}\b")

FULL_V2_TEMPLATE_FLAGS = frozenset(
    {
        "generic_kfp",
        "generic_controlTest",
        "generic_exclusions",
        "generic_evidence",
    }
)


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def _reference_urls(references: Any) -> list[str]:
    if not isinstance(references, list):
        return []
    urls: list[str] = []
    for entry in references:
        if isinstance(entry, dict):
            url = entry.get("url")
            if isinstance(url, str) and url.strip():
                urls.append(url.strip())
    return urls


def detect_template_flags(uc: dict[str, Any]) -> list[str]:
    """Return sorted template-fingerprint flag IDs present on this sidecar."""
    flags: set[str] = set()

    kfp = _as_str(uc.get("knownFalsePositives"))
    if kfp.startswith(GENERIC_KFP_PREFIX):
        flags.add("generic_kfp")
    for banned in BANNED_LOOKUP_NAMES:
        if banned in kfp:
            flags.add("generic_kfp")

    ct = uc.get("controlTest")
    if isinstance(ct, dict):
        pos = _as_str(ct.get("positiveScenario"))
        neg = _as_str(ct.get("negativeScenario"))
        if GENERIC_CONTROLTEST_PHRASE in pos:
            flags.add("generic_controlTest")
        if "operational_exceptions.csv" in neg:
            flags.add("generic_controlTest")

    exclusions = _as_str(uc.get("exclusions"))
    if GENERIC_EXCLUSIONS_PHRASE in exclusions:
        flags.add("generic_exclusions")

    evidence = _as_str(uc.get("evidence"))
    if GENERIC_EVIDENCE_RE.search(evidence):
        flags.add("generic_evidence")

    visualization = _as_str(uc.get("visualization"))
    if VISUALIZATION_STUB_RE.search(visualization):
        flags.add("generic_visualization")

    ref_urls = _reference_urls(uc.get("references"))
    generic_ref_hits = sum(1 for url in ref_urls if url in GENERIC_REF_URLS)
    if generic_ref_hits >= 3 and len(ref_urls) <= 4:
        flags.add("generic_references")

    return sorted(flags)


_UC_ID_RE = r"UC-\d+\.\d+\.\d+"

V2_CONTROLTEST_VARIANT_RE = re.compile(r"\bVariant \d+ confirms\b")
V2_CONTROLTEST_SKELETON_RE = re.compile(rf"^{_UC_ID_RE} (?:positive|negative) \(")
V2_PURPOSE_BUILT_PHRASE = "Purpose-built for"
V2_KFP_SELFREF_HEADING_RE = re.compile(
    rf"\*\*[^*\n]*(?:\({_UC_ID_RE}\)|for {_UC_ID_RE})\*\*"
)
V2_EVIDENCE_SKELETON_RE = re.compile(
    rf"^Saved search `[^`]+` \({_UC_ID_RE}\), SOC dashboard panel"
)
V2_EXCLUSIONS_SKELETON_RE = re.compile(
    r"^(?:Covers the detection logic documented for '"
    r"|Covers personal hobby monitoring for '.*' only\.)"
)
V2_TITLE_TOKEN_SALAD_RE = re.compile(
    rf"{_UC_ID_RE} — (?:[A-Z][\w/+.&-]*, )+[A-Z][\w/+.&-]* —"
)
V2_EXCEPTION_REGISTER = "ops_exception_register.csv"
V2_LANTERN_ROOT_URL = "https://lantern.splunk.com"

#: v2 flag id -> (sidecar field the residue lives in, human description).
V2_FAMILIES: dict[str, tuple[str, str]] = {
    "v2_description_selfref": (
        "description",
        "description cites its own UC ID instead of describing the detection",
    ),
    "v2_description_purpose_built": (
        "description",
        "description carries the generated 'Purpose-built for ...' sentence",
    ),
    "v2_description_title_salad": (
        "description",
        "description lists title tokens ('UC-X — A, B, C —') instead of prose",
    ),
    "v2_value_selfref": (
        "value",
        "value statement cites its own UC ID (generated value skeleton)",
    ),
    "v2_controlTest_variant": (
        "controlTest",
        "control test carries the generated 'Variant N confirms' sentence",
    ),
    "v2_controlTest_skeleton": (
        "controlTest",
        "control test opens with the generated 'UC-X positive/negative (...)' skeleton",
    ),
    "v2_kfp_selfref_heading": (
        "knownFalsePositives",
        "false-positive headings cite the UC ID (generated KFP skeleton)",
    ),
    "v2_exception_register": (
        "knownFalsePositives",
        "generic ops_exception_register.csv suppression lookup",
    ),
    "v2_evidence_skeleton": (
        "evidence",
        "evidence uses the shared 'Saved search ... SOC dashboard panel' skeleton",
    ),
    "v2_exclusions_skeleton": (
        "exclusions",
        "exclusions use the shared 'Covers the detection logic documented for' skeleton",
    ),
    "v2_lantern_root_reference": (
        "references",
        "reference points at the Splunk Lantern home page, not a specific article",
    ),
}


def _uc_id(uc: dict[str, Any]) -> str:
    raw = _as_str(uc.get("id")).strip()
    if not raw:
        return ""
    return raw if raw.startswith("UC-") else f"UC-{raw}"


def detect_template_flags_v2(uc: dict[str, Any]) -> list[str]:
    """Return sorted v2 template-family flag IDs (see ``V2_FAMILIES``)."""
    flags: set[str] = set()
    uc_id = _uc_id(uc)

    description = _as_str(uc.get("description"))
    if uc_id and uc_id in description:
        flags.add("v2_description_selfref")
    if V2_PURPOSE_BUILT_PHRASE in description:
        flags.add("v2_description_purpose_built")
    if V2_TITLE_TOKEN_SALAD_RE.search(description):
        flags.add("v2_description_title_salad")

    if uc_id and uc_id in _as_str(uc.get("value")):
        flags.add("v2_value_selfref")

    ct = uc.get("controlTest")
    if isinstance(ct, dict):
        pos = _as_str(ct.get("positiveScenario"))
        neg = _as_str(ct.get("negativeScenario"))
        if V2_CONTROLTEST_VARIANT_RE.search(pos) or V2_CONTROLTEST_VARIANT_RE.search(neg):
            flags.add("v2_controlTest_variant")
        if V2_CONTROLTEST_SKELETON_RE.search(pos) or V2_CONTROLTEST_SKELETON_RE.search(neg):
            flags.add("v2_controlTest_skeleton")

    kfp = _as_str(uc.get("knownFalsePositives"))
    if V2_KFP_SELFREF_HEADING_RE.search(kfp):
        flags.add("v2_kfp_selfref_heading")
    if V2_EXCEPTION_REGISTER in kfp:
        flags.add("v2_exception_register")

    if V2_EVIDENCE_SKELETON_RE.search(_as_str(uc.get("evidence"))):
        flags.add("v2_evidence_skeleton")
    if V2_EXCLUSIONS_SKELETON_RE.search(_as_str(uc.get("exclusions"))):
        flags.add("v2_exclusions_skeleton")

    if any(
        url.rstrip("/") == V2_LANTERN_ROOT_URL for url in _reference_urls(uc.get("references"))
    ):
        flags.add("v2_lantern_root_reference")

    return sorted(flags)


#: Value templates written by the retired handcraft generator. Each one only
#: restates the title, a sourcetype and a rotating category phrase.
VALUE_REMOVABLE_TEMPLATES: dict[str, re.Pattern[str]] = {
    "V1": re.compile(rf"^For '.*', {_UC_ID_RE} converts"),
    "V2": re.compile(rf"^Operators running {_UC_ID_RE} on"),
    "V3": re.compile(rf"^{_UC_ID_RE} operationalises '"),
    "V4": re.compile(rf"^{_UC_ID_RE} accelerates insight into"),
    "V5": re.compile(rf"^{_UC_ID_RE} helps teams contain"),
    "V6": re.compile(rf"^Tracking .* via {_UC_ID_RE}"),
    "V7": re.compile(rf"^{_UC_ID_RE} gives .* teams"),
}

#: Templated values that are flagged but not removed.
VALUE_FLAGGED_TEMPLATES: dict[str, re.Pattern[str]] = {
    "V8": re.compile(r"^Operations and risk leaders in .* use signals from"),
    "V9": re.compile(rf"^Alerting on .* through {_UC_ID_RE}"),
}

#: Template families per narrative field. Every pattern matches wording that
#: only the retired generators produced; hand-written text does not use it.
#: A sidecar citing its own UC ID in ``description``, ``value`` or
#: ``controlTest`` is a further family (``self_ref``), checked in code.
FIELD_TEMPLATE_PATTERNS: dict[str, dict[str, re.Pattern[str]]] = {
    "description": {
        "scheduled_window": re.compile(r"`the scheduled window`"),
        "configured_threshold": re.compile(r"\bconfigured threshold\b"),
        "configured_sourcetype": re.compile(r"`configured sourcetype`"),
        "target_index": re.compile(r"\bindex=target_index\b"),
        "watch_terms": re.compile(r"\bWatch terms:"),
        "threshold_bundle": re.compile(r"\bThreshold bundle:"),
        "keyword_routing": re.compile(r"Mapped to keywords .* for dashboard routing"),
        "purpose_built": re.compile(re.escape(V2_PURPOSE_BUILT_PHRASE)),
        "title_salad": V2_TITLE_TOKEN_SALAD_RE,
        "ops_risk_sentence": re.compile(
            r"telemetry in `index=[^`]+` to surface operational risk before it impacts"
        ),
        "continuous_validation": re.compile(
            r"Splunk continuously validates .* using the saved search in this UC"
        ),
    },
    "value": {
        **{f"value_{k.lower()}": p for k, p in VALUE_REMOVABLE_TEMPLATES.items()},
        **{f"value_{k.lower()}": p for k, p in VALUE_FLAGGED_TEMPLATES.items()},
    },
    "evidence": {
        "saved_search_skeleton": V2_EVIDENCE_SKELETON_RE,
        "audit_evidence_export": re.compile(r"weekly export to `index=audit_evidence`"),
        "audit_evidence_archive": re.compile(
            r"^Saved search results archived to the `audit_evidence` index with .* control tagging"
        ),
        "restricted_audit_index": re.compile(
            r"^Saved search `\d+_\d+_\d+_evidence` archived to restricted audit index\.$"
        ),
        "evidence_v1": GENERIC_EVIDENCE_RE,
    },
    "exclusions": {
        "covers_detection_logic": V2_EXCLUSIONS_SKELETON_RE,
        "out_of_scope_boilerplate": re.compile(
            r"^Excludes test/sandbox environments, pre-production systems, "
            r"development instances without regulated data"
        ),
        "maintenance_boilerplate": re.compile(
            r"^Exclude planned maintenance windows, DR exercises, vendor pack updates, "
            r"and seasonal demand patterns"
        ),
        "exclusions_v1": re.compile(re.escape(GENERIC_EXCLUSIONS_PHRASE)),
    },
    "controlTest": {
        "uc_skeleton": V2_CONTROLTEST_SKELETON_RE,
        "variant_n": V2_CONTROLTEST_VARIANT_RE,
        "lab_host_v1": re.compile(re.escape(GENERIC_CONTROLTEST_PHRASE)),
    },
}
SELF_REF_FIELDS = ("description", "value", "controlTest")


def _field_texts(uc: dict[str, Any], field: str) -> list[str]:
    if field == "controlTest":
        ct = uc.get("controlTest")
        if not isinstance(ct, dict):
            return []
        return [_as_str(ct.get(k)) for k in ("positiveScenario", "negativeScenario")]
    return [_as_str(uc.get(field))]


def field_template_families(uc: dict[str, Any]) -> dict[str, list[str]]:
    """Map each narrative field to the template families its text matches.

    Fields with no match are left out, so an empty dict means no template text.
    """
    uc_id = _uc_id(uc)
    out: dict[str, list[str]] = {}
    for field, patterns in FIELD_TEMPLATE_PATTERNS.items():
        texts = [t for t in _field_texts(uc, field) if t.strip()]
        if not texts:
            continue
        hits = {name for name, pat in patterns.items() if any(pat.search(t) for t in texts)}
        if (
            field in SELF_REF_FIELDS
            and uc_id
            and any(re.search(rf"{re.escape(uc_id)}(?![\d.]*\d)", t) for t in texts)
        ):
            hits.add("self_ref")
        if hits:
            out[field] = sorted(hits)
    return out


GE_BROKEN_SENTENCE_PREFIX = "It turns "

#: ``generated_fields`` result entries are catalogue keys where one exists
#: (``v`` value, ``ge`` grandmaExplanation). ``description`` has no catalogue key.
GENERATED_FIELD_KEYS = ("description", "ge", "v")


def removable_value_template(value: Any) -> str | None:
    """Id (V1-V7) of the removable value template ``value`` matches, else None."""
    text = _as_str(value).strip()
    if not text:
        return None
    for family, pattern in VALUE_REMOVABLE_TEMPLATES.items():
        if pattern.search(text):
            return family
    return None


def generated_fields(uc: dict[str, Any]) -> list[str]:
    """Catalogue keys of the narrative fields whose text is machine-templated.

    Returns a sorted subset of ``GENERATED_FIELD_KEYS``: ``v`` (value),
    ``ge`` (grandmaExplanation) and ``description``. Only per-record
    patterns count, so the result depends on this sidecar alone.
    """
    fields: set[str] = set()
    uc_id = _uc_id(uc)

    value = _as_str(uc.get("value")).strip()
    if value and (
        (uc_id and uc_id in value)
        or removable_value_template(value)
        or any(p.search(value) for p in VALUE_FLAGGED_TEMPLATES.values())
    ):
        fields.add("v")

    description = _as_str(uc.get("description"))
    if (
        (uc_id and uc_id in description)
        or V2_PURPOSE_BUILT_PHRASE in description
        or V2_TITLE_TOKEN_SALAD_RE.search(description)
    ):
        fields.add("description")

    ge = _as_str(uc.get("grandmaExplanation")).strip()
    title = _as_str(uc.get("title")).strip()
    if ge and (
        ge.startswith(GE_BROKEN_SENTENCE_PREFIX)
        or (title and ge.endswith((f" — {title}", f" - {title}")))
    ):
        fields.add("ge")

    return sorted(fields)


def v2_flags_in_fields(flags: list[str] | set[str], fields: set[str]) -> list[str]:
    """Subset of v2 ``flags`` whose residue lives in one of ``fields``."""
    return sorted(flag for flag in flags if V2_FAMILIES.get(flag, ("", ""))[0] in fields)


def is_fully_templated_v2(flags: list[str] | set[str]) -> bool:
    """True when all four v2 bulk narrative fingerprints are present."""
    return FULL_V2_TEMPLATE_FLAGS.issubset(set(flags))


def extract_domain_tokens(uc: dict[str, Any]) -> set[str]:
    """Tokens an agent must reflect in hand-crafted narrative fields."""
    tokens: set[str] = set()
    for field_name in ("spl", "dataSources", "app", "title", "implementation"):
        text = _as_str(uc.get(field_name))
        for match in INDEX_TOKEN_RE.finditer(text):
            tokens.add(match.group(1).lower())
        for match in SOURCETYPE_TOKEN_RE.finditer(text):
            tokens.add(match.group(1).lower())
        for match in SPLUNKBASE_TOKEN_RE.finditer(text):
            sid = match.group(1) or match.group(2)
            if sid:
                tokens.add(f"splunkbase_{sid}")
    title = _as_str(uc.get("title"))
    for word in TITLE_WORD_RE.findall(title):
        lowered = word.lower()
        if lowered not in {"monitoring", "detection", "alert", "use", "case"}:
            tokens.add(lowered)
    return tokens


def infer_priority(uc: dict[str, Any], *, rel_path: str = "") -> Priority:
    """Queue priority for hand-craft burndown."""
    flags = detect_template_flags(uc)
    if not flags:
        return "P4"

    compliance = uc.get("compliance")
    if isinstance(compliance, list):
        for entry in compliance:
            if not isinstance(entry, dict):
                continue
            assurance = _as_str(entry.get("assurance")).lower()
            if assurance == "full":
                return "P0"

    if "cat-10-" in rel_path or "cat-17-" in rel_path or "cat-09-" in rel_path:
        return "P1"
    if "cat-25-" in rel_path:
        return "P3"
    return "P2"
