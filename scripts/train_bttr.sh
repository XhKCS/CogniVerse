#!/usr/bin/env bash
# Launch or resume the pinned BTTR baseline on the frozen internal manifests.
#
# Required: exactly GPU 0 exposed through CUDA_VISIBLE_DEVICES (the default).
# Examples:
#   scripts/train_bttr.sh                              # start a new 30-epoch run
#   scripts/train_bttr.sh --resume                     # continue from last.ckpt
#   scripts/train_bttr.sh --resume --max-steps 5000    # continue to a step cap
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"
export PYTHONPATH="src:third_party/BTTR${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"

OUTPUT="${OUTPUT:-checkpoints/bttr/phase2-main-seed42}"
MAX_EPOCHS="${MAX_EPOCHS:-30}"
MAX_TIME_S="${MAX_TIME_S:-14400}"
NUM_WORKERS="${NUM_WORKERS:-4}"
PYTHON="${PYTHON:-envs/cv-bttr/.venv/bin/python}"

if [[ "$CUDA_VISIBLE_DEVICES" == *,* ]]; then
  printf 'Expose exactly GPU 0 via CUDA_VISIBLE_DEVICES, got %s\n' "$CUDA_VISIBLE_DEVICES" >&2
  exit 2
fi

exec "$PYTHON" -m cogniverse.training.bttr_train \
  --config configs/bttr.yaml \
  --device cuda:0 \
  --output "$OUTPUT" \
  --max-epochs "$MAX_EPOCHS" \
  --max-time-s "$MAX_TIME_S" \
  --num-workers "$NUM_WORKERS" \
  "$@"
