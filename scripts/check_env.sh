#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
exec "${CV_PYTHON:-python3}" -m cogniverse.phase0.env_audit "$@"
