#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$APP_DIR/.venv"
STATE="$HOME/.local/state/ambient-vlm-music"
LOG="$STATE/setup.log"
mkdir -p "$STATE"
exec > >(tee -a "$LOG") 2>&1
fail(){ code=$?; echo; echo "Setup stopped. Log: $LOG"; command -v zenity >/dev/null && zenity --error --title="Ambient VLM Music" --text="Setup stopped.\n\nLog: $LOG" 2>/dev/null || true; read -r -p "Press Enter to close..." _ || true; exit $code; }
trap fail ERR
cd "$APP_DIR"
[[ -f main.py && -f requirements.txt ]] || { echo "Project files are missing from $APP_DIR."; read -r -p "Press Enter to close..." _ || true; exit 1; }
check(){ [[ -x "$VENV/bin/python" ]] && "$VENV/bin/python" - <<'PY' >/dev/null 2>&1
import numpy, cv2, mediapipe, sounddevice, pedalboard, PIL
from PyQt6.QtWidgets import QApplication
PY
}
make_icon(){
 mkdir -p "$HOME/.local/share/applications"
 cat > "$HOME/.local/share/applications/ambient-vlm-music.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Ambient VLM Music
Comment=Play ambient music with movement
Exec=/usr/bin/env bash "$APP_DIR/launch.sh"
Icon=$APP_DIR/ambient_vlm_music.png
Terminal=false
Categories=AudioVideo;Audio;Music;
StartupNotify=true
EOF
 chmod +x "$HOME/.local/share/applications/ambient-vlm-music.desktop"
 if [[ -d "$HOME/Desktop" ]]; then cp "$HOME/.local/share/applications/ambient-vlm-music.desktop" "$HOME/Desktop/Ambient VLM Music.desktop"; chmod +x "$HOME/Desktop/Ambient VLM Music.desktop"; gio set "$HOME/Desktop/Ambient VLM Music.desktop" metadata::trusted true 2>/dev/null || true; fi
}
if ! check; then
 echo "Internet and the Ubuntu administrator password are required for first-time setup."
 echo "The password will not appear while typed; this is normal."
 sudo -v
 sudo apt-get update
 sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv python3-pip python3-dev build-essential portaudio19-dev libportaudio2 libasound2-dev libgl1 libegl1 libglib2.0-0 libxkbcommon-x11-0 libxcb-cursor0 v4l-utils zenity
 [[ -x "$VENV/bin/python" ]] || python3 -m venv --system-site-packages "$VENV"
 "$VENV/bin/python" -m pip install --upgrade pip setuptools wheel
 "$VENV/bin/python" -m pip install -r requirements.txt || { echo "Library download failed. If the error names MediaPipe or says 'no matching distribution,' this JetPack/Python version needs a compatible ARM64 MediaPipe build."; exit 1; }
 echo "Checking that the Python libraries load..."
 # Run the same import test without hiding output, so the log shows which library failed.
 "$VENV/bin/python" -c "import numpy, cv2, mediapipe, sounddevice, pedalboard, PIL; from PyQt6.QtWidgets import QApplication; print('All libraries loaded.')"
 date -Iseconds > "$VENV/.setup-complete"
fi
chmod +x setup-and-launch.sh launch.sh "Install Ambient VLM Music.desktop" 2>/dev/null || true
make_icon
echo "Setup complete. Starting Ambient VLM Music..."
# Keep the terminal open if the demo crashes, so the error can be read.
trap - ERR
set +e
"$VENV/bin/python" main.py
status=$?
if [[ $status -ne 0 ]]; then
 echo
 echo "The demo stopped with an error (code $status). Log: $LOG"
 read -r -p "Press Enter to close..." _ || true
fi
exit $status
