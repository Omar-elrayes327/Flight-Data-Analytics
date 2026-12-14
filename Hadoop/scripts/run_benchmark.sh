#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python}"
RUN_NAME="${RUN_NAME:-run_$(date -u +%Y%m%dT%H%M%SZ)}"

"$PYTHON" "$ROOT/src/run_jobs.py" --run-name "$RUN_NAME"
"$PYTHON" "$ROOT/src/export_results.py"
"$PYTHON" "$ROOT/src/validate_results.py"

printf 'Completed run %s. Results: %s\n' "$RUN_NAME" "$ROOT/outputs"
