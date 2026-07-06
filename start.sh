#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_PORT="${PRISM_APP_PORT:-7860}"
COMFY_PORT="${PRISM_COMFY_PORT:-8188}"
DEVICE="${PRISM_DEVICE:-auto}"
COMFY_PATH="${PRISM_COMFYUI_PATH:-${COMFYUI_PATH:-}}"
LISTEN="127.0.0.1"
OPEN_BROWSER="1"
START_COMFY="1"
SERVER_MODE="0"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --server) LISTEN="0.0.0.0"; SERVER_MODE="1"; shift ;;
    --no-browser) OPEN_BROWSER="0"; shift ;;
    --no-comfy) START_COMFY="0"; shift ;;
    --device) DEVICE="$2"; shift 2 ;;
    --comfy-path) COMFY_PATH="$2"; shift 2 ;;
    --app-port) APP_PORT="$2"; shift 2 ;;
    --comfy-port) COMFY_PORT="$2"; shift 2 ;;
    *) echo "Unknown option: $1"; exit 2 ;;
  esac
done

if [[ "$DEVICE" == "auto" ]]; then
  if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
    DEVICE="cuda"
  else
    DEVICE="cpu"
  fi
fi

if [[ -z "$COMFY_PATH" ]]; then
  for candidate in "$ROOT/ComfyUI" "$ROOT/../ComfyUI" "$HOME/ComfyUI" "$HOME/ComfyUI_windows_portable"; do
    if [[ -f "$candidate/main.py" || -f "$candidate/ComfyUI/main.py" ]]; then
      COMFY_PATH="$candidate"
      break
    fi
  done
fi

PYTHON_BIN="${PYTHON:-python3}"
mkdir -p "$ROOT/logs"

ARGS=(
  "$ROOT/prism/server.py"
  --app-host "$LISTEN"
  --app-port "$APP_PORT"
  --comfy-host "127.0.0.1"
  --comfy-port "$COMFY_PORT"
  --device "$DEVICE"
)

if [[ -n "$COMFY_PATH" ]]; then
  ARGS+=(--comfy-path "$COMFY_PATH")
fi
if [[ "$START_COMFY" == "1" ]]; then
  ARGS+=(--start-comfy)
fi
if [[ "$OPEN_BROWSER" == "1" ]]; then
  ARGS+=(--open)
fi
if [[ "$SERVER_MODE" == "1" ]]; then
  ARGS+=(--server)
fi

echo "Prism launcher"
echo "  app:   http://$LISTEN:$APP_PORT"
echo "  comfy: http://127.0.0.1:$COMFY_PORT"
echo "  path:  ${COMFY_PATH:-not found}"
echo "  logs:  $ROOT/logs"
echo ""

DOCTOR_ARGS=("$ROOT/scripts/doctor.py" --no-api)
if [[ -n "$COMFY_PATH" ]]; then
  DOCTOR_ARGS+=(--comfy-path "$COMFY_PATH")
fi
"$PYTHON_BIN" "${DOCTOR_ARGS[@]}" || echo "Preflight found missing pieces (see above). Starting anyway."
echo ""

"$PYTHON_BIN" "${ARGS[@]}" >"$ROOT/logs/app.out.log" 2>"$ROOT/logs/app.err.log" &
APP_PID="$!"
cat > "$ROOT/.prism-pids.json" <<JSON
{"app": $APP_PID, "url": "http://127.0.0.1:$APP_PORT", "comfy": "http://127.0.0.1:$COMFY_PORT"}
JSON

echo "Started PID $APP_PID. Stop with: ./stop.sh"
