#!/usr/bin/env bash
# Dev server with a short graceful-shutdown cap so reload never hangs.
set -euo pipefail
cd "$(dirname "$0")/.."
exec .venv/bin/uvicorn app.main:app --reload --timeout-graceful-shutdown 3
