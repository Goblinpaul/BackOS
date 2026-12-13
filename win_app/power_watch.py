"""Redesign 07 (auto-conexao): the PC's resume from sleep wakes the links at once, as the Mac's
NSWorkspaceDidWakeNotification does (mac_app/screen_watch.py). Windows broadcasts WM_POWERBROADCAST
to every top-level window; Qt hands it to a native event filter before any window sees it."""

import ctypes
import logging

LOGGER = logging.getLogger(__name__)

WM_POWERBROADCAST = 0x0218
PBT_APMRESUMESUSPEND = 0x0007       # the user woke it
PBT_APMRESUMEAUTOMATIC = 0x0012     # any resume, the user's or a timer's
RESUMES = frozenset((PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC))


def is_resume(message: int, wparam: int) -> bool:
    return message == WM_POWERBROADCAST and wparam in RESUMES


class _MSG(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint), ("wParam", ctypes.c_size_t),
                ("lParam", ctypes.c_ssize_t), ("time", ctypes.c_ulong), ("x", ctypes.c_long),
                ("y", ctypes.c_long)]


def read_message(address):
    """(message, wParam) of the MSG at `address`, or None."""
    try:
        msg = _MSG.from_address(int(address))
    except (TypeError, ValueError, OverflowError):
        return None
    return msg.message, msg.wParam


def make_filter(on_resume, *, reader=read_message):
    """A QAbstractNativeEventFilter that calls `on_resume` on a resume; never consumes the
    message, so Windows and Qt still see it. None off Windows or without Qt."""
    try:
        from PySide6.QtCore import QAbstractNativeEventFilter
    except ImportError:
        return None

    class PowerFilter(QAbstractNativeEventFilter):
        def nativeEventFilter(self, event_type, message):
            try:
                if bytes(event_type) == b"windows_generic_MSG":
                    read = reader(message)
                    # Every top-level window gets the broadcast; waking twice is harmless (idempotent).
                    if read is not None and is_resume(*read):
                        on_resume()
            except Exception:
                LOGGER.exception("Power filter failed")
            return False, 0

    return PowerFilter()
