"""
Main application window and system-tray integration.

Architecture
------------
* Tkinter runs on the main thread.
* pystray runs in a daemon thread (via Icon.run()).
* The 1-second heartbeat is driven by root.after() — everything that touches
  Tkinter state stays on the main thread.
* Sound and notifications run in short-lived daemon threads.
* Tray callbacks schedule work on the main thread via root.after(0, ...).
"""

import logging
import threading
import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageDraw

try:
    import pystray
    _PYSTRAY_AVAILABLE = True
except ImportError:
    _PYSTRAY_AVAILABLE = False

from .config import (
    COLOR_BG,
    COLOR_BTN_BG,
    COLOR_BTN_FG,
    COLOR_BTN_HOVER,
    COLOR_FG,
    COLOR_LONG_BREAK,
    COLOR_MUTED,
    COLOR_SHORT_BREAK,
    COLOR_WORK,
    Config,
)
from .notifications import send_notification
from .sound import SoundPlayer
from .timer_core import Phase, TimerCore

logger = logging.getLogger(__name__)

# ── Phase metadata ────────────────────────────────────────────────────────────

PHASE_COLOR = {
    Phase.WORK: COLOR_WORK,
    Phase.SHORT_BREAK: COLOR_SHORT_BREAK,
    Phase.LONG_BREAK: COLOR_LONG_BREAK,
}

PHASE_LABEL = {
    Phase.WORK: "Work",
    Phase.SHORT_BREAK: "Short Break",
    Phase.LONG_BREAK: "Long Break",
}

PHASE_COMPLETE_MSG = {
    Phase.WORK: ("Work session complete!", "Time to take a break."),
    Phase.SHORT_BREAK: ("Break over!", "Back to work!"),
    Phase.LONG_BREAK: ("Long break over!", "Start a fresh cycle!"),
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_tray_image(phase: Phase, size: int = 64) -> Image.Image:
    """Solid filled circle in the phase's accent colour."""
    color = PHASE_COLOR[phase]
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    m = 4
    draw.ellipse([m, m, size - m, size - m], fill=color)
    return img


def _fmt(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


# ── Main application ──────────────────────────────────────────────────────────

class PomodoroApp:
    """Top-level controller that owns the window, timer, tray, and audio."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.config = Config()
        self.sound = SoundPlayer()
        self.tray_icon = None
        self._running_label_job = None  # for the blinking dot cancel

        self.timer = TimerCore(
            config=self.config,
            on_phase_complete=self._on_phase_complete,
            on_tick=self._refresh_ui,
        )

        self._build_window()
        self._build_ui()
        self._refresh_ui()       # initial display
        self._start_tray()
        self._schedule_tick()    # begin 1-second heartbeat

    # ── Window ────────────────────────────────────────────────────────────────

    def _build_window(self) -> None:
        self.root.title("Pomodoro")
        self.root.configure(bg=COLOR_BG)
        self.root.geometry("340x400")
        self.root.resizable(False, False)
        # Hide to tray instead of quitting
        self.root.protocol("WM_DELETE_WINDOW", self._minimize_to_tray)

        # Center on screen
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"340x400+{sw // 2 - 170}+{sh // 2 - 200}")

    # ── UI layout ─────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        # Top accent stripe — colour changes with phase
        self.accent_bar = tk.Frame(self.root, height=5, bg=COLOR_WORK)
        self.accent_bar.pack(fill="x", side="top")

        # Content container
        body = tk.Frame(self.root, bg=COLOR_BG)
        body.pack(fill="both", expand=True, padx=28, pady=20)

        # Phase label
        self.phase_var = tk.StringVar(value="Work")
        self.phase_lbl = tk.Label(
            body,
            textvariable=self.phase_var,
            font=("Helvetica", 17, "bold"),
            fg=COLOR_WORK,
            bg=COLOR_BG,
        )
        self.phase_lbl.pack()

        # Session counter
        self.session_var = tk.StringVar(value=f"Session 1 of {self.config.sessions_before_long}")
        tk.Label(
            body,
            textvariable=self.session_var,
            font=("Helvetica", 11),
            fg=COLOR_MUTED,
            bg=COLOR_BG,
        ).pack(pady=(2, 0))

        # Timer display — large, monospaced digits
        self.timer_var = tk.StringVar(value="25:00")
        self.timer_lbl = tk.Label(
            body,
            textvariable=self.timer_var,
            font=("Helvetica", 76, "bold"),
            fg=COLOR_FG,
            bg=COLOR_BG,
        )
        self.timer_lbl.pack(pady=(14, 2))

        # Status dot (● Running  /  ⏸ Paused)
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(
            body,
            textvariable=self.status_var,
            font=("Helvetica", 10),
            fg=COLOR_MUTED,
            bg=COLOR_BG,
        ).pack(pady=(0, 18))

        # Control buttons
        btn_row = tk.Frame(body, bg=COLOR_BG)
        btn_row.pack()

        self.start_btn = self._btn(btn_row, "Start", self._toggle, width=9)
        self.start_btn.pack(side="left", padx=5)

        self._btn(btn_row, "Reset", self._reset, width=7).pack(side="left", padx=5)
        self._btn(btn_row, "⚙", self._open_settings, width=3).pack(side="left", padx=5)

    def _btn(self, parent, text: str, cmd, width: int = 8) -> tk.Button:
        b = tk.Button(
            parent,
            text=text,
            command=cmd,
            font=("Helvetica", 11),
            fg=COLOR_BTN_FG,
            bg=COLOR_BTN_BG,
            activebackground=COLOR_BTN_HOVER,
            activeforeground=COLOR_BTN_FG,
            relief="flat",
            cursor="hand2",
            width=width,
            pady=7,
            bd=0,
        )
        b.bind("<Enter>", lambda _e: b.config(bg=COLOR_BTN_HOVER))
        b.bind("<Leave>", lambda _e: b.config(bg=COLOR_BTN_BG))
        return b

    # ── Tick heartbeat ────────────────────────────────────────────────────────

    def _schedule_tick(self) -> None:
        self.root.after(1000, self._do_tick)

    def _do_tick(self) -> None:
        self.timer.tick()
        self._schedule_tick()

    # ── Timer controls ────────────────────────────────────────────────────────

    def _toggle(self) -> None:
        if self.timer.running:
            self.timer.pause()
            self.start_btn.config(text="Start")
        else:
            self.timer.start()
            self.start_btn.config(text="Pause")
        self._refresh_ui()

    def _reset(self) -> None:
        self.timer.reset()
        self.start_btn.config(text="Start")

    # ── Phase callbacks (called from timer, always on main thread) ────────────

    def _on_phase_complete(self, phase: Phase, session: int) -> None:
        self.sound.play_alarm()
        title, body = PHASE_COMPLETE_MSG[phase]
        send_notification(title, body)

    # ── UI refresh ────────────────────────────────────────────────────────────

    def _refresh_ui(self) -> None:
        phase = self.timer.phase
        secs = self.timer.seconds_remaining
        session = self.timer.session
        total = self.config.sessions_before_long
        color = PHASE_COLOR[phase]
        label = PHASE_LABEL[phase]

        # Timer digits
        self.timer_var.set(_fmt(secs))

        # Phase & session text
        self.phase_var.set(label)
        self.phase_lbl.config(fg=color)

        if phase == Phase.WORK:
            self.session_var.set(f"Session {session} of {total}")
        else:
            self.session_var.set("Take a break  ☕" if phase == Phase.SHORT_BREAK else "Long break  🌿")

        # Running status
        self.status_var.set("● Running" if self.timer.running else "Ready" if secs == self.timer._phase_duration(phase) else "⏸ Paused")

        # Accent stripe
        self.accent_bar.config(bg=color)

        # Window title shows countdown
        self.root.title(f"Pomodoro  {_fmt(secs)} — {label}")

        # Tray
        self._update_tray(phase, label)

    # ── System tray ───────────────────────────────────────────────────────────

    def _start_tray(self) -> None:
        if not _PYSTRAY_AVAILABLE:
            logger.warning("pystray not installed — tray icon disabled.")
            return

        try:
            menu = pystray.Menu(
                pystray.MenuItem("Show window", self._tray_show, default=True),
                pystray.MenuItem("Start / Pause", self._tray_toggle),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", self._tray_quit),
            )
            self.tray_icon = pystray.Icon(
                name="pomodoro",
                icon=_make_tray_image(Phase.WORK),
                title="Pomodoro — Work",
                menu=menu,
            )
            threading.Thread(target=self.tray_icon.run, daemon=True, name="tray").start()
        except Exception as exc:
            logger.warning("Tray icon unavailable: %s", exc)
            self.tray_icon = None

    def _update_tray(self, phase: Phase, label: str) -> None:
        if self.tray_icon is None:
            return
        try:
            self.tray_icon.icon = _make_tray_image(phase)
            self.tray_icon.title = f"Pomodoro — {label}"
        except Exception:
            pass  # tray may not be running yet

    # Tray callbacks — always schedule onto the main thread
    def _tray_show(self, icon=None, item=None) -> None:
        self.root.after(0, self._show_window)

    def _tray_toggle(self, icon=None, item=None) -> None:
        self.root.after(0, self._toggle)

    def _tray_quit(self, icon=None, item=None) -> None:
        self.root.after(0, self._quit)

    # ── Window management ─────────────────────────────────────────────────────

    def _minimize_to_tray(self) -> None:
        self.root.withdraw()

    def _show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit(self) -> None:
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()

    # ── Settings dialog ───────────────────────────────────────────────────────

    def _open_settings(self) -> None:
        SettingsDialog(self.root, self.config, self._apply_settings)

    def _apply_settings(self, new_cfg: Config) -> None:
        self.config = new_cfg
        self.timer.config = new_cfg
        self.timer.reset()
        self.start_btn.config(text="Start")


# ── Settings dialog ───────────────────────────────────────────────────────────

class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, config: Config, on_save) -> None:
        super().__init__(parent)
        self.config = config
        self.on_save = on_save

        self.title("Settings")
        self.configure(bg=COLOR_BG)
        self.resizable(False, False)
        self.grab_set()  # modal

        # Position near parent
        px, py = parent.winfo_x(), parent.winfo_y()
        self.geometry(f"280x270+{px + 30}+{py + 55}")

        self._build()

    def _build(self) -> None:
        tk.Label(
            self, text="Settings",
            font=("Helvetica", 14, "bold"),
            fg=COLOR_FG, bg=COLOR_BG,
        ).pack(pady=(18, 10))

        grid = tk.Frame(self, bg=COLOR_BG)
        grid.pack(padx=24, fill="x")

        self._work_var = self._row(grid, "Work duration (min)", self.config.work_minutes, 0)
        self._short_var = self._row(grid, "Short break (min)", self.config.short_break_minutes, 1)
        self._long_var = self._row(grid, "Long break (min)", self.config.long_break_minutes, 2)
        self._sessions_var = self._row(grid, "Sessions per cycle", self.config.sessions_before_long, 3)

        btn_row = tk.Frame(self, bg=COLOR_BG)
        btn_row.pack(pady=20)

        for text, cmd, bg in [
            ("Cancel", self.destroy, COLOR_BTN_BG),
            ("Save", self._save, COLOR_WORK),
        ]:
            tk.Button(
                btn_row, text=text, command=cmd,
                font=("Helvetica", 10), fg=COLOR_BTN_FG, bg=bg,
                relief="flat", width=9, pady=5, cursor="hand2",
            ).pack(side="left", padx=6)

    def _row(self, parent, label: str, default: int, row: int) -> tk.IntVar:
        tk.Label(
            parent, text=label,
            font=("Helvetica", 10), fg=COLOR_FG, bg=COLOR_BG, anchor="w",
        ).grid(row=row, column=0, sticky="w", pady=5)

        var = tk.IntVar(value=default)
        tk.Spinbox(
            parent, from_=1, to=240, textvariable=var, width=5,
            bg=COLOR_BTN_BG, fg=COLOR_FG,
            buttonbackground=COLOR_BTN_BG, insertbackground=COLOR_FG,
            relief="flat", font=("Helvetica", 10),
        ).grid(row=row, column=1, padx=(12, 0), pady=5)
        return var

    def _save(self) -> None:
        try:
            cfg = Config(
                work_minutes=max(1, self._work_var.get()),
                short_break_minutes=max(1, self._short_var.get()),
                long_break_minutes=max(1, self._long_var.get()),
                sessions_before_long=max(1, self._sessions_var.get()),
            )
        except tk.TclError:
            return  # invalid spinbox value — ignore
        self.on_save(cfg)
        self.destroy()
