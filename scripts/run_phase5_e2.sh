#!/usr/bin/env bash
# Run E2 on the frozen photo_test manifest after annotations are exported.
# Gated by CONFIRM=E2 because it consumes user-collected test data.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "${CONFIRM:-}" != "E2" ]; then
  cat >&2 <<'MSG'
E2 photo_test is NOT started.
Export approved annotations first (Web: 实拍标注 -> 导出 photo_test), then:
  scripts/stop_demo.sh
  CONFIRM=E2 scripts/run_phase5_e2.sh
MSG
  exit 2
fi
if [ ! -s data/manifests/photo_test.jsonl ] || [ ! -f data/photo_test/fingerprint.json ]; then
  echo "photo_test manifest/fingerprint missing; export approved annotations first." >&2
  exit 2
fi
count=$(wc -l < data/manifests/photo_test.jsonl)
if [ "$count" -lt "${MIN_PHOTO_TEST:-1}" ]; then
  echo "photo_test has $count rows (< MIN_PHOTO_TEST=${MIN_PHOTO_TEST:-1})." >&2
  exit 2
fi

GPU_ID="${GPU_ID:-0}"
MODELS="${MODELS:-bttr qwen3vl_zero qwen3vl_lora}"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
LOG_DIR="$ROOT/reports/phase5"
mkdir -p "$LOG_DIR"
free_mib=$(nvidia-smi -i "$GPU_ID" --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
if [ "${free_mib:-0}" -lt "${MIN_FREE_MIB:-15000}" ]; then
  echo "GPU $GPU_ID has ${free_mib} MiB free; stop the demo workers first." >&2
  exit 2
fi

model_env() {
  case "$1" in
    bttr|bttr_seed7) echo "$ROOT/envs/cv-bttr/.venv/bin/python" ;;
    qwen3vl_zero|qwen3vl_lora) echo "$ROOT/envs/cv-vlm/.venv/bin/python" ;;
  esac
}
model_config() {
  case "$1" in
    bttr) echo "configs/bttr_photo.yaml" ;;
    bttr_seed7) echo "configs/bttr_seed7.yaml" ;;
    qwen3vl_zero) echo "configs/vlm_zero.yaml" ;;
    qwen3vl_lora) echo "configs/vlm_lora.yaml" ;;
  esac
}
model_artifact() {
  case "$1" in
    bttr) echo "$ROOT/checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt" ;;
    bttr_seed7) echo "$ROOT/checkpoints/bttr/official-seed7/best.ckpt" ;;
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
  run_id="phase5-e2-${model}-photo_test"
  run_dir="$ROOT/results/runs/$run_id"
  log="$LOG_DIR/${run_id}.log"
  if [ -f "$run_dir/scored/metrics.json" ]; then
    echo "[skip] $run_id already scored"
    continue
  fi
  adapter="$(model_adapter "$model")"
  cmd=("$(model_env "$model")" -m cogniverse.evaluation.runner run
    --model "$model" --config "$(model_config "$model")" --artifact "$(model_artifact "$model")"
    --device cuda:0 --split photo_test --purpose frozen_eval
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
echo "E2 complete."
