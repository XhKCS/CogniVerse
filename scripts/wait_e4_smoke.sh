#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p reports/phase5

MAX_WAIT_MIN="${MAX_WAIT_MIN:-720}"
LOG=reports/phase5/e4_wait.log
: > "$LOG"

for ((minute = 0; minute < MAX_WAIT_MIN; minute++)); do
  printf '%s waiting for GPU 0 (minute %d/%d)\n' "$(date -Is)" "$minute" "$MAX_WAIT_MIN" >> "$LOG"
  if PYTHONPATH=src envs/cv-vlm/.venv/bin/python scripts/check_e4_preflight.py \
      >> "$LOG" 2>&1; then
    ALLOWED="$(
      PYTHONPATH=src envs/cv-vlm/.venv/bin/python - <<'PY'
import json
from pathlib import Path
p=json.loads(Path('reports/phase5/e4_preflight.json').read_text())
print('yes' if p.get('smoke',{}).get('allowed') else 'no')
PY
    )"
    if [[ "$ALLOWED" == "yes" ]]; then
      echo "$(date -Is) GPU 0 available; starting authorized smoke" >> "$LOG"
      CONFIRM=E4_SMOKE scripts/run_e4_smoke.sh >> "$LOG" 2>&1
      exit $?
    fi
  fi
  sleep 60
done

echo "$(date -Is) timed out after ${MAX_WAIT_MIN} minutes; smoke not started" >> "$LOG"
exit 4
