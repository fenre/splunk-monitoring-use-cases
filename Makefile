.PHONY: _require-py311 bootstrap help build serve clean clean-tree audit audit-text-quality uc-review-triage uc-review-route uc-review-deep uc-review-adjudicate uc-review-status uc-review-calibrate-select uc-review-report audit-metrics-snapshot snapshot-metrics devcontainer-init stewardship-digest sync-generated sync-generated-check generate-published-rollups generate-api-v1 preflight preflight-fast preflight-check ci audit-reproducibility audit-reproducibility-fast splunk-uc-help test

PYTHON ?= python3
BUILD  := $(PYTHON) tools/build/build.py --out dist
DIST   := dist

# P6 (scripts taxonomy, 2026-05-09): the dispatcher lives under
# src/splunk_uc/. Until the package is editable-installed, we put
# src/ on PYTHONPATH on demand. Both ``python3 -m splunk_uc <verb>``
# and the legacy ``python3 scripts/<name>.py`` shims work; this
# variable is the canonical way Makefile targets reach the new CLI.
SPLUNK_UC := PYTHONPATH=src $(PYTHON) -m splunk_uc

# --- Python floor guard (>=3.11) ---
#
# The build pipeline and the cascade generators import ``datetime.UTC``
# and ``tomllib``, both of which require Python 3.11+. Running them under
# an older interpreter (e.g. the macOS system ``python3.9``) fails deep
# inside a generator with a cryptic ``ImportError: cannot import name
# 'UTC' from 'datetime'`` — a footgun that has cost real CI round-trips.
# ``_require-py311`` fails fast with actionable guidance instead. It is a
# prerequisite of the "do everything" targets (preflight*, bootstrap)
# and of the cascade umbrella so the footgun can never reach a generator.
_require-py311:
	@$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)' || { \
	  echo "ERROR: '$(PYTHON)' is too old — this repo needs Python >= 3.11 (datetime.UTC, tomllib)."; \
	  echo "       Active: $$($(PYTHON) --version 2>&1)"; \
	  echo "       Fix:   make bootstrap        # set up a 3.11+ env + deps + git hooks"; \
	  echo "       Or:    source .venv/bin/activate   # if you already created one with uv/venv"; \
	  exit 1; \
	}

bootstrap: ## One-command dev setup: install splunk_uc + extras and register git hooks (pre-commit + pre-push)
	@echo "→ [1/3] Checking Python floor (>=3.11)…"
	@$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)' || { \
	  echo "ERROR: '$(PYTHON)' is Python <3.11. Create/activate a 3.11+ environment first, e.g.:"; \
	  echo "         uv venv --python 3.12 && source .venv/bin/activate"; \
	  echo "       then re-run 'make bootstrap'."; \
	  exit 1; \
	}
	@echo "→ [2/3] Installing splunk-uc (editable) with [audits,dev,test] extras…"
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[audits,dev,test]"
	@echo "→ [3/3] Registering git hooks (pre-commit + pre-push)…"
	pre-commit install --install-hooks --hook-type pre-commit --hook-type pre-push
	@echo ""
	@echo "✓ Bootstrap complete."
	@echo "  Drift sweep before pushing:  make preflight-check"
	@echo "  Fast cascade-only check:     make preflight-fast"

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

build: ## Build the full site into dist/
	$(BUILD)

serve: build ## Build then serve locally on port 8000
	cd $(DIST) && $(PYTHON) -m http.server 8000

clean: ## Remove dist/ and build artefacts
	rm -rf $(DIST)

clean-tree: ## Remove every local build-output directory (dist/, dist1/, dist2/, dist-*/, .build-tmp/)
	rm -rf dist dist[0-9] dist-* .build-tmp

# --- Gates ---

audit: ## Run the lint and content gates CI runs (src/splunk_uc/gates.py)
	$(SPLUNK_UC) run-gates lint content

# --- UC text review ---

audit-text-quality: ## Deterministic UC text-quality pre-pass -> reports/uc-review/deterministic.jsonl
	$(SPLUNK_UC) audit-text-quality

# --- UC text-quality review (docs/uc-text-review-rubric.md) ---
# Model tiers need `pip install cursor-sdk` and CURSOR_API_KEY. Pass
# CAT=cat-NN to scope a run and ARGS="--dry-run" (or --limit N, --model ID)
# to adjust it. Unscoped runs skip cat-25 (the fun category); CAT=cat-25
# or ARGS=--include-fun includes it.
UC_REVIEW := $(PYTHON) scripts/uc_review_runner.py
UC_REVIEW_SCOPE = $(if $(CAT),--category $(CAT),)

uc-review-triage: ## Fast-model triage of stale UCs (CAT=cat-NN, ARGS=...)
	$(UC_REVIEW) triage $(UC_REVIEW_SCOPE) $(ARGS)

uc-review-route: ## Show which UCs the deep tier would review, and why (CAT=cat-NN)
	$(UC_REVIEW) route $(UC_REVIEW_SCOPE) $(ARGS)

uc-review-deep: ## Heavy-model deep review of routed UCs (CAT=cat-NN, ARGS=...)
	$(UC_REVIEW) deep $(UC_REVIEW_SCOPE) $(ARGS)

uc-review-adjudicate: ## Second-opinion review of deep-review blockers (CAT=cat-NN)
	$(UC_REVIEW) adjudicate $(UC_REVIEW_SCOPE) $(ARGS)

uc-review-status: ## UC review record counts per tier and category
	$(UC_REVIEW) status

uc-review-calibrate-select: ## Write the stratified 150-UC calibration set
	$(UC_REVIEW) calibrate select

uc-review-report: ## Roll the review ledger into summary.json, fix-queue.json, docs/uc-review-findings.md
	$(SPLUNK_UC) generate-uc-review-report

audit-metrics-snapshot: ## Ensure release-time metrics snapshot exists
	$(PYTHON) scripts/snapshot_metrics.py --check

snapshot-metrics: ## Write data/metrics-history/<VERSION>.json from dist/metrics.json
	$(PYTHON) scripts/snapshot_metrics.py --write

devcontainer-init: ## Bootstrap a fresh devcontainer (called by .devcontainer/devcontainer.json postCreateCommand)
	# Repo-overhaul plan §P11 (2026-05-13): single source of truth for
	# devcontainer bootstrap logic. .devcontainer/devcontainer.json hands
	# off to this target so the install sequence has one home, not two.
	# Idempotent: safe to re-run on `Rebuild Container` or on a host
	# checkout when a contributor wants the same setup outside a
	# container.
	@echo "→ [1/3] Installing splunk-uc (editable) with [audits,dev,test] extras…"
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[audits,dev,test]"
	@echo "→ [2/3] Registering git hooks (pre-commit + pre-push; pre-commit already in [dev])…"
	pre-commit install --install-hooks --hook-type pre-commit --hook-type pre-push
	@echo "→ [3/3] Warm-building dist/ so 'make serve' works immediately…"
	$(BUILD)
	@echo ""
	@echo "✓ Devcontainer ready."
	@echo "  Try:  make serve   # then open http://localhost:8000"
	@echo "  Or:   make audit   # core audits (~30s)"
	@echo "  Or:   make help    # list every target"

stewardship-digest: ## Generate dist/stewardship-digest.{json,md}
	$(SPLUNK_UC) generate-stewardship-digest

# --- Sync-generated umbrella (PR-2 lean-mode) ---
#
# One umbrella drift gate for the cascade-style generators. `make sync-generated` runs every cascade generator in
# dependency-safe order; `make sync-generated-check` runs the same
# set with `--check` flags (no writes, exits non-zero on any drift).
#
# CI calls `make sync-generated-check`. Local "fix all drift in one
# shot" recovery is `make sync-generated && git add -A && git diff
# --staged`.
#
# Order matters: sidecar mutators first, derived reports next, doc
# footers last. Re-shuffling without thinking about read/write
# dependencies will break the chain. The generators themselves are
# idempotent — a second run is a no-op.
#
# Excluded from the umbrella on purpose:
#   - `generate-api-surface --check` lives in audits-build because
#     it depends on a fresh `make build`.
#   - Pure structural / schema audits (`audit-mitre-taxonomy`,
#     `audit-known-fp`, etc.) run as gates in src/splunk_uc/gates.py.
sync-generated: _require-py311 ## Run every cascade-style generator (write-mode) in dependency-safe order
	@echo "==> [1/12] sidecar mutator: equipment-tags"
	@$(SPLUNK_UC) generate-equipment-tags
	@echo "==> [2/12] sidecar mutator: grandma-explanations"
	@$(SPLUNK_UC) generate-grandma-explanations
	@echo "==> [3/12] derived artefact: non-technical-view.js"
	@$(SPLUNK_UC) generate-non-technical-view
	@echo "==> [4/12] derived report: prerequisites graph"
	@$(SPLUNK_UC) audit-prerequisites --write-report
	@echo "==> [5/12] derived report: compliance gaps"
	@$(SPLUNK_UC) audit-compliance-gaps
	@echo "==> [6/12] derived report: sandbox validation"
	@$(SPLUNK_UC) audit-sandbox-validation
	@echo "==> [7/12] derived report: evidence packs"
	@$(SPLUNK_UC) generate-evidence-packs
	@echo "==> [8/12] derived report: mapping ledger"
	@$(SPLUNK_UC) generate-mapping-ledger
	@echo "==> [9/12] derived report: Cisco portfolio coverage"
	@$(SPLUNK_UC) generate-cisco-coverage
	@echo "==> [10/12] derived artefact: splunk-uc-recommender app"
	@$(SPLUNK_UC) generate-recommender-app
	@echo "==> [11/12] doc footer: backlinks index"
	@$(PYTHON) scripts/generate_backlinks.py
	@echo "==> [12/12] doc footer: APA references + inline citations"
	@$(PYTHON) scripts/generate_doc_references.py
	@echo "==> sync-generated: done"

# The --check gates only read, so they run side by side. Output is buffered
# per gate and printed in a fixed order, so a failure log reads the same as a
# serial run.
sync-generated-check: _require-py311 ## CI drift gate — run every cascade generator with --check (exits non-zero on drift)
	@set -u; \
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	i=0; \
	for step in \
	  "$(SPLUNK_UC) generate-equipment-tags --check" \
	  "$(SPLUNK_UC) generate-grandma-explanations --check" \
	  "$(SPLUNK_UC) audit-prerequisites --check" \
	  "$(SPLUNK_UC) audit-compliance-gaps --check" \
	  "$(SPLUNK_UC) audit-sandbox-validation --check" \
	  "$(SPLUNK_UC) generate-evidence-packs --check" \
	  "$(SPLUNK_UC) generate-mapping-ledger --check" \
	  "$(SPLUNK_UC) generate-recommender-app --check" \
	  "$(PYTHON) scripts/generate_backlinks.py --check" \
	  "$(PYTHON) scripts/generate_doc_references.py --check"; do \
	  i=$$((i+1)); \
	  printf '%s\n' "$$step" > "$$tmp/$$i.cmd"; \
	  ( eval "$$step" > "$$tmp/$$i.log" 2>&1; echo $$? > "$$tmp/$$i.rc" ) & \
	done; \
	wait; \
	failed=0; \
	for n in $$(seq 1 $$i); do \
	  echo "==> $$(sed -e 's#^$(SPLUNK_UC) ##' -e 's#^$(PYTHON) ##' "$$tmp/$$n.cmd")"; \
	  cat "$$tmp/$$n.log"; \
	  if [ "$$(cat "$$tmp/$$n.rc")" != "0" ]; then \
	    failed=1; echo "    DRIFT in: $$(sed -e 's#^$(SPLUNK_UC) ##' -e 's#^$(PYTHON) ##' "$$tmp/$$n.cmd")"; \
	  fi; \
	done; \
	if [ $$failed -ne 0 ]; then \
	  echo ""; \
	  echo "FAIL: one or more sync-generated --check gates detected drift."; \
	  echo "      Fix: run \`make sync-generated\` locally, then commit the diff."; \
	  exit 1; \
	fi; \
	echo "==> sync-generated-check: clean"

# Rollups that are generated in the CI build job and copied into dist/.
# They are gitignored. CI sets SOURCE_DATE_EPOCH to the HEAD commit time.
# Locally the generators read that same commit time from git. The fixed
# fallback dates apply only when git is not available.
# Three waves. Inside a wave the commands share no inputs, so they run side by
# side; a wave ends before the next starts because a later command reads an
# earlier one's output:
#   wave 2  evidence packs read the compliance reports, the recommender app reads
#           the packs, and the license inventory lists the app's vendored LICENSE;
#           the scorecard, the review report and the perf/a11y audit read the
#           provenance and mapping files
#   wave 3  backlinks index every doc on disk, itself included, so they run
#           last and twice
# Each command's output is buffered and printed in order, so a log reads like a
# serial run.
generate-published-rollups: _require-py311 ## Regenerate the gitignored rollups the build copies into dist/
	@set -u; \
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	wave() { \
	  i=0; rm -f "$$tmp"/*.cmd "$$tmp"/*.log "$$tmp"/*.rc; \
	  for c in "$$@"; do \
	    i=$$((i+1)); printf '%s\n' "$$c" > "$$tmp/$$i.cmd"; \
	    ( eval "$$c" > "$$tmp/$$i.log" 2>&1; echo $$? > "$$tmp/$$i.rc" ) & \
	  done; \
	  wait; fail=0; \
	  for n in $$(seq 1 $$i); do \
	    echo "==> $$(sed -e 's#^$(SPLUNK_UC) ##' -e 's#^$(PYTHON) ##' "$$tmp/$$n.cmd")"; \
	    cat "$$tmp/$$n.log"; \
	    [ "$$(cat "$$tmp/$$n.rc")" = "0" ] || fail=1; \
	  done; \
	  [ $$fail -eq 0 ] || { echo "generate-published-rollups: a command above failed"; exit 1; }; \
	}; \
	wave \
	  "$(SPLUNK_UC) generate-equipment-app-map" \
	  "$(SPLUNK_UC) generate-cisco-coverage" \
	  "$(SPLUNK_UC) audit-prerequisites --write-report" \
	  "$(SPLUNK_UC) audit-compliance-gaps" \
	  "$(SPLUNK_UC) audit-sandbox-validation" \
	  "$(PYTHON) scripts/simulate_controltest.py" \
	  "$(SPLUNK_UC) audit-splunk-version-matrix && $(PYTHON) scripts/generate_doc_references.py --only docs/splunk-version-matrix.md" \
	  "$(SPLUNK_UC) audit-compliance-mappings" \
	  "$(SPLUNK_UC) audit-splunk-cloud-compat" \
	  "$(PYTHON) scripts/build_provenance.py" \
	  "$(PYTHON) scripts/samples_index.py" \
	  "$(SPLUNK_UC) generate-non-technical-view"; \
	wave \
	  "$(SPLUNK_UC) generate-evidence-packs && $(SPLUNK_UC) generate-recommender-app && $(SPLUNK_UC) audit-license-inventory --write && $(SPLUNK_UC) audit-license-inventory --check" \
	  "$(SPLUNK_UC) generate-scorecard" \
	  "$(SPLUNK_UC) generate-uc-review-report" \
	  "$(SPLUNK_UC) audit-perf-a11y"; \
	wave "$(PYTHON) scripts/generate_backlinks.py && $(PYTHON) scripts/generate_backlinks.py"; \
	echo "==> generate-published-rollups: done"

# api/v1 is generated after the rollups, in order: the surface, then the
# starter packs and the OSCAL round trip, which read what it wrote and share
# nothing with each other. The rollups already wrote api/v1/evidence-packs/,
# which the surface leaves in place.
generate-api-v1: _require-py311 ## Regenerate api/v1 (surface, starter packs, OSCAL round trip)
	@set -u; \
	$(SPLUNK_UC) generate-api-surface || exit 1; \
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	( $(SPLUNK_UC) generate-starter-packs --validate > "$$tmp/starter.log" 2>&1; echo $$? > "$$tmp/starter.rc" ) & \
	( $(SPLUNK_UC) audit-oscal-roundtrip > "$$tmp/oscal.log" 2>&1; echo $$? > "$$tmp/oscal.rc" ) & \
	wait; fail=0; \
	for n in starter oscal; do \
	  echo "==> $$n"; cat "$$tmp/$$n.log"; \
	  [ "$$(cat "$$tmp/$$n.rc")" = "0" ] || fail=1; \
	done; \
	[ $$fail -eq 0 ] || { echo "generate-api-v1: a command above failed"; exit 1; }; \
	echo "==> generate-api-v1: done"

# --- Preflight (local "make CI green before you push") ---
#
# The drift gates in .github/workflows/validate.yml are partitioned across
# five parallel jobs and most are fail-fast, so a single push can surface
# stale committed artefacts one-CI-round-trip at a time. These three
# targets collapse that loop into a local command so you commit a clean
# tree the first time.
#
#   make preflight        regenerate EVERY committed derived artefact, then
#                          `git status` so you can review + commit the diff.
#   make preflight-check   CI-faithful drift mirror — writes nothing you must
#                          keep; exits non-zero if any committed artefact is
#                          stale (what the pre-push hook + a careful dev run).
#   make preflight-fast    the ~30s subset (cascade generators)
#                          the pre-push hook runs on every push.
#
# Ordering matters and is enforced below:
#   1. sync-generated      sidecar mutators rewrite content/ FIRST, then the
#                          cascade derived reports read the mutated sidecars.
#   2. build               dist/ (catalog.json, dist/reports/*) reflects (1).
#   3. api-surface         api/v1/* is regenerated from dist/.
#   4. report writers      cloud-compat, oscal-roundtrip (needs api/v1),
#                          perf-a11y (needs dist/).
#   5. non-technical-view  non-technical-view.js from data/non-technical-view.json.
preflight: _require-py311 ## Regenerate every committed derived artefact, then show the diff to commit
	@echo "==> preflight [1/5] cascade generators (sidecar mutators + derived reports)"
	@$(MAKE) --no-print-directory sync-generated
	@echo "==> preflight [2/5] full site build → dist/"
	@$(BUILD)
	@echo "==> preflight [3/5] api/v1 static surface"
	@$(SPLUNK_UC) generate-api-surface
	@$(SPLUNK_UC) generate-starter-packs
	@echo "==> preflight [4/5] standalone report writers"
	@echo "    → docs/splunk-cloud-compat.md"
	@$(SPLUNK_UC) audit-splunk-cloud-compat
	@echo "    → reports/oscal-roundtrip.json"
	@$(SPLUNK_UC) audit-oscal-roundtrip
	@echo "    → reports/perf-a11y.json"
	@$(SPLUNK_UC) audit-perf-a11y
	@echo "==> preflight [5/5] non-technical-view.js"
	@$(SPLUNK_UC) generate-non-technical-view
	@echo ""
	@echo "==> preflight: done. Review and commit the diff below:"
	@git status --short

preflight-fast: _require-py311 ## Fast pre-push drift subset: cascade --check (~30s)
	@$(MAKE) --no-print-directory sync-generated-check
	@echo "==> preflight-fast: clean"

preflight-check: _require-py311 ## CI-faithful drift mirror: fail if any committed derived artefact is stale
	@set -e; failed=0; \
	echo "==> preflight-check [1/5] cascade generators (--check)"; \
	$(MAKE) --no-print-directory sync-generated-check || failed=1; \
	echo "==> preflight-check [2/5] full site build → dist/"; \
	$(BUILD); \
	echo "==> preflight-check [3/5] api/v1 static surface (--check)"; \
	$(SPLUNK_UC) generate-api-surface --check || { failed=1; echo "    DRIFT: api/v1"; }; \
	echo "==> preflight-check [4/5] standalone report writers"; \
	$(SPLUNK_UC) audit-splunk-cloud-compat; \
	if ! git diff --exit-code docs/splunk-cloud-compat.md >/dev/null 2>&1; then failed=1; echo "    DRIFT: docs/splunk-cloud-compat.md"; fi; \
	$(SPLUNK_UC) audit-splunk-version-matrix --check || { failed=1; echo "    DRIFT: splunk-version-matrix"; }; \
	python3 scripts/simulate_controltest.py --check || { failed=1; echo "    DRIFT: reports/attack-simulation.json"; }; \
	$(SPLUNK_UC) audit-oscal-roundtrip --check || { failed=1; echo "    DRIFT: reports/oscal-roundtrip.json"; }; \
	if [ $$failed -ne 0 ]; then \
	  echo ""; \
	  echo "FAIL: preflight-check found stale committed artefacts above."; \
	  echo "      Fix: run \`make preflight\`, then commit the diff."; \
	  exit 1; \
	fi; \
	echo "==> preflight-check: clean — safe to push"

ci: _require-py311 ## Run what CI runs: drift, unit tests and every gate group (~5-8 min)
	@set -e; failed=0; \
	echo "==> make ci [1/3] drift (preflight-check: build + cascade + api + reports)"; \
	$(MAKE) --no-print-directory preflight-check || failed=1; \
	echo "==> make ci [2/3] unit tests"; \
	$(MAKE) --no-print-directory test || failed=1; \
	echo "==> make ci [3/3] gates (lint, content, build, frontend)"; \
	$(SPLUNK_UC) run-gates lint content build frontend || failed=1; \
	if [ $$failed -ne 0 ]; then \
	  echo ""; \
	  echo "FAIL: make ci found problems above. For stale generated artefacts: make preflight"; \
	  exit 1; \
	fi; \
	echo ""; \
	echo "==> make ci: clean"

audit-reproducibility: ## Two consecutive --reproducible builds must match (~90s)
	$(SPLUNK_UC) audit-reproducibility

audit-reproducibility-fast: ## Single --reproducible build smoke (~30s)
	$(SPLUNK_UC) audit-reproducibility --first-build-only

# --- splunk_uc dispatcher (P6) ---

splunk-uc-help: ## Show the splunk_uc CLI help
	@$(SPLUNK_UC) --help

# --- Tests ---

test: ## Run the unit tests CI runs
	PYTHONPATH=src $(PYTHON) -m pytest tests/build/ tests/scripts/ tests/splunk_uc/ -q -n auto --dist loadscope -m "not nightly"
