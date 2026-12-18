"""Search-evidence helpers for evidence-gated equipment tags.

An equipment registry entry (``tools/build/enrichment.py`` ``EQUIPMENT``)
opts into evidence gating by carrying an ``evidence`` block, on the vendor
entry and on each model::

    "evidence": {
        "sourcetypes": ["cisco:asa*"],   # fnmatch globs, lowercase
        "indexes": ["cisco_aci*"],
        "macros": ["cisco_asa*"],
        "cimModels": ["Network_Traffic"],  # data models the add-on populates
        "references": ["https://splunk.github.io/splunk-add-on-for-cisco-asa/DataTypes/"]
    }

For gated vendors a model tag needs proof in the search itself (``spl`` /
``cimSpl`` / a matching ``splVariants`` entry): a sourcetype, index or
macro that the model produces. A product named in ``app`` only stands in
for that proof when the search names no vendor-specific sourcetype of its
own and reads a data model listed in the model's ``cimModels``. The vendor
tag alone may also come from ``app`` for generic syslog / SNMP / NetFlow
searches. Words in the prose fields never count.

Used by ``generators.equipment_tags`` (the tag writer) and
``audits.cisco_tag_evidence`` (the CSV work list and the CI gate).
"""

from __future__ import annotations

import fnmatch
import functools
import re
import string
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

# Sourcetypes that any vendor can emit; they neither prove nor disprove a
# vendor. Kept deliberately short.
NEUTRAL_SOURCETYPES: tuple[str, ...] = (
    "syslog",
    "syslog:*",
    "snmp",
    "snmp:*",
    "snmptrap*",
    "snmp_ta*",
    "sc4snmp*",
    "radius*",
    "netflow*",
    "ipfix*",
    "sflow*",
    "stream:*",
    "gnmi*",
    "telegraf*",
    "otel*",
    "prometheus*",
    "json",
    "_json",
    "csv",
    "http*",
    "hec*",
    "script*",
    "rest*",
    "metrics*",
    "stash",
)

# Sourcetype / index tokens of vendors that compete with a Cisco product.
# A search that only reads one of these, in a use case whose ``app`` field
# also lists a Cisco product, is a multi-vendor use case that needs a Cisco
# variant (category B / E2) rather than an unrelated mis-tag (category C).
PEER_VENDOR_TOKENS: tuple[str, ...] = (
    "pan:",
    "pan_",
    "paloalto",
    "palo_alto",
    "fgt",
    "fortigate",
    "fortinet",
    "fortianalyzer",
    "fortiweb",
    "cp_log",
    "checkpoint",
    "opsec",
    "juniper",
    "junos",
    "aruba",
    "f5:",
    "f5_",
    "bigip",
    "zscaler",
    "sophos",
    "sonicwall",
    "barracuda",
    "watchguard",
    "netskope",
    "bluecoat",
    "symantec",
    "infoblox",
    "arista",
    "extreme",
    "ruckus",
    "mist",
    "versa",
    "silverpeak",
    "velocloud",
    "avaya",
    "zoom",
    "ms:teams",
    "microsoft:teams",
    "crowdstrike",
    "sentinelone",
    "carbonblack",
    "okta",
    "proofpoint",
    "mimecast",
    "nozomi",
    "claroty",
    "dragos",
    "citrix",
    "netscaler",
    "nsx",
    "nutanix",
    "brocade",
    "hpe",
    "gigamon",
)

_SOURCETYPE_EQ = re.compile(
    r"""(?<![\w.!])sourcetype\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s|)\]"',]+))""",
    re.IGNORECASE,
)
_SOURCETYPE_IN = re.compile(r"(?<![\w.])sourcetype\s+IN\s*\(([^)]*)\)", re.IGNORECASE)
_INDEX_EQ = re.compile(
    r"""(?<![\w.!])index\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s|)\]"',]+))""",
    re.IGNORECASE,
)
_INDEX_IN = re.compile(r"(?<![\w.])index\s+IN\s*\(([^)]*)\)", re.IGNORECASE)
_MACRO = re.compile(r"`([A-Za-z0-9_\-]+)(?:\([^`]*\))?`")
_DATAMODEL = re.compile(
    r"(?:datamodel\s*[=:]|from\s+datamodel|\|\s*datamodel\s|\btstats\b[^|]*\bnodename\s*=)",
    re.IGNORECASE,
)
# Captures ``datamodel=Network_Traffic.All_Traffic``, ``from datamodel Risk``,
# ``datamodel:Change``, and ``| datamodel Authentication``. The caller folds
# a dotted dataset down to the root model.
_DATAMODEL_NAME = re.compile(
    r"""(?ix)
    (?:
        \bdatamodel\s*[=:]\s*["'`]?([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)
      | \bfrom\s+datamodel\s+([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)
      | \|\s*datamodel\s+([A-Za-z_][A-Za-z0-9_]*)
    )
    """
)
# ``eval st=lower(coalesce(sourcetype, ...))`` makes ``st`` an alias whose
# ``match(st, "cisco:ios|juniper:junos")`` filter names sourcetypes.
_SOURCETYPE_ALIAS = re.compile(r"\beval\s+(\w+)\s*=\s*[^|,]*?\bsourcetype\b", re.IGNORECASE)
_MATCH_CALL = re.compile(r"""\bmatch\(\s*(\w+)\s*,\s*"([^"]+)"\s*\)""", re.IGNORECASE)
_REGEX_SOURCETYPE = re.compile(r"^[a-z0-9_]+(?::[a-z0-9_\-]+)+$")
_LIST_ITEM = re.compile(r"""\"([^\"]+)\"|'([^']+)'|([^\s,\"']+)""")
# Macros that wrap a CIM / ES accelerated data model search.
_CIM_MACROS: tuple[str, ...] = (
    "summariesonly",
    "security_content_summariesonly",
    "drop_dm_object_name",
    "cim_*",
)
_TOKEN_CHARS = string.ascii_lowercase + string.digits


@dataclass(frozen=True)
class SplEvidence:
    """Data sources a search names explicitly."""

    sourcetypes: frozenset[str] = field(default_factory=frozenset)
    indexes: frozenset[str] = field(default_factory=frozenset)
    macros: frozenset[str] = field(default_factory=frozenset)
    uses_datamodel: bool = False
    datamodels: frozenset[str] = field(default_factory=frozenset)

    @property
    def specific_sourcetypes(self) -> frozenset[str]:
        return frozenset(s for s in self.sourcetypes if not is_neutral_sourcetype(s))


def _list_values(body: str) -> list[str]:
    out = []
    for m in _LIST_ITEM.finditer(body):
        val = next(g for g in m.groups() if g)
        if val.upper() != "OR":
            out.append(val)
    return out


def extract_spl_evidence(*spl_texts: str | None) -> SplEvidence:
    """Return the sourcetypes, indexes and macros named in the given searches."""
    sourcetypes: set[str] = set()
    indexes: set[str] = set()
    macros: set[str] = set()
    datamodels: set[str] = set()
    uses_dm = False
    for text in spl_texts:
        if not text:
            continue
        # Each regex below needs a literal keyword, so skip the ones whose
        # keyword is absent. Only for ASCII text: IGNORECASE also folds a few
        # non-ASCII letters (the long s, the Kelvin sign) onto ASCII ones.
        low = text.lower() if text.isascii() else None
        if low is None or "sourcetype" in low:
            for m in _SOURCETYPE_EQ.finditer(text):
                sourcetypes.add(next(g for g in m.groups() if g).strip().lower())
            for m in _SOURCETYPE_IN.finditer(text):
                sourcetypes.update(v.lower() for v in _list_values(m.group(1)))
            aliases = {"sourcetype"} | {a.lower() for a in _SOURCETYPE_ALIAS.findall(text)}
            for m in _MATCH_CALL.finditer(text):
                if m.group(1).lower() in aliases:
                    sourcetypes.update(
                        alt
                        for alt in (p.strip("^$()?: ").lower() for p in m.group(2).split("|"))
                        if _REGEX_SOURCETYPE.match(alt)
                    )
        if low is None or "index" in low:
            for m in _INDEX_EQ.finditer(text):
                indexes.add(next(g for g in m.groups() if g).strip().lower())
            for m in _INDEX_IN.finditer(text):
                indexes.update(v.lower() for v in _list_values(m.group(1)))
        if "`" in text:
            for m in _MACRO.finditer(text):
                macros.add(m.group(1).lower())
        if low is None or "datamodel" in low:
            for m in _DATAMODEL_NAME.finditer(text):
                datamodels.add(next(g for g in m.groups() if g))
        if (low is None or "datamodel" in low or ("tstats" in low and "nodename" in low)) and (
            _DATAMODEL.search(text)
        ):
            uses_dm = True
    if any(_glob_any(mac, _CIM_MACROS) for mac in macros):
        uses_dm = True
    return SplEvidence(
        frozenset(sourcetypes),
        frozenset(indexes),
        frozenset(macros),
        uses_dm,
        frozenset(datamodels),
    )


@functools.lru_cache(maxsize=4096)
def _glob_regex(globs: tuple[str, ...]) -> re.Pattern[str] | None:
    if not globs:
        return None
    return re.compile("|".join(fnmatch.translate(g) for g in globs))


_GLOB_BY_ID: dict[int, tuple[Any, int, re.Pattern[str] | None]] = {}


def _glob_any(value: str, globs: Iterable[str]) -> bool:
    if isinstance(globs, list):
        hit = _GLOB_BY_ID.get(id(globs))
        if hit is not None and hit[0] is globs and hit[1] == len(globs):
            regex = hit[2]
        else:
            regex = _glob_regex(tuple(globs))
            if len(_GLOB_BY_ID) > 20000:
                _GLOB_BY_ID.clear()
            _GLOB_BY_ID[id(globs)] = (globs, len(globs), regex)
    else:
        regex = _glob_regex(globs if isinstance(globs, tuple) else tuple(globs))
    return regex is not None and regex.match(value) is not None


def is_neutral_sourcetype(sourcetype: str) -> bool:
    st = sourcetype.lower()
    return st.strip("*") == "" or _glob_any(st, NEUTRAL_SOURCETYPES)


def is_peer_vendor_token(value: str) -> bool:
    v = value.lower()
    return any(tok in v for tok in PEER_VENDOR_TOKENS)


_BLOCK_MEMO: dict[int, tuple[Any, Any, dict[str, list[str]]]] = {}


def clear_evidence_cache() -> None:
    _BLOCK_MEMO.clear()
    _PATTERNS_BY_BLOCK.clear()


def evidence_block(entry: dict[str, Any]) -> dict[str, list[str]]:
    """Lower-cased evidence lists for one registry entry (memoised per entry).

    The memo is keyed on the entry and checked against the identity of its
    ``evidence`` object, so replacing the evidence (as tests do) is seen at
    once. Callers must not mutate the returned lists.
    """
    raw = entry.get("evidence")
    hit = _BLOCK_MEMO.get(id(entry))
    if hit is not None and hit[0] is entry and hit[1] is raw:
        return hit[2]
    block = _evidence_block(raw or {})
    _BLOCK_MEMO[id(entry)] = (entry, raw, block)
    return block


def _evidence_block(block: dict[str, Any]) -> dict[str, list[str]]:
    return {
        k: [str(v).lower() for v in block.get(k) or []]
        for k in ("sourcetypes", "indexes", "macros")
    } | {
        "cimModels": [str(v) for v in block.get("cimModels") or []],
        "references": [str(v) for v in block.get("references") or []],
    }


_PATTERNS_BY_BLOCK: dict[int, tuple[Any, tuple[Any, ...], tuple[int, ...], tuple[Any, ...]]] = {}


def _block_patterns(block: dict[str, list[str]]) -> tuple[re.Pattern[str] | None, ...]:
    """The block's sourcetype, index and macro globs as three compiled regexes.

    Memoised per block object; a different list object or length recompiles.
    """
    lists = (block["sourcetypes"], block["indexes"], block["macros"])
    lens = (len(lists[0]), len(lists[1]), len(lists[2]))
    hit = _PATTERNS_BY_BLOCK.get(id(block))
    if (
        hit is not None
        and hit[0] is block
        and hit[2] == lens
        and hit[1][0] is lists[0]
        and hit[1][1] is lists[1]
        and hit[1][2] is lists[2]
    ):
        return hit[3]
    pats = tuple(_glob_regex(tuple(globs)) for globs in lists)
    if len(_PATTERNS_BY_BLOCK) > 20000:
        _PATTERNS_BY_BLOCK.clear()
    _PATTERNS_BY_BLOCK[id(block)] = (block, lists, lens, pats)
    return pats


def matches_evidence(ev: SplEvidence, block: dict[str, list[str]]) -> bool:
    """True when the search names a sourcetype, index or macro from ``block``."""
    if not (ev.sourcetypes or ev.indexes or ev.macros):
        return False
    for regex, values in zip(
        _block_patterns(block), (ev.sourcetypes, ev.indexes, ev.macros), strict=True
    ):
        if regex is not None:
            for value in values:
                if regex.match(value) is not None:
                    return True
    return False


def matches_cim_model(ev: SplEvidence, block: dict[str, list[str]]) -> bool:
    """True when the search reads a data model listed in ``block['cimModels']``.

    ``Network_Traffic.All_Traffic`` folds to ``Network_Traffic``; names
    compare case-insensitively.
    """
    allowed = {name.lower() for name in block.get("cimModels") or []}
    return any(token.split(".", 1)[0].lower() in allowed for token in ev.datamodels)


def matches_sourcetype(ev: SplEvidence, block: dict[str, list[str]]) -> bool:
    return any(_glob_any(s, block["sourcetypes"]) for s in ev.sourcetypes)


def token_contains(haystack_lower: str, pattern_lower: str) -> bool:
    """Case-folded containment that refuses matches inside a longer word.

    ``aci`` matches ``Splunk_TA_cisco-ACI`` and ``Cisco ACI`` but not
    ``capacity`` or ``Modacity``; ``cisco:ios`` does not match
    ``cisco:iosxe``. Only letters and digits count as word characters.
    """
    if not pattern_lower:
        return False
    start = 0
    n = len(pattern_lower)
    while True:
        i = haystack_lower.find(pattern_lower, start)
        if i < 0:
            return False
        before = haystack_lower[i - 1] if i > 0 else ""
        after = haystack_lower[i + n] if i + n < len(haystack_lower) else ""
        edge_ok_before = not (before and before in _TOKEN_CHARS and pattern_lower[0] in _TOKEN_CHARS)
        edge_ok_after = not (after and after in _TOKEN_CHARS and pattern_lower[-1] in _TOKEN_CHARS)
        if edge_ok_before and edge_ok_after:
            return True
        start = i + 1


def gated_entries(equipment: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Registry entries that opt into evidence gating."""
    return [e for e in equipment if e.get("evidence")]


def _app_mentions(app_lower: str, tas: Iterable[str]) -> bool:
    for p in tas:
        p_lower = str(p).lower()
        if p_lower in app_lower and token_contains(app_lower, p_lower):
            return True
    return False


def search_allows_app_evidence(ev: SplEvidence, vendor_block: dict[str, list[str]]) -> bool:
    """Whether a product named in ``app`` may stand in for search evidence.

    Only when the search names no vendor-specific sourcetype at all (it
    reads a CIM data model, a macro, a generic syslog / SNMP / NetFlow
    feed, or an index) and does not read a competing vendor's index.
    """
    if ev.specific_sourcetypes:
        return False
    if any(is_peer_vendor_token(i) for i in ev.indexes) and not any(
        _glob_any(i, vendor_block["indexes"]) for i in ev.indexes
    ):
        return False
    return True


def gated_screen(gated: list[dict[str, Any]]) -> Callable[[str, SplEvidence, Iterable[str]], bool]:
    """Return a cheap test that is False only when no entry in ``gated`` can tag.

    ``compute_gated_tags`` tags only through a variant model, a sourcetype /
    index / macro glob, or a TA named in ``app``. The screen checks the union
    of those over every entry and model at once, so a search that fails it
    gets no gated tags and the per-entry loop can be skipped.
    """
    blocks = []
    tas: list[str] = []
    compounds: set[str] = set()
    for entry in gated:
        blocks.append(evidence_block(entry))
        tas.extend(str(p).lower() for p in entry.get("tas") or [])
        for model in entry.get("models") or []:
            blocks.append(evidence_block(model))
            tas.extend(str(p).lower() for p in model.get("tas") or [])
            compounds.add(f"{entry['id']}_{model['id']}")
    union = tuple(
        _glob_regex(tuple(g for b in blocks for g in b[kind]))
        for kind in ("sourcetypes", "indexes", "macros")
    )
    app_mentions: dict[str, bool] = {}

    def could_tag(app_text: str, ev: SplEvidence, variant_models: Iterable[str] = ()) -> bool:
        if any(v in compounds for v in variant_models):
            return True
        for regex, values in zip(union, (ev.sourcetypes, ev.indexes, ev.macros), strict=True):
            if regex is not None and any(regex.match(v) is not None for v in values):
                return True
        app_lower = (app_text or "").replace("`", "").lower()
        hit = app_mentions.get(app_lower)
        if hit is None:
            hit = app_mentions[app_lower] = _app_mentions(app_lower, tas)
        return hit

    return could_tag


def compute_gated_tags(
    entry: dict[str, Any],
    app_text: str,
    ev: SplEvidence,
    variant_models: Iterable[str] = (),
) -> tuple[bool, set[str]]:
    """Return (vendor_tagged, model_compounds) for one gated registry entry."""
    eq_id = entry["id"]
    app_lower = (app_text or "").replace("`", "").lower()
    vendor_block = evidence_block(entry)
    app_ok = search_allows_app_evidence(ev, vendor_block)
    variants = set(variant_models)

    models: set[str] = set()
    for model in entry.get("models") or []:
        compound = f"{eq_id}_{model['id']}"
        block = evidence_block(model)
        if compound in variants or matches_evidence(ev, block):
            models.add(compound)
        elif (
            app_ok
            and matches_cim_model(ev, block)
            and _app_mentions(app_lower, model.get("tas") or [])
        ):
            models.add(compound)

    vendor = bool(models) or matches_evidence(ev, vendor_block)
    if not vendor and app_ok and _app_mentions(app_lower, entry.get("tas") or []):
        vendor = True
    return vendor, models
