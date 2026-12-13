"""Integrated title bar of the Windows 11 Settings look (pedido 23/11 14:27): the window draws its own
caption (app icon + name, the search box, min / max / close) and Windows keeps everything else.

How: the window is frameless for Qt (Qt.FramelessWindowHint, so Qt's geometry has no frame) and
gets WS_THICKFRAME | WS_CAPTION | WS_MINIMIZEBOX | WS_MAXIMIZEBOX back, so DWM still gives it the
Win11 shadow, rounded corners, snap (drag to the edges, Win+arrows) and the minimize/maximize
animations. WM_NCCALCSIZE makes the client area the whole window (inset by the frame when maximized,
so nothing hangs off the monitor); WM_NCHITTEST answers the resize borders and HTCAPTION over the
empty part of the title bar. Public Win32 API only, no elevation.

Off: BEAMER_TITULO=sistema (system caption back) or any platform other than the real Windows one.
"""

from __future__ import annotations

import os
import sys
from typing import Callable, Optional

WM_NCCALCSIZE = 0x0083
WM_NCHITTEST = 0x0084
HTCLIENT, HTCAPTION = 1, 2
HTLEFT, HTRIGHT, HTTOP, HTTOPLEFT, HTTOPRIGHT, HTBOTTOM, HTBOTTOMLEFT, HTBOTTOMRIGHT = 10, 11, 12, 13, 14, 15, 16, 17
GWL_STYLE = -16
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_SYSMENU = 0x00080000
SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0020  # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
SM_CXSIZEFRAME, SM_CYSIZEFRAME, SM_CXPADDEDBORDER = 32, 33, 92
BORDER = 6  # logical px of the resize band inside the window edge (top edge: inside the title bar)


def wanted(env: Optional[dict] = None) -> bool:
    env = os.environ if env is None else env
    if sys.platform != "win32" or env.get("BEAMER_TITULO", "").lower() == "sistema":
        return False
    plat = env.get("QT_QPA_PLATFORM", "")
    return plat in ("", "windows") or plat.startswith("windows:")


def hit(x: int, y: int, w: int, h: int, border: int, maximized: bool, in_caption: bool) -> int:
    """Hit-test code for a point (x, y) in window px of a w x h window (pure, tested)."""
    if not maximized:
        left, right = x < border, x >= w - border
        top, bottom = y < border, y >= h - border
        if top and left:
            return HTTOPLEFT
        if top and right:
            return HTTOPRIGHT
        if bottom and left:
            return HTBOTTOMLEFT
        if bottom and right:
            return HTBOTTOMRIGHT
        if left:
            return HTLEFT
        if right:
            return HTRIGHT
        if top:
            return HTTOP
        if bottom:
            return HTBOTTOM
    return HTCAPTION if in_caption else HTCLIENT


def install(widget) -> bool:
    """Give the window back its Win32 frame styles (call once, after winId exists)."""
    if sys.platform != "win32":
        return False
    import ctypes

    u = ctypes.windll.user32
    hwnd = int(widget.winId())
    get = u.GetWindowLongPtrW if hasattr(u, "GetWindowLongPtrW") else u.GetWindowLongW
    put = u.SetWindowLongPtrW if hasattr(u, "SetWindowLongPtrW") else u.SetWindowLongW
    get.restype = ctypes.c_ssize_t
    put.restype = ctypes.c_ssize_t
    put.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    style = get(ctypes.c_void_p(hwnd), GWL_STYLE)
    put(ctypes.c_void_p(hwnd), GWL_STYLE, style | WS_THICKFRAME | WS_CAPTION | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU)
    u.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, SWP_FLAGS)
    return True


def _frame_px(hwnd) -> tuple:
    import ctypes

    u = ctypes.windll.user32
    try:
        dpi = u.GetDpiForWindow(ctypes.c_void_p(hwnd))
        fx = u.GetSystemMetricsForDpi(SM_CXSIZEFRAME, dpi) + u.GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi)
        fy = u.GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + u.GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi)
    except AttributeError:
        fx = u.GetSystemMetrics(SM_CXSIZEFRAME) + u.GetSystemMetrics(SM_CXPADDEDBORDER)
        fy = u.GetSystemMetrics(SM_CYSIZEFRAME) + u.GetSystemMetrics(SM_CXPADDEDBORDER)
    return fx, fy


def handle(widget, message, in_caption: Callable[[float, float], bool]) -> Optional[int]:
    """nativeEvent body: the LRESULT for the two messages we own, None for everything else.
    `in_caption(x, y)` (logical px of the window) says whether a point is empty title bar."""
    import ctypes
    from ctypes import wintypes

    msg = wintypes.MSG.from_address(int(message))
    if msg.message == WM_NCCALCSIZE:
        if not msg.wParam:
            return None
        if widget.isMaximized():
            # NCCALCSIZE_PARAMS.rgrc[0] is the proposed window rect: inset by the frame, which a
            # maximized window pushes off the monitor on every side
            rect = wintypes.RECT.from_address(msg.lParam)
            fx, fy = _frame_px(msg.hWnd)
            rect.left += fx
            rect.top += fy
            rect.right -= fx
            rect.bottom -= fy
        return 0
    if msg.message == WM_NCHITTEST:
        u = ctypes.windll.user32
        pt = wintypes.POINT(ctypes.c_short(msg.lParam & 0xFFFF).value,
                            ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value)
        u.ScreenToClient(msg.hWnd, ctypes.byref(pt))
        r = wintypes.RECT()
        u.GetClientRect(msg.hWnd, ctypes.byref(r))
        dpr = widget.devicePixelRatioF() or 1.0
        x, y = pt.x, pt.y
        border = round(BORDER * dpr)
        return hit(x, y, r.right - r.left, r.bottom - r.top, border, widget.isMaximized(),
                   in_caption(x / dpr, y / dpr))
    return None
