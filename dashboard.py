"""PyQt6 dashboard: annotated camera view, scrolling piano roll, and controls."""
import time
import numpy as np
import cv2
import sounddevice as sd
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QSize
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap, QShortcut, QKeySequence
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QGroupBox, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QRadioButton, QSizePolicy, QSlider, QVBoxLayout, QWidget, QScrollArea,
)
from mapping import (
    hand_to_note, pose_to_note, face_to_note,
    Y_AXIS_VOLUME, Y_AXIS_REVERB, Y_AXIS_BRIGHTNESS, Y_AXIS_DELAY,
)

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #0b0b18;
    color: #c8c8e8;
}
QGroupBox {
    border: 1px solid #1e1e40;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 6px;
    color: #5566aa;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 1px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
}
QSlider::groove:horizontal {
    background: #18183a;
    height: 3px;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #5580ff;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 6px;
}
QSlider::sub-page:horizontal {
    background: #5580ff;
    border-radius: 2px;
}
QRadioButton {
    color: #8899cc;
    font-size: 10px;
    spacing: 4px;
}
QRadioButton::indicator {
    width: 10px;
    height: 10px;
    border-radius: 5px;
    border: 1px solid #3344aa;
    background: #18183a;
}
QRadioButton::indicator:checked {
    background: #5580ff;
    border-color: #5580ff;
}
QLabel#status_label {
    color: #5566aa;
    font-size: 10px;
    padding: 2px 4px;
}
QLabel#info_label {
    background: #0e0e22;
    border: 1px solid #1a1a3a;
    border-radius: 4px;
    padding: 4px 8px;
    color: #8899cc;
    font-size: 11px;
}
"""

_BTN_ACTIVE   = "background:#5580ff;color:#fff;border:none;border-radius:4px;font-weight:bold;font-size:10px;padding:4px 0;"
_BTN_INACTIVE = "background:#18183a;color:#5566aa;border:1px solid #2a2a55;border-radius:4px;font-size:10px;padding:4px 0;"


# ── Responsive video view ──────────────────────────────────────────────────────

class VideoPreview(QWidget):
    """Letterbox the latest camera frame to fit the widget at any window size.

    Frames are retained at their original pixel dimensions. Qt invokes
    paintEvent automatically after a resize, so no resize timer or camera
    restart is needed.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._frame = QPixmap()
        self.setMinimumSize(160, 90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self):
        return QSize(640, 360)

    def set_frame(self, frame: QPixmap):
        self._frame = frame
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#080810"))
        if not self._frame.isNull():
            # Preserve the actual incoming frame ratio (including non-16:9).
            rect = self.rect().adjusted(1, 1, -1, -1)
            fitted = self._frame.size()
            fitted.scale(rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
            x = rect.x() + (rect.width() - fitted.width()) // 2
            y = rect.y() + (rect.height() - fitted.height()) // 2
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(x, y, fitted.width(), fitted.height(), self._frame)
        painter.setPen(QPen(QColor("#1a1a40"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()


# ── Piano Roll ─────────────────────────────────────────────────────────────────

class PianoRollWidget(QWidget):
    MIN_NOTE = 45
    MAX_NOTE = 86
    VIEW_SECONDS = 14.0

    def __init__(self):
        super().__init__()
        self._notes: list = []
        self._t = 0.0
        self.setMinimumSize(300, 80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(33)

    def add_note(self, midi: int, color: tuple, velocity: float):
        self._notes.append({"t": self._t, "note": midi, "color": color, "vel": velocity})

    def _tick(self):
        self._t += 0.033
        cutoff = self._t - self.VIEW_SECONDS * 1.5
        self._notes = [n for n in self._notes if n["t"] > cutoff]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        nr = self.MAX_NOTE - self.MIN_NOTE
        LW = 28

        p.fillRect(0, 0, w, h, QColor(8, 8, 18))

        for note in range(self.MIN_NOTE, self.MAX_NOTE + 1):
            deg  = note % 12
            frac = (note - self.MIN_NOTE) / nr
            y    = int((1.0 - frac) * h)
            if deg == 0:
                p.setPen(QPen(QColor(35, 35, 75), 1))
                p.drawLine(LW, y, w, y)
                p.setPen(QColor(55, 55, 100))
                p.setFont(QFont("monospace", 8))
                p.drawText(2, y + 4, f"C{note // 12 - 1}")
            elif deg in (2, 4, 5, 7, 9, 11):
                p.setPen(QPen(QColor(16, 16, 32), 1))
                p.drawLine(LW, y, w, y)
            else:
                p.fillRect(LW, y, w - LW, max(1, int(h / nr)), QColor(11, 11, 22))

        for s in range(0, int(self.VIEW_SECONDS) + 1, 2):
            x = w - int(s / self.VIEW_SECONDS * (w - LW))
            p.setPen(QPen(QColor(20, 20, 42), 1))
            p.drawLine(x, 0, x, h)

        note_h = max(5, int(h / nr * 0.85))
        for n in self._notes:
            age = self._t - n["t"]
            if age < 0:
                continue
            alpha = int(255 * max(0.0, 1.0 - age / 7.5))
            if alpha == 0:
                continue
            x    = w - int(age / self.VIEW_SECONDS * (w - LW))
            frac = (n["note"] - self.MIN_NOTE) / nr
            y    = int((1.0 - frac) * h) - note_h // 2
            r, g, b = n["color"]
            if age < 0.5:
                ga = int(55 * (1.0 - age / 0.5))
                p.fillRect(x - 10, y - 3, 54, note_h + 6, QColor(r, g, b, ga))
            p.setBrush(QColor(r, g, b, alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(x - 2, y, 36, note_h, 3, 3)

        p.setPen(QPen(QColor(80, 80, 180, 90), 1))
        p.drawLine(w - 1, 0, w - 1, h)
        p.end()


# ── Settings Dialog ────────────────────────────────────────────────────────────

def _scan_cameras() -> list:
    """Return [(index, label), ...] for every openable camera."""
    results = []
    for i in range(8):
        # Fast name lookup from sysfs before opening
        try:
            with open(f"/sys/class/video4linux/video{i}/name") as f:
                sysname = f.read().strip()
        except OSError:
            sysname = None
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            cap.release()
            name = sysname or f"Camera {i}"
            results.append((i, f"{name}  ({w}×{h})"))
    return results


_SKIP_AUDIO = ("APE", "dmix", "sysdefault", "null", "pulse", "jack", "demixer")


def _scan_audio_outputs() -> list:
    """Return [(index, label), ...] for usable stereo outputs (no internal DSP noise)."""
    results = []
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_output_channels"] < 2 or dev["hostapi"] != 0:
            continue
        if any(s in dev["name"] for s in _SKIP_AUDIO):
            continue
        results.append((i, dev["name"]))
    return results


class SettingsDialog(QDialog):
    def __init__(self, camera_index: int, audio_index: int,
                 mirror: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setStyleSheet(DARK_STYLE + """
            QDialog { border: 1px solid #2a2a55; }
            QPushButton {
                background: #18183a; color: #c8c8e8;
                border: 1px solid #2a2a55; border-radius: 4px;
                padding: 5px 16px; font-size: 11px;
            }
            QPushButton:hover  { background: #22224a; }
            QPushButton:default { background: #5580ff; color: #fff; border-color: #5580ff; }
            QCheckBox { color: #c8c8e8; font-size: 11px; spacing: 6px; }
            QCheckBox::indicator {
                width: 14px; height: 14px;
                border-radius: 3px; border: 1px solid #3344aa;
                background: #18183a;
            }
            QCheckBox::indicator:checked { background: #5580ff; border-color: #5580ff; }
            QComboBox {
                background: #18183a; border: 1px solid #2a2a55;
                border-radius: 4px; padding: 4px 8px; color: #c8c8e8;
                font-size: 11px;
            }
            QComboBox QAbstractItemView {
                background: #18183a; color: #c8c8e8;
                selection-background-color: #2a2a66;
            }
        """)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Camera
        cam_group = QGroupBox("CAMERA")
        cam_layout = QVBoxLayout(cam_group)
        self._cam_combo = QComboBox()
        cameras = _scan_cameras()
        if not cameras:
            self._cam_combo.addItem("No cameras found", -1)
        else:
            for idx, label in cameras:
                self._cam_combo.addItem(label, idx)
                if idx == camera_index:
                    self._cam_combo.setCurrentIndex(self._cam_combo.count() - 1)
        cam_layout.addWidget(self._cam_combo)
        layout.addWidget(cam_group)

        # Audio output
        audio_group = QGroupBox("AUDIO OUTPUT")
        audio_layout = QVBoxLayout(audio_group)
        self._audio_combo = QComboBox()
        audio_devs = _scan_audio_outputs()
        if not audio_devs:
            self._audio_combo.addItem("No audio outputs found", -1)
        else:
            for idx, label in audio_devs:
                self._audio_combo.addItem(label, idx)
                if idx == audio_index:
                    self._audio_combo.setCurrentIndex(self._audio_combo.count() - 1)
        audio_layout.addWidget(self._audio_combo)
        layout.addWidget(audio_group)

        # Mirror
        self._mirror_cb = QCheckBox("Mirror video  (horizontal flip)")
        self._mirror_cb.setChecked(mirror)
        layout.addWidget(self._mirror_cb)

        # OK / Cancel
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def values(self) -> dict:
        return {
            "camera_index": self._cam_combo.currentData(),
            "audio_index":  self._audio_combo.currentData(),
            "mirror":       self._mirror_cb.isChecked(),
        }


# ── Control Panel ──────────────────────────────────────────────────────────────

class ControlPanel(QWidget):
    reverb_size_changed    = pyqtSignal(float)
    reverb_wet_changed     = pyqtSignal(float)
    delay_time_changed     = pyqtSignal(float)
    delay_feedback_changed = pyqtSignal(float)
    brightness_changed     = pyqtSignal(float)
    volume_changed         = pyqtSignal(float)
    move_threshold_changed = pyqtSignal(float)
    min_interval_changed   = pyqtSignal(float)
    mode_changed           = pyqtSignal(str)
    y_axis_changed         = pyqtSignal(str)
    settings_requested     = pyqtSignal()
    mute_changed           = pyqtSignal(bool)
    drone_enabled_changed  = pyqtSignal(bool)
    drone_midi_changed     = pyqtSignal(int)
    drone_volume_changed   = pyqtSignal(float)
    drone_mod_rate_changed  = pyqtSignal(float)
    drone_mod_depth_changed = pyqtSignal(float)

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(190)
        self.setMaximumWidth(260)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        title_row = QHBoxLayout()
        title = QLabel("CONTROLS")
        title.setStyleSheet(
            "font-size: 11px; font-weight: bold; color: #5580ff; letter-spacing: 3px;"
        )
        self._mute_btn = QPushButton("MUTE")
        self._mute_btn.setCheckable(True)
        self._mute_btn.setFixedHeight(24)
        self._mute_btn.setStyleSheet(
            "background:#18183a;color:#c8c8e8;border:1px solid #2a2a55;"
            "border-radius:4px;font-size:10px;font-weight:bold;"
        )
        self._mute_btn.toggled.connect(self._on_mute)
        title_row.addWidget(title)
        title_row.addStretch()
        title_row.addWidget(self._mute_btn)
        root.addLayout(title_row)

        # ── Mode toggle ──
        mg = QGroupBox("MODE")
        ml = QHBoxLayout(mg)
        ml.setContentsMargins(6, 6, 6, 6)
        ml.setSpacing(4)
        self._btn_hands = QPushButton("HANDS")
        self._btn_body  = QPushButton("BODY")
        self._btn_face  = QPushButton("FACE")
        for btn in (self._btn_hands, self._btn_body, self._btn_face):
            btn.setCheckable(True)
            btn.setFixedHeight(26)
        self._btn_hands.setChecked(True)
        self._btn_hands.setStyleSheet(_BTN_ACTIVE)
        self._btn_body.setStyleSheet(_BTN_INACTIVE)
        self._btn_face.setStyleSheet(_BTN_INACTIVE)
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self._btn_hands)
        self._mode_group.addButton(self._btn_body)
        self._mode_group.addButton(self._btn_face)
        self._mode_group.setExclusive(True)
        self._mode_group.buttonToggled.connect(self._on_mode_toggle)
        self._btn_settings = QPushButton("⚙")
        self._btn_settings.setFixedHeight(26)
        self._btn_settings.setFixedWidth(32)
        self._btn_settings.setStyleSheet(
            "background:#0e0e28;color:#8899cc;border:1px solid #2a2a55;"
            "border-radius:4px;font-size:13px;padding:0;"
        )
        self._btn_settings.clicked.connect(self.settings_requested.emit)
        ml.addWidget(self._btn_hands)
        ml.addWidget(self._btn_body)
        ml.addWidget(self._btn_face)
        ml.addWidget(self._btn_settings)
        root.addWidget(mg)

        # ── Y-axis assignment ──
        yg = QGroupBox("Y AXIS →")
        yl = QVBoxLayout(yg)
        yl.setSpacing(2)
        self._y_group   = QButtonGroup(self)
        self._rb_vol    = QRadioButton("Volume")
        self._rb_rev    = QRadioButton("Reverb")
        self._rb_bright = QRadioButton("Brightness")
        self._rb_delay  = QRadioButton("Delay")
        self._rb_vol.setChecked(True)
        for rb in (self._rb_vol, self._rb_rev, self._rb_bright, self._rb_delay):
            self._y_group.addButton(rb)
            yl.addWidget(rb)
        self._y_group.buttonToggled.connect(self._on_y_axis_toggle)
        root.addWidget(yg)

        # Named slider refs for live Y-axis animation
        self._y_sliders: dict = {}

        # ── Reverb ──
        rg = QGroupBox("REVERB")
        rl = QVBoxLayout(rg)
        rl.setSpacing(2)
        self._add_slider(rl, "Room Size", 20, 100, 75,
                         lambda v: self.reverb_size_changed.emit(v / 100))
        self._y_sliders[Y_AXIS_REVERB] = self._add_slider(
            rl, "Wet Mix", 0, 100, 50,
            lambda v: self.reverb_wet_changed.emit(v / 100))
        root.addWidget(rg)

        # ── Delay ──
        dg = QGroupBox("DELAY")
        dl = QVBoxLayout(dg)
        dl.setSpacing(2)
        self._y_sliders[Y_AXIS_DELAY] = self._add_slider(
            dl, "Time (s)", 5, 80, 35,
            lambda v: self.delay_time_changed.emit(v / 100))
        self._add_slider(dl, "Feedback", 0, 80, 35,
                         lambda v: self.delay_feedback_changed.emit(v / 100))
        root.addWidget(dg)

        # ── Tone ──
        tg = QGroupBox("TONE")
        tl = QVBoxLayout(tg)
        tl.setSpacing(2)
        self._y_sliders[Y_AXIS_BRIGHTNESS] = self._add_slider(
            tl, "Brightness", 10, 100, 60,
            lambda v: self.brightness_changed.emit(v / 100))
        self._y_sliders[Y_AXIS_VOLUME] = self._add_slider(
            tl, "Volume", 10, 80, 40,
            lambda v: self.volume_changed.emit(v / 400))
        root.addWidget(tg)

        # ── Tracking ──
        hg = QGroupBox("TRACKING")
        hl = QVBoxLayout(hg)
        hl.setSpacing(2)
        self._add_slider(hl, "Move Thresh",  1, 50, 12,
                         lambda v: self.move_threshold_changed.emit(v / 1000))
        self._add_slider(hl, "Min Interval", 2, 30,  8,
                         lambda v: self.min_interval_changed.emit(v / 10))
        root.addWidget(hg)

        # ── Drone ──
        NOTE_NAMES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']

        def _midi_name(m): return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"

        droneg = QGroupBox("DRONE")
        dronel = QVBoxLayout(droneg)
        dronel.setSpacing(4)

        self._drone_btn = QPushButton("OFF")
        self._drone_btn.setCheckable(True)
        self._drone_btn.setFixedHeight(24)
        self._drone_btn.setStyleSheet(_BTN_INACTIVE)
        self._drone_btn.toggled.connect(self._on_drone_toggle)
        dronel.addWidget(self._drone_btn)

        self._drone_root_lbl = QLabel("Root: C2")
        self._drone_root_lbl.setStyleSheet("font-size: 10px; color: #6677aa;")
        drone_root_sl = QSlider(Qt.Orientation.Horizontal)
        drone_root_sl.setRange(24, 60)
        drone_root_sl.setValue(36)
        def _on_drone_root(v):
            self._drone_root_lbl.setText(f"Root: {_midi_name(v)}")
            self.drone_midi_changed.emit(v)
        drone_root_sl.valueChanged.connect(_on_drone_root)
        dronel.addWidget(self._drone_root_lbl)
        dronel.addWidget(drone_root_sl)

        self._add_slider(dronel, "Volume", 0, 80, 25,
                         lambda v: self.drone_volume_changed.emit(v / 100))
        self._add_slider(dronel, "Mod Rate (Hz)", 1, 200, 15,
                         lambda v: self.drone_mod_rate_changed.emit(v / 100))
        self._add_slider(dronel, "Mod Depth", 0, 100, 15,
                         lambda v: self.drone_mod_depth_changed.emit(v / 100))
        root.addWidget(droneg)

        root.addStretch()

    def set_y_slider(self, y_axis: str, y_norm: float):
        """Move the slider that corresponds to the active Y-axis (0=min, 1=max).
        Fires the slider's valueChanged signal, which updates the audio param live."""
        s = self._y_sliders.get(y_axis)
        if s is None:
            return
        val = int(s.minimum() + y_norm * (s.maximum() - s.minimum()))
        s.setValue(val)   # signal fires → audio param updates

    def _on_mute(self, checked: bool):
        if checked:
            self._mute_btn.setStyleSheet(
                "background:#cc2244;color:#fff;border:1px solid #ff3355;"
                "border-radius:4px;font-size:10px;font-weight:bold;"
            )
            self._mute_btn.setText("MUTED")
        else:
            self._mute_btn.setStyleSheet(
                "background:#18183a;color:#c8c8e8;border:1px solid #2a2a55;"
                "border-radius:4px;font-size:10px;font-weight:bold;"
            )
            self._mute_btn.setText("MUTE")
        self.mute_changed.emit(checked)

    def _on_drone_toggle(self, checked: bool):
        self._drone_btn.setStyleSheet(_BTN_ACTIVE if checked else _BTN_INACTIVE)
        self._drone_btn.setText("ON" if checked else "OFF")
        self.drone_enabled_changed.emit(checked)

    def _on_mode_toggle(self, btn, checked: bool):
        if not checked:
            return
        for b in (self._btn_hands, self._btn_body, self._btn_face):
            b.setStyleSheet(_BTN_INACTIVE)
        btn.setStyleSheet(_BTN_ACTIVE)
        if btn is self._btn_hands:
            self.mode_changed.emit("hands")
        elif btn is self._btn_body:
            self.mode_changed.emit("body")
        elif btn is self._btn_face:
            self.mode_changed.emit("face")

    def _on_y_axis_toggle(self, btn, checked: bool):
        if not checked:
            return
        if btn is self._rb_vol:
            self.y_axis_changed.emit(Y_AXIS_VOLUME)
        elif btn is self._rb_rev:
            self.y_axis_changed.emit(Y_AXIS_REVERB)
        elif btn is self._rb_bright:
            self.y_axis_changed.emit(Y_AXIS_BRIGHTNESS)
        elif btn is self._rb_delay:
            self.y_axis_changed.emit(Y_AXIS_DELAY)

    def _add_slider(self, layout, label, lo, hi, default, callback) -> QSlider:
        lbl = QLabel(label)
        lbl.setStyleSheet("font-size: 10px; color: #6677aa;")
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setValue(default)
        s.valueChanged.connect(callback)
        layout.addWidget(lbl)
        layout.addWidget(s)
        return s


# ── Main Window ────────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self, audio_engine, camera_thread, hand_tracker, pose_tracker, face_tracker):
        super().__init__()
        self.audio        = audio_engine
        self.camera       = camera_thread
        self.hand_tracker = hand_tracker
        self.pose_tracker = pose_tracker
        self.face_tracker = face_tracker

        self._mode           = "hands"
        self._y_axis         = Y_AXIS_VOLUME
        self._last_note_time: dict = {}
        self._move_threshold = 0.012
        self._min_interval   = 0.8

        self.setWindowTitle("Ambient VLM Music — Hand / Body Tracking")
        # Allow compact displays; Qt layouts automatically reallocate space
        # when the window is resized, maximized, or put into fullscreen.
        self.setMinimumSize(540, 360)
        self.resize(1100, 760)
        self.setStyleSheet(DARK_STYLE)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setSpacing(8)
        root.setContentsMargins(8, 8, 8, 8)

        # ── Centre column: camera on top, piano roll below ──
        centre = QWidget()
        cl = QVBoxLayout(centre)
        cl.setSpacing(6)
        cl.setContentsMargins(0, 0, 0, 0)

        self._mode_title = QLabel("CAMERA  — HANDS MODE")
        self._mode_title.setStyleSheet(
            "font-size: 10px; font-weight: bold; color: #5566aa; letter-spacing: 2px;"
        )
        self._cam_label = VideoPreview()

        self._info_label = QLabel("Waiting for tracking…")
        self._info_label.setObjectName("info_label")
        self._info_label.setWordWrap(True)
        self._info_label.setFixedHeight(40)

        self._status_label = QLabel("Starting…")
        self._status_label.setObjectName("status_label")

        roll_title = QLabel("PIANO ROLL")
        roll_title.setStyleSheet(
            "font-size: 10px; font-weight: bold; color: #5566aa; letter-spacing: 2px;"
        )
        self.piano_roll = PianoRollWidget()
        self.piano_roll.setMinimumHeight(80)

        cl.addWidget(self._mode_title)
        cl.addWidget(self._cam_label, 4)
        cl.addWidget(self._info_label)
        cl.addWidget(self._status_label)
        cl.addWidget(roll_title)
        cl.addWidget(self.piano_roll, 1)

        # ── Right: scrollable controls (no clipped sliders at 720p) ──
        self.controls = ControlPanel()
        self.controls_scroll = QScrollArea()
        self.controls_scroll.setWidgetResizable(True)
        self.controls_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.controls_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.controls_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.controls_scroll.setMinimumWidth(200)
        self.controls_scroll.setMaximumWidth(280)
        self.controls_scroll.setWidget(self.controls)

        root.addWidget(centre, 1)
        root.addWidget(self.controls_scroll)

        # Manual fullscreen toggle; everything also resizes automatically
        # during ordinary window resizing and screen-resolution changes.
        self._fullscreen_shortcut = QShortcut(QKeySequence("F11"), self)
        self._fullscreen_shortcut.activated.connect(self._toggle_fullscreen)

        # Wire controls → audio engine
        self.controls.reverb_size_changed.connect(
            lambda v: setattr(self.audio, "reverb_size", v))
        self.controls.reverb_wet_changed.connect(
            lambda v: setattr(self.audio, "reverb_wet", v))
        self.controls.delay_time_changed.connect(
            lambda v: setattr(self.audio, "delay_seconds", v))
        self.controls.delay_feedback_changed.connect(
            lambda v: setattr(self.audio, "delay_feedback", v))
        self.controls.brightness_changed.connect(
            lambda v: setattr(self.audio, "tone_brightness", v))
        self.controls.volume_changed.connect(
            lambda v: setattr(self.audio, "master_volume", v))
        self.controls.move_threshold_changed.connect(
            lambda v: setattr(self, "_move_threshold", v))
        self.controls.min_interval_changed.connect(
            lambda v: setattr(self, "_min_interval", v))

        # Wire mode / y-axis / settings
        self.controls.mode_changed.connect(self._on_mode_changed)
        self.controls.y_axis_changed.connect(self._on_y_axis_changed)
        self.controls.settings_requested.connect(self._open_settings)

        # Wire mute
        self.controls.mute_changed.connect(
            lambda v: setattr(self.audio, "muted", v))

        # Wire drone
        self.controls.drone_enabled_changed.connect(
            lambda v: setattr(self.audio, "drone_enabled", v))
        self.controls.drone_midi_changed.connect(
            lambda v: setattr(self.audio, "drone_midi", v))
        self.controls.drone_volume_changed.connect(
            lambda v: setattr(self.audio, "drone_volume", v))
        self.controls.drone_mod_rate_changed.connect(
            lambda v: setattr(self.audio, "drone_mod_rate", v))
        self.controls.drone_mod_depth_changed.connect(
            lambda v: setattr(self.audio, "drone_mod_depth", v))

        # Wire camera → all trackers
        self.camera.frame_for_tracking.connect(self.hand_tracker.submit_frame)
        self.camera.frame_for_tracking.connect(self.pose_tracker.submit_frame)
        self.camera.frame_for_tracking.connect(self.face_tracker.submit_frame)

        # Wire tracker outputs — always connected, mode-checked inside handlers
        self.hand_tracker.annotated_frame.connect(self._on_hand_frame)
        self.pose_tracker.annotated_frame.connect(self._on_pose_frame)
        self.face_tracker.annotated_frame.connect(self._on_face_frame)
        self.hand_tracker.hands_detected.connect(self._on_hands)
        self.pose_tracker.pose_detected.connect(self._on_pose)
        self.face_tracker.face_detected.connect(self._on_face)

        # Raw frame fallback (while trackers spin up)
        self.camera.frame_ready.connect(self._on_raw_frame)
        self._got_annotated = False

    # ── Frame display ──────────────────────────────────────────────────────────

    def _show_frame(self, frame: np.ndarray):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        img = QImage(rgb.data, w, h, rgb.strides[0],
                     QImage.Format.Format_RGB888)
        # QImage wraps NumPy memory, so copy it before the local array dies.
        self._cam_label.set_frame(QPixmap.fromImage(img.copy()))

    def _on_raw_frame(self, frame: np.ndarray):
        if not self._got_annotated:
            self._show_frame(frame)

    def _on_hand_frame(self, frame: np.ndarray):
        if self._mode == "hands":
            self._got_annotated = True
            self._show_frame(frame)

    def _on_pose_frame(self, frame: np.ndarray):
        if self._mode == "body":
            self._got_annotated = True
            self._show_frame(frame)

    def _on_face_frame(self, frame: np.ndarray):
        if self._mode == "face":
            self._got_annotated = True
            self._show_frame(frame)

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    # ── Mode / Y-axis switches ─────────────────────────────────────────────────

    def _on_mode_changed(self, mode: str):
        self._mode = mode
        self._last_note_time.clear()
        labels = {"hands": "HANDS MODE", "body": "BODY MODE", "face": "FACE MODE"}
        self._mode_title.setText(f"CAMERA  — {labels.get(mode, mode.upper())}")

    def _on_y_axis_changed(self, y_axis: str):
        self._y_axis = y_axis

    # ── Note triggering ────────────────────────────────────────────────────────

    def _maybe_trigger(self, key: str, midi: int, vel: float,
                       rgb: tuple, movement: float) -> bool:
        now     = time.time()
        elapsed = now - self._last_note_time.get(key, 0.0)
        if movement > self._move_threshold or elapsed > self._min_interval:
            self.audio.trigger_async(midi, vel)
            self.piano_roll.add_note(midi, rgb, vel)
            self._last_note_time[key] = now
            return True
        return False

    def _on_hands(self, hands: list):
        if self._mode != "hands":
            return
        parts    = []
        y_norms  = []
        for hand in hands:
            midi, vel, rgb, y_norm = hand_to_note(hand)
            y_norms.append(y_norm)
            triggered = self._maybe_trigger(
                hand.handedness, midi, vel, rgb, hand.velocity)
            tag = " ✦" if triggered else ""
            parts.append(
                f"{hand.handedness}: x={hand.centroid[0]:.2f} "
                f"y={hand.centroid[1]:.2f} note={midi}{tag}"
            )
        if y_norms:
            self.controls.set_y_slider(self._y_axis,
                                       sum(y_norms) / len(y_norms))
        if hands:
            self._info_label.setText("  |  ".join(parts))
            self._status_label.setText(f"{len(hands)} hand(s)  ·  Y→{self._y_axis}")
        else:
            self._info_label.setText("No hands detected")
            self._status_label.setText(f"Waiting…  ·  Y→{self._y_axis}")

    def _on_face(self, face):
        if self._mode != "face":
            return
        if face is None:
            self._info_label.setText("No face detected")
            self._status_label.setText(f"Waiting for face…  ·  Y→{self._y_axis}")
            return
        midi, vel, rgb, y_norm = face_to_note(face)
        self.controls.set_y_slider(self._y_axis, y_norm)
        self._maybe_trigger("face", midi, vel, rgb, face.mouth_open)
        self._info_label.setText(
            f"mouth:{face.mouth_open:.2f}  "
            f"eyes L:{face.left_eye:.2f} R:{face.right_eye:.2f}  "
            f"brows L:{face.left_brow:.2f} R:{face.right_brow:.2f}  "
            f"tilt:{face.head_tilt:+.2f}"
        )
        self._status_label.setText(
            f"Face mode  ·  note={midi}  ·  Y→{self._y_axis}")

    def _on_pose(self, pose):
        if self._mode != "body":
            return
        parts   = []
        y_norms = []
        pairs   = [("Left",  pose.left_wrist,  pose.left_velocity),
                   ("Right", pose.right_wrist, pose.right_velocity)]
        for side, wrist, vel in pairs:
            if wrist is None:
                continue
            midi, v, rgb, y_norm = pose_to_note(wrist, vel, side)
            y_norms.append(y_norm)
            triggered = self._maybe_trigger(side, midi, v, rgb, vel)
            tag = " ✦" if triggered else ""
            parts.append(
                f"{side}: x={wrist[0]:.2f} y={wrist[1]:.2f} note={midi}{tag}"
            )
        if y_norms:
            self.controls.set_y_slider(self._y_axis,
                                       sum(y_norms) / len(y_norms))
        if parts:
            self._info_label.setText("  |  ".join(parts))
            self._status_label.setText(f"Body mode  ·  Y→{self._y_axis}")
        else:
            self._info_label.setText("No body detected")
            self._status_label.setText(f"Waiting for body…  ·  Y→{self._y_axis}")

    def _open_settings(self):
        dlg = SettingsDialog(
            camera_index=self.camera.camera_index,
            audio_index=getattr(self.audio, "device_index", 0) or 0,
            mirror=self.camera.mirror,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()

        # Mirror — takes effect on the next frame, no restart needed
        self.camera.mirror = v["mirror"]

        # Camera — restart thread with new index if changed
        if v["camera_index"] not in (-1, None) and v["camera_index"] != self.camera.camera_index:
            self.camera.stop()
            self.camera.camera_index = v["camera_index"]
            self.camera.start()

        # Audio — restart stream with new device if changed
        if v["audio_index"] not in (-1, None) and v["audio_index"] != getattr(self.audio, "device_index", None):
            self.audio.stop()
            self.audio.start(device_index=v["audio_index"])

    def closeEvent(self, event):
        self.camera.stop()
        self.hand_tracker.stop()
        self.pose_tracker.stop()
        self.face_tracker.stop()
        self.audio.stop()
        super().closeEvent(event)
