"""
Default settings and UI colour palette (Catppuccin-Mocha inspired).
"""
from dataclasses import dataclass

# ── Defaults ──────────────────────────────────────────────────────────────────

DEFAULT_WORK_MINUTES = 25
DEFAULT_SHORT_BREAK_MINUTES = 5
DEFAULT_LONG_BREAK_MINUTES = 15
DEFAULT_SESSIONS = 4


@dataclass
class Config:
    work_minutes: int = DEFAULT_WORK_MINUTES
    short_break_minutes: int = DEFAULT_SHORT_BREAK_MINUTES
    long_break_minutes: int = DEFAULT_LONG_BREAK_MINUTES
    sessions_before_long: int = DEFAULT_SESSIONS


# ── Colours ───────────────────────────────────────────────────────────────────

COLOR_BG = "#1e1e2e"
COLOR_FG = "#cdd6f4"
COLOR_MUTED = "#585b70"
COLOR_BTN_BG = "#313244"
COLOR_BTN_FG = "#cdd6f4"
COLOR_BTN_HOVER = "#45475a"

# Phase accent colours
COLOR_WORK = "#f38ba8"        # Catppuccin Red (Pomodoro / tomato feel)
COLOR_SHORT_BREAK = "#a6e3a1"  # Catppuccin Green
COLOR_LONG_BREAK = "#89b4fa"   # Catppuccin Blue
