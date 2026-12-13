"""System backdrop: Mica on the settings window, Acrylic on floating surfaces.

On by default since the Windows 11 Settings look was approved (pedido 23/11 14:27, "Mica na
janela"): material "glass" (transparency effects on, no high contrast) and Windows 11 22H2+
(DWMWA_SYSTEMBACKDROP_TYPE = 2). BEAMER_MICA=0 turns it off. Without it (Windows 10, transparency
off, high contrast, offscreen) the window paints the solid Win11 fallback (#202020 / #f3f3f3).

With Mica the whole window is the backdrop (title bar, NavigationView and content, as Settings);
the cards are the translucent Fluent layer over it. Public DWM API only, no elevation.
"""

from __future__ import annotations

import os
import sys
from typing import Optional

DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_NONE, DWMSBT_MAINWINDOW, DWMSBT_TRANSIENTWINDOW = 1, 2, 3
MIN_BUILD = 22621
SIDEBAR_ALPHA = 0.55  # the sidebar token over Mica: tinted like the Mac sidebar, labels stay AA
# dialog / menu fill over Acrylic: text sits right on it, so a denser tint. MEDIDO 22/11: at .72 a
# light dialog over a dark window went #d3d3d3 and the t2 gray fell 3.95 -> 3.61:1; .85 keeps it.
ACRYLIC_ALPHA = 0.85
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2
MENU_RADIUS_ACRYLIC = 8  # = the DWM ROUND clip, so the fill and the Acrylic share one outline


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except Exception:
        return 0


def wanted(material: str, env: Optional[dict] = None, build: Optional[int] = None) -> bool:
    env = os.environ if env is None else env
    build = windows_build() if build is None else build
    return env.get("BEAMER_MICA", "") != "0" and material == "glass" and build >= MIN_BUILD


def acrylic_wanted(material: str, env: Optional[dict] = None, build: Optional[int] = None) -> bool:
    """Acrylic on dialogs and menus stays opt-in (BEAMER_MICA=1), as before 23/11: only the main
    window's Mica became the default."""
    env = os.environ if env is None else env
    return env.get("BEAMER_MICA", "") == "1" and wanted(material, env, build)


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "rgba(%d, %d, %d, %d)" % (r, g, b, round(alpha * 255))


DWMWA_USE_IMMERSIVE_DARK_MODE = 20


def set_dark(hwnd: int, dark: bool) -> bool:
    """Dark or light Mica / caption (DWMWA_USE_IMMERSIVE_DARK_MODE). True on S_OK."""
    if sys.platform != "win32" or not hwnd:
        return False
    import ctypes
    from ctypes import wintypes

    v = ctypes.c_int(1 if dark else 0)
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), DWMWA_USE_IMMERSIVE_DARK_MODE,
                                                      ctypes.byref(v), ctypes.sizeof(v)) == 0


def apply(hwnd: int, kind: int = DWMSBT_MAINWINDOW) -> bool:
    """Ask DWM for the backdrop and extend the frame into the client area. True on S_OK."""
    if sys.platform != "win32" or not hwnd:
        return False
    import ctypes
    from ctypes import wintypes

    class MARGINS(ctypes.Structure):
        _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]

    dwm = ctypes.windll.dwmapi
    v = ctypes.c_int(kind)
    hr = dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(v), ctypes.sizeof(v))
    if hr != 0:
        return False
    m = MARGINS(-1, -1, -1, -1)
    return dwm.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(m)) == 0


def round_corners(hwnd: int) -> bool:
    """Frameless popups get the Windows 11 rounded clip (DWMWCP_ROUND, 8 px), so the Acrylic
    never shows square corners outside the menu's own rounded fill."""
    if sys.platform != "win32" or not hwnd:
        return False
    import ctypes
    from ctypes import wintypes

    v = ctypes.c_int(DWMWCP_ROUND)
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), DWMWA_WINDOW_CORNER_PREFERENCE,
                                                      ctypes.byref(v), ctypes.sizeof(v)) == 0


_filter = None


def _show_filter():
    """ONE parentless event filter for every Acrylic surface (built lazily: this module stays
    importable without Qt). MEDIDO 22/11: a filter parented to each dialog, plus a Python ref on
    the dialog, segfaulted the process when a second Acrylic dialog replaced the first (rc 139)."""
    global _filter
    if _filter is None:
        from PySide6.QtCore import QEvent, QObject

        class _AcrylicOnShow(QObject):
            def eventFilter(self, obj, ev):
                if ev.type() == QEvent.Type.Show and not getattr(obj, "acrylic_applied", False):
                    hwnd = int(obj.winId())
                    obj.acrylic_applied = apply(hwnd, DWMSBT_TRANSIENTWINDOW)
                    if obj.acrylic_applied and obj.windowType() == _popup_type():
                        round_corners(hwnd)
                return False

        _filter = _AcrylicOnShow()
    return _filter


def _popup_type():
    from PySide6.QtCore import Qt

    return Qt.WindowType.Popup


def acrylic(widget, material: str, env: Optional[dict] = None, build: Optional[int] = None) -> bool:
    """Floating surface (dialog, popup menu): Acrylic (DWMSBT_TRANSIENTWINDOW) behind the same
    opt-in as Mica. Call before the first show; the surface then paints its own fill at
    ACRYLIC_ALPHA (dialog_qss / menu_qss with acrylic=True). `widget.acrylic_applied` turns True
    once DWM accepted it on show. Returns whether the opt-in is on (False = nothing touched)."""
    widget.acrylic_applied = False
    if not acrylic_wanted(material, env, build):
        return False
    from PySide6.QtCore import Qt

    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    widget.installEventFilter(_show_filter())
    return True


def read(hwnd: int) -> int:
    """The backdrop type DWM holds for `hwnd` (0 when unknown)."""
    if sys.platform != "win32" or not hwnd:
        return 0
    import ctypes
    from ctypes import wintypes

    v = ctypes.c_int(0)
    hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), DWMWA_SYSTEMBACKDROP_TYPE,
                                                    ctypes.byref(v), ctypes.sizeof(v))
    return v.value if hr == 0 else 0
