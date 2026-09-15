"""MediaPipe Pose tracker — extracts wrist positions for arm-based music control."""
import queue
import math
from dataclasses import dataclass
import cv2
import numpy as np
import mediapipe as mp
from PyQt6.QtCore import QThread, pyqtSignal

# Upper-body landmark indices
_L_SHOULDER, _R_SHOULDER = 11, 12
_L_ELBOW,    _R_ELBOW    = 13, 14
_L_WRIST,    _R_WRIST    = 15, 16
_L_HIP,      _R_HIP      = 23, 24
_NOSE                     = 0

BODY_CONNECTIONS = [
    (_L_SHOULDER, _R_SHOULDER),
    (_L_SHOULDER, _L_HIP), (_R_SHOULDER, _R_HIP), (_L_HIP, _R_HIP),
    (_NOSE, _L_SHOULDER),  (_NOSE, _R_SHOULDER),
]
LEFT_ARM_CONNECTIONS  = [(_L_SHOULDER, _L_ELBOW), (_L_ELBOW, _L_WRIST)]
RIGHT_ARM_CONNECTIONS = [(_R_SHOULDER, _R_ELBOW), (_R_ELBOW, _R_WRIST)]

LEFT_COLOR  = (60,  170, 255)   # BGR orange-ish
RIGHT_COLOR = (255, 160,  50)   # BGR cyan-ish
BODY_COLOR  = (90,  90,  130)   # BGR neutral


@dataclass
class PoseData:
    left_wrist:   tuple | None   # (x, y) normalised, or None if invisible
    right_wrist:  tuple | None
    left_velocity:  float
    right_velocity: float


class PoseTracker(QThread):
    pose_detected    = pyqtSignal(object)       # PoseData
    annotated_frame  = pyqtSignal(np.ndarray)   # BGR with skeleton

    def __init__(self, detection_conf: float = 0.5, tracking_conf: float = 0.5):
        super().__init__()
        self.detection_conf = detection_conf
        self.tracking_conf  = tracking_conf
        self._queue: queue.Queue = queue.Queue(maxsize=2)
        self._running = False
        self._prev_left:  tuple | None = None
        self._prev_right: tuple | None = None

    def submit_frame(self, frame: np.ndarray):
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(frame)
            except queue.Full:
                pass

    def run(self):
        pose_model = mp.solutions.pose.Pose(
            min_detection_confidence=self.detection_conf,
            min_tracking_confidence=self.tracking_conf,
        )
        self._running = True

        while self._running:
            try:
                frame = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue

            rgb    = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose_model.process(rgb)
            ann    = frame.copy()

            left_wrist  = None
            right_wrist = None
            left_vel    = 0.0
            right_vel   = 0.0

            if result.pose_landmarks:
                lms = result.pose_landmarks.landmark
                ann = self._draw_skeleton(ann, lms)

                def _get(idx):
                    lm = lms[idx]
                    return (lm.x, lm.y) if lm.visibility > 0.4 else None

                left_wrist  = _get(_L_WRIST)
                right_wrist = _get(_R_WRIST)

                if left_wrist and self._prev_left:
                    left_vel = math.hypot(left_wrist[0]  - self._prev_left[0],
                                          left_wrist[1]  - self._prev_left[1])
                if right_wrist and self._prev_right:
                    right_vel = math.hypot(right_wrist[0] - self._prev_right[0],
                                           right_wrist[1] - self._prev_right[1])

                self._prev_left  = left_wrist
                self._prev_right = right_wrist

                # Pitch bars at top
                for wrist, color in [(left_wrist, LEFT_COLOR), (right_wrist, RIGHT_COLOR)]:
                    if wrist:
                        bx = int(wrist[0] * ann.shape[1])
                        cv2.rectangle(ann, (bx - 3, 0), (bx + 3, 8), color, -1)

            self.pose_detected.emit(PoseData(left_wrist, right_wrist, left_vel, right_vel))
            self.annotated_frame.emit(ann)

        pose_model.close()

    def _draw_skeleton(self, frame: np.ndarray, lms) -> np.ndarray:
        h, w = frame.shape[:2]

        def pt(idx):
            return int(lms[idx].x * w), int(lms[idx].y * h)

        def vis(idx):
            return lms[idx].visibility > 0.4

        # Torso / body
        for s, e in BODY_CONNECTIONS:
            if vis(s) and vis(e):
                cv2.line(frame, pt(s), pt(e), BODY_COLOR, 3, cv2.LINE_AA)

        # Left arm (orange)
        for s, e in LEFT_ARM_CONNECTIONS:
            if vis(s) and vis(e):
                cv2.line(frame, pt(s), pt(e), LEFT_COLOR, 5, cv2.LINE_AA)
        if vis(_L_WRIST):
            cv2.circle(frame, pt(_L_WRIST), 10, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, pt(_L_WRIST), 10, LEFT_COLOR, 3, cv2.LINE_AA)
            cv2.putText(frame, "L", (pt(_L_WRIST)[0] - 5, pt(_L_WRIST)[1] - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, LEFT_COLOR, 2, cv2.LINE_AA)

        # Right arm (blue)
        for s, e in RIGHT_ARM_CONNECTIONS:
            if vis(s) and vis(e):
                cv2.line(frame, pt(s), pt(e), RIGHT_COLOR, 5, cv2.LINE_AA)
        if vis(_R_WRIST):
            cv2.circle(frame, pt(_R_WRIST), 10, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, pt(_R_WRIST), 10, RIGHT_COLOR, 3, cv2.LINE_AA)
            cv2.putText(frame, "R", (pt(_R_WRIST)[0] - 5, pt(_R_WRIST)[1] - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, RIGHT_COLOR, 2, cv2.LINE_AA)

        # Body joint dots
        for idx in (_L_SHOULDER, _R_SHOULDER, _L_ELBOW, _R_ELBOW,
                    _L_HIP, _R_HIP, _NOSE):
            if vis(idx):
                cv2.circle(frame, pt(idx), 6, BODY_COLOR, -1, cv2.LINE_AA)

        return frame

    def stop(self):
        self._running = False
        self.wait()
