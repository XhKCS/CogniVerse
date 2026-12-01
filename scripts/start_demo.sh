#!/usr/bin/env bash
# Start the local CogniVerse demo: BTTR worker, Qwen worker, FastAPI, built UI.
# Only 127.0.0.1 is bound. Use SSH port forwarding; do not expose the port.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

GPU_ID="${GPU_ID:-0}"
APP_PORT="${APP_PORT:-8100}"
BTTR_WORKER_PORT="${BTTR_WORKER_PORT:-8011}"
VLM_WORKER_PORT="${VLM_WORKER_PORT:-8012}"
LOG_DIR="${LOG_DIR:-$ROOT/reports/phase6}"
PID_DIR="${PID_DIR:-$ROOT/.cache/phase6/pids}"
BTTR_CKPT="${BTTR_CKPT:-$ROOT/checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt}"
QWEN_SNAPSHOT="${QWEN_SNAPSHOT:-$ROOT/.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17}"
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

for port in "$APP_PORT" "$BTTR_WORKER_PORT" "$VLM_WORKER_PORT"; do
  port_busy "$port" && fail "port $port is already in use; stop the old demo or choose another port"
done
for name in api bttr-worker vlm-worker; do
  if [ -f "$PID_DIR/$name.pid" ] && alive "$(cat "$PID_DIR/$name.pid")"; then
    fail "$name is already running (PID $(cat "$PID_DIR/$name.pid")); run scripts/stop_demo.sh first"
  fi
done
[ -f "$BTTR_CKPT" ] || fail "BTTR checkpoint not found: $BTTR_CKPT"
[ -d "$QWEN_SNAPSHOT" ] || fail "Qwen snapshot not found: $QWEN_SNAPSHOT"
[ -f "$ROOT/app/frontend/dist/index.html" ] || fail "frontend not built; run scripts/build_web.sh"
[ -x "$CV_NODE" ] || fail "project Node not found: $CV_NODE"

if command -v nvidia-smi >/dev/null 2>&1; then
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU_ID" 2>/dev/null || echo 0)
  echo "GPU $GPU_ID memory used before start: ${used} MiB"
fi

started=()
cleanup_on_error() {
  for pid in "${started[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
  rm -f "$PID_DIR"/api.pid "$PID_DIR"/bttr-worker.pid "$PID_DIR"/vlm-worker.pid
}
trap cleanup_on_error ERR

echo "starting BTTR worker on 127.0.0.1:$BTTR_WORKER_PORT"
nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src:$ROOT/third_party/BTTR" \
  "$ROOT/envs/cv-bttr/.venv/bin/python" -m cogniverse.workers.model_worker \
  --model bttr --config "$ROOT/configs/bttr.yaml" --artifact "$BTTR_CKPT" \
  --device cuda:0 --host 127.0.0.1 --port "$BTTR_WORKER_PORT" \
  >>"$LOG_DIR/bttr-worker.log" 2>&1 &
BTTR_PID=$!
started+=("$BTTR_PID")
echo "$BTTR_PID" >"$PID_DIR/bttr-worker.pid"
sleep 1
alive "$BTTR_PID" || { tail -40 "$LOG_DIR/bttr-worker.log" >&2; fail "BTTR worker exited"; }

echo "starting Qwen3-VL zero-shot worker on 127.0.0.1:$VLM_WORKER_PORT (loads ~8.5 GiB)"
nohup env CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH="$ROOT/src" \
  "$ROOT/envs/cv-vlm/.venv/bin/python" -m cogniverse.workers.model_worker \
  --model qwen3vl_zero --config "$ROOT/configs/vlm_zero.yaml" --artifact "$QWEN_SNAPSHOT" \
  --device cuda:0 --host 127.0.0.1 --port "$VLM_WORKER_PORT" \
  >>"$LOG_DIR/vlm-worker.log" 2>&1 &
VLM_PID=$!
started+=("$VLM_PID")
echo "$VLM_PID" >"$PID_DIR/vlm-worker.pid"

echo "waiting for both workers (VLM load can take ~30-60 s)..."
for spec in "$BTTR_PID bttr 120" "$VLM_PID qwen3vl_zero 240"; do
  set -- $spec
  pid=$1; name=$2; limit=$3
  start=$(date +%s)
  while true; do
    if ! alive "$pid"; then
      tail -60 "$LOG_DIR"/*-worker.log >&2 || true
      fail "$name worker exited during load"
    fi
    status=$(curl -fsS "http://127.0.0.1:$([ "$name" = bttr ] && echo "$BTTR_WORKER_PORT" || echo "$VLM_WORKER_PORT")/health" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status",""))' 2>/dev/null || true)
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
  VLM_WORKER_URL="http://127.0.0.1:$VLM_WORKER_PORT" \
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
