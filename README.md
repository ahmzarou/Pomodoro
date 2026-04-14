# Pomodoro Timer

A lightweight, native-feeling Pomodoro timer for Ubuntu 22.04+ built with
Python (Tkinter + pystray + pygame).

## Features

| Feature | Detail |
|---------|--------|
| Pomodoro cycle | 25 min work → 5 min short break × 4 → 15 min long break |
| Customisable durations | Work / Short Break / Long Break / sessions per cycle |
| Phase display | Colour-coded label + session counter |
| Desktop notifications | Via `notify-send` (libnotify) |
| Alarm sound | Synthesised triple-beep (generated on first run, saved to `assets/alarm.wav`) |
| System tray | Phase-colour icon; Start/Pause/Quit without opening the window |
| Minimize to tray | Closing the window hides it; use tray → *Show window* to restore |

## Requirements

### System packages

```bash
sudo apt install python3-tk libnotify-bin
```

> **GNOME Shell tray icon** — Ubuntu 22.04+ uses GNOME Shell which removes the
> classic system tray by default. Install the
> [AppIndicator and KStatusNotifierItem Support](https://extensions.gnome.org/extension/615/appindicator-support/)
> extension (via the GNOME Extensions app or `gnome-shell-extension-appindicator`
> package) so the tray icon appears.
>
> ```bash
> sudo apt install gnome-shell-extension-appindicator
> # Then log out and back in, and enable the extension in GNOME Extensions.
> ```

### Python packages

```bash
pip install -r requirements.txt
```

Or in a virtual environment (recommended):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running

```bash
python main.py
```

## Project layout

```
Pomodoro/
├── main.py                  # Entry point
├── requirements.txt
├── assets/
│   └── alarm.wav            # Auto-generated on first run
└── pomodoro/
    ├── config.py            # Defaults & colour palette
    ├── timer_core.py        # Phase state machine (no UI)
    ├── sound.py             # Alarm synthesis & playback
    ├── notifications.py     # notify-send wrapper
    └── ui.py                # Tkinter window + pystray tray
```

## Usage

- **Start / Pause** — toggle the countdown
- **Reset** — restart the entire cycle (Work, Session 1)
- **⚙** — open Settings to customise durations
- **System tray** → *Start / Pause* or *Quit* without opening the window
- Closing the window minimises to tray; to exit fully use tray → *Quit*
