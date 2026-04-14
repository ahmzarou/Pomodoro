#!/usr/bin/env python3
"""
Pomodoro Timer — Ubuntu desktop application
Run with:  python main.py
"""
import logging
import tkinter as tk

from pomodoro.ui import PomodoroApp

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s  %(name)s  %(message)s",
)


def main() -> None:
    root = tk.Tk()
    PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
