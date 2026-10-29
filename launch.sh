#!/usr/bin/env bash
set -u
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$APP_DIR/.venv"
STATE="$HOME/.local/state/ambient-vlm-music"; mkdir -p "$STATE"
ready(){ [[ -f "$VENV/.setup-complete" && -x "$VENV/bin/python" ]] && "$VENV/bin/python" - <<'PY' >/dev/null 2>&1
import numpy, cv2, mediapipe, sounddevice, pedalboard, PIL
from PyQt6.QtWidgets import QApplication
PY
}
if ! ready; then
 command -v gnome-terminal >/dev/null && exec gnome-terminal -- bash "$APP_DIR/setup-and-launch.sh"
 command -v x-terminal-emulator >/dev/null && exec x-terminal-emulator -e bash "$APP_DIR/setup-and-launch.sh"
 exec bash "$APP_DIR/setup-and-launch.sh"
fi
cd "$APP_DIR"
"$VENV/bin/python" main.py >>"$STATE/run.log" 2>&1
status=$?
[[ $status -eq 0 ]] || { command -v zenity >/dev/null && zenity --error --title="Ambient VLM Music" --text="The demo stopped.\n\nLog: $STATE/run.log" 2>/dev/null || true; }
exit $status
