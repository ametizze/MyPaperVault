"""Optional clipboard support that fails gracefully.

`pyperclip` is an optional dependency. If it is not installed or no clipboard
backend is available (common on headless servers), every function reports a
clear status instead of raising.

Security note: the system clipboard is shared with other applications. We warn
the user and attempt to clear the clipboard after a configurable delay.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

try:  # pragma: no cover - import availability is environment-specific
    import pyperclip

    _PYPERCLIP_AVAILABLE = True
except Exception:  # pragma: no cover
    pyperclip = None  # type: ignore[assignment]
    _PYPERCLIP_AVAILABLE = False

DEFAULT_CLEAR_DELAY = 20  # seconds

WARNING_MESSAGE = (
    "Warning: the clipboard may be readable by other applications. "
    "The clipboard will be cleared automatically."
)

UNAVAILABLE_MESSAGE = (
    "Clipboard support is unavailable. Install 'pyperclip' and a clipboard "
    "backend, or copy the value manually."
)


@dataclass
class ClipboardResult:
    """Outcome of a clipboard operation."""

    ok: bool
    message: str


def is_available() -> bool:
    """Return True if a working clipboard backend appears to be present."""
    if not _PYPERCLIP_AVAILABLE:
        return False
    try:
        # `paste` is the cheapest reliable availability probe.
        pyperclip.paste()
        return True
    except Exception:
        return False


def copy(text: str, clear_after: int | None = DEFAULT_CLEAR_DELAY) -> ClipboardResult:
    """Copy `text` to the clipboard and schedule it to be cleared.

    If `clear_after` is a positive number of seconds, a background timer clears
    the clipboard (only if it still holds the same value we wrote).
    """
    if not is_available():
        return ClipboardResult(ok=False, message=UNAVAILABLE_MESSAGE)

    try:
        pyperclip.copy(text)
    except Exception:
        return ClipboardResult(ok=False, message=UNAVAILABLE_MESSAGE)

    if clear_after and clear_after > 0:
        _schedule_clear(text, clear_after)
        message = f"{WARNING_MESSAGE} (clearing in {clear_after}s)"
    else:
        message = WARNING_MESSAGE
    return ClipboardResult(ok=True, message=message)


def clear() -> ClipboardResult:
    """Clear the clipboard immediately."""
    if not is_available():
        return ClipboardResult(ok=False, message=UNAVAILABLE_MESSAGE)
    try:
        pyperclip.copy("")
        return ClipboardResult(ok=True, message="Clipboard cleared.")
    except Exception:
        return ClipboardResult(ok=False, message=UNAVAILABLE_MESSAGE)


def _schedule_clear(expected: str, delay: int) -> None:
    """Start a daemon timer that clears the clipboard after `delay` seconds.

    It only clears if the clipboard still contains the value we wrote, so we do
    not wipe something the user copied in the meantime.
    """

    def _do_clear() -> None:  # pragma: no cover - timing dependent
        try:
            if pyperclip.paste() == expected:
                pyperclip.copy("")
        except Exception:
            pass

    timer = threading.Timer(delay, _do_clear)
    timer.daemon = True
    timer.start()
