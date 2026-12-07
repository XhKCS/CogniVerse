#!/usr/bin/env bash
# Stop only the processes started by scripts/start_demo.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="${PID_DIR:-$ROOT/.cache/phase6/pids}"

for name in api lora-worker vlm-worker bttr-seed7-worker bttr-worker; do
  pidfile="$PID_DIR/$name.pid"
  if [ ! -f "$pidfile" ]; then
    echo "$name: no PID file"
    continue
  fi
  pid=$(cat "$pidfile")
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid"
    for _ in $(seq 1 20); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.25
    done
    if kill -0 "$pid" 2>/dev/null; then
      echo "$name: PID $pid did not exit; leaving it running (inspect manually)" >&2
      continue
    fi
    echo "$name: stopped PID $pid"
  else
    echo "$name: PID $pid is not running"
  fi
  rm -f "$pidfile"
done
