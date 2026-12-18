.PHONY: _require-py311 bootstrap help build serve clean clean-tree audit audit-text-quality uc-review-triage uc-review-route uc-review-deep uc-review-adjudicate uc-review-status uc-review-calibrate-select uc-review-report devcontainer-init sync-generated sync-generated-check generate-published-rollups generate-api-v1 ci audit-reproducibility audit-reproducibility-fast splunk-uc-help test

PYTHON ?= python3
BUILD  := $(PYTHON) tools/build/build.py --out dist --reproducible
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
# prerequisite of the build, the generators and ``make ci``.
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
	@echo "  Before pushing:  make ci"

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# The same build CI runs: write catalog.json, generate the rollups and api/v1
# from it, then build the whole site.
build: _require-py311 ## Build the full site into dist/
	$(BUILD) --only parse meta
	@test -s $(DIST)/catalog.json || { echo "$(DIST)/catalog.json is missing or empty after parse + meta"; exit 1; }
	@$(MAKE) --no-print-directory generate-published-rollups
	@$(MAKE) --no-print-directory generate-api-v1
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
	@$(MAKE) --no-print-directory build
	@echo ""
	@echo "✓ Devcontainer ready."
	@echo "  Try:  make serve   # then open http://localhost:8000"
	@echo "  Or:   make audit   # core audits (~30s)"
	@echo "  Or:   make help    # list every target"

# --- Generators that rewrite use-case sidecars ---
#
# These two write into content/, so their output is committed. The content
# gates run them with --check.
sync-generated: _require-py311 ## Rewrite the generated sidecar fields (equipment tags, plain-language explanations)
	@$(SPLUNK_UC) generate-equipment-tags
	@$(SPLUNK_UC) generate-grandma-explanations

sync-generated-check: _require-py311 ## Fail if a generated sidecar field is out of date
	@$(SPLUNK_UC) generate-equipment-tags --check
	@$(SPLUNK_UC) generate-grandma-explanations --check

# Rollups that are generated in the CI build job and copied into dist/.
# They are gitignored. CI sets SOURCE_DATE_EPOCH to the HEAD commit time.
# Locally the generators read that same commit time from git. The fixed
# fallback dates apply only when git is not available.
# Two waves. Inside a wave the commands share no inputs, so they run side by
# side; the second wave starts after the first because it reads its output:
#   wave 2  evidence packs read the compliance reports;
#           the scorecard and the review report read the provenance and
#           mapping files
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
	  "$(SPLUNK_UC) audit-splunk-version-matrix" \
	  "$(SPLUNK_UC) audit-compliance-mappings" \
	  "$(SPLUNK_UC) audit-splunk-cloud-compat" \
	  "$(PYTHON) scripts/build_provenance.py" \
	  "$(PYTHON) scripts/samples_index.py" \
	  "$(SPLUNK_UC) generate-non-technical-view"; \
	wave \
	  "$(SPLUNK_UC) generate-evidence-packs" \
	  "$(SPLUNK_UC) generate-scorecard" \
	  "$(SPLUNK_UC) generate-uc-review-report"; \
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

ci: _require-py311 ## Run what CI runs: build, unit tests and every gate group
	@$(MAKE) --no-print-directory build
	@$(MAKE) --no-print-directory test
	@$(SPLUNK_UC) run-gates lint content build frontend

audit-reproducibility: ## Two consecutive --reproducible builds must match (~90s)
	$(SPLUNK_UC) audit-reproducibility

audit-reproducibility-fast: ## Single --reproducible build smoke (~30s)
	$(SPLUNK_UC) audit-reproducibility --first-build-only

# --- splunk_uc dispatcher (P6) ---

splunk-uc-help: ## Show the splunk_uc CLI help
	@$(SPLUNK_UC) --help

# --- Tests ---

test: ## Run the unit tests CI runs
	PYTHONPATH=src $(PYTHON) -m pytest tests/build/ tests/scripts/ tests/splunk_uc/ -q -n auto --dist loadscope
