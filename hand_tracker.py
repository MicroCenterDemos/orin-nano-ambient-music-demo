"""MediaPipe hand tracking thread — emits skeleton data every frame."""
import queue
import math
from dataclasses import dataclass, field
import cv2
import numpy as np
import mediapipe as mp
from PyQt6.QtCore import QThread, pyqtSignal

# MediaPipe hand landmark connectivity (standard 21-point skeleton)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),         # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),          # index
    (5, 9), (9, 10), (10, 11), (11, 12),     # middle
    (9, 13), (13, 14), (14, 15), (15, 16),   # ring
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # pinky + palm
]

# Fingertip landmark indices
FINGERTIPS = [4, 8, 12, 16, 20]
# Finger MCP indices (knuckle base)
FINGER_MCPS = [2, 5, 9, 13, 17]


@dataclass
class HandData:
    handedness: str          # 'Left' or 'Right'
    landmarks: list          # [(x, y, z), ...] 21 items, normalized 0–1
    centroid: tuple          # (cx, cy) wrist-to-middle-finger midpoint
    velocity: float          # movement magnitude since last frame (0–1)
    fingers_up: int          # count of extended fingers


class HandTracker(QThread):
    hands_detected = pyqtSignal(list)           # list[HandData], every frame
    annotated_frame = pyqtSignal(np.ndarray)    # BGR frame with skeleton drawn

    # Per-hand colors  (BGR)
    COLORS = {
        "Right": (50, 160, 255),    # blue/cyan
        "Left":  (40, 160, 255),    # warm orange — actual draw color set in draw()
    }
    LEFT_COLOR  = (60,  170, 255)   # BGR orange-ish
    RIGHT_COLOR = (255, 160,  50)   # BGR cyan-ish

    def __init__(self, max_hands: int = 2, detection_conf: float = 0.6,
                 tracking_conf: float = 0.5):
        super().__init__()
        self.max_hands = max_hands
        self.detection_conf = detection_conf
        self.tracking_conf = tracking_conf
        self._queue: queue.Queue = queue.Queue(maxsize=2)
        self._running = False
        # Previous centroids for velocity computation, keyed by handedness
        self._prev: dict = {}

    def submit_frame(self, frame: np.ndarray):
        """Drop oldest if busy — always keeps most recent frame."""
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
        hands_model = mp.solutions.hands.Hands(
            max_num_hands=self.max_hands,
            min_detection_confidence=self.detection_conf,
            min_tracking_confidence=self.tracking_conf,
        )
        self._running = True

        while self._running:
            try:
                frame = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands_model.process(rgb)

            hand_data_list = []
            annotated = frame.copy()

            if result.multi_hand_landmarks and result.multi_handedness:
                for lm_obj, handed_obj in zip(
                    result.multi_hand_landmarks, result.multi_handedness
                ):
                    label = handed_obj.classification[0].label  # 'Left' or 'Right'
                    lms = [(lm.x, lm.y, lm.z) for lm in lm_obj.landmark]

                    # Centroid: average of all landmarks
                    cx = sum(x for x, y, z in lms) / len(lms)
                    cy = sum(y for x, y, z in lms) / len(lms)

                    # Velocity vs previous frame
                    prev = self._prev.get(label, (cx, cy))
                    velocity = math.hypot(cx - prev[0], cy - prev[1])
                    self._prev[label] = (cx, cy)

                    # Count extended fingers (tip above pip joint in Y)
                    fingers_up = 0
                    for tip, mcp in zip(FINGERTIPS[1:], FINGER_MCPS[1:]):
                        if lms[tip][1] < lms[mcp][1]:  # Y flipped (0=top)
                            fingers_up += 1
                    # Thumb: compare x instead of y
                    if abs(lms[4][0] - lms[3][0]) > 0.04:
                        fingers_up += 1

                    hand_data_list.append(HandData(
                        handedness=label,
                        landmarks=lms,
                        centroid=(cx, cy),
                        velocity=velocity,
                        fingers_up=fingers_up,
                    ))

                    # Draw skeleton on annotated frame
                    annotated = self._draw_hand(annotated, lms, label)

            self.hands_detected.emit(hand_data_list)
            self.annotated_frame.emit(annotated)

        hands_model.close()

    def _draw_hand(self, frame: np.ndarray, lms: list, label: str) -> np.ndarray:
        h, w = frame.shape[:2]
        color = self.RIGHT_COLOR if label == "Right" else self.LEFT_COLOR

        # Connections
        for s, e in HAND_CONNECTIONS:
            x1, y1 = int(lms[s][0] * w), int(lms[s][1] * h)
            x2, y2 = int(lms[e][0] * w), int(lms[e][1] * h)
            cv2.line(frame, (x1, y1), (x2, y2), color, 3, cv2.LINE_AA)

        # Landmarks
        for i, (x, y, _) in enumerate(lms):
            px, py = int(x * w), int(y * h)
            radius = 8 if i in FINGERTIPS else 5
            cv2.circle(frame, (px, py), radius, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (px, py), radius, color, 2, cv2.LINE_AA)

        # Label near wrist
        wx, wy = int(lms[0][0] * w), int(lms[0][1] * h)
        cv2.putText(frame, label, (wx - 10, wy + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)

        # Pitch position indicator bar at top of frame
        cx = lms[9][0]  # middle finger MCP = reliable centroid
        bar_x = int(cx * w)
        bar_color = color
        cv2.rectangle(frame, (bar_x - 3, 0), (bar_x + 3, 8), bar_color, -1)

        return frame

    def stop(self):
        self._running = False
        self.wait()
