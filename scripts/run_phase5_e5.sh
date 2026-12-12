#!/usr/bin/env bash
# Run the frozen E5 degradation matrix (3 models x clean + 6 conditions).
# Gated by CONFIRM=E5; only GPU 0 is authorized. Existing scored runs are kept.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "${CONFIRM:-}" != "E5" ]; then
  cat >&2 <<'MSG'
E5 is NOT started.
To launch after confirming the frozen transforms:
  CONFIRM=E5 scripts/run_phase5_e5.sh
MSG
  exit 2
fi

GPU_ID="${GPU_ID:-0}"
MODELS="${MODELS:-bttr qwen3vl_zero qwen3vl_lora}"
CONDITIONS="${CONDITIONS:-clean blur_light blur_heavy rotate_light rotate_heavy illumination_light illumination_heavy}"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
LOG_DIR="$ROOT/reports/phase5"
mkdir -p "$LOG_DIR"

if [ "$GPU_ID" != "0" ]; then
  echo "Only GPU 0 is authorized for this project; got GPU_ID=$GPU_ID" >&2
  exit 2
fi

require_gpu() {
  local free_mib
  free_mib=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
  if [ "${free_mib:-0}" -lt "${MIN_FREE_MIB:-15000}" ]; then
    echo "GPU 0 has ${free_mib} MiB free (< ${MIN_FREE_MIB:-15000}); aborting E5." >&2
    exit 2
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
    bttr) echo "configs/bttr.yaml" ;;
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
  python="$(model_env "$model")"
  config="$(model_config "$model")"
  artifact="$(model_artifact "$model")"
  adapter="$(model_adapter "$model")"
  for condition in $CONDITIONS; do
    run_id="phase5-e5-${model}-${condition}"
    run_dir="$ROOT/results/runs/$run_id"
    data_root="$ROOT/data/e5/$condition"
    log="$LOG_DIR/${run_id}.log"
    if [ ! -f "$data_root/dataset_fingerprint.json" ]; then
      echo "[error] missing E5 condition data: $data_root" >&2
      exit 2
    fi
    if [ -f "$run_dir/scored/metrics.json" ]; then
      echo "[skip] $run_id already scored"
      continue
    fi
    if [ -d "$run_dir" ] && [ ! -f "$run_dir/predictions.jsonl" ]; then
      echo "[error] $run_id exists without predictions.jsonl" >&2
      exit 2
    fi
    require_gpu
    cmd=("$python" -m cogniverse.evaluation.runner run
      --model "$model" --config "$config" --artifact "$artifact"
      --device cuda:0 --split test2019 --purpose frozen_eval
      --data-root "$data_root" --output "$run_dir" --warmup 1 --timeout 180)
    if [ -n "$adapter" ]; then
      cmd+=(--adapter "$adapter")
    fi
    if [ -f "$run_dir/predictions.jsonl" ]; then
      cmd+=(--resume)
    fi
    echo "[run] $run_id"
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
done
echo "E5 complete. See $LOG_DIR and $ROOT/results/runs."
