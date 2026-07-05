#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/.resonance-image-pids.json"

if [[ ! -f "$PID_FILE" ]]; then
  echo "No Resonance Image PID file found."
  exit 0
fi

PID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("app",""))' "$PID_FILE")"
if [[ -n "$PID" ]]; then
  echo "Stopping Resonance Image process tree $PID..."
  pkill -TERM -P "$PID" 2>/dev/null || true
  kill "$PID" 2>/dev/null || true
fi
rm -f "$PID_FILE"
echo "Resonance Image stopped."
