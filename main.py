#!/usr/bin/env python3
"""Ambient VLM Music — hand / body / face tracking edition."""
import sys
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
    window.show()

    audio.start()
    camera.start()
    hands.start()
    pose.start()
    face.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
