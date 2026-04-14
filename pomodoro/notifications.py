"""
Desktop notifications via notify-send (libnotify-bin, ships with Ubuntu).
Degrades gracefully when notify-send is absent.
"""
import logging
import subprocess

logger = logging.getLogger(__name__)


def send_notification(title: str, body: str, timeout_ms: int = 6000) -> None:
    """Fire-and-forget desktop notification. Never raises."""
    try:
        subprocess.Popen(
            [
                "notify-send",
                "--app-name=Pomodoro",
                "--icon=alarm-symbolic",
                f"--expire-time={timeout_ms}",
                title,
                body,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        logger.warning(
            "notify-send not found. Install it with: sudo apt install libnotify-bin"
        )
    except Exception as exc:
        logger.warning("Notification failed: %s", exc)
