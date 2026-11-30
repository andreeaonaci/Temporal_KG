#!/usr/bin/env bash
# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Control the long scrape + Google-translate rerun on a VM. See docs/VM_RUN.md.
#
#   bash scripts/vm_run.sh test     # 10 articles in the foreground
#   bash scripts/vm_run.sh start    # whole seed in the background, auto-restart
#   bash scripts/vm_run.sh status   # progress
#   bash scripts/vm_run.sh log      # follow the output
#   bash scripts/vm_run.sh stop     # stop (resume later with start)
set -euo pipefail
cd "$(dirname "$0")/.."

PY=.venv/bin/python
[[ -x $PY ]] || { echo "run scripts/vm_setup.sh first"; exit 1; }
mkdir -p logs
PIDFILE=logs/full_rerun.pid
OUT=logs/full_rerun.out

# Run settings (override any of them by exporting before calling this script).
export TEMPORAL_KG_INGESTION_TRANSLATION_BACKEND="${TEMPORAL_KG_INGESTION_TRANSLATION_BACKEND:-local}"
# Languages the local model doesn't cover fail (retried at the end) instead of
# reaching Google, which blocks this machine's IP. Set true if Google works here.
export TEMPORAL_KG_INGESTION_TRANSLATION_GOOGLE_FALLBACK="${TEMPORAL_KG_INGESTION_TRANSLATION_GOOGLE_FALLBACK:-false}"
export TEMPORAL_KG_INGESTION_TRANSLATION_RATE_LIMIT_DELAY="${TEMPORAL_KG_INGESTION_TRANSLATION_RATE_LIMIT_DELAY:-0.3}"
export TEMPORAL_KG_INGESTION_TRANSLATION_MAX_RETRIES="${TEMPORAL_KG_INGESTION_TRANSLATION_MAX_RETRIES:-4}"
export TEMPORAL_KG_INGESTION_SCRAPE_WORKERS="${TEMPORAL_KG_INGESTION_SCRAPE_WORKERS:-8}"
export TEMPORAL_KG_INGESTION_TRANSLATION_BREAKER_PAUSE="${TEMPORAL_KG_INGESTION_TRANSLATION_BREAKER_PAUSE:-600}"

running() { [[ -f $PIDFILE ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; }

case "${1:-status}" in
  test)
    $PY scripts/full_rerun.py --limit "${2:-10}" --batch-size "${2:-10}"
    $PY scripts/full_rerun.py --status
    ;;
  start)
    running && { echo "already running (pid $(cat $PIDFILE))"; exit 0; }
    # Restart after crashes until a run finishes cleanly, then retry the
    # translation failures once.
    setsid bash -c "
      until $PY scripts/full_rerun.py; do echo \"[\$(date -Is)] crashed, restarting in 60s\"; sleep 60; done
      $PY scripts/full_rerun.py --retry-failed
      echo \"[\$(date -Is)] FINISHED\"
    " >> "$OUT" 2>&1 < /dev/null &
    echo $! > "$PIDFILE"
    echo "started (pid $!). Follow with: bash scripts/vm_run.sh log"
    ;;
  stop)
    running || { echo "not running"; exit 0; }
    kill -- -"$(cat $PIDFILE)" 2>/dev/null || kill "$(cat $PIDFILE)"
    rm -f "$PIDFILE"
    echo "stopped; 'start' resumes where it left off"
    ;;
  status)
    running && echo "state            : RUNNING (pid $(cat $PIDFILE))" || echo "state            : not running"
    $PY scripts/full_rerun.py --status
    ;;
  log)
    tail -n 30 -f "$OUT"
    ;;
  *)
    echo "usage: $0 {test [N]|start|stop|status|log}"; exit 1 ;;
esac
