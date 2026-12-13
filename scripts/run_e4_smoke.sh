#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "${CONFIRM:-}" != "E4_SMOKE" ]]; then
  echo "Refusing to run: set CONFIRM=E4_SMOKE (smoke only; formal training is gated separately)." >&2
  exit 2
fi

mkdir -p reports/phase5 checkpoints/qwen3vl_lora

PYTHONPATH=src envs/cv-vlm/.venv/bin/python scripts/check_e4_preflight.py \
  | tee reports/phase5/e4_preflight.log

SMOKE_ALLOWED="$(
  PYTHONPATH=src envs/cv-vlm/.venv/bin/python - <<'PY'
import json
from pathlib import Path
p=json.loads(Path('reports/phase5/e4_preflight.json').read_text())
print('yes' if p.get('smoke',{}).get('allowed') else 'no')
PY
)"
if [[ "$SMOKE_ALLOWED" != "yes" ]]; then
  echo "Smoke not started: GPU 0 is busy or E4 preflight failed. See reports/phase5/e4_preflight.json." >&2
  exit 3
fi

export CUDA_VISIBLE_DEVICES=0
PYTHONPATH=src envs/cv-vlm/.venv/bin/python scripts/train_vlm_lora_e4.py \
  --mode smoke \
  --limit 32 \
  --max-steps 10 \
  --bs 2 \
  --accum 1 \
  --max-len 512 \
  --output checkpoints/qwen3vl_lora/e4-25-smoke \
  2>&1 | tee reports/phase5/e4_smoke.log

PYTHONPATH=src envs/cv-vlm/.venv/bin/python scripts/check_e4_smoke.py \
  | tee reports/phase5/e4_smoke_check.log
