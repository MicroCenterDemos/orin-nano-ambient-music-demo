"""Bell tone synthesis and audio playback engine."""
import sys
import threading
import numpy as np
import sounddevice as sd
import pedalboard

SAMPLE_RATE = 48000
CHANNELS = 2
BLOCK_SIZE = 512


_SKIP_NAMES = ("APE", "dmix", "sysdefault", "null", "pulse", "jack", "demixer")


def _usable_outputs():
    """Yield (index, dev) for ALSA stereo outputs, skipping internal DSP devices."""
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_output_channels"] < 2 or dev["hostapi"] != 0:
            continue
        if any(s in dev["name"] for s in _SKIP_NAMES):
            continue
        yield i, dev


def _find_output_device() -> int | None:
    """Prefer USB audio; fall back to first usable non-APE ALSA output."""
    candidates = list(_usable_outputs())
    # USB first
    for i, dev in candidates:
        if "USB" in dev["name"] or "usb" in dev["name"]:
            return i
    # Anything else
    return candidates[0][0] if candidates else None


class BellNote:
    def __init__(self, audio: np.ndarray):
        self.audio = audio  # (N, 2) float32
        self.pos = 0

    @property
    def done(self):
        return self.pos >= len(self.audio)

    def read(self, n: int) -> np.ndarray:
        chunk = self.audio[self.pos:self.pos + n]
        self.pos += n
        if len(chunk) < n:
            pad = np.zeros((n - len(chunk), CHANNELS), dtype=np.float32)
            chunk = np.vstack([chunk, pad]) if len(chunk) > 0 else pad
        return chunk


class AudioEngine:
    def __init__(self):
        self._notes: list = []
        self._lock = threading.Lock()
        self._stream = None
        # Bell / effects params
        self.reverb_size = 0.75
        self.reverb_wet = 0.5
        self.delay_seconds = 0.35
        self.delay_feedback = 0.35
        self.tone_brightness = 0.6
        self.master_volume = 0.2
        # Mute
        self.muted = False
        # Drone oscillator
        self.drone_enabled = False
        self.drone_midi    = 36     # C2
        self.drone_volume  = 0.125
        self.drone_mod_rate  = 0.15  # LFO Hz
        self.drone_mod_depth = 0.15  # 0–1; at 1.0 = ±1 octave pitch swing
        self._drone_phase  = 0.0
        self._lfo_phase    = 0.0

    def render_note(self, midi_note: int, velocity: float = 0.7,
                    brightness: float | None = None,
                    reverb_wet: float | None = None) -> np.ndarray:
        """Pre-render a bell tone with effects. Per-note overrides take precedence."""
        sr = SAMPLE_RATE
        duration = 7.0
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
        b = brightness if brightness is not None else self.tone_brightness
        r_wet = reverb_wet if reverb_wet is not None else self.reverb_wet

        # Inharmonic partials characteristic of metal bells
        wave = (
            np.sin(2 * np.pi * freq * t) * 1.0
            + np.sin(2 * np.pi * freq * 2.756 * t) * 0.45 * b
            + np.sin(2 * np.pi * freq * 5.404 * t) * 0.20 * b
            + np.sin(2 * np.pi * freq * 8.933 * t) * 0.08 * b
            + np.sin(2 * np.pi * freq * 13.34 * t) * 0.04 * b
        )

        attack = int(0.004 * sr)
        env = np.exp(-t * 0.9)
        env[:attack] = np.linspace(0, 1, attack)
        wave = wave * env * velocity * 0.25

        pan = float(np.random.uniform(-0.25, 0.25))
        left = wave * min(1.0, 1.0 - pan)
        right = wave * min(1.0, 1.0 + pan)
        audio = np.column_stack([left, right]).astype(np.float32)

        board = pedalboard.Pedalboard([
            pedalboard.Reverb(
                room_size=self.reverb_size,
                wet_level=r_wet,
                dry_level=max(0.0, 1.0 - r_wet * 0.5),
                damping=0.5,
            ),
            pedalboard.Delay(
                delay_seconds=self.delay_seconds,
                feedback=self.delay_feedback,
                mix=0.3,
            ),
        ])
        processed = board.process(audio, sr)
        return processed.astype(np.float32)

    def trigger_async(self, midi_note: int, velocity: float = 0.7,
                      brightness: float | None = None,
                      reverb_wet: float | None = None):
        """Non-blocking note trigger — renders in background thread."""
        def _render_and_queue():
            audio = self.render_note(midi_note, velocity, brightness, reverb_wet)
            with self._lock:
                self._notes.append(BellNote(audio))

        threading.Thread(target=_render_and_queue, daemon=True).start()

    def _callback(self, outdata, frames, time_info, status):
        if self.muted:
            outdata[:] = 0.0
            return

        mixed = np.zeros((frames, CHANNELS), dtype=np.float32)

        # Bell notes
        with self._lock:
            for note in self._notes:
                mixed += note.read(frames)
            self._notes = [n for n in self._notes if not n.done]

        # Drone oscillator
        if self.drone_enabled:
            root_freq = 440.0 * (2.0 ** ((self.drone_midi - 69) / 12.0))

            # LFO accumulates phase per-sample
            lfo_inc = 2.0 * np.pi * self.drone_mod_rate / SAMPLE_RATE
            lfo_phases = self._lfo_phase + np.arange(1, frames + 1) * lfo_inc
            self._lfo_phase = float(lfo_phases[-1] % (2.0 * np.pi))
            lfo = np.sin(lfo_phases)                     # -1 … +1

            # Pitch modulation — depth 0=none, 1=±1 octave
            freqs = root_freq * (2.0 ** (lfo * self.drone_mod_depth))

            # Phase accumulation for variable-frequency oscillator
            phase_incs = 2.0 * np.pi * freqs / SAMPLE_RATE
            phases = self._drone_phase + np.cumsum(phase_incs)
            self._drone_phase = float(phases[-1] % (2.0 * np.pi))

            # Warm harmonics (octave + fifth)
            wave = (
                np.sin(phases) * 0.60
                + np.sin(phases * 2) * 0.25
                + np.sin(phases * 3) * 0.08
            ).astype(np.float32)

            # Tremolo scales with mod depth too
            tremolo = (1.0 - self.drone_mod_depth * 0.2
                       + self.drone_mod_depth * 0.2 * np.sin(lfo_phases * 0.5)
                       ).astype(np.float32)
            wave *= tremolo * self.drone_volume

            mixed += np.column_stack([wave, wave])

        outdata[:] = np.tanh(mixed * self.master_volume)

    def start(self, device_index: int | None = None):
        if device_index is not None:
            self.device_index = device_index
        elif not hasattr(self, "device_index") or self.device_index is None:
            self.device_index = _find_output_device()
        try:
            self._stream = self._open_stream(self.device_index)
        except Exception as exc:
            if self.device_index is None:
                raise
            # The chosen device can be busy (held by the desktop sound server) or
            # not support 48 kHz. Fall back to the system default output.
            print(f"Audio device {self.device_index} could not be opened ({exc}); "
                  "using the system default output instead.", file=sys.stderr)
            self.device_index = None
            self._stream = self._open_stream(None)

    def _open_stream(self, device):
        stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            blocksize=BLOCK_SIZE,
            device=device,
            callback=self._callback,
        )
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
        return stream

    def stop(self):
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
