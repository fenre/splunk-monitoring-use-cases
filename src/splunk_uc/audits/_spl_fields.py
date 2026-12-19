"""Raw event field names an SPL search reads.

``walk_spl`` follows a search from its base search up to the first
transforming command (``stats``, ``chart``, ``timechart``, ``top``,
``rare`` and the like) and records every field the search reads from the
event. A field the search creates first (``eval``, ``rex``, ``lookup``
``OUTPUT``, ``rename``, ``eventstats``) is not a raw field when it is
read later.

The walk is conservative. Macros, subsearches, ``join``/``append`` and
any command it does not model make the result ``opaque``: the caller
cannot claim the search reads only the fields listed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from splunk_uc.audits.spl_grammar import _split_pipes, _strip_comments

#: Fields every event carries, whatever the sourcetype.
BUILTIN_FIELDS = frozenset(
    {
        "_time",
        "_raw",
        "_indextime",
        "_cd",
        "_bkt",
        "_serial",
        "_si",
        "_sourcetype",
        "_subsecond",
        "host",
        "source",
        "sourcetype",
        "index",
        "linecount",
        "punct",
        "splunk_server",
        "splunk_server_group",
        "eventtype",
        "tag",
        "timestartpos",
        "timeendpos",
        "date_hour",
        "date_mday",
        "date_minute",
        "date_month",
        "date_second",
        "date_wday",
        "date_year",
        "date_zone",
    }
)

# Base-search keys that select events or set the time range rather than
# read an event field.
_META_KEYS = frozenset(
    {
        "index",
        "sourcetype",
        "source",
        "host",
        "eventtype",
        "tag",
        "earliest",
        "latest",
        "splunk_server",
        "splunk_server_group",
        "_index_earliest",
        "_index_latest",
        "savedsearch",
        "starttime",
        "endtime",
        "timeformat",
        "_time",
        "_raw",
        "punct",
        "linecount",
    }
)
_KEYWORDS = frozenset(
    {"and", "or", "not", "xor", "like", "in", "true", "false", "null", "by", "as", "over"}
)

_FIELD = r"[A-Za-z_][A-Za-z0-9_]*(?:(?:\.|\{\}\.?|::)[A-Za-z0-9_@]+)*(?:\{\})?"
_FIELD_RE = re.compile(_FIELD)
_DQUOTED = re.compile(r'"(?:\\.|[^"\\])*"')
_SQUOTED = re.compile(r"'([^']+)'")
_IDENT = re.compile(rf"(?<![\w.'$@{{}}:-])({_FIELD})(?![\w(])(?!\s*\()")
_TERM = re.compile(rf"(?<![\w.:'$-])({_FIELD})\s*(?:!=|<=|>=|==|=|<|>)(?!=)")
_IN_TERM = re.compile(rf"(?<![\w.:'$-])({_FIELD})\s+IN\s*\(", re.IGNORECASE)
_OPTION = re.compile(r"\b[a-z_]+\s*=\s*(?:\"[^\"]*\"|\S+)")
_AS_PAIR = re.compile(r"(\"[^\"]+\"|'[^']+'|\S+)\s+as\s+(\"[^\"]+\"|'[^']+'|\S+)", re.IGNORECASE)
_AGG = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]*)\(((?:[^()]|\([^()]*\))*)\)"
    r"(?:\s+as\s+(\"[^\"]+\"|'[^']+'|\S+))?",
    re.IGNORECASE,
)
_BARE_COUNT = re.compile(
    r"(?:^|\s)(count|dc|distinct_count)(?:\s+as\s+(\S+))?(?=\s|$)", re.IGNORECASE
)

_STATS_LIKE = frozenset(
    {"stats", "chart", "timechart", "geostats", "sistats", "sichart", "sitimechart"}
)
_TRANSFORMING = _STATS_LIKE | frozenset(
    {
        "top",
        "rare",
        "xyseries",
        "untable",
        "transpose",
        "contingency",
        "associate",
        "correlate",
        "mstats",
        "tstats",
        "pivot",
    }
)
_GENERATING = frozenset(
    {
        "tstats",
        "mstats",
        "inputlookup",
        "inputcsv",
        "rest",
        "makeresults",
        "metadata",
        "metasearch",
        "datamodel",
        "from",
        "pivot",
        "dbinspect",
        "eventcount",
        "loadjob",
        "savedsearch",
        "union",
        "multisearch",
        "mcatalog",
    }
)
_MODELLED = frozenset(
    {
        "search",
        "where",
        "regex",
        "eval",
        "fieldformat",
        "rex",
        "erex",
        "rename",
        "table",
        "fields",
        "dedup",
        "sort",
        "bin",
        "bucket",
        "lookup",
        "iplocation",
        "spath",
        "fillnull",
        "makemv",
        "mvexpand",
        "nomv",
        "filldown",
        "mvcombine",
        "convert",
        "strcat",
        "addinfo",
        "transaction",
        "eventstats",
        "streamstats",
        "rangemap",
        "addtotals",
        "head",
        "tail",
        "reverse",
        "uniq",
        "localize",
        "noop",
        "typer",
        "tags",
    }
)
_IPLOCATION_FIELDS = (
    "City",
    "Country",
    "Region",
    "lat",
    "lon",
    "MetroCode",
    "Timezone",
    "Continent",
)


@dataclass
class FieldWalk:
    """What one search reads and creates before its first transforming command."""

    refs: set[str] = field(default_factory=set)
    created: set[str] = field(default_factory=set)
    opaque: list[str] = field(default_factory=list)
    open_outputs: bool = False

    def read(self, names: Iterable[str]) -> None:
        for raw in names:
            name = raw.strip().strip("\"'")
            if not name or "*" in name or name.startswith("$") or name in self.created:
                continue
            if name.lower() in _KEYWORDS or not _FIELD_RE.fullmatch(name):
                continue
            self.refs.add(name)

    def create(self, names: Iterable[str]) -> None:
        for raw in names:
            name = raw.strip().strip("\"'")
            if name:
                self.created.add(name)


def expression_fields(expr: str) -> set[str]:
    """Field names an ``eval`` or ``where`` expression reads."""
    blank = _DQUOTED.sub('""', expr)
    found = set(_SQUOTED.findall(blank))
    blank = _SQUOTED.sub(" ", blank)
    for match in _IDENT.finditer(blank):
        token = match.group(1)
        if token.lower() not in _KEYWORDS:
            found.add(token)
    return found


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    depth = 0
    quote = ""
    current: list[str] = []
    for ch in text:
        if quote:
            current.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return parts


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,]+", text.strip()) if t]


def _search_terms(text: str, walk: FieldWalk) -> None:
    blank = _DQUOTED.sub('""', text)
    if "[" in blank:
        walk.opaque.append("subsearch")
    if "`" in blank:
        walk.opaque.append("macro")
    for regex in (_TERM, _IN_TERM):
        for match in regex.finditer(blank):
            key = match.group(1)
            if key.lower() in _META_KEYS or key.startswith("tag::"):
                continue
            walk.read([key])


def _stats_like(args: str, walk: FieldWalk, *, create: bool) -> None:
    parts = re.split(r"\bby\b", _DQUOTED.sub('""', args), maxsplit=1, flags=re.IGNORECASE)
    head = _OPTION.sub(" ", parts[0])
    by = parts[1] if len(parts) > 1 else ""
    for match in _AGG.finditer(head):
        func, inner, alias = match.group(1), match.group(2).strip(), match.group(3)
        if inner.lower().startswith("eval(") and inner.endswith(")"):
            walk.read(expression_fields(inner[5:-1]))
        elif inner:
            walk.read(expression_fields(inner))
        if create:
            walk.create([alias or f"{func}({inner})"])
    if create:
        for match in _BARE_COUNT.finditer(head):
            walk.create([match.group(2) or match.group(1)])
    walk.read(_tokens(_OPTION.sub(" ", by)))


def _lookup(args: str, walk: FieldWalk) -> None:
    body = re.sub(
        r"\b(?:local|update|event_time_field|append|max_matches|override_if_null)\s*=\s*\S+",
        " ",
        args,
    )
    tokens = _tokens(body)[1:]
    split = next((i for i, t in enumerate(tokens) if t.upper() in ("OUTPUT", "OUTPUTNEW")), None)
    inputs = tokens if split is None else tokens[:split]
    outputs = None if split is None else tokens[split + 1 :]

    def _event_side(part: list[str]) -> list[str]:
        names: list[str] = []
        i = 0
        while i < len(part):
            if i + 2 < len(part) and part[i + 1].upper() == "AS":
                names.append(part[i + 2])
                i += 3
            else:
                names.append(part[i])
                i += 1
        return names

    walk.read(_event_side(inputs))
    if outputs is None:
        walk.open_outputs = True
    else:
        walk.create(_event_side(outputs))


def _command(cmd: str, args: str, walk: FieldWalk) -> None:
    blank = _DQUOTED.sub('""', args)
    if cmd == "search":
        _search_terms(args, walk)
    elif cmd == "where":
        walk.read(expression_fields(args))
    elif cmd == "regex":
        match = re.match(rf"\s*({_FIELD})\s*!?=", blank)
        if match:
            walk.read([match.group(1)])
    elif cmd in ("eval", "fieldformat"):
        for part in _split_top_level(args):
            name, eq, expr = part.partition("=")
            if eq:
                walk.read(expression_fields(expr))
                walk.create([name])
    elif cmd == "rex":
        match = re.search(r"\bfield\s*=\s*(\S+)", blank)
        if match:
            walk.read([match.group(1)])
        if "mode=sed" not in blank.replace(" ", ""):
            walk.create(re.findall(r"\(\?P?<([A-Za-z_][A-Za-z0-9_]*)>", args))
    elif cmd == "erex":
        walk.create(re.findall(rf"^\s*({_FIELD})", blank))
    elif cmd == "rename":
        for old, new in _AS_PAIR.findall(args):
            walk.read([old])
            walk.create([new])
    elif cmd in ("table", "fields"):
        if not re.match(r"\s*-", args):
            walk.read(_tokens(args.lstrip("+ ")))
    elif cmd == "dedup":
        names = re.sub(r"\b(?:keepevents|keepempty|consecutive)\s*=\s*\S+|\bsortby\b", " ", blank)
        walk.read(t.lstrip("+-") for t in _tokens(names) if not t.isdigit())
    elif cmd == "sort":
        names = re.sub(r"\b(?:num|str|ip|auto)\(([^)]*)\)", r"\1", blank)
        walk.read(
            t.lstrip("+-")
            for t in _tokens(names)
            if t not in ("-", "+", "limit") and not t.isdigit()
        )
    elif cmd in ("bin", "bucket"):
        tokens = _tokens(_OPTION.sub(" ", re.sub(r"\bas\s+\S+", " ", blank, flags=re.IGNORECASE)))
        if tokens:
            walk.read([tokens[0]])
        alias = re.search(r"\bas\s+(\S+)", blank, re.IGNORECASE)
        if alias:
            walk.create([alias.group(1)])
    elif cmd == "lookup":
        _lookup(args, walk)
    elif cmd == "iplocation":
        tokens = _tokens(_OPTION.sub(" ", blank))
        if tokens:
            walk.read([tokens[-1]])
        prefix = re.search(r"\bprefix\s*=\s*(\S+)", blank)
        pre = prefix.group(1).strip("\"'") if prefix else ""
        walk.create(pre + name for name in _IPLOCATION_FIELDS)
    elif cmd == "spath":
        source = re.search(r"\binput\s*=\s*(\S+)", blank)
        output = re.search(r"\boutput\s*=\s*(\S+)", blank)
        path = re.search(r"\bpath\s*=\s*(\S+)", args) or re.match(r"\s*([^\s=]+)\s*$", args)
        if source:
            walk.read([source.group(1)])
        if output:
            walk.create([output.group(1)])
        elif path:
            walk.create([path.group(1)])
        else:
            walk.open_outputs = True
    elif cmd == "fillnull":
        walk.create(_tokens(re.sub(r"\bvalue\s*=\s*(\"[^\"]*\"|\S+)", " ", args)))
    elif cmd in ("makemv", "mvexpand", "nomv", "filldown", "mvcombine"):
        tokens = _tokens(_OPTION.sub(" ", args))
        if tokens:
            walk.read([tokens[-1]])
    elif cmd == "convert":
        for inner, alias in re.findall(r"\b[a-z_]+\(([^)]*)\)(?:\s+as\s+(\S+))?", blank, re.I):
            walk.read([inner])
            walk.create([alias or inner])
    elif cmd == "strcat":
        tokens = [t for t in re.split(r"\s+", re.sub(r"\ballrequired\s*=\s*\S+", " ", args)) if t]
        if tokens:
            walk.read(t for t in tokens[:-1] if not t.startswith('"'))
            walk.create([tokens[-1]])
    elif cmd == "addinfo":
        walk.create(["info_min_time", "info_max_time", "info_search_time", "info_sid"])
    elif cmd == "transaction":
        walk.read(_tokens(_OPTION.sub(" ", blank)))
        walk.create(["duration", "eventcount", "closed_txn", "field_match_sum", "linecount"])
    elif cmd in ("eventstats", "streamstats"):
        _stats_like(args, walk, create=True)
    elif cmd == "rangemap":
        match = re.search(r"\bfield\s*=\s*(\S+)", blank)
        if match:
            walk.read([match.group(1)])
        walk.create(["range"])
    elif cmd == "addtotals":
        walk.create(["Total"])


def walk_spl(spl: str) -> FieldWalk:
    """Return the raw fields ``spl`` reads before its first transforming command."""
    walk = FieldWalk()
    starts_with_pipe = spl.lstrip().startswith("|")
    first = True
    for segment in _split_pipes(_strip_comments(spl)):
        text = segment.strip()
        if not text:
            continue
        match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\b\s*(.*)$", text, re.S)
        cmd, args = (match.group(1).lower(), match.group(2)) if match else ("", text)
        if first:
            first = False
            if starts_with_pipe and cmd in _GENERATING:
                walk.opaque.append(f"generating:{cmd}")
                return walk
            _search_terms(args if cmd == "search" else text, walk)
            continue
        blank = _DQUOTED.sub('""', text)
        if "`" in blank:
            walk.opaque.append("macro")
        if cmd in _TRANSFORMING:
            if cmd in ("top", "rare"):
                walk.read(_tokens(_OPTION.sub(" ", re.sub(r"\bby\b", " ", args, flags=re.I))))
            elif cmd in _STATS_LIKE:
                _stats_like(re.sub(r"\bover\b", " by ", args, flags=re.I), walk, create=False)
            else:
                walk.opaque.append(f"command:{cmd}")
            return walk
        if "[" in blank:
            walk.opaque.append("subsearch")
            return walk
        if cmd not in _MODELLED:
            walk.opaque.append(f"command:{cmd}")
            return walk
        _command(cmd, args, walk)
    return walk
