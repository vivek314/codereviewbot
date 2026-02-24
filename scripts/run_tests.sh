#!/usr/bin/env bash
# ── Run tests using the Windows Python that has all dependencies installed.
# Usage:  bash scripts/run_tests.sh [extra pytest args]
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WIN_PYTEST="C:/Users/Vivek/AppData/Local/Packages/PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0/LocalCache/local-packages/Python312/Scripts/pytest.exe"

cd "$REPO_ROOT"
PYTHONPATH="." "$WIN_PYTEST" "$@"
