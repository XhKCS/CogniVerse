#!/usr/bin/env bash
# Run the E2-B supplementary test on the 210 test-only real photos.
#
# The logical split is still ``photo_test`` so the existing runner/scorer
# contracts are reused, but --data-root points at an isolated root that does
# not touch the original 490-item manifest/fingerprint.
#
# Gated by CONFIRM=E2B; only GPU 0 is authorized.  Existing scored runs are
# preserved and skipped.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "${CONFIRM:-}" != "E2B" ]; then
  cat >&2 <<'MSG'
E2-B (210 test-only photos) is NOT started.
After the import audit passes:
  CONFIRM=E2B scripts/run_phase5_e2b.sh
MSG
  exit 2
fi

GPU_ID="${GPU_ID:-0}"
MODELS="${MODELS:-bttr qwen3vl_zero qwen3vl_lora}"
DATA_ROOT="$ROOT/data/photo_test/testonly_210/data_root"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
LOG_DIR="$ROOT/reports/phase5"
mkdir -p "$LOG_DIR"

if [ "$GPU_ID" != "0" ]; then
  echo "Only GPU 0 is authorized for this project; got GPU_ID=$GPU_ID" >&2
  exit 2
fi
if [ ! -s "$DATA_ROOT/manifests/photo_test.jsonl" ] \
   || [ ! -f "$DATA_ROOT/photo_test/fingerprint.json" ]; then
  echo "E2-B isolated manifest/fingerprint missing; run import first." >&2
  exit 2
fi
count=$(wc -l < "$DATA_ROOT/manifests/photo_test.jsonl")
if [ "$count" -ne 210 ]; then
  echo "E2-B manifest has $count rows, expected 210." >&2
  exit 2
fi

require_gpu() {
  local free_mib util_pct
  free_mib=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
  util_pct=$(nvidia-smi -i 0 --query-gpu=utilization.gpu --format=csv,noheader,nounits | tr -d ' ')
  if [ "${free_mib:-0}" -lt "${MIN_FREE_MIB:-24000}" ] \
     || [ "${util_pct:-100}" -gt "${MAX_UTIL:-20}" ]; then
    echo "GPU 0 is busy: ${free_mib} MiB free, ${util_pct}% util" >&2
    exit 3
  fi
}

model_env() {
  case "$1" in
    bttr) echo "$ROOT/envs/cv-bttr/.venv/bin/python" ;;
    qwen3vl_zero|qwen3vl_lora) echo "$ROOT/envs/cv-vlm/.venv/bin/python" ;;
    *) echo "unknown model $1" >&2; exit 2 ;;
  esac
}
model_config() {
  case "$1" in
    bttr) echo "configs/bttr_photo.yaml" ;;
    qwen3vl_zero) echo "configs/vlm_zero.yaml" ;;
    qwen3vl_lora) echo "configs/vlm_lora.yaml" ;;
  esac
}
model_artifact() {
  case "$1" in
    bttr) echo "$ROOT/checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt" ;;
    qwen3vl_zero|qwen3vl_lora) echo "$ROOT/.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17" ;;
  esac
}
model_adapter() {
  case "$1" in
    qwen3vl_lora) echo "$ROOT/checkpoints/qwen3vl_lora/phase4-cv-bundle" ;;
    *) echo "" ;;
  esac
}

for model in $MODELS; do
  run_id="phase5-e2b-${model}-photo_test_210"
  run_dir="$ROOT/results/runs/$run_id"
  log="$LOG_DIR/${run_id}.log"
  if [ -f "$run_dir/scored/metrics.json" ]; then
    echo "[skip] $run_id already scored"
    continue
  fi
  require_gpu
  adapter="$(model_adapter "$model")"
  cmd=("$(model_env "$model")" -m cogniverse.evaluation.runner run
    --model "$model" --config "$(model_config "$model")" --artifact "$(model_artifact "$model")"
    --device cuda:0 --split photo_test --purpose frozen_eval
    --data-root "$DATA_ROOT"
    --output "$run_dir" --warmup 1 --timeout 180)
  if [ -n "$adapter" ]; then
    cmd+=(--adapter "$adapter")
  fi
  if [ -s "$run_dir/predictions.jsonl" ] && [ ! -f "$run_dir/scored/metrics.json" ]; then
    echo "[resume] $run_id from existing predictions"
    cmd+=(--resume)
  fi
  echo "[run] $run_id ($count photos)"
  env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" \
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 \
    HF_HOME="$ROOT/.cache/huggingface" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    CV_NODE="$CV_NODE" "${cmd[@]}" >"$log" 2>&1 || {
      echo "[error] run failed: $run_id (see $log)" >&2
      exit 1
    }
  env PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" CV_NODE="$CV_NODE" \
    "$ROOT/envs/cv-eval/.venv/bin/python" -m cogniverse.evaluation.runner score \
    --run "$run_dir" --output "$run_dir/scored" --node "$CV_NODE" >>"$log" 2>&1 || {
      echo "[error] score failed: $run_id (see $log)" >&2
      exit 1
    }
  echo "[done] $run_id"
done
echo "E2-B complete."
