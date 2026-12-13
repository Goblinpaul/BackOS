"""WindowsOS, PC side: lock state, locking the workstation, and keeping the PC awake while a peer drives it.
Everything is a no-op off Windows (the same app also runs on Linux)."""

import ctypes
import logging
import sys

LOGGER = logging.getLogger(__name__)

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def is_locked():
    if sys.platform != "win32":
        return None
    import unlock_win
    return unlock_win.is_locked()


def lock_screen() -> None:
    if sys.platform == "win32" and not ctypes.windll.user32.LockWorkStation():
        raise OSError("LockWorkStation failed")


def keep_awake(on: bool) -> None:
    """Per thread: call it on the GUI thread, which lives as long as the app."""
    if sys.platform != "win32":
        return
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if on else 0)
    set_state = ctypes.windll.kernel32.SetThreadExecutionState
    set_state.argtypes = [ctypes.c_uint32]
    set_state.restype = ctypes.c_uint32
    if not set_state(flags):
        LOGGER.warning("SetThreadExecutionState failed")
