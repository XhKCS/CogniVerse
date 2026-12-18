#!/usr/bin/env bash
# Start the local CogniVerse demo: BTTR (ours), BTTR seed7, Qwen zero-shot and
# Qwen LoRA workers, FastAPI and the built UI.
# Only 127.0.0.1 is bound. Use SSH port forwarding; do not expose the port.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

GPU_ID="${GPU_ID:-0}"
APP_PORT="${APP_PORT:-8110}"
BTTR_WORKER_PORT="${BTTR_WORKER_PORT:-8011}"
BTTR_SEED7_WORKER_PORT="${BTTR_SEED7_WORKER_PORT:-8014}"
VLM_WORKER_PORT="${VLM_WORKER_PORT:-8012}"
LORA_WORKER_PORT="${LORA_WORKER_PORT:-8013}"
ENABLE_LORA="${ENABLE_LORA:-1}"
LOG_DIR="${LOG_DIR:-$ROOT/reports/phase6}"
PID_DIR="${PID_DIR:-$ROOT/.cache/phase6/pids}"
BTTR_CKPT="${BTTR_CKPT:-$ROOT/checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt}"
BTTR_CONFIG="${BTTR_CONFIG:-$ROOT/configs/bttr_web.yaml}"
BTTR_SEED7_CKPT="${BTTR_SEED7_CKPT:-$ROOT/checkpoints/bttr/official-seed7/best.ckpt}"
QWEN_SNAPSHOT="${QWEN_SNAPSHOT:-$ROOT/.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17}"
LORA_ADAPTER="${LORA_ADAPTER:-$ROOT/checkpoints/qwen3vl_lora/phase4-cv-bundle}"
LORA_CONFIG="${LORA_CONFIG:-$ROOT/configs/vlm_lora.yaml}"
CV_NODE="${CV_NODE:-$ROOT/.cache/nvm/versions/node/v22.22.1/bin/node}"

mkdir -p "$LOG_DIR" "$PID_DIR"
export PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false
export HF_HOME="${HF_HOME:-$ROOT/.cache/huggingface}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

fail() { echo "error: $*" >&2; exit 1; }
port_busy() {
  ss -ltn 2>/dev/null | awk '{print $4}' | grep -Eq "[:.]$1$"
}
alive() { kill -0 "$1" 2>/dev/null; }

ports=("$APP_PORT" "$BTTR_WORKER_PORT" "$BTTR_SEED7_WORKER_PORT" "$VLM_WORKER_PORT")
if [ "$ENABLE_LORA" = "1" ]; then
  ports+=("$LORA_WORKER_PORT")
fi
for port in "${ports[@]}"; do
  if port_busy "$port"; then
    fail "port $port is already in use; stop the old demo or choose another port"
  fi
done
for name in api bttr-worker bttr-seed7-worker vlm-worker lora-worker; do
  if [ -f "$PID_DIR/$name.pid" ] && alive "$(cat "$PID_DIR/$name.pid")"; then
    fail "$name is already running (PID $(cat "$PID_DIR/$name.pid")); run scripts/stop_demo.sh first"
  fi
done
[ -f "$BTTR_CKPT" ] || fail "BTTR checkpoint not found: $BTTR_CKPT"
[ -f "$BTTR_SEED7_CKPT" ] || fail "BTTR seed7 checkpoint not found: $BTTR_SEED7_CKPT"
[ -d "$QWEN_SNAPSHOT" ] || fail "Qwen snapshot not found: $QWEN_SNAPSHOT"
if [ "$ENABLE_LORA" = "1" ]; then
  [ -f "$LORA_ADAPTER/adapter_model.safetensors" ] || fail "LoRA adapter not found: $LORA_ADAPTER"
fi
[ -f "$ROOT/app/frontend/dist/index.html" ] || fail "frontend not built; run scripts/build_web.sh"
[ -x "$CV_NODE" ] || fail "project Node not found: $CV_NODE"

if command -v nvidia-smi >/dev/null 2>&1; then
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU_ID" 2>/dev/null || echo 0)
  echo "GPU $GPU_ID memory used before start: ${used} MiB"
  if [ "$ENABLE_LORA" = "1" ]; then
    free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i "$GPU_ID" 2>/dev/null || echo 0)
    if [ "${free:-0}" -lt "${LORA_MIN_FREE_MIB:-12000}" ]; then
      fail "GPU $GPU_ID has ${free:-0} MiB free; LoRA worker needs about 10-12 GiB. Re-run with ENABLE_LORA=0 to start only BTTR + zero-shot."
    fi
  fi
fi

started=()
cleanup_on_error() {
  for pid in "${started[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
  rm -f "$PID_DIR"/api.pid "$PID_DIR"/bttr-worker.pid "$PID_DIR"/bttr-seed7-worker.pid "$PID_DIR"/vlm-worker.pid "$PID_DIR"/lora-worker.pid
}
trap cleanup_on_error ERR

echo "starting BTTR worker on 127.0.0.1:$BTTR_WORKER_PORT"
nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" \
  "$ROOT/envs/cv-bttr/.venv/bin/python" -m cogniverse.workers.model_worker \
  --model bttr --config "$BTTR_CONFIG" --artifact "$BTTR_CKPT" \
  --device cuda:0 --host 127.0.0.1 --port "$BTTR_WORKER_PORT" \
  >>"$LOG_DIR/bttr-worker.log" 2>&1 &
BTTR_PID=$!
started+=("$BTTR_PID")
echo "$BTTR_PID" >"$PID_DIR/bttr-worker.pid"
sleep 1
alive "$BTTR_PID" || { tail -40 "$LOG_DIR/bttr-worker.log" >&2; fail "BTTR worker exited"; }

echo "starting teammate BTTR seed7 worker on 127.0.0.1:$BTTR_SEED7_WORKER_PORT"
nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" \
  "$ROOT/envs/cv-bttr/.venv/bin/python" -m cogniverse.workers.model_worker \
  --model bttr_seed7 --config "$ROOT/configs/bttr_seed7.yaml" --artifact "$BTTR_SEED7_CKPT" \
  --device cuda:0 --host 127.0.0.1 --port "$BTTR_SEED7_WORKER_PORT" \
  >>"$LOG_DIR/bttr-seed7-worker.log" 2>&1 &
BTTR_SEED7_PID=$!
started+=("$BTTR_SEED7_PID")
echo "$BTTR_SEED7_PID" >"$PID_DIR/bttr-seed7-worker.pid"

echo "starting Qwen3-VL zero-shot worker on 127.0.0.1:$VLM_WORKER_PORT (loads ~8.5 GiB)"
nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src" \
  "$ROOT/envs/cv-vlm/.venv/bin/python" -m cogniverse.workers.model_worker \
  --model qwen3vl_zero --config "$ROOT/configs/vlm_zero.yaml" --artifact "$QWEN_SNAPSHOT" \
  --device cuda:0 --host 127.0.0.1 --port "$VLM_WORKER_PORT" \
  >>"$LOG_DIR/vlm-worker.log" 2>&1 &
VLM_PID=$!
started+=("$VLM_PID")
echo "$VLM_PID" >"$PID_DIR/vlm-worker.pid"

if [ "$ENABLE_LORA" = "1" ]; then
  echo "starting Qwen3-VL LoRA worker on 127.0.0.1:$LORA_WORKER_PORT (base + adapter, ~8.6 GiB)"
  nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src" \
    "$ROOT/envs/cv-vlm/.venv/bin/python" -m cogniverse.workers.model_worker \
    --model qwen3vl_lora --config "$LORA_CONFIG" --artifact "$QWEN_SNAPSHOT" \
    --adapter "$LORA_ADAPTER" \
    --device cuda:0 --host 127.0.0.1 --port "$LORA_WORKER_PORT" \
    >>"$LOG_DIR/lora-worker.log" 2>&1 &
  LORA_PID=$!
  started+=("$LORA_PID")
  echo "$LORA_PID" >"$PID_DIR/lora-worker.pid"
else
  echo "LoRA worker disabled (ENABLE_LORA=0); Web will show it unavailable"
fi

echo "waiting for workers (VLM/LoRA load can take ~30-90 s)..."
wait_specs=("$BTTR_PID bttr $BTTR_WORKER_PORT 120" "$BTTR_SEED7_PID bttr_seed7 $BTTR_SEED7_WORKER_PORT 120" "$VLM_PID qwen3vl_zero $VLM_WORKER_PORT 300")
if [ "$ENABLE_LORA" = "1" ]; then
  wait_specs+=("$LORA_PID qwen3vl_lora $LORA_WORKER_PORT 300")
fi
for spec in "${wait_specs[@]}"; do
  set -- $spec
  pid=$1; name=$2; port=$3; limit=$4
  start=$(date +%s)
  while true; do
    if ! alive "$pid"; then
      tail -60 "$LOG_DIR"/*-worker.log >&2 || true
      fail "$name worker exited during load"
    fi
    status=$(curl -fsS "http://127.0.0.1:$port/health" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status",""))' 2>/dev/null || true)
    if [ "$status" = "ready" ]; then
      echo "  $name ready"
      break
    fi
    if [ $(( $(date +%s) - start )) -ge "$limit" ]; then
      tail -60 "$LOG_DIR"/*-worker.log >&2 || true
      fail "$name did not become ready in ${limit}s"
    fi
    sleep 2
  done
done

echo "starting FastAPI on 127.0.0.1:$APP_PORT"
nohup env APP_CONFIG="$ROOT/configs/app.yaml" APP_PORT="$APP_PORT" APP_HOST=127.0.0.1 \
  BTTR_WORKER_URL="http://127.0.0.1:$BTTR_WORKER_PORT" \
  BTTR_SEED7_WORKER_URL="http://127.0.0.1:$BTTR_SEED7_WORKER_PORT" \
  VLM_WORKER_URL="http://127.0.0.1:$VLM_WORKER_PORT" \
  VLM_LORA_WORKER_URL="http://127.0.0.1:$LORA_WORKER_PORT" \
  CV_NODE="$CV_NODE" PYTHONPATH="$ROOT/src:$ROOT/app/backend" \
  "$ROOT/envs/cv-web/.venv/bin/python" -m cogniverse_app \
  >>"$LOG_DIR/api.log" 2>&1 &
API_PID=$!
started+=("$API_PID")
echo "$API_PID" >"$PID_DIR/api.pid"
sleep 1
alive "$API_PID" || { tail -60 "$LOG_DIR/api.log" >&2; fail "API exited"; }

for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$APP_PORT/api/v1/health" >/dev/null 2>&1; then
    trap - ERR
    echo
    echo "CogniVerse demo is running:"
    echo "  UI/API : http://127.0.0.1:$APP_PORT"
    echo "  logs   : $LOG_DIR"
    echo "  stop   : scripts/stop_demo.sh"
    echo "  forward: on your Windows machine run"
    echo "           ssh -N -L $APP_PORT:127.0.0.1:$APP_PORT <user>@<server>"
    exit 0
  fi
  alive "$API_PID" || { tail -60 "$LOG_DIR/api.log" >&2; fail "API exited during startup"; }
  sleep 1
done
tail -60 "$LOG_DIR/api.log" >&2
fail "API did not answer /api/v1/health"
