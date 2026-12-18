"""Regression tests for repository scripts under ``scripts/``."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = str(REPO_ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)


def test_import_generate_recommender_app():
    # Phase 6 closure (2026-05-11): the legacy ``scripts/generate_recommender_app.py``
    # shim is gone; the implementation lives under ``splunk_uc.generators``.
    importlib.import_module("splunk_uc.generators.recommender_app")
