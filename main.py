#!/usr/bin/env python3
"""Ambient VLM Music — hand / body / face tracking edition."""
import os
import sys

# OpenCV must be imported before PyQt6 creates the window. The pip build of
# opencv-contrib-python (required by MediaPipe) points Qt at its own bundled
# Qt5 plugins when it is imported. PyQt6 uses Qt6 and cannot load those, so it
# would stop with "Could not load the Qt platform plugin". Undo that setting.
import cv2

_CV2_DIR = os.path.dirname(os.path.abspath(cv2.__file__))
for _var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QPA_FONTDIR"):
    if os.environ.get(_var, "").startswith(_CV2_DIR):
        del os.environ[_var]

from PyQt6.QtWidgets import QApplication
from audio import AudioEngine
from camera import CameraThread
from hand_tracker import HandTracker
from pose_tracker import PoseTracker
from face_tracker import FaceTracker
from dashboard import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Ambient VLM Music")

    audio   = AudioEngine()
    camera  = CameraThread(camera_index=0)
    hands   = HandTracker(max_hands=2, detection_conf=0.6, tracking_conf=0.5)
    pose    = PoseTracker(detection_conf=0.5, tracking_conf=0.5)
    face    = FaceTracker(max_faces=1, detection_conf=0.5, tracking_conf=0.5)

    window = MainWindow(audio, camera, hands, pose, face)
    # Qt automatically recomputes the responsive layout on maximization,
    # window resizing and desktop resolution changes. F11 toggles fullscreen.
    window.showMaximized()

    audio.start()
    camera.start()
    hands.start()
    pose.start()
    face.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
