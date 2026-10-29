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
IMPORT_TEST="import numpy, cv2, mediapipe, sounddevice, pedalboard, PIL; import mediapipe as mp; mp.solutions.hands.Hands; mp.solutions.pose.Pose; mp.solutions.face_mesh.FaceMesh; from PyQt6.QtWidgets import QApplication"
REQ_STAMP="$(sha256sum requirements.txt | cut -c1-16)"
# Ready = private environment exists, was built from this exact requirements.txt, and every library loads.
check(){ [[ -x "$VENV/bin/python" && "$(cat "$VENV/.setup-complete" 2>/dev/null)" == "$REQ_STAMP" ]] && "$VENV/bin/python" -c "$IMPORT_TEST" >/dev/null 2>&1; }
# Jetsons often boot with the wrong date. Ubuntu then rejects its update
# servers ("Release file ... is not valid yet"). Fix the clock automatically.
clock_synced(){ [[ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" == "yes" ]]; }
web_time(){ # prints the current UTC time (seconds) from a web server's Date header
 python3 - <<'PY' 2>/dev/null
import urllib.request, email.utils
for url in ("http://ports.ubuntu.com/", "http://archive.ubuntu.com/", "http://www.google.com/"):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=10)
        d = r.headers.get("Date")
    except Exception as e:
        d = getattr(e, "headers", {}).get("Date") if hasattr(e, "headers") else None
    if d:
        print(int(email.utils.parsedate_to_datetime(d).timestamp())); break
PY
}
fix_clock(){
 echo "Checking the system clock..."
 sudo timedatectl set-ntp true 2>/dev/null || true
 for _ in $(seq 1 15); do clock_synced && break; sleep 2; done
 now_web="$(web_time || true)"
 if [[ -n "$now_web" ]]; then
  drift=$(( now_web - $(date +%s) )); drift=${drift#-}
  if (( drift > 120 )); then
   echo "Clock was off by about $((drift / 60)) minutes. Correcting it."
   sudo date -u -s "@$now_web" >/dev/null
   sudo hwclock -w 2>/dev/null || true
  fi
 elif ! clock_synced; then
  echo "Could not check the time online. If setup fails, set the date and time in Settings > System > Date & Time."
 fi
 echo "Clock: $(date)"
}
apt_update(){
 out="$(sudo apt-get update 2>&1)" && { echo "$out"; return 0; }
 echo "$out"
 if grep -q "not valid yet" <<<"$out"; then
  echo "Clock still disagrees with Ubuntu's servers; retrying without the date check."
  sudo apt-get -o Acquire::Check-Date=false update
 else
  return 1
 fi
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
 fix_clock
 apt_update
 sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv python3-pip python3-dev build-essential portaudio19-dev libportaudio2 libasound2-dev libgl1 libegl1 libglib2.0-0 libxkbcommon-x11-0 libxcb-cursor0 v4l-utils zenity
 # The environment must be isolated from Ubuntu's own Python libraries: Ubuntu's
 # matplotlib/scipy are built for a different NumPy and crash MediaPipe on import.
 if [[ -d "$VENV" ]] && { ! grep -qi "include-system-site-packages *= *false" "$VENV/pyvenv.cfg" 2>/dev/null || [[ ! -x "$VENV/bin/python" ]]; }; then
  echo "Removing the old private Python environment and rebuilding it..."
  rm -rf "$VENV"
 fi
 [[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
 "$VENV/bin/python" -m pip install --upgrade pip setuptools wheel
 "$VENV/bin/python" -m pip install --prefer-binary -r requirements.txt || { echo "Library download failed. Check the internet connection and run setup again. If it fails the same way, send $LOG to the maintainer."; exit 1; }
 echo "Checking that the Python libraries load..."
 # Run the same import test without hiding output, so the log shows which library failed.
 "$VENV/bin/python" -c "$IMPORT_TEST; print('All libraries loaded.')"
 echo "$REQ_STAMP" > "$VENV/.setup-complete"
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
