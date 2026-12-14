#!/usr/bin/env bash
# Wait for an idle GPU 0 window, then run E2-B.  Never kills other processes.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports/phase5

MAX_WAIT_MIN="${MAX_WAIT_MIN:-720}"
LOG="${LOG:-reports/phase5/e2b_wait.log}"
: > "$LOG"

for ((minute = 0; minute < MAX_WAIT_MIN; minute++)); do
  free_mib=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d ' ')
  util_pct=$(nvidia-smi -i 0 --query-gpu=utilization.gpu --format=csv,noheader,nounits | tr -d ' ')
  printf '%s GPU0 free=%s MiB util=%s%% (minute %d/%d)\n' \
    "$(date -Is)" "${free_mib:-?}" "${util_pct:-?}" "$minute" "$MAX_WAIT_MIN" >> "$LOG"
  if [ "${free_mib:-0}" -ge "${MIN_FREE_MIB:-24000}" ] \
     && [ "${util_pct:-100}" -le "${MAX_UTIL:-20}" ]; then
    echo "$(date -Is) GPU 0 idle; starting E2-B" >> "$LOG"
    set +e
    CONFIRM=E2B scripts/run_phase5_e2b.sh >> "$LOG" 2>&1
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
      echo "$(date -Is) E2-B complete" >> "$LOG"
      exit 0
    fi
    if [ "$rc" -eq 3 ]; then
      echo "$(date -Is) GPU became busy; will retry after the next idle window" >> "$LOG"
    else
      echo "$(date -Is) E2-B failed with exit $rc" >> "$LOG"
      exit "$rc"
    fi
  fi
  sleep 60
done

echo "$(date -Is) timed out after ${MAX_WAIT_MIN} minutes; E2-B not started" >> "$LOG"
exit 4
