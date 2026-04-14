"""
Alarm sound management.

Generates a triple-beep WAV on first run (no bundled audio needed),
then plays it with pygame. Degrades silently when pygame is unavailable.
"""
import logging
import math
import os
import struct
import threading
import wave

logger = logging.getLogger(__name__)

_ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
_BEEP_FILE = os.path.join(_ASSETS_DIR, "alarm.wav")

# Alarm parameters
_SAMPLE_RATE = 44_100
_FREQUENCY = 880      # A5 — clearly audible
_BEEP_DURATION = 0.18  # seconds per beep
_PAUSE_DURATION = 0.10  # silence between beeps
_N_BEEPS = 3
_FADE_SAMPLES = 400   # linear fade-in / fade-out length


def _generate_alarm() -> None:
    """Write a synthesised triple-beep to assets/alarm.wav."""
    os.makedirs(_ASSETS_DIR, exist_ok=True)

    n_beep = int(_SAMPLE_RATE * _BEEP_DURATION)
    n_pause = int(_SAMPLE_RATE * _PAUSE_DURATION)

    with wave.open(_BEEP_FILE, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(_SAMPLE_RATE)

        for b in range(_N_BEEPS):
            for i in range(n_beep):
                t = i / _SAMPLE_RATE
                sample = int(32_767 * math.sin(2 * math.pi * _FREQUENCY * t))
                # Soft fade in/out to avoid clicks
                fade = min(i, n_beep - i, _FADE_SAMPLES) / _FADE_SAMPLES
                wf.writeframes(struct.pack("<h", int(sample * fade)))

            if b < _N_BEEPS - 1:
                silence = struct.pack("<h", 0) * n_pause
                wf.writeframes(silence)


def _ensure_alarm() -> None:
    if not os.path.exists(_BEEP_FILE):
        _generate_alarm()


class SoundPlayer:
    """Wraps pygame.mixer; safe to create even when pygame is missing."""

    def __init__(self) -> None:
        self._mixer = None
        self._pygame = None
        self._init()

    def _init(self) -> None:
        try:
            import pygame  # noqa: PLC0415
            pygame.mixer.init(frequency=_SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self._pygame = pygame
            self._mixer = pygame.mixer
            logger.debug("pygame mixer initialised.")
        except ImportError:
            logger.warning("pygame not installed — sound disabled.")
        except Exception as exc:
            logger.warning("pygame mixer init failed: %s", exc)

    def play_alarm(self) -> None:
        """Play the alarm in a daemon thread so the UI is never blocked."""
        if self._mixer is None:
            return

        def _play() -> None:
            try:
                _ensure_alarm()
                sound = self._mixer.Sound(_BEEP_FILE)
                sound.play()
                # Block the daemon thread until playback finishes
                import time  # noqa: PLC0415
                time.sleep(sound.get_length() + 0.15)
            except Exception as exc:
                logger.warning("Sound playback error: %s", exc)

        threading.Thread(target=_play, daemon=True).start()
