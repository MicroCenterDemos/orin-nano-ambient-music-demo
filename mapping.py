"""Convert hand / pose / face tracking data to musical parameters."""
import math

# Two-octave pentatonic ranges per side
LEFT_SCALE  = [48, 50, 52, 55, 57, 60, 62, 64, 67, 69]  # C3–A4  (bass)
RIGHT_SCALE = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81]  # C4–A5  (melody)

# Three-octave pentatonic for face (wide head sweep)
FACE_SCALE  = [48, 50, 52, 55, 57, 60, 62, 64, 67, 69, 72, 74, 76]  # C3–E5

LEFT_RGB  = (255, 140, 40)   # warm orange
RIGHT_RGB = (60,  170, 255)  # cool blue
FACE_RGB  = (200, 120, 255)  # purple

Y_AXIS_VOLUME     = "volume"
Y_AXIS_REVERB     = "reverb"
Y_AXIS_BRIGHTNESS = "brightness"
Y_AXIS_DELAY      = "delay"


def _pick_note(scale: list, cx: float) -> int:
    idx = int(cx * len(scale))
    return scale[max(0, min(len(scale) - 1, idx))]


def _hand_openness(lms: list) -> float:
    """0=fist, 1=fully spread. Fingertip spread relative to palm size."""
    # Palm size: wrist (0) → middle-finger MCP (9)
    palm = math.hypot(lms[9][0] - lms[0][0], lms[9][1] - lms[0][1]) + 1e-6
    # Average distance from palm centre (lm 9) to each fingertip
    spread = sum(
        math.hypot(lms[t][0] - lms[9][0], lms[t][1] - lms[9][1])
        for t in (4, 8, 12, 16, 20)
    ) / 5
    return min(1.0, max(0.0, spread / (palm * 1.6)))


def hand_to_note(hand) -> tuple:
    """
    Returns (midi, velocity, rgb, y_norm).
    X → pitch across pentatonic scale.
    Velocity → hand openness (fist=quiet, spread fingers=loud).
    y_norm (0=bottom, 1=top) → caller routes to the active Y-axis slider.
    """
    scale = RIGHT_SCALE if hand.handedness == "Right" else LEFT_SCALE
    rgb   = RIGHT_RGB   if hand.handedness == "Right" else LEFT_RGB
    midi  = _pick_note(scale, hand.centroid[0])
    vel   = 0.1 + _hand_openness(hand.landmarks) * 0.9
    y_norm = 1.0 - hand.centroid[1]
    return midi, vel, rgb, y_norm


def pose_to_note(wrist_xy: tuple, velocity: float, side: str) -> tuple:
    """
    Returns (midi, velocity, rgb, y_norm).
    Same contract as hand_to_note.
    """
    scale  = LEFT_SCALE  if side == "Left"  else RIGHT_SCALE
    rgb    = LEFT_RGB    if side == "Left"  else RIGHT_RGB
    midi   = _pick_note(scale, wrist_xy[0])
    vel    = min(1.0, 0.3 + velocity * 4.0)
    y_norm = 1.0 - wrist_xy[1]
    return midi, vel, rgb, y_norm


def face_to_note(face) -> tuple:
    """
    Returns (midi, velocity, rgb, y_norm).
    Head X → pitch across wide pentatonic range.
    Mouth openness → velocity (open wide = louder strike).
    Head Y → y_norm for Y-axis routing.
    """
    midi   = _pick_note(FACE_SCALE, face.head_x)
    vel    = min(1.0, 0.15 + face.mouth_open * 0.85)
    y_norm = 1.0 - face.head_y
    return midi, vel, FACE_RGB, y_norm
