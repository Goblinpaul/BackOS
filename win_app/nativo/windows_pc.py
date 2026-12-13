"""This PC's switchable top-level windows for the Timeline's NOW row (Win32, read-only).

`list_windows()` returns core.window_switcher.Window in Z order (front first), keeping what Alt-Tab
keeps: visible, unowned or app-window, not tool windows, not cloaked (other virtual desktop /
suspended UWP), with a title. `focus(wid)` brings one forward. The raw Win32 calls sit behind
`Win32Api` so tests run anywhere with a fake."""

from __future__ import annotations

import os
import sys
from typing import Callable, List, Optional

from core.window_switcher import Window

GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
DWMWA_CLOAKED = 14
SW_RESTORE = 9


class Win32Api:
    """Thin ctypes layer. Every method returns a plain Python value."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes, self.wintypes = ctypes, wintypes
        self.user32 = ctypes.windll.user32
        self.dwmapi = ctypes.windll.dwmapi
        self.kernel32 = ctypes.windll.kernel32

    def enum(self) -> List[int]:
        found: List[int] = []
        proto = self.ctypes.WINFUNCTYPE(self.wintypes.BOOL, self.wintypes.HWND, self.wintypes.LPARAM)

        def callback(hwnd, _lparam):
            found.append(int(hwnd or 0))
            return True

        self.user32.EnumWindows(proto(callback), 0)
        return found

    def visible(self, hwnd: int) -> bool:
        return bool(self.user32.IsWindowVisible(hwnd))

    def owner(self, hwnd: int) -> int:
        return int(self.user32.GetWindow(hwnd, GW_OWNER) or 0)

    def exstyle(self, hwnd: int) -> int:
        return int(self.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)) & 0xFFFFFFFF

    def cloaked(self, hwnd: int) -> bool:
        value = self.ctypes.c_int(0)
        ok = self.dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, self.ctypes.byref(value), self.ctypes.sizeof(value))
        return ok == 0 and value.value != 0

    def title(self, hwnd: int) -> str:
        length = self.user32.GetWindowTextLengthW(hwnd)
        buffer = self.ctypes.create_unicode_buffer(length + 1)
        self.user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value

    def iconic(self, hwnd: int) -> bool:
        return bool(self.user32.IsIconic(hwnd))

    def pid(self, hwnd: int) -> int:
        pid = self.wintypes.DWORD(0)
        self.user32.GetWindowThreadProcessId(hwnd, self.ctypes.byref(pid))
        return int(pid.value)

    def process_name(self, pid: int) -> str:
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = self.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            size = self.wintypes.DWORD(1024)
            buffer = self.ctypes.create_unicode_buffer(1024)
            if self.kernel32.QueryFullProcessImageNameW(handle, 0, buffer, self.ctypes.byref(size)):
                return os.path.splitext(os.path.basename(buffer.value))[0]
            return ""
        finally:
            self.kernel32.CloseHandle(handle)

    def rect(self, hwnd: int) -> tuple:
        r = self.wintypes.RECT()
        if self.user32.GetWindowRect(hwnd, self.ctypes.byref(r)):
            return (float(r.left), float(r.top), float(r.right - r.left), float(r.bottom - r.top))
        return ()

    def restore_and_focus(self, hwnd: int) -> bool:
        if self.user32.IsIconic(hwnd):
            self.user32.ShowWindow(hwnd, SW_RESTORE)
        return bool(self.user32.SetForegroundWindow(hwnd))


def switchable(api, hwnd: int, skip: Optional[set] = None) -> bool:
    if not hwnd or (skip and hwnd in skip) or not api.visible(hwnd):
        return False
    ex = api.exstyle(hwnd)
    if ex & WS_EX_TOOLWINDOW and not ex & WS_EX_APPWINDOW:
        return False
    if ex & WS_EX_NOACTIVATE and not ex & WS_EX_APPWINDOW:
        return False
    if api.owner(hwnd) and not ex & WS_EX_APPWINDOW:
        return False
    if api.cloaked(hwnd):
        return False
    return bool(api.title(hwnd).strip())


def list_windows(api=None, skip: Optional[set] = None) -> List[Window]:
    """Front-to-back switchable windows; [] off Windows."""
    if api is None:
        if sys.platform != "win32":
            return []
        api = Win32Api()
    windows: List[Window] = []
    names: dict = {}
    for hwnd in api.enum():
        if not switchable(api, hwnd, skip):
            continue
        pid = api.pid(hwnd)
        if pid not in names:
            names[pid] = api.process_name(pid) or ""
        title = api.title(hwnd)
        app = names[pid] or title
        windows.append(Window(wid=hwnd, pid=pid, app=app, title=title, minimized=api.iconic(hwnd), bounds=api.rect(hwnd)))
    return windows


def focus(wid: int, api=None) -> bool:
    if api is None:
        if sys.platform != "win32":
            return False
        api = Win32Api()
    return api.restore_and_focus(wid)


def timeline_source(model, skip: Callable[[], set] = set):
    """windows() callable for the Timeline: this PC's windows as the shared model's WindowItem
    (front 03 contract: id, title, app, origin="pc"). `model` is that timeline_model module."""
    return lambda: [model.WindowItem("win:pc:%d" % w.wid, w.title, w.app, "pc") for w in list_windows(skip=skip())]
