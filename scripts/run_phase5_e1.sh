#!/usr/bin/env bash
# Run the frozen E1 official-test matrix (M1/M2/M3 x test2014/2016/2019).
# This script refuses to start unless CONFIRM=E1, so creating it does not launch
# the official test. Stop scripts/start_demo.sh first; GPU 0 must be free.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "${CONFIRM:-}" != "E1" ]; then
  cat >&2 <<'MSG'
E1 official test is NOT started.
This script is gated by the user's confirmation.
To launch after confirmation:
  scripts/stop_demo.sh
  CONFIRM=E1 scripts/run_phase5_e1.sh
MSG
  exit 2
fi

GPU_ID="${GPU_ID:-0}"
SPLITS="${SPLITS:-test2014 test2016 test2019}"
MODELS="${MODELS:-bttr qwen3vl_zero qwen3vl_lora}"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
LOG_DIR="$ROOT/reports/phase5"
mkdir -p "$LOG_DIR"

if [ "$GPU_ID" != "0" ]; then
  echo "Only GPU 0 is authorized for this project; got GPU_ID=$GPU_ID" >&2
  exit 2
fi
free_mib=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
if [ "${free_mib:-0}" -lt "${MIN_FREE_MIB:-15000}" ]; then
  echo "GPU 0 has ${free_mib} MiB free (< ${MIN_FREE_MIB:-15000}); stop the demo workers first." >&2
  exit 2
fi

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

for split in $SPLITS; do
  for model in $MODELS; do
    run_id="phase5-e1-${model}-${split}"
    run_dir="$ROOT/results/runs/$run_id"
    log="$LOG_DIR/${run_id}.log"
    if [ -f "$run_dir/scored/metrics.json" ]; then
      echo "[skip] $run_id already scored"
      continue
    fi
    if [ -d "$run_dir" ] && [ ! -f "$run_dir/predictions.jsonl" ]; then
      echo "[error] $run_id exists without predictions.jsonl" >&2
      exit 2
    fi
    config="$(model_config "$model")"
    artifact="$(model_artifact "$model")"
    adapter="$(model_adapter "$model")"
    python="$(model_env "$model")"
    cmd=("$python" -m cogniverse.evaluation.runner run
      --model "$model" --config "$config" --artifact "$artifact"
      --device cuda:0 --split "$split" --purpose frozen_eval
      --output "$run_dir" --warmup 1 --timeout 180)
    if [ -n "$adapter" ]; then
      cmd+=(--adapter "$adapter")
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
echo "E1 complete. See $LOG_DIR and $ROOT/results/runs."
