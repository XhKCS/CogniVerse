#!/usr/bin/env bash
# Unified evaluation of the teammate-delivered E4-25 LoRA adapters
# (epoch1/epoch2/epoch3) on val884, E1 test2014/2016/2019, E2 and E2-B.
#
# Gated by CONFIRM=E4.  Default authorization is GPU 0, and it must be idle by
# the same guardrails used by E2-B (free >= 24000 MiB and util <= 20%).
# On 2026-12-17 the user explicitly authorized temporarily sharing GPU 1 while
# another user's vLLM was running; ALLOW_SHARED_GPU=1 with GPU_ID=1 relaxes the
# utilization check only, still requires >= 24000 MiB free and never touches
# other processes.  Runs are serial and existing scored runs are skipped.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "${CONFIRM:-}" != "E4" ]; then
  cat >&2 <<'MSG'
E4-25 unified evaluation is NOT started.
After delivery integration checks pass:
  CONFIRM=E4 scripts/run_phase5_e4.sh
MSG
  exit 2
fi

GPU_ID="${GPU_ID:-0}"
EPOCHS="${EPOCHS:-1 2 3}"
DATASETS="${DATASETS:-val test2014 test2016 test2019 photo_test photo_test_210}"
CONFIG="configs/vlm_lora_e4_25.yaml"
ARTIFACT="$ROOT/.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17"
E2B_DATA_ROOT="$ROOT/data/photo_test/testonly_210/data_root"
PY="$ROOT/envs/cv-vlm/.venv/bin/python"
SCORE_PY="$ROOT/envs/cv-eval/.venv/bin/python"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"
LOG_DIR="$ROOT/reports/phase5"
mkdir -p "$LOG_DIR"

if [ "$GPU_ID" != "0" ]; then
  if [ "$GPU_ID" != "1" ] || [ "${ALLOW_SHARED_GPU:-0}" != "1" ]; then
    echo "Only GPU 0 is authorized by default; GPU 1 requires ALLOW_SHARED_GPU=1 (explicit user authorization)." >&2
    exit 2
  fi
fi
if [ ! -f "$ARTIFACT/config.json" ]; then
  echo "Pinned base snapshot missing: $ARTIFACT" >&2
  exit 2
fi
if [ ! -s "$E2B_DATA_ROOT/manifests/photo_test.jsonl" ]; then
  echo "E2-B isolated manifest missing: $E2B_DATA_ROOT" >&2
  exit 2
fi

verify_delivery() {
  "$PY" -I scripts/verify_e4_delivery.py \
    --output reports/e4/E4_25_delivery/integration_checks.json \
    > reports/e4/E4_25_delivery/integration_checks.log 2>&1 || {
      echo "E4 delivery verification failed; see reports/e4/E4_25_delivery/integration_checks.log" >&2
      exit 1
    }
}

require_gpu() {
  local free_mib util_pct
  free_mib=$(nvidia-smi -i "$GPU_ID" --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
  util_pct=$(nvidia-smi -i "$GPU_ID" --query-gpu=utilization.gpu --format=csv,noheader,nounits | tr -d ' ')
  if [ "${free_mib:-0}" -lt "${MIN_FREE_MIB:-24000}" ]; then
    echo "GPU ${GPU_ID} has insufficient free memory: ${free_mib} MiB free (need >=${MIN_FREE_MIB:-24000} MiB)" >&2
    exit 3
  fi
  if [ "${ALLOW_SHARED_GPU:-0}" != "1" ] && [ "${util_pct:-100}" -gt "${MAX_UTIL:-20}" ]; then
    echo "GPU ${GPU_ID} is busy: ${free_mib} MiB free, ${util_pct}% util (need <=${MAX_UTIL:-20}% util; set ALLOW_SHARED_GPU=1 only with explicit user authorization)" >&2
    exit 3
  fi
}

run_id_for() {
  local epoch="$1" dataset="$2"
  case "$dataset" in
    val) echo "phase5-e4-25-epoch${epoch}-val" ;;
    test2014|test2016|test2019) echo "phase5-e4-25-epoch${epoch}-${dataset}" ;;
    photo_test) echo "phase5-e4-25-epoch${epoch}-photo_test" ;;
    photo_test_210) echo "phase5-e4-25-epoch${epoch}-photo_test_210" ;;
    *) echo "unknown dataset $dataset" >&2; exit 2 ;;
  esac
}

split_for() {
  case "$1" in
    photo_test|photo_test_210) echo "photo_test" ;;
    *) echo "$1" ;;
  esac
}

data_root_for() {
  case "$1" in
    photo_test_210) echo "$E2B_DATA_ROOT" ;;
    *) echo "$ROOT/data" ;;
  esac
}

verify_delivery

for epoch in $EPOCHS; do
  adapter="$ROOT/checkpoints/qwen3vl_lora/e4-25/epoch${epoch}"
  if [ ! -f "$adapter/adapter_model.safetensors" ] || [ ! -f "$adapter/adapter_config.json" ]; then
    echo "Missing E4 epoch${epoch} adapter: $adapter" >&2
    exit 2
  fi
  for dataset in $DATASETS; do
    run_id="$(run_id_for "$epoch" "$dataset")"
    run_dir="$ROOT/results/runs/$run_id"
    log="$LOG_DIR/${run_id}.log"
    if [ -f "$run_dir/scored/metrics.json" ]; then
      echo "[skip] $run_id already scored"
      continue
    fi
    require_gpu
    split="$(split_for "$dataset")"
    data_root="$(data_root_for "$dataset")"
    cmd=("$PY" -m cogniverse.evaluation.runner run
      --model qwen3vl_lora --config "$CONFIG" --artifact "$ARTIFACT"
      --adapter "$adapter" --device cuda:0 --split "$split"
      --purpose frozen_eval --data-root "$data_root"
      --output "$run_dir" --warmup 1 --timeout 180)
    if [ -s "$run_dir/predictions.jsonl" ]; then
      echo "[resume] $run_id from existing predictions"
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
      "$SCORE_PY" -m cogniverse.evaluation.runner score \
      --run "$run_dir" --output "$run_dir/scored" --node "$CV_NODE" >>"$log" 2>&1 || {
        echo "[error] score failed: $run_id (see $log)" >&2
        exit 1
      }
    echo "[done] $run_id"
  done
done
echo "E4-25 unified evaluation complete. See $LOG_DIR and $ROOT/results/runs."
