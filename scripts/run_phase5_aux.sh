#!/usr/bin/env bash
# Auxiliary seed7 official-test comparison; appendix only, not the main table.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
[ "${CONFIRM:-}" = "AUX" ] || { echo "Set CONFIRM=AUX to run the seed7 auxiliary test." >&2; exit 2; }
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
for split in test2014 test2016 test2019; do
  run_id="phase5-aux-bttr_seed7-$split"
  out="$ROOT/results/runs/$run_id"
  log="$ROOT/reports/phase5/$run_id.log"
  if [ -f "$out/scored/metrics.json" ]; then echo "[skip] $run_id"; continue; fi
  echo "[run] $run_id"
  env CUDA_VISIBLE_DEVICES=0 PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" \
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 \
    envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
    --model bttr_seed7 --config configs/bttr_seed7_eval.yaml \
    --artifact checkpoints/bttr/official-seed7/best.ckpt \
    --device cuda:0 --split "$split" --purpose frozen_eval \
    --output "$out" --warmup 1 --timeout 180 >"$log" 2>&1 || { echo "run failed"; exit 1; }
  env PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" CV_NODE="$CV_NODE" \
    envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
    --run "$out" --output "$out/scored" --node "$CV_NODE" >>"$log" 2>&1 || { echo "score failed"; exit 1; }
  echo "[done] $run_id"
done
