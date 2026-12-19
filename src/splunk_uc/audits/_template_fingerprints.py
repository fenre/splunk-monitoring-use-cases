"""Detect bulk-enricher template fingerprints in UC sidecars.

Shared by ``audit-template-text``, ``audit-text-quality`` and ``honesty-report``.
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
from collections import Counter
from typing import Any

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
V2_KFP_SELFREF_HEADING_RE = re.compile(rf"\*\*[^*\n]*(?:\({_UC_ID_RE}\)|for {_UC_ID_RE})\*\*")
V2_EVIDENCE_SKELETON_RE = re.compile(rf"^Saved search `[^`]+` \({_UC_ID_RE}\), SOC dashboard panel")
V2_EXCLUSIONS_SKELETON_RE = re.compile(
    r"^(?:Covers the detection logic documented for '"
    r"|Covers personal hobby monitoring for '.*' only\.)"
)
V2_TITLE_TOKEN_SALAD_RE = re.compile(rf"{_UC_ID_RE} — (?:[A-Z][\w/+.&-]*, )+[A-Z][\w/+.&-]* —")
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

    if any(url.rstrip("/") == V2_LANTERN_ROOT_URL for url in _reference_urls(uc.get("references"))):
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
#: A sidecar citing its own UC ID in ``description`` or ``value`` is a
#: further family (``self_ref``), checked in code.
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
        "replay_sample": re.compile(r"^Replay sample `[^`]+` events (?:with|matching) "),
    },
}
SELF_REF_FIELDS = ("description", "value")

#: Bold titles of generated ``knownFalsePositives`` list items. A title that
#: cites a UC ID, or an item body that quotes the sidecar's own title, is a
#: further family (``self_ref_title`` / ``quotes_own_title``), checked in code.
KFP_TITLE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ops_skeleton": re.compile(
        r"^(?:Maintenance window on |Batch `[^`]+` on |Onboarding burst for |Synthetic probe on )"
    ),
    "capacity_skeleton": re.compile(
        r"^(?:Patch Tuesday on |Nightly backup I/O on |New host onboarding$)"
    ),
    "rba_skeleton": re.compile(
        r"^(?:Approved exercise replay|Sibling rule interference|Macro or lookup drift)$"
    ),
    "escu_skeleton": re.compile(
        r"^(?:ESCU content update|TA field alias drift on |Approved atomic test on |EDR bulk install on )"
    ),
    "compliance_skeleton": re.compile(
        r"^(?:External assessor sampling|Planned maintenance affecting control telemetry"
        r"|Third-party processor under contract|Authorised .+ testing"
        r"|Scheduled register refresh lag|Emergency break-glass access)$"
    ),
    "nis2_skeleton": re.compile(
        r"^(?:Unclassified / pre-classified mapping lag|Authorised control exercise"
        r"|Evidence artefact delay|Proxy awareness timestamp)$"
    ),
    "network_skeleton": re.compile(
        r"^(?:Certificate or EAP profile rollout|RADIUS/PSN maintenance restart"
        r"|Guest or IoT onboarding surge|Approved pen-test or scanner traffic"
        r"|Vulnerability scanner signature matches|Policy push during change window"
        r"|Encrypted traffic inspection gap|Red-team C2 simulation"
        r"|Remote workforce login storm|IdP or SAML metadata refresh"
        r"|Split-tunnel policy change|Synthetic ZTNA health checks)$"
    ),
    "soc_skeleton": re.compile(
        r"^(?:Approved vulnerability scanner|Signature definition update|Red-team emulation"
        r"|Backup replication traffic|Active major incident triage|Correlation rule tuning"
        r"|Risk-Based Alerting aggregation|Holiday on-call gap)$"
    ),
    "soci_skeleton": re.compile(
        r"^(?:Planned maintenance window|Pen-test / red-team activity"
        r"|Vendor remote-access sessions|Regulatory transition / grace period)$"
    ),
}
#: Generated "Suppression mechanism" paragraphs naming an exception register
#: that no add-on or use case defines.
KFP_SUPPRESSION_RE = re.compile(
    r"^\*\*Suppression(?: mechanism)?(?::\*\*|\*\*:) "
    r"(?:(?:ES Notable Event Suppression or )?`[^`]+\.csv` keyed on "
    r"|filter results with lookup `[a-z0-9]+(?:_\d+){3}_exceptions`)"
)
_KFP_ITEM_RE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+")
_KFP_TITLE_RE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+\*\*(.+?)\*\*")
_KFP_NUMBER_RE = re.compile(r"^(\s*)\d+([.)])")


def split_kfp_blocks(text: str) -> list[tuple[str, str]]:
    """Split a known-false-positives text into ``(separator, block)`` pairs.

    A block starts after a blank line or at a list item; ``separator`` is the
    whitespace that preceded it, so joining the pairs restores the text.
    """
    blocks: list[tuple[str, str]] = []
    sep = ""
    for i, part in enumerate(re.split(r"(\n\s*\n)", text)):
        if i % 2:
            sep = part
            continue
        current: list[str] = []
        for line in part.split("\n"):
            if current and _KFP_ITEM_RE.match(line):
                blocks.append((sep, "\n".join(current)))
                sep, current = "\n", []
            current.append(line)
        if "\n".join(current).strip():
            blocks.append((sep, "\n".join(current)))
    return blocks


def kfp_block_family(block: str, uc_id: str, title: str) -> str | None:
    """Template family of one known-false-positives block, else None."""
    text = block.strip()
    if KFP_SUPPRESSION_RE.match(text):
        return "suppression_register"
    m = _KFP_TITLE_RE.match(text)
    if not m:
        return None
    heading = m.group(1).strip()
    for name, pattern in KFP_TITLE_PATTERNS.items():
        if pattern.search(heading):
            return name
    if re.search(_UC_ID_RE, heading):
        return "self_ref_title"
    if title and re.search(rf"['\"\u201c\u2018]{re.escape(title)}['\"\u201d\u2019]", text):
        return "quotes_own_title"
    return None


def kfp_template_families(uc: dict[str, Any]) -> list[str]:
    """Sorted template families found in ``knownFalsePositives``."""
    text = _as_str(uc.get("knownFalsePositives"))
    uc_id, title = _uc_id(uc), _as_str(uc.get("title")).strip()
    return sorted(
        {f for _, b in split_kfp_blocks(text) if (f := kfp_block_family(b, uc_id, title))}
    )


#: A ``grandmaExplanation`` whose last ``GE_ENDING_WORDS`` words are shared by
#: at least ``GE_MIN_REPEATS`` use cases ends in a stock sentence.
GE_ENDING_WORDS = 9
GE_MIN_REPEATS = 5


def ge_ending(text: str) -> str:
    words = _as_str(text).split()
    return " ".join(words[-GE_ENDING_WORDS:]) if len(words) >= GE_ENDING_WORDS else ""


def ge_shared_endings(ucs: list[dict[str, Any]]) -> set[str]:
    """Endings of ``grandmaExplanation`` shared by ``GE_MIN_REPEATS`` or more of ``ucs``."""
    counts = Counter(ge_ending(_as_str(uc.get("grandmaExplanation"))) for uc in ucs)
    return {e for e, n in counts.items() if e and n >= GE_MIN_REPEATS}


#: A ``detailedImplementation`` sentence or code block whose skeleton (see
#: ``di_skeleton``) appears in at least this many use cases is generated text.
DI_MIN_REPEATS = 100
_DI_FENCE_RE = re.compile(r"^\s*```")
_DI_HEADING_RE = re.compile(
    r"^\s*(?:#{1,6} \S.*|\*\*[^*]+\*\*:?|Step \d+\s*[\u2014\u2013-].*"
    r"|[A-Z][^.!?:;]{0,60}|[A-Za-z][^!?:;]{0,50}:)\s*$"
)
_DI_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z•(\[`*\"'])")


def di_skeleton(text: str, uc: dict[str, Any]) -> str:
    """Wording of ``text`` with names, values, numbers, IDs and the title masked."""
    s = text
    title = _as_str(uc.get("title")).strip()
    if title:
        s = re.sub(re.escape(title), "TITLE", s, flags=re.IGNORECASE)
    s = re.sub(r"`+[^`]*`+", "`x`", s)
    s = re.sub(r"\*\*[^*]+\*\*", "**x**", s)
    s = re.sub(r"\"[^\"]*\"|“[^”]*”|'[^'\s][^']*'", "'x'", s)
    s = re.sub(r"\b[\w.:]+=(?:'x'|\S+)", "k=v", s)
    s = re.sub(_UC_ID_RE, "UC-X", s)
    s = re.sub(r"\d+(?:\.\d+)*", "N", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _di_parse(text: str) -> list[tuple[str, str]]:
    """Split into ``(kind, text)`` units: ``code``, ``heading``, ``prose`` or ``blank``."""
    units: list[tuple[str, str]] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if _DI_FENCE_RE.match(line):
            j = i + 1
            while j < len(lines) and not _DI_FENCE_RE.match(lines[j]):
                j += 1
            units.append(("code", "\n".join(lines[i : j + 1])))
            i = j + 1
            continue
        if not line.strip():
            units.append(("blank", line))
        elif _DI_HEADING_RE.match(line) and len(line.split()) <= 10:
            units.append(("heading", line))
        else:
            units.append(("prose", line))
        i += 1
    return units


def _di_sentences(line: str) -> list[str]:
    parts = _DI_SENTENCE_SPLIT_RE.split(line.strip())
    out: list[str] = []
    for part in parts:
        if out and re.fullmatch(r"(?:[-*•]\s*)?(?:\d+|[A-Za-z])[.)]", out[-1].strip()):
            out[-1] = f"{out[-1]} {part}"
        else:
            out.append(part)
    return out


def _di_code_body(block: str) -> str:
    return "\n".join(block.split("\n")[1:-1])


def _uc_spl_texts(uc: dict[str, Any]) -> set[str]:
    texts = [_as_str(uc.get("spl")), _as_str(uc.get("cimSpl"))]
    for variant in uc.get("splVariants") or []:
        if isinstance(variant, dict):
            texts.append(_as_str(variant.get("spl")))
    return {re.sub(r"\s+", " ", t).strip() for t in texts if t.strip()}


def _di_keys(uc: dict[str, Any]) -> list[tuple[str, str]]:
    """``(kind, skeleton)`` for every prose sentence and non-SPL code block."""
    keys: list[tuple[str, str]] = []
    spl = _uc_spl_texts(uc)
    for kind, text in _di_parse(_as_str(uc.get("detailedImplementation"))):
        if kind == "prose":
            for sentence in _di_sentences(text):
                keys.append(("prose", di_skeleton(sentence, uc)))
        elif kind == "code":
            body = _di_code_body(text)
            if re.sub(r"\s+", " ", body).strip() not in spl:
                keys.append(("code", di_skeleton(body, uc)))
    return keys


def di_repeated_skeletons(ucs: list[dict[str, Any]]) -> set[tuple[str, str]]:
    """Skeletons that appear in ``DI_MIN_REPEATS`` or more of ``ucs``."""
    counts: Counter[tuple[str, str]] = Counter()
    for uc in ucs:
        counts.update(set(_di_keys(uc)))
    return {k for k, n in counts.items() if n >= DI_MIN_REPEATS and k[1]}


def di_template_units(uc: dict[str, Any], repeated: set[tuple[str, str]]) -> int:
    """Number of repeated sentences and code blocks in ``detailedImplementation``."""
    return sum(1 for k in _di_keys(uc) if k in repeated)


def strip_di_template(uc: dict[str, Any], repeated: set[tuple[str, str]]) -> str:
    """``detailedImplementation`` without repeated sentences, code blocks and empty sections."""
    spl = _uc_spl_texts(uc)
    kept: list[tuple[str, str]] = []
    for kind, text in _di_parse(_as_str(uc.get("detailedImplementation"))):
        if kind == "prose":
            sentences = _di_sentences(text)
            keep = [s for s in sentences if ("prose", di_skeleton(s, uc)) not in repeated]
            if len(keep) == len(sentences):
                kept.append((kind, text))
            elif keep:
                lead = text[: len(text) - len(text.lstrip())]
                kept.append((kind, lead + " ".join(keep)))
            continue
        if kind == "code":
            body = _di_code_body(text)
            if (
                re.sub(r"\s+", " ", body).strip() not in spl
                and (
                    "code",
                    di_skeleton(body, uc),
                )
                in repeated
            ):
                continue
        kept.append((kind, text))
    out: list[tuple[str, str]] = []
    for idx, (kind, text) in enumerate(kept):
        if kind == "heading":
            minor = text.rstrip().endswith(":")
            has_content = False
            for k, t in kept[idx + 1 :]:
                if k == "heading" and (minor or not t.rstrip().endswith(":")):
                    break
                if k in ("prose", "code"):
                    has_content = True
                    break
            if not has_content:
                continue
        out.append((kind, text))
    joined = "\n".join(t for _, t in out)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def strip_kfp_template(uc: dict[str, Any]) -> str:
    """``knownFalsePositives`` with generated blocks removed and lists renumbered."""
    text = _as_str(uc.get("knownFalsePositives"))
    uc_id, title = _uc_id(uc), _as_str(uc.get("title")).strip()
    kept = [(s, b) for s, b in split_kfp_blocks(text) if not kfp_block_family(b, uc_id, title)]
    out: list[str] = []
    n = 0
    for i, (sep, block) in enumerate(kept):
        m = _KFP_NUMBER_RE.match(block)
        if m:
            n += 1
            block = f"{m.group(1)}{n}{m.group(2)}" + block[m.end() :]
        out.append(("" if i == 0 else sep or "\n\n") + block)
    return "".join(out).strip()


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
