"""Ollama VLM worker — analyzes camera frames and emits scene data."""
import json
import queue
import re
import base64
import cv2
import numpy as np
import ollama
from PyQt6.QtCore import QThread, pyqtSignal


PROMPT = (
    "Analyze this scene. Respond with ONLY valid JSON, no other text:\n"
    '{"people_count": <int>, '
    '"dominant_color": "<red|orange|yellow|green|cyan|blue|purple|pink|white|gray|brown|black>", '
    '"movement": "<none|slow|medium|fast>", '
    '"brightness": <0.0-1.0>}'
)

DEFAULT_SCENE = {
    "people_count": 0,
    "dominant_color": "gray",
    "movement": "none",
    "brightness": 0.5,
}


def _extract_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except Exception:
            pass
    return {}


class VLMWorker(QThread):
    scene_analyzed = pyqtSignal(dict)
    status_message = pyqtSignal(str)

    def __init__(self, model: str = "moondream:latest"):
        super().__init__()
        self.model = model
        self._queue: queue.Queue = queue.Queue(maxsize=1)
        self._running = False

    def submit_frame(self, frame: np.ndarray):
        """Drop-oldest policy: always keeps the most recent frame."""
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
        self._running = True
        while self._running:
            try:
                frame = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue
            self._analyze(frame)

    def _analyze(self, frame: np.ndarray):
        self.status_message.emit(f"Analyzing… [{self.model}]")
        try:
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            img_b64 = base64.b64encode(buf.tobytes()).decode("utf-8")

            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": PROMPT, "images": [img_b64]}],
                format="json",
            )
            text = response["message"]["content"]
            scene = _extract_json(text)
            scene = {**DEFAULT_SCENE, **scene}  # fill missing keys
            self.scene_analyzed.emit(scene)
            self.status_message.emit(
                f"{scene['people_count']} person(s) | "
                f"{scene['dominant_color']} | "
                f"movement: {scene['movement']}"
            )
        except Exception as e:
            self.status_message.emit(f"VLM error: {e}")
            self.scene_analyzed.emit(dict(DEFAULT_SCENE))

    def set_model(self, model: str):
        self.model = model

    def stop(self):
        self._running = False
        self.wait()
