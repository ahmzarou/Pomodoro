"""
Pure timer state-machine — no UI, no threading.

Driven externally by a 1-second heartbeat (e.g. Tkinter's after()).
"""
from enum import Enum, auto
from typing import Callable

from .config import Config


class Phase(Enum):
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()


class TimerCore:
    def __init__(
        self,
        config: Config,
        on_phase_complete: Callable,
        on_tick: Callable,
    ) -> None:
        self.config = config
        self.on_phase_complete = on_phase_complete
        self.on_tick = on_tick

        self.phase: Phase = Phase.WORK
        self.session: int = 1
        self.running: bool = False
        self.seconds_remaining: int = config.work_minutes * 60

    # ── Public controls ───────────────────────────────────────────────────────

    def start(self) -> None:
        self.running = True

    def pause(self) -> None:
        self.running = False

    def reset(self) -> None:
        """Reset to the very beginning of a fresh Pomodoro cycle."""
        self.running = False
        self.phase = Phase.WORK
        self.session = 1
        self.seconds_remaining = self.config.work_minutes * 60
        self.on_tick()

    def tick(self) -> None:
        """Called once per second by the scheduler. No-op when paused."""
        if not self.running:
            return

        self.seconds_remaining -= 1

        if self.seconds_remaining <= 0:
            # Notify listeners *before* advancing so they see the phase that ended.
            self.on_phase_complete(self.phase, self.session)
            self._advance_phase()
        else:
            self.on_tick()

    # ── Internal ──────────────────────────────────────────────────────────────

    def _phase_duration(self, phase: Phase) -> int:
        if phase == Phase.WORK:
            return self.config.work_minutes * 60
        elif phase == Phase.SHORT_BREAK:
            return self.config.short_break_minutes * 60
        else:
            return self.config.long_break_minutes * 60

    def _advance_phase(self) -> None:
        """Determine next phase, update state, and notify UI."""
        if self.phase == Phase.WORK:
            if self.session >= self.config.sessions_before_long:
                self.phase = Phase.LONG_BREAK
            else:
                self.phase = Phase.SHORT_BREAK
        elif self.phase == Phase.SHORT_BREAK:
            self.session += 1
            self.phase = Phase.WORK
        else:  # LONG_BREAK
            self.session = 1
            self.phase = Phase.WORK

        self.seconds_remaining = self._phase_duration(self.phase)
        self.on_tick()
