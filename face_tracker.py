"""Facial feature tracking using MediaPipe Face Mesh."""
import math
import queue
from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

_fm = mp.solutions.face_mesh

# Key landmark indices
_NOSE_TIP              = 1
_CHIN                  = 152
_L_EYE_TOP, _L_EYE_BOT = 159, 145
_L_EYE_L,   _L_EYE_R   = 33,  133
_R_EYE_TOP, _R_EYE_BOT = 386, 374
_R_EYE_L,   _R_EYE_R   = 362, 263
_L_BROW = (70, 63, 105, 66, 107)
_R_BROW = (300, 293, 334, 296, 336)
_UPPER_LIP = 13
_LOWER_LIP = 14


@dataclass
class FaceData:
    head_x:     float   # nose X, 0–1
    head_y:     float   # nose Y, 0–1
    mouth_open: float   # 0–1
    left_brow:  float   # 0–1 (raised=1)
    right_brow: float   # 0–1
    left_eye:   float   # 0–1 (open=1)
    right_eye:  float   # 0–1
    head_tilt:  float   # −1..+1 (+ = tilted right in image)


class FaceTracker(QThread):
    face_detected   = pyqtSignal(object)       # FaceData | None
    annotated_frame = pyqtSignal(np.ndarray)

    # BGR colours
    _FACE_COLOR   = (200, 120, 255)
    _EYE_OPEN     = (80,  220,  80)
    _EYE_CLOSED   = (80,   80, 200)
    _MOUTH_OPEN   = (60,  200, 100)
    _MOUTH_CLOSED = (80,   60, 120)
    _BROW_COLOR   = (180, 140, 255)

    def __init__(self, max_faces: int = 1,
                 detection_conf: float = 0.5,
                 tracking_conf:  float = 0.5):
        super().__init__()
        self.max_faces      = max_faces
        self.detection_conf = detection_conf
        self.tracking_conf  = tracking_conf
        self._queue   = queue.Queue(maxsize=2)
        self._running = False

    def submit_frame(self, frame: np.ndarray):
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            try:  self._queue.get_nowait()
            except queue.Empty: pass
            try:  self._queue.put_nowait(frame)
            except queue.Full: pass

    def run(self):
        mesh = _fm.FaceMesh(
            max_num_faces=self.max_faces,
            refine_landmarks=True,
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
            result = mesh.process(rgb)
            ann    = frame.copy()
            data   = None

            if result.multi_face_landmarks:
                lms  = result.multi_face_landmarks[0].landmark
                h, w = frame.shape[:2]
                data = self._extract(lms)
                ann  = self._draw(ann, lms, data, w, h)

            self.face_detected.emit(data)
            self.annotated_frame.emit(ann)

        mesh.close()

    # ── Feature extraction ─────────────────────────────────────────────────────

    def _extract(self, lms) -> FaceData:
        face_h = abs(lms[_CHIN].y - lms[_L_EYE_TOP].y) + 1e-6

        def ear(top, bot, left, right):
            return abs(lms[top].y - lms[bot].y) / (abs(lms[left].x - lms[right].x) + 1e-6)

        l_ear  = ear(_L_EYE_TOP, _L_EYE_BOT, _L_EYE_L, _L_EYE_R)
        r_ear  = ear(_R_EYE_TOP, _R_EYE_BOT, _R_EYE_L, _R_EYE_R)
        l_open = min(1.0, max(0.0, (l_ear - 0.10) / 0.25))
        r_open = min(1.0, max(0.0, (r_ear - 0.10) / 0.25))

        l_brow_y = sum(lms[i].y for i in _L_BROW) / len(_L_BROW)
        r_brow_y = sum(lms[i].y for i in _R_BROW) / len(_R_BROW)
        l_brow   = min(1.0, max(0.0, (lms[_L_EYE_TOP].y - l_brow_y) / (face_h * 0.25)))
        r_brow   = min(1.0, max(0.0, (lms[_R_EYE_TOP].y - r_brow_y) / (face_h * 0.25)))

        mouth_open = min(1.0, max(0.0,
            abs(lms[_UPPER_LIP].y - lms[_LOWER_LIP].y) / (face_h * 0.35)))

        # Head tilt from the angle between the inner eye corners
        dx   = lms[_L_EYE_R].x - lms[_R_EYE_L].x
        dy   = lms[_L_EYE_R].y - lms[_R_EYE_L].y
        tilt = max(-1.0, min(1.0, math.atan2(dy, abs(dx) + 1e-6) / (math.pi / 4)))

        return FaceData(
            head_x=lms[_NOSE_TIP].x,
            head_y=lms[_NOSE_TIP].y,
            mouth_open=mouth_open,
            left_brow=l_brow,
            right_brow=r_brow,
            left_eye=l_open,
            right_eye=r_open,
            head_tilt=tilt,
        )

    # ── Overlay drawing ────────────────────────────────────────────────────────

    def _draw(self, frame, lms, data: FaceData, w: int, h: int) -> np.ndarray:
        def pt(i): return (int(lms[i].x * w), int(lms[i].y * h))

        def lerp_col(c1, c2, t):
            return tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))

        # Faint face oval
        for s, e in _fm.FACEMESH_FACE_OVAL:
            cv2.line(frame, pt(s), pt(e), (55, 45, 70), 2, cv2.LINE_AA)

        # Eyebrows
        for s, e in _fm.FACEMESH_LEFT_EYEBROW:
            cv2.line(frame, pt(s), pt(e), self._BROW_COLOR, 3, cv2.LINE_AA)
        for s, e in _fm.FACEMESH_RIGHT_EYEBROW:
            cv2.line(frame, pt(s), pt(e), self._BROW_COLOR, 3, cv2.LINE_AA)

        # Eyes – colour reflects openness
        l_col = lerp_col(self._EYE_CLOSED, self._EYE_OPEN, data.left_eye)
        r_col = lerp_col(self._EYE_CLOSED, self._EYE_OPEN, data.right_eye)
        for s, e in _fm.FACEMESH_LEFT_EYE:
            cv2.line(frame, pt(s), pt(e), l_col, 3, cv2.LINE_AA)
        for s, e in _fm.FACEMESH_RIGHT_EYE:
            cv2.line(frame, pt(s), pt(e), r_col, 3, cv2.LINE_AA)

        # Lips – colour reflects openness
        m_col = lerp_col(self._MOUTH_CLOSED, self._MOUTH_OPEN,
                         min(1.0, data.mouth_open * 2))
        for s, e in _fm.FACEMESH_LIPS:
            cv2.line(frame, pt(s), pt(e), m_col, 3, cv2.LINE_AA)

        # Nose tip dot
        cv2.circle(frame, pt(_NOSE_TIP), 6, self._FACE_COLOR, -1, cv2.LINE_AA)

        # Pitch bar at top of frame (head X position)
        bx = int(data.head_x * w)
        cv2.rectangle(frame, (bx - 3, 0), (bx + 3, 8), self._FACE_COLOR, -1)

        # Feature readout at bottom
        fh = frame.shape[0]
        infos = [
            f"mouth:{data.mouth_open:.2f}  tilt:{data.head_tilt:+.2f}",
            f"L.eye:{data.left_eye:.2f}  R.eye:{data.right_eye:.2f}",
            f"L.brow:{data.left_brow:.2f}  R.brow:{data.right_brow:.2f}",
        ]
        for i, txt in enumerate(infos):
            cv2.putText(frame, txt, (8, fh - 12 - i * 16),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, self._FACE_COLOR, 1, cv2.LINE_AA)
        return frame

    def stop(self):
        self._running = False
        self.wait()
