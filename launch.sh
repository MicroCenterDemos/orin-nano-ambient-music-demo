#!/usr/bin/env bash
set -u
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$APP_DIR/.venv"
STATE="$HOME/.local/state/ambient-vlm-music"; mkdir -p "$STATE"
REQ_STAMP="$(sha256sum "$APP_DIR/requirements.txt" | cut -c1-16)"
ready(){ [[ -x "$VENV/bin/python" && "$(cat "$VENV/.setup-complete" 2>/dev/null)" == "$REQ_STAMP" ]] && "$VENV/bin/python" -c "import numpy, cv2, mediapipe, sounddevice, pedalboard, PIL; import mediapipe as mp; mp.solutions.hands.Hands; mp.solutions.pose.Pose; mp.solutions.face_mesh.FaceMesh; from PyQt6.QtWidgets import QApplication" >/dev/null 2>&1; }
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
