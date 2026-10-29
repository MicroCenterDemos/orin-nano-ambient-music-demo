"""USB webcam capture thread."""
import numpy as np
import cv2
from PyQt6.QtCore import QThread, pyqtSignal


class CameraThread(QThread):
    frame_ready = pyqtSignal(np.ndarray)
    frame_for_tracking = pyqtSignal(np.ndarray)

    def __init__(self, camera_index: int = 0, mirror: bool = True):
        super().__init__()
        self.camera_index = camera_index
        self.mirror = mirror
        self._running = False

    def run(self):
        cap = cv2.VideoCapture(self.camera_index)
        # Ask for MJPEG: most USB webcams only reach 30 fps at 1280x720 in this
        # format (the default YUYV format is often limited to 5-10 fps). Ignored if unsupported.
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)

        self._running = True
        while self._running:
            ret, frame = cap.read()
            if not ret:
                self.msleep(50)
                continue
            f = cv2.flip(frame, 1) if self.mirror else frame.copy()
            self.frame_ready.emit(f)
            self.frame_for_tracking.emit(f)
            self.msleep(33)

        cap.release()

    def stop(self):
        self._running = False
        self.wait()
