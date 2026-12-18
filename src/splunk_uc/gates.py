"""The CI gates, in one list that CI and ``make ci`` both run.

Each CI job runs one group with ``python -m splunk_uc run-gates <group>``.
Every gate in the group runs even when an earlier one fails; the command
exits 1 at the end with a list of the gates that failed. A gate is a bash
snippet run from the repository root with ``PYTHONPATH=src`` set.

Groups:

* ``lint`` and ``content`` need only a checkout.
* ``build`` and ``frontend`` read the built catalog (``dist/`` and
  ``api/v1/``) and the root npm dependencies.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Gate:
    name: str
    command: str

    @property
    def script(self) -> str:
        return textwrap.dedent(self.command).strip() + "\n"


GATES: dict[str, tuple[Gate, ...]] = {
    "lint": (
        Gate("GitHub Actions pin audit", r"python3 -m splunk_uc audit-action-pins"),
        Gate(
            "splunk_uc CLI dispatcher smoke",
            r"""
            python3 -m splunk_uc --help
            python3 -m splunk_uc --version
            """,
        ),
        Gate(
            "mypy --strict (P4 floor — splunk_uc.*)",
            r"""
            pip install --disable-pip-version-check "mypy>=1.10" "types-PyYAML>=6.0.12"
            mypy --no-incremental src/splunk_uc/
            """,
        ),
        Gate(
            "Docs-UC map JS syntax",
            r"""
            node -e "
              const vm = require('vm');
              const fs = require('fs');
              const code = fs.readFileSync('docs-uc-map.js', 'utf8');
              const script = new vm.Script(code, { filename: 'docs-uc-map.js' });
              const ctx = vm.createContext({});
              script.runInContext(ctx);
              const n = Object.keys(ctx.DOC_UC_MAP || {}).length;
              const r = Object.keys(ctx.UC_DOC_MAP || {}).length;
              if (n < 1) { console.error('No doc entries found'); process.exit(1); }
              console.log(n + ' doc entries, ' + r + ' reverse UC entries OK');
            "
            """,
        ),
        Gate(
            "Version consistency",
            r"""
            VER=$(cat VERSION | tr -d '[:space:]')
            CL_VER=$(grep -m1 -E '^## \[[0-9]' CHANGELOG.md | sed 's/## \[\(.*\)\].*/\1/')
            RN_VER=$(python3 -c "import re; m=re.search(r'<span class=\"rn-version-tag[^\"]*\">([^<]+)</span>', open('index.html').read()); print(m.group(1).strip() if m else '')")
            echo "VERSION file: $VER"
            echo "CHANGELOG top (released): $CL_VER"
            echo "Release notes top: $RN_VER"
            FAIL=0
            if [ -z "$CL_VER" ]; then
              echo "::error::CHANGELOG.md has no numbered release heading (e.g. '## [6.0]')."
              FAIL=1
            fi
            if [ "$VER" != "$CL_VER" ]; then
              echo "::error::VERSION ($VER) does not match CHANGELOG top entry ($CL_VER)"
              FAIL=1
            fi
            if [ "$VER" != "$RN_VER" ]; then
              echo "::error::VERSION ($VER) does not match release notes top entry ($RN_VER)"
              FAIL=1
            fi
            exit $FAIL
            """,
        ),
    ),
    "content": (
        Gate(
            "UC ID uniqueness and permanent-identity ledger",
            r"""
            python3 -m splunk_uc generate-id-ledger --check
            python3 -m splunk_uc audit-uc-ids
            """,
        ),
        Gate(
            "UC identifier blast-radius guard",
            r"python3 -m splunk_uc audit-uc-id-migration-blast --check",
        ),
        Gate(
            "UC structure validation (full scan)", r"python3 -m splunk_uc audit-uc-structure --full"
        ),
        Gate("SPL grammar linter", r"python3 -m splunk_uc audit-spl-grammar --check"),
        Gate("ESCU drill-down SPL", r"python3 -m splunk_uc audit-escu-drilldown-spl --check"),
        Gate(
            "Splunkbase app status",
            r"""
            if [ -z "$BASE_SHA" ]; then
              echo "Full Splunkbase sweep runs weekly (splunkbase-sync.yml)."
              exit 0
            fi
            mapfile -t files < <(git diff --name-only "$BASE_SHA"...HEAD -- content | grep -E '/UC-.*\.json$' || true)
            if [ "${#files[@]}" -eq 0 ]; then
              echo "No use-case sidecars changed."
              exit 0
            fi
            args=()
            for f in "${files[@]}"; do args+=(--only "$f"); done
            python3 -m splunk_uc audit-splunkbase-app-status --check "${args[@]}"
            """,
        ),
        Gate("SPL hallucination audit", r"python3 -m splunk_uc audit-spl-hallucinations"),
        Gate(
            "SPL reference validation",
            r"""
            if [ -z "$BASE_SHA" ] || git diff --name-only "$BASE_SHA"...HEAD -- \
                src/splunk_uc/audits/spl_references.py 'src/splunk_uc/audits/_spl_*.py' \
                data/escu-macros.json | grep -q .; then
              python3 -m splunk_uc audit-spl-references --check --summary-only
              exit 0
            fi
            mapfile -t files < <(git diff --name-only --diff-filter=d "$BASE_SHA"...HEAD -- content | grep -E '/UC-.*\.json$' || true)
            if [ "${#files[@]}" -eq 0 ]; then
              echo "No use-case sidecars changed."
              exit 0
            fi
            python3 -m splunk_uc audit-spl-references --check --files "${files[@]}"
            """,
        ),
        Gate("Splunkbase catalog freshness", r"python3 scripts/sync_splunkbase_catalog.py --check"),
        Gate(
            "Equipment app map generator drift", r"python3 -m splunk_uc generate-equipment-app-map"
        ),
        Gate("Equipment app map audit", r"python3 -m splunk_uc audit-equipment-app-map --check"),
        Gate("Equipment model tags", r"python3 -m splunk_uc audit-equipment-models --check"),
        Gate("Cisco tag evidence", r"python3 -m splunk_uc audit-cisco-tag-evidence --check"),
        Gate("Cisco sourcetype list", r"python3 -m splunk_uc audit-cisco-sourcetypes --check"),
        Gate(
            "Cisco portfolio coverage ratchet", r"python3 -m splunk_uc audit-cisco-coverage --check"
        ),
        Gate("Starter-pack audit", r"python3 -m splunk_uc audit-starter-packs --check"),
        Gate(
            "Starter-pack API render (hermetic)",
            r"python3 -m splunk_uc generate-starter-packs --check --validate",
        ),
        Gate(
            "Audit — schema diff",
            r"""
            set -euo pipefail
            BASELINE_TAG="$(git tag -l 'v*' --sort=-version:refname | head -n1 || true)"
            if [ -z "${BASELINE_TAG}" ]; then
              echo '::notice::No v* git tags; skipping schema_diff (no baseline ref).'
              exit 0
            fi
            python3 tools/audits/schema_diff.py --baseline-tag "${BASELINE_TAG}"
            """,
        ),
        Gate(
            "Placeholder and scaffolding detector",
            r"python3 -m splunk_uc audit-placeholders --check",
        ),
        Gate("MITRE ATT&CK taxonomy", r"python3 -m splunk_uc audit-mitre-taxonomy --check"),
        Gate("Monitoring-type policy", r"python3 -m splunk_uc audit-monitoring-type --check"),
        Gate("CIM ↔ SPL alignment", r"python3 -m splunk_uc audit-cim-spl-alignment --check"),
        Gate("Known false positives hygiene", r"python3 -m splunk_uc audit-known-fp --check"),
        Gate(
            "UC text-quality blockers (changed use cases)",
            r"""
            if [ -z "$BASE_SHA" ]; then
              echo "Full scan runs nightly (build-reproducibility.yml)."
              exit 0
            fi
            mapfile -t files < <(git diff --name-only --diff-filter=d "$BASE_SHA"...HEAD -- content | grep -E '/UC-.*\.json$' || true)
            if [ "${#files[@]}" -eq 0 ]; then
              echo "No use-case sidecars changed."
              exit 0
            fi
            python3 -m splunk_uc audit-text-quality --files "${files[@]}" --no-clusters --no-spelling --no-write --check --max-blocker 0
            """,
        ),
        Gate(
            "Compliance mapping audit (schema + regulations + golden + baseline)",
            r"python3 -m splunk_uc audit-compliance-mappings",
        ),
        Gate(
            "Regulation field alignment (compliance[].regulation labels)",
            r"python3 -m splunk_uc audit-regulation-alignment",
        ),
        Gate("NO KBF coverage matrix drift gate", r"python3 -m splunk_uc audit-no-kbf-coverage"),
        Gate(
            "Phase 5.4 signed provenance ledger audit", r"python3 -m splunk_uc audit-mapping-ledger"
        ),
        Gate(
            "Phase C-2 evidence-signatures audit (hermetic)",
            r"python3 -m splunk_uc audit-evidence-signatures --check",
        ),
    ),
    "build": (
        Gate("Catalog schema validation", r"python3 -m splunk_uc audit-catalog-schema"),
        Gate("Non-technical view sync", r"python3 -m splunk_uc audit-non-technical-sync"),
        Gate(
            "Tests that read the built catalogue",
            r"""
            python3 -m pytest -q -p no:cacheprovider \
              tests/build/test_typed_models.py \
              tests/scripts/test_audit_dashboard_spl.py
            """,
        ),
        Gate("Cascade-generator drift gate (umbrella)", r"make sync-generated-check"),
        Gate(
            "Story-layer UI smoke tests",
            r"""
            node tools/audits/_phase3a_smoke.js
            node tools/audits/_phase3b_smoke.js
            node tools/audits/_phase3c_smoke.js
            node tools/audits/_phase5_primer_smoke.js
            node tools/audits/starter_plan_parity.js
            """,
        ),
        Gate(
            "Audit — api/v1 recommender + equipment indexes are non-empty",
            r"python3 tools/audits/api_surface_nonempty.py dist",
        ),
        Gate(
            "Audit — URL freeze",
            r"""
            set -euo pipefail
            BASELINE_TAG="$(git tag -l 'v*' --sort=-version:refname | head -n1 || true)"
            if [ -z "${BASELINE_TAG}" ]; then
              echo '::notice::No v* git tags; skipping url_freeze (no baseline manifest ref).'
              exit 0
            fi
            python3 tools/audits/url_freeze.py --baseline-tag "${BASELINE_TAG}" --head dist/api/manifest.json
            """,
        ),
        Gate(
            "Quality metadata coverage (warn-only)", r"python3 -m splunk_uc audit-quality-metadata"
        ),
        Gate("Splunk Cloud compatibility audit", r"python3 -m splunk_uc audit-splunk-cloud-compat"),
        Gate(
            "Splunk Cloud audit — generated report is committed",
            r"""
            CHANGED=$(git diff --name-only -- docs/splunk-cloud-compat.md)
            if [ -n "$CHANGED" ]; then
              echo "::error::docs/splunk-cloud-compat.md is out of date — run \`python -m splunk_uc audit-splunk-cloud-compat\` and commit"
              git --no-pager diff --stat -- docs/splunk-cloud-compat.md
              exit 1
            fi
            """,
        ),
        Gate(
            "Splunk version-matrix audit (P18)",
            r"python3 -m splunk_uc audit-splunk-version-matrix --check",
        ),
    ),
    "frontend": (
        Gate(
            "Non-technical view JS syntax",
            r"""
            node -e "
              const vm = require('vm');
              const fs = require('fs');
              const code = fs.readFileSync('non-technical-view.js', 'utf8');
              const script = new vm.Script(code, { filename: 'non-technical-view.js' });
              const ctx = vm.createContext({ window: {} });
              script.runInContext(ctx);
              const n = Object.keys(ctx.window.NON_TECHNICAL || {}).length;
              if (n < 1) { console.error('No categories found'); process.exit(1); }
              console.log(n + ' categories OK');
            "
            """,
        ),
        Gate("Recommender frontend unit tests", r"node --test tests/recommender/match.test.mjs"),
        Gate(
            "Phase 4.4 scorecard.html render test", r"node --test tests/scorecard/render.test.mjs"
        ),
        Gate(
            "Phase 4.5d ATT&CK simulation gate", r"python3 scripts/simulate_controltest.py --check"
        ),
        Gate(
            "Phase 4.5e OSCAL round-trip gate",
            r"python3 -m splunk_uc audit-oscal-roundtrip --check",
        ),
        Gate("Accessibility gate (axe-core)", r"python3 -m splunk_uc audit-perf-a11y --a11y-only"),
    ),
}


def _run(gate: Gate, env: dict[str, str], *, annotate: bool) -> tuple[int, float]:
    if annotate:
        print(f"::group::{gate.name}", flush=True)
    else:
        print(f"==> {gate.name}", flush=True)
    started = time.monotonic()
    rc = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", gate.script],
        cwd=REPO_ROOT,
        env=env,
        check=False,
    ).returncode
    elapsed = time.monotonic() - started
    if annotate:
        print("::endgroup::", flush=True)
        if rc:
            print(f"::error title={gate.name}::gate failed (exit {rc})", flush=True)
    return rc, elapsed


def run_groups(groups: list[str]) -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in ("src", env.get("PYTHONPATH", "")) if p)
    annotate = env.get("GITHUB_ACTIONS") == "true"
    results: list[tuple[str, int, float]] = []
    for group in groups:
        for gate in GATES[group]:
            rc, elapsed = _run(gate, env, annotate=annotate)
            results.append((gate.name, rc, elapsed))

    failed = [name for name, rc, _ in results if rc]
    lines = ["| Gate | Result | Seconds |", "| --- | --- | ---: |"]
    lines += [
        f"| {name} | {'FAIL' if rc else 'ok'} | {elapsed:.0f} |" for name, rc, elapsed in results
    ]
    print("\n".join(lines))
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Gates: {', '.join(groups)}\n\n" + "\n".join(lines) + "\n\n")
    if failed:
        print(f"\n{len(failed)} of {len(results)} gates failed: {', '.join(failed)}")
        return 1
    print(f"\nAll {len(results)} gates passed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the CI gates of one or more groups.")
    parser.add_argument("groups", nargs="*", choices=sorted(GATES), metavar="GROUP")
    parser.add_argument("--list", action="store_true", help="list the gates and exit")
    args = parser.parse_args(argv)
    groups = args.groups or list(GATES)
    if args.list:
        for group in groups:
            print(f"{group}:")
            for gate in GATES[group]:
                print(f"  {gate.name}")
        return 0
    return run_groups(groups)


if __name__ == "__main__":
    sys.exit(main())
