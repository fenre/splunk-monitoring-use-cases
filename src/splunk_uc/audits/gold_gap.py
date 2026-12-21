#!/usr/bin/env python3
"""Per-UC Gold gap inventory: v1 Gold tier plus the v2 (UC-1.1.1) bar.

A UC is *full Gold* when it reaches the ``gold`` tier of
``schemas/uc-profile-gold.json`` (``audits.gold_profile``) and passes
``audits.gold_profile_v2``. v1 depth findings that do not affect the tier
(vendor-UI validation, product-specific troubleshooting) are reported as
advisories.

Sidecars no longer store ``equipment`` / ``equipmentModels``; the build
computes them. The v1 check therefore runs on the sidecar with those tags
resolved the way the build does. ``equipmentModels`` counts as satisfied
when every resolved equipment entry defines no models in the registry,
because no model tag can exist for it.

Read-only: reports go to stdout, or to ``--out`` when given.

Usage:
    python -m splunk_uc audit-gold-gap                       # summary table
    python -m splunk_uc audit-gold-gap --category cat-18     # one category
    python -m splunk_uc audit-gold-gap --list                # one line per non-Gold UC
    python -m splunk_uc audit-gold-gap --json --out dist/gold-gap.json
    python -m splunk_uc audit-gold-gap --files content/cat-18-*/UC-18.1.1.json --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from splunk_uc.audits import gold_profile, gold_profile_v2

REPO_ROOT = Path(__file__).resolve().parents[3]
CONTENT_DIR = REPO_ROOT / "content"

ADVISORY_PREFIXES = (
    "For Gold depth:",
    "Troubleshooting should mention",
)


@lru_cache(maxsize=1)
def _equipment_with_models() -> frozenset[str]:
    import importlib

    # equipment_tags puts scripts/ on sys.path, where equipment_lib lives.
    importlib.import_module("splunk_uc.generators.equipment_tags")
    equipment_lib = importlib.import_module("equipment_lib")
    return frozenset(e["id"] for e in equipment_lib.load_equipment() if e.get("models"))


def resolve_tags(uc: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Return the sidecar as the build sees it, and whether models are N/A."""
    from splunk_uc.generators.equipment_tags import with_resolved_tags

    resolved = with_resolved_tags(uc)
    equipment = resolved.get("equipment") or []
    models_na = (
        bool(equipment)
        and not resolved.get("equipmentModels")
        and not (set(equipment) & _equipment_with_models())
    )
    if models_na:
        resolved = {**resolved, "equipmentModels": []}
    return resolved, models_na


def gap_kind(gap: str) -> str:
    """Collapse numbers and parenthetical detail so gaps group by kind."""
    prefix, sep, rest = gap.partition(": ")
    if not sep:
        prefix, rest = "", gap
    kind = re.sub(r"\d+", "N", rest.split(" (")[0]).strip()
    return f"{prefix}: {kind}" if prefix else kind


def audit_file(path: Path) -> dict[str, Any]:
    uc = json.loads(path.read_text(encoding="utf-8"))
    resolved, models_na = resolve_tags(uc)
    v1 = gold_profile.audit_uc(resolved, path)
    v2 = gold_profile_v2.audit_uc_v2(uc, path)
    advisories = [g for g in v1["gaps"] if g.startswith(ADVISORY_PREFIXES)]
    v1_gaps = [g for g in v1["gaps"] if g not in advisories]
    gaps = [f"v1: {g}" for g in v1_gaps] + [f"v2: {g}" for g in v2["gaps"]]
    v2_pass = v2["tier"] == "v2-pass"
    return {
        "id": uc.get("id", path.stem.removeprefix("UC-")),
        "file": str(path.relative_to(REPO_ROOT)),
        "category": path.parent.name,
        "v1Tier": v1["tier"],
        "v2Score": v2["score"],
        "v2Pass": v2_pass,
        "fullGold": v1["tier"] == "gold" and v2_pass,
        "equipmentModelsNotApplicable": models_na,
        "gaps": gaps,
        "advisories": [f"v1: {a}" for a in advisories],
    }


def find_files(files: list[str] | None, category: str | None) -> list[Path]:
    if files:
        out: list[Path] = []
        for f in files:
            p = Path(f)
            if not p.is_absolute():
                p = (Path.cwd() / p).resolve()
            if p.exists():
                out.append(p)
            else:
                out.extend(CONTENT_DIR.rglob(Path(f).name))
        return sorted(out)
    if category:
        dirs = sorted(d for d in CONTENT_DIR.glob(f"{category}*") if d.is_dir())
        return sorted(p for d in dirs for p in d.glob("UC-*.json"))
    return sorted(CONTENT_DIR.rglob("UC-*.json"))


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_cat: dict[str, Counter[str]] = defaultdict(Counter)
    gap_counts: Counter[str] = Counter()
    advisory_counts: Counter[str] = Counter()
    for r in results:
        c = by_cat[r["category"]]
        c["total"] += 1
        c["fullGold"] += r["fullGold"]
        c[f"v1_{r['v1Tier']}"] += 1
        c["v2Pass"] += r["v2Pass"]
        for g in r["gaps"]:
            gap_counts[gap_kind(g)] += 1
        for a in r["advisories"]:
            advisory_counts[gap_kind(a)] += 1
    total = len(results)
    full = sum(r["fullGold"] for r in results)
    return {
        "total": total,
        "fullGold": full,
        "notFullGold": total - full,
        "byCategory": {k: dict(v) for k, v in sorted(by_cat.items())},
        "byGap": dict(gap_counts.most_common()),
        "byAdvisory": dict(advisory_counts.most_common()),
    }


def print_summary(summary: dict[str, Any]) -> None:
    total = summary["total"]
    pct = summary["fullGold"] / total * 100 if total else 0.0
    print(f"\nGold gap inventory: {total} UCs, {summary['fullGold']} full Gold ({pct:.1f}%)\n")
    print(
        f"  {'category':46s} {'UCs':>5} {'full':>5} {'gold':>5} {'silv':>5}"
        f" {'bron':>5} {'none':>5} {'v2ok':>5}"
    )
    for cat, c in summary["byCategory"].items():
        print(
            f"  {cat:46s} {c['total']:5d} {c.get('fullGold', 0):5d} {c.get('v1_gold', 0):5d}"
            f" {c.get('v1_silver', 0):5d} {c.get('v1_bronze', 0):5d} {c.get('v1_none', 0):5d}"
            f" {c.get('v2Pass', 0):5d}"
        )
    print("\n  Gaps by kind:")
    for gap, n in summary["byGap"].items():
        print(f"  {n:7d}  {gap}")
    if summary["byAdvisory"]:
        print("\n  Advisories (do not affect the tier):")
        for gap, n in summary["byAdvisory"].items():
            print(f"  {n:7d}  {gap}")
    print()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Per-UC Gold gap inventory (v1 Gold tier with build-time equipment tags + v2 bar)."
    )
    ap.add_argument("--files", nargs="+", metavar="FILE", help="Audit specific UC files")
    ap.add_argument("--category", help="Limit to one category directory prefix, e.g. cat-18")
    ap.add_argument("--list", action="store_true", help="Print one line per non-Gold UC")
    ap.add_argument("--json", action="store_true", help="Emit the full JSON inventory")
    ap.add_argument("--out", type=Path, help="Write JSON to this path instead of stdout")
    ap.add_argument(
        "--check", action="store_true", help="Exit 1 if any audited UC is not full Gold"
    )
    args = ap.parse_args(argv)

    files = find_files(args.files, args.category)
    if not files:
        print("No UC files found.", file=sys.stderr)
        return 1

    results = [audit_file(p) for p in files]
    summary = summarise(results)

    if args.json or args.out:
        payload = json.dumps({"summary": summary, "ucs": results}, indent=2, ensure_ascii=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(payload + "\n", encoding="utf-8")
            print(f"Wrote {args.out}")
        else:
            print(payload)
    elif args.list:
        for r in results:
            if not r["fullGold"]:
                print(f"UC-{r['id']}\t{r['v1Tier']}\tv2={r['v2Score']}\t" + "; ".join(r["gaps"]))
    else:
        print_summary(summary)

    if args.check and summary["notFullGold"]:
        print(f"FAIL: {summary['notFullGold']} of {summary['total']} UC(s) are not full Gold.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
