"""The CI gates, in one list that CI and ``make ci`` both run.

Each CI job runs one group with ``python -m splunk_uc run-gates <group>``.
The gates run in parallel, one per CPU, and their output is printed in the
order they are listed. Every gate runs even when another fails; the command
exits 1 at the end with a list of the gates that failed. A gate is a bash
snippet run from the repository root with ``PYTHONPATH=src`` set; gates must
not depend on each other's output.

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
from concurrent.futures import ThreadPoolExecutor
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
        Gate("Version consistency", r"python3 -m splunk_uc prepare-release --check"),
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
              echo "Full Splunkbase sweep runs weekly (weekly.yml)."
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
            "Equipment app map",
            r"""
            python3 -m splunk_uc generate-equipment-app-map
            python3 -m splunk_uc audit-equipment-app-map --check
            """,
        ),
        Gate(
            "Generated sidecar fields are current",
            r"""
            python3 -m splunk_uc generate-equipment-tags --check
            python3 -m splunk_uc generate-grandma-explanations --check
            """,
        ),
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
              echo "Runs on pull requests, over the use cases they change."
              exit 0
            fi
            mapfile -t files < <(git diff --name-only --diff-filter=d "$BASE_SHA"...HEAD -- content | grep -E '/UC-.*\.json$' || true)
            if [ "${#files[@]}" -eq 0 ]; then
              echo "No use-case sidecars changed."
              exit 0
            fi
            python3 -m splunk_uc audit-text-quality --files "${files[@]}" --no-clusters --no-spelling --check --max-blocker 0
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
        Gate("NIS2 no-gap matrix", r"python3 -m splunk_uc audit-nis2-no-gap"),
        Gate("Trust markers in public text", r"python3 -m splunk_uc audit-trust-markers --check"),
    ),
    "build": (
        Gate("Catalog schema validation", r"python3 -m splunk_uc audit-catalog-schema"),
        Gate("Non-technical view sync", r"python3 -m splunk_uc audit-non-technical-sync"),
        Gate(
            "Tests that read the built catalogue",
            r"""
            python3 -m pytest -q -p no:cacheprovider \
              tests/build/test_typed_models.py
            """,
        ),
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
            "Quality metadata coverage (warn-only)", r"python3 -m splunk_uc audit-quality-metadata"
        ),
        Gate("Splunk Cloud compatibility audit", r"python3 -m splunk_uc audit-splunk-cloud-compat"),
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


def _run(gate: Gate, env: dict[str, str]) -> tuple[int, float, str]:
    started = time.monotonic()
    proc = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", gate.script],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    return proc.returncode, time.monotonic() - started, proc.stdout


def _report(gate: Gate, rc: int, output: str, *, annotate: bool) -> None:
    print(f"::group::{gate.name}" if annotate else f"==> {gate.name}")
    sys.stdout.write(output)
    if annotate:
        print("::endgroup::")
        if rc:
            print(f"::error title={gate.name}::gate failed (exit {rc})")
    sys.stdout.flush()


def run_groups(groups: list[str], jobs: int | None = None) -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in ("src", env.get("PYTHONPATH", "")) if p)
    annotate = env.get("GITHUB_ACTIONS") == "true"
    selected = [gate for group in groups for gate in GATES[group]]
    results: list[tuple[str, int, float]] = []
    with ThreadPoolExecutor(max_workers=jobs or os.cpu_count() or 1) as pool:
        futures = [pool.submit(_run, gate, env) for gate in selected]
        for gate, future in zip(selected, futures, strict=True):
            rc, elapsed, output = future.result()
            _report(gate, rc, output, annotate=annotate)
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
    parser.add_argument(
        "-j", "--jobs", type=int, default=None, help="gates to run at once (default: CPU count)"
    )
    args = parser.parse_args(argv)
    groups = args.groups or list(GATES)
    if args.list:
        for group in groups:
            print(f"{group}:")
            for gate in GATES[group]:
                print(f"  {gate.name}")
        return 0
    return run_groups(groups, args.jobs)


if __name__ == "__main__":
    sys.exit(main())
