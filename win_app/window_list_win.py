"""WindowsOS 1.1: the windows a capture can pick in Window mode, read-only.

EnumWindows walks the top-level windows front to back; a window counts when it is visible, not
minimised, not cloaked (other virtual desktops, suspended UWP), not a tool window and not ours (the
capture's own overlay). Its rectangle is DWMWA_EXTENDED_FRAME_BOUNDS: the visible frame without the
invisible resize border GetWindowRect adds on Windows 10/11. Nothing is sent to any window, no
PrintWindow: the capture cuts the frame it froze. Titles stay in memory, never logged.
"""

import ctypes
import os
from ctypes import wintypes

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
MIN_SIDE = 8


def eligible(info, own_pid):
    """Whether a window described by `info` (dict from describe()) is offered in Window mode."""
    if not info["visible"] or info["iconic"] or info["cloaked"] or info["pid"] == own_pid:
        return False
    exstyle = info["exstyle"]
    if exstyle & WS_EX_TOOLWINDOW and not exstyle & WS_EX_APPWINDOW:
        return False
    if exstyle & WS_EX_NOACTIVATE and not exstyle & WS_EX_APPWINDOW:
        return False
    left, top, right, bottom = info["rect"]
    return right - left >= MIN_SIDE and bottom - top >= MIN_SIDE


def window_at(windows, point):
    """The front-most window (list front to back) whose rectangle holds `point`; None over the
    desktop. Rectangles and point in the same space (physical pixels)."""
    x, y = point
    for window in windows:
        left, top, right, bottom = window["rect"]
        if left <= x < right and top <= y < bottom:
            return window
    return None


def to_view(rect, screens):
    """A physical-pixel rectangle as view points of the screen holding its centre: `screens` is a
    list of (physical (left, top, width, height), logical (x, y), ratio). None off every screen.
    Mixed DPI: the rectangle is converted with that one screen's ratio (a window straddling two
    screens of different scale comes out right on the screen holding its centre only)."""
    left, top, right, bottom = rect
    cx, cy = (left + right) / 2, (top + bottom) / 2
    for (sx, sy, sw, sh), (lx, ly), ratio in screens:
        if sx <= cx < sx + sw and sy <= cy < sy + sh:
            return (lx + (left - sx) / ratio, ly + (top - sy) / ratio,
                    (right - left) / ratio, (bottom - top) / ratio)
    return None


if os.name == "nt":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _dwmapi = ctypes.WinDLL("dwmapi")
    _ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = (_ENUM, wintypes.LPARAM)
    _user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    _user32.IsIconic.argtypes = (wintypes.HWND,)
    _user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    _user32.GetWindowLongW.restype = ctypes.c_long
    _user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    _user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    _user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    _user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _dwmapi.DwmGetWindowAttribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)

    def _frame(hwnd):
        rect = wintypes.RECT()
        if _dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect),
                                         ctypes.sizeof(rect)) != 0:
            if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return 0, 0, 0, 0
        return rect.left, rect.top, rect.right, rect.bottom

    def _cloaked(hwnd):
        value = wintypes.DWORD()
        result = _dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(value), ctypes.sizeof(value))
        return result == 0 and value.value != 0

    def describe(hwnd):
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        length = _user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, title, length + 1)
        return {"hwnd": int(hwnd or 0), "pid": pid.value, "title": title.value,
                "visible": bool(_user32.IsWindowVisible(hwnd)), "iconic": bool(_user32.IsIconic(hwnd)),
                "cloaked": _cloaked(hwnd), "exstyle": _user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF,
                "rect": _frame(hwnd)}

    def windows(own_pid=None):
        """The eligible top-level windows, front to back, rectangles in physical pixels."""
        own_pid = os.getpid() if own_pid is None else own_pid
        found = []

        def visit(hwnd, _lparam):
            info = describe(hwnd)
            if eligible(info, own_pid):
                found.append(info)
            return True

        _user32.EnumWindows(_ENUM(visit), 0)
        return found

else:  # Linux / tests off Windows: no window list, Window mode falls back to the whole screen

    def windows(own_pid=None):
        return []
