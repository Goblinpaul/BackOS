"""Live window thumbnails for the Timeline: DwmRegisterThumbnail (first in the SPEC order).

DWM composes the source window straight into a rect of our top-level window, so the tile follows
what the window shows now (video, typing) at no copy cost. Public dwmapi only, ctypes, no elevation.

What stays with the still frame (PcThumbs / PrintWindow), painted under the live layer:
- the rounded corners: a DWM thumbnail is a plain rectangle, so it goes INSET by LIVE_INSET px, where
  the corner arc of the tile (radius 10) already lies outside it, and the still frame shows in that
  thin band and in the corners;
- a window that refused the still capture (PROTECTED) never gets a live layer: DWM would show it
  black, and the notice icon + name + "Protected by Windows" stays visible;
- anything the live layer cannot register (other desktop, closed window) just keeps the still.

Rects here are in physical px of the destination client area (Qt logical rect x devicePixelRatio).
`source_rect` and `LiveThumbs.sync` are pure over an injectable `api`, so the logic is tested anywhere.
"""

from __future__ import annotations

import sys
from typing import Dict, Optional, Tuple

from .thumbnails import cover_top

DWM_TNP_RECTDESTINATION = 0x01
DWM_TNP_RECTSOURCE = 0x02
DWM_TNP_OPACITY = 0x04
DWM_TNP_VISIBLE = 0x08
DWM_TNP_SOURCECLIENTAREAONLY = 0x10
LIVE_INSET = 3  # > 10 * (1 - 1/sqrt(2)) = 2.93: the square corner falls inside the rounded tile

Rect = Tuple[int, int, int, int]  # x, y, w, h


def source_rect(client_w: int, client_h: int, dst_w: int, dst_h: int) -> Rect:
    """Part of the source client area shown: cover, anchored at the top (same rule as the still)."""
    x, y, w, h = cover_top(client_w, client_h, dst_w, dst_h)
    return int(round(x)), int(round(y)), int(round(w)), int(round(h))


def inset(r: Rect, d: int = LIVE_INSET) -> Rect:
    x, y, w, h = r
    return x + d, y + d, max(0, w - 2 * d), max(0, h - 2 * d)


class DwmApi:
    """Thin ctypes wrapper. Every call returns falsy on failure instead of raising."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes

        self.ct, self.wt = ctypes, wintypes
        self.dwm = ctypes.windll.dwmapi
        self.user32 = ctypes.windll.user32

        class PROPS(ctypes.Structure):
            _fields_ = [("dwFlags", wintypes.DWORD), ("rcDestination", wintypes.RECT),
                        ("rcSource", wintypes.RECT), ("opacity", ctypes.c_ubyte),
                        ("fVisible", wintypes.BOOL), ("fSourceClientAreaOnly", wintypes.BOOL)]

        self.PROPS = PROPS
        self.dwm.DwmRegisterThumbnail.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.POINTER(ctypes.c_void_p)]
        self.dwm.DwmRegisterThumbnail.restype = ctypes.c_long
        self.dwm.DwmUnregisterThumbnail.argtypes = [ctypes.c_void_p]
        self.dwm.DwmUnregisterThumbnail.restype = ctypes.c_long
        self.dwm.DwmUpdateThumbnailProperties.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROPS)]
        self.dwm.DwmUpdateThumbnailProperties.restype = ctypes.c_long

    def register(self, dest: int, src: int) -> Optional[int]:
        h = self.ct.c_void_p()
        if self.dwm.DwmRegisterThumbnail(dest, src, self.ct.byref(h)) != 0 or not h.value:
            return None
        return int(h.value)

    def unregister(self, thumb: int) -> None:
        self.dwm.DwmUnregisterThumbnail(thumb)

    def client_size(self, hwnd: int) -> Optional[Tuple[int, int]]:
        r = self.wt.RECT()
        if not self.user32.IsWindow(hwnd) or not self.user32.GetClientRect(hwnd, self.ct.byref(r)):
            return None
        return (r.right, r.bottom) if r.right > 0 and r.bottom > 0 else None

    def update(self, thumb: int, dest: Rect, src: Rect) -> bool:
        p = self.PROPS()
        p.dwFlags = (DWM_TNP_RECTDESTINATION | DWM_TNP_RECTSOURCE | DWM_TNP_OPACITY | DWM_TNP_VISIBLE
                     | DWM_TNP_SOURCECLIENTAREAONLY)
        p.rcDestination = self.wt.RECT(dest[0], dest[1], dest[0] + dest[2], dest[1] + dest[3])
        p.rcSource = self.wt.RECT(src[0], src[1], src[0] + src[2], src[1] + src[3])
        p.opacity, p.fVisible, p.fSourceClientAreaOnly = 255, True, True
        return self.dwm.DwmUpdateThumbnailProperties(thumb, self.ct.byref(p)) == 0


def available() -> bool:
    """Real Windows platform only (offscreen has no DWM window to compose into)."""
    if sys.platform != "win32":
        return False
    try:
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.platformName() == "windows"
    except ImportError:
        return False


class LiveThumbs:
    """Live layers of one destination window, keyed by source hwnd."""

    def __init__(self, dest_hwnd: int, api=None):
        self.dest = int(dest_hwnd)
        self.api = api if api is not None else DwmApi()
        self.thumbs: Dict[int, int] = {}
        self.placed: Dict[int, Tuple[Rect, Rect]] = {}

    def sync(self, tiles: Dict[int, Rect]) -> Dict[int, Rect]:
        """`tiles` = {source hwnd: tile rect (physical px)}. Registers new, moves kept, drops the rest.
        Returns {hwnd: destination rect} of the layers actually live."""
        for hwnd in [h for h in self.thumbs if h not in tiles]:
            self._drop(hwnd)
        live = {}
        for hwnd, tile in tiles.items():
            size = self.api.client_size(hwnd)
            dest = inset(tile)
            if size is None or dest[2] <= 0 or dest[3] <= 0:
                self._drop(hwnd)
                continue
            src = source_rect(size[0], size[1], dest[2], dest[3])
            if hwnd not in self.thumbs:
                t = self.api.register(self.dest, hwnd)
                if t is None:
                    continue
                self.thumbs[hwnd] = t
            if self.placed.get(hwnd) != (dest, src):
                if not self.api.update(self.thumbs[hwnd], dest, src):
                    self._drop(hwnd)
                    continue
                self.placed[hwnd] = (dest, src)
            live[hwnd] = dest
        return live

    def _drop(self, hwnd: int) -> None:
        t = self.thumbs.pop(hwnd, None)
        self.placed.pop(hwnd, None)
        if t is not None:
            self.api.unregister(t)

    def close(self) -> None:
        for hwnd in list(self.thumbs):
            self._drop(hwnd)

    def __len__(self) -> int:
        return len(self.thumbs)
