"""Real window thumbnails for the Timeline (SPEC-NATIVO "Miniaturas com conteúdo real").

Order of the SPEC: DwmRegisterThumbnail (live) -> Windows.Graphics.Capture (still) -> PrintWindow
(PW_RENDERFULLCONTENT) as the last resort. The live layer is live_thumbs.py. The still frame comes
from front 04's `window_thumbs_win` (WGC by plain ctypes, then PrintWindow) when it is in the app
(`load_shared`); until then this module's own fallback is used. It implements the last one with ctypes only
(no WinRT, no private API, no elevation): the still frame of the window, cropped to its client
area (no empty title bar), scaled with a quality filter. A window that refuses capture
(SetWindowDisplayAffinity, DRM, elevated) comes back as PROTECTED: the view then shows icon + name +
the notice; nothing tries to get around it.

`cover_top` and `client_crop` are pure so tests run anywhere.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Optional, Tuple

PW_RENDERFULLCONTENT = 0x00000002
PROTECTED = "protected"
UNAVAILABLE = "unavailable"


@dataclass
class Shot:
    image: object = None          # QImage or None
    reason: str = ""              # "" | PROTECTED | UNAVAILABLE
    source: str = ""              # who took it: "wgc" / "printwindow" (front 04) or "" (here)


def cover_top(src_w: float, src_h: float, dst_w: float, dst_h: float) -> Tuple[float, float, float, float]:
    """Source rect that fills dst keeping the proportion: centered across, anchored at the top."""
    if min(src_w, src_h, dst_w, dst_h) <= 0:
        return 0.0, 0.0, float(src_w), float(src_h)
    k = max(dst_w / src_w, dst_h / src_h)
    w, h = dst_w / k, dst_h / k
    return (src_w - w) / 2, 0.0, w, h


def client_crop(window_rect: Tuple[int, int, int, int], client_origin: Tuple[int, int],
                client_size: Tuple[int, int]) -> Tuple[int, int, int, int]:
    """Client area inside the PrintWindow bitmap (which covers the whole window rect)."""
    wx, wy, ww, wh = window_rect
    cx, cy = client_origin[0] - wx, client_origin[1] - wy
    cw, ch = client_size
    cx, cy = max(0, cx), max(0, cy)
    return cx, cy, max(0, min(cw, ww - cx)), max(0, min(ch, wh - cy))


def looks_blank(img, samples: int = 64) -> bool:
    """A protected window prints as one flat color (black on WDA_MONITOR / excluded)."""
    if img is None or img.isNull():
        return True
    w, h = img.width(), img.height()
    first = img.pixel(0, 0)
    step = max(1, int((w * h / samples) ** .5))
    for y in range(0, h, step):
        for x in range(0, w, step):
            if img.pixel(x, y) != first:
                return False
    return True


def capture(hwnd: int) -> Shot:
    """Still frame of `hwnd`'s client area via PrintWindow(PW_RENDERFULLCONTENT)."""
    if sys.platform != "win32" or not hwnd:
        return Shot(None, UNAVAILABLE)
    import ctypes
    from ctypes import wintypes

    from PySide6.QtGui import QImage

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    for fn in (user32.GetWindowDC, user32.ReleaseDC, gdi32.CreateCompatibleDC, gdi32.CreateDIBSection,
               gdi32.SelectObject, gdi32.DeleteObject, gdi32.DeleteDC):
        fn.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
    gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    user32.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]

    r = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return Shot(None, UNAVAILABLE)
    ww, wh = r.right - r.left, r.bottom - r.top
    if ww <= 0 or wh <= 0:
        return Shot(None, UNAVAILABLE)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = ww, -wh, 1, 32  # top-down BGRA
    bits = ctypes.c_void_p()
    screen_dc = user32.GetWindowDC(None)
    mem = gdi32.CreateCompatibleDC(screen_dc)
    gdi32.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT,
                                       ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.DWORD]
    dib = gdi32.CreateDIBSection(screen_dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    try:
        if not dib or not mem:
            return Shot(None, UNAVAILABLE)
        old = gdi32.SelectObject(mem, dib)
        ok = user32.PrintWindow(hwnd, mem, PW_RENDERFULLCONTENT)
        gdi32.SelectObject(mem, old)
        if not ok:
            return Shot(None, PROTECTED)
        buf = (ctypes.c_ubyte * (ww * wh * 4)).from_address(bits.value)
        img = QImage(bytes(buf), ww, wh, ww * 4, QImage.Format.Format_RGB32).copy()
    finally:
        if dib:
            gdi32.DeleteObject(dib)
        if mem:
            gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, screen_dc)
    cr = wintypes.RECT()
    pt = wintypes.POINT(0, 0)
    if user32.GetClientRect(hwnd, ctypes.byref(cr)) and user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        x, y, w, h = client_crop((r.left, r.top, ww, wh), (pt.x, pt.y), (cr.right, cr.bottom))
        if w > 0 and h > 0:
            img = img.copy(x, y, w, h)
    if looks_blank(img):
        return Shot(None, PROTECTED)
    return Shot(img, "")


def load_shared(importer=None):
    """Front 04's still-frame provider (`window_thumbs_win`: WGC first by ctypes, PrintWindow last),
    when it is in the app; None otherwise. One behaviour for the Timeline and the capture picker:
    this module's own PrintWindow is only the fallback while 04 is not integrated."""
    if sys.platform != "win32" and importer is None:
        return None
    try:
        if importer is not None:
            return importer()
        import window_thumbs_win  # noqa: PLC0415 (win_app is on sys.path in the app)
        return window_thumbs_win
    except Exception:  # missing, or its WGC/ctypes setup failed: fall back, never crash the Timeline
        return None


def shared_capture(wt, box: Tuple[int, int], dpr: float):
    """`capture_fn` over 04's `window_thumb(hwnd, box, ratio)` -> Shot. Its FAILED (elevated window,
    nothing painted) shows the same notice as PROTECTED there, so it maps to PROTECTED here too."""
    def fn(hwnd: int) -> Shot:
        t = wt.window_thumb(hwnd, box=tuple(box), ratio=dpr)
        if getattr(t, "status", None) == wt.OK and getattr(t, "image", None) is not None:
            shot = Shot(t.image, "")
        else:
            shot = Shot(None, PROTECTED)
        shot.source = getattr(t, "source", "") or "04"
        return shot
    fn.shared = True
    return fn


class PcThumbs:
    """`thumbs` callable for TimelineView: this PC's windows ("win:pc:<hwnd>") get their real frame;
    `reason(item)` tells the view why one has none (PROTECTED -> icon + name + notice). Captures of the
    history get their own PNG (`path`, never re-captured); remote windows return None.
    Still frame: front 04's provider when present (WGC -> PrintWindow), else `capture` here."""

    def __init__(self, size: Tuple[int, int] = (360, 225), dpr: float = 1.0, capture_fn=None, shared=None):
        self.size, self.dpr = size, dpr
        if capture_fn is None:
            wt = load_shared() if shared is None else shared
            capture_fn = shared_capture(wt, size, dpr) if wt else capture
        self.capture_fn = capture_fn
        self.reasons = {}
        self.sources = {}  # item id -> "wgc" | "printwindow" (04) | "" (local PrintWindow)
        self._cache = {}  # one capture per window per opening: the view repaints on every key

    def refresh(self) -> None:
        self._cache.clear()
        self.reasons.clear()
        self.sources.clear()

    @staticmethod
    def hwnd_of(item) -> Optional[int]:
        iid = str(getattr(item, "id", "") or "")
        if not iid.startswith("win:pc:"):
            return None
        try:
            return int(iid.rsplit(":", 1)[1])
        except ValueError:
            return None

    def __call__(self, item):
        hwnd = self.hwnd_of(item)
        if hwnd is None:
            return self._file(item)
        if item.id in self._cache:
            return self._cache[item.id]
        shot = self.capture_fn(hwnd)
        self.reasons[item.id] = shot.reason
        self.sources[item.id] = getattr(shot, "source", "")
        out = None if shot.image is None else scaled(shot.image, self.size[0], self.size[1], self.dpr)
        self._cache[item.id] = out
        return out

    def _file(self, item):
        """A capture of the history: its own PNG file (never a re-capture). Remote windows: None."""
        path = getattr(item, "path", "")
        if not path or str(getattr(item, "id", "")).startswith("win:"):
            return None
        if item.id not in self._cache:
            from PySide6.QtGui import QImage

            img = QImage(str(path))
            self._cache[item.id] = None if img.isNull() else scaled(img, self.size[0], self.size[1], self.dpr)
        return self._cache[item.id]

    def reason(self, item) -> str:
        return self.reasons.get(getattr(item, "id", None), "")


def scaled(img, dst_w: int, dst_h: int, dpr: float = 1.0):
    """Cover-top crop and a smooth downscale to dst (x dpr for HiDPI)."""
    from PySide6.QtCore import QRect, Qt

    x, y, w, h = cover_top(img.width(), img.height(), dst_w, dst_h)
    part = img.copy(QRect(int(round(x)), int(round(y)), int(round(w)), int(round(h))))
    out = part.scaled(int(dst_w * dpr), int(dst_h * dpr), Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.SmoothTransformation)
    out.setDevicePixelRatio(dpr)
    return out
