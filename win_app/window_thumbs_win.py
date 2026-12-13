"""Real thumbnails on the PC (SPEC-NATIVO "Miniaturas com conteudo real", 22/11 06:25).

Two sources, both local and read-only:
- open windows (Timeline "Janelas abertas" 360x225 and the capture's window picker):
  * live: `DwmLiveThumbnail`, DwmRegisterThumbnail into one of our own top-level windows, client
    area only (no empty caption), cover anchored at the top. DWM composes it: no copy, no cost;
  * still frame / cache: `window_thumb`, Windows.Graphics.Capture first (`wgc_win`, plain ctypes,
    the window's visible frame), PrintWindow(PW_RENDERFULLCONTENT) as the last resort; either is
    cut to the client area (the caption and the invisible resize borders go), cover anchored at the
    top, reduced with a smooth filter from the monitor's own scale (sharp on HiDPI, never enlarged).
- saved captures (Timeline panel 184x115): `history_thumb`, from the real PNG of the history,
  cached by path + size + mtime.

A window that asks not to be captured (SetWindowDisplayAffinity: DRM, password managers) is never
read: its status is PROTECTED and the tile shows icon + name + PROTECTED_TEXT. A failed capture
(elevated window seen from a non-elevated process, a window that paints nothing) is FAILED and shows
the same text. Nothing here elevates, sends input or asks for a permission. Titles stay in memory.
"""

import ctypes
import os
from ctypes import wintypes

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

import wgc_win
from core.i18n import N_

TIMELINE_BOX = (360, 225)  # Timeline window thumbnail, view points (16:10)
HISTORY_BOX = (184, 115)   # Timeline captures panel, view points
OK, PROTECTED, FAILED = "ok", "protected", "failed"
# The tile's warning: an N_ source string like every other (English source; the UI shows tr(warning)).
PROTECTED_TEXT = N_("Window protected by Windows. Its content cannot be captured.")
PW_RENDERFULLCONTENT = 0x00000002
WDA_NONE = 0
WGC = wgc_win.AVAILABLE  # Windows.Graphics.Capture by ctypes (wgc_win); PrintWindow is the fallback


class Thumb:
    """One tile's picture: `image` (QImage, None unless status is OK) and why there is none."""

    __slots__ = ("status", "image", "hwnd", "title", "source")

    def __init__(self, status, image=None, hwnd=0, title="", source=""):
        self.status, self.image, self.hwnd, self.title = status, image, hwnd, title
        self.source = source   # "wgc" or "printwindow" when OK

    @property
    def warning(self):
        return "" if self.status == OK else PROTECTED_TEXT


def cover_top(src, box):
    """The part of a `src` (w, h) picture shown in a `box` (w, h) with object-fit: cover anchored at
    the top: (x, y, w, h) in source pixels, centred across, y = 0. Same aspect as `box`, never
    stretched. (0, 0, 0, 0) for an empty source or box."""
    sw, sh = src
    bw, bh = box
    if sw <= 0 or sh <= 0 or bw <= 0 or bh <= 0:
        return 0, 0, 0, 0
    if sw * bh > sh * bw:            # wider than the box: keep the height, cut the sides
        w, h = max(1, round(sh * bw / bh)), sh
    else:                            # taller: keep the width, cut the bottom (the top matters)
        w, h = sw, max(1, round(sw * bh / bw))
    return (sw - w) // 2, 0, w, h


def content_rect(window_rect, client_rect):
    """The window's content: its client area (screen coordinates) inside its frame, so an empty
    caption and the invisible borders are cut while a window that draws in its caption (client
    area covering it) keeps it. The frame itself when the client area is empty."""
    wl, wt, wr, wb = window_rect
    cl, ct, cr, cb = client_rect
    left, top, right, bottom = max(wl, cl), max(wt, ct), min(wr, cr), min(wb, cb)
    if right - left <= 0 or bottom - top <= 0:
        return window_rect
    return left, top, right, bottom


def fit_image(image, box, ratio=1.0):
    """`image` cut with cover_top and reduced (smooth filter) to `box` view points at `ratio`
    device pixels per point; devicePixelRatio set so it paints at `box`. A source smaller than
    the target is not enlarged: its pixels are kept and the ratio says how big to paint them."""
    x, y, w, h = cover_top((image.width(), image.height()), box)
    if w <= 0 or h <= 0:
        return None
    cut = image.copy(QRect(x, y, w, h))
    tw, th = max(1, round(box[0] * ratio)), max(1, round(box[1] * ratio))
    if w > tw:
        cut = cut.scaled(tw, th, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    cut.setDevicePixelRatio(cut.width() / box[0])
    return cut


_HISTORY_CACHE = {}


def history_thumb(path, box=HISTORY_BOX, ratio=1.0, cache=_HISTORY_CACHE):
    """A saved capture's tile from its real PNG (not the 320 px thumb, which would be enlarged on a
    2x screen); cached by path, size and mtime, so a replaced PNG makes a new one. None if unreadable."""
    try:
        stat = os.stat(path)
    except OSError:
        return None
    key = (os.path.abspath(path), stat.st_size, stat.st_mtime_ns, tuple(box), float(ratio))
    if key in cache:
        return cache[key]
    image = QImage(path)
    thumb = None if image.isNull() else fit_image(image, box, ratio)
    for old in [k for k in cache if k[0] == key[0]]:
        del cache[old]
    cache[key] = thumb
    return thumb


if os.name == "nt":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    _dwmapi = ctypes.WinDLL("dwmapi")

    class _BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                    ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    class _DWM_THUMBNAIL_PROPERTIES(ctypes.Structure):
        _fields_ = [("dwFlags", wintypes.DWORD), ("rcDestination", wintypes.RECT),
                    ("rcSource", wintypes.RECT), ("opacity", ctypes.c_ubyte),
                    ("fVisible", wintypes.BOOL), ("fSourceClientAreaOnly", wintypes.BOOL)]

    _DWM_TNP_RECTDESTINATION, _DWM_TNP_RECTSOURCE, _DWM_TNP_OPACITY = 0x1, 0x2, 0x4
    _DWM_TNP_VISIBLE, _DWM_TNP_SOURCECLIENTAREAONLY = 0x8, 0x10

    _user32.GetWindowDisplayAffinity.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    _user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _user32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
    _user32.IsWindow.argtypes = (wintypes.HWND,)
    _user32.IsIconic.argtypes = (wintypes.HWND,)
    _user32.PrintWindow.argtypes = (wintypes.HWND, wintypes.HDC, wintypes.UINT)
    _user32.GetDC.argtypes = (wintypes.HWND,)
    _user32.GetDC.restype = wintypes.HDC
    _user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
    _gdi32.CreateCompatibleDC.argtypes = (wintypes.HDC,)
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.CreateDIBSection.argtypes = (wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD)
    _gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    _gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HGDIOBJ)
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.DeleteObject.argtypes = (wintypes.HGDIOBJ,)
    _gdi32.DeleteDC.argtypes = (wintypes.HDC,)
    _dwmapi.DwmRegisterThumbnail.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.POINTER(ctypes.c_void_p))
    _dwmapi.DwmUnregisterThumbnail.argtypes = (ctypes.c_void_p,)
    _dwmapi.DwmUpdateThumbnailProperties.argtypes = (ctypes.c_void_p, ctypes.POINTER(_DWM_THUMBNAIL_PROPERTIES))
    _dwmapi.DwmQueryThumbnailSourceSize.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.SIZE))

    def protected(hwnd):
        """Whether the window asked not to be captured (any display affinity but WDA_NONE)."""
        value = wintypes.DWORD()
        return bool(_user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(value))) and value.value != WDA_NONE

    def _rects(hwnd):
        frame, client, origin = wintypes.RECT(), wintypes.RECT(), wintypes.POINT(0, 0)
        if not _user32.GetWindowRect(hwnd, ctypes.byref(frame)) or \
                not _user32.GetClientRect(hwnd, ctypes.byref(client)) or \
                not _user32.ClientToScreen(hwnd, ctypes.byref(origin)):
            return None
        return ((frame.left, frame.top, frame.right, frame.bottom),
                (origin.x, origin.y, origin.x + client.right, origin.y + client.bottom))

    def _print(hwnd, width, height):
        """PrintWindow(PW_RENDERFULLCONTENT) into a 32-bit top-down DIB; a QImage or None."""
        screen = _user32.GetDC(None)
        dc = _gdi32.CreateCompatibleDC(screen)
        header = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        bitmap = _gdi32.CreateDIBSection(dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
        try:
            if not bitmap or not bits.value:
                return None
            old = _gdi32.SelectObject(dc, bitmap)
            done = _user32.PrintWindow(hwnd, dc, PW_RENDERFULLCONTENT)
            _gdi32.SelectObject(dc, old)
            if not done:
                return None
            data = ctypes.string_at(bits.value, width * height * 4)
            return QImage(data, width, height, width * 4, QImage.Format.Format_RGB32).copy()
        finally:
            if bitmap:
                _gdi32.DeleteObject(bitmap)
            _gdi32.DeleteDC(dc)
            _user32.ReleaseDC(None, screen)

    def _blank(image):
        """All black, frame included: what a refused PrintWindow leaves in the zeroed DIB (MEDIDO
        22/11 on a WDA_MONITOR window). A white or one-colour window still has its caption/border."""
        small = image.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        return all(small.pixel(x, y) & 0xFFFFFF == 0 for y in range(16) for x in range(16)) and \
            image.pixel(image.width() // 2, image.height() // 2) & 0xFFFFFF == 0

    def window_thumb(hwnd, box=TIMELINE_BOX, ratio=1.0, title="", wgc=None):
        """A still Thumb of one window: content area, cover anchored at the top, `box` points at
        `ratio`. Rectangles are physical pixels (the app is per-monitor DPI aware), so `ratio` is
        the monitor's scale and the picture is taken at that scale and only ever reduced.
        `wgc`: try Windows.Graphics.Capture first (default: when available); False = PrintWindow only."""
        wgc = WGC if wgc is None else bool(wgc) and WGC
        hwnd = int(hwnd or 0)
        if not hwnd or not _user32.IsWindow(hwnd) or _user32.IsIconic(hwnd):
            return Thumb(FAILED, hwnd=hwnd, title=title)
        if protected(hwnd):
            return Thumb(PROTECTED, hwnd=hwnd, title=title)
        rects = _rects(hwnd)
        if rects is None:
            return Thumb(FAILED, hwnd=hwnd, title=title)
        frame, client = rects
        width, height = frame[2] - frame[0], frame[3] - frame[1]
        if width <= 0 or height <= 0 or width * height > 64_000_000:
            return Thumb(FAILED, hwnd=hwnd, title=title)
        image, source = None, "wgc"
        if wgc:   # first choice: the compositor's own frame of the window (visible bounds)
            shot = wgc_win.capture(hwnd)
            if shot is not None and not _blank(shot[0]):
                image, frame = shot
                if image.width() != frame[2] - frame[0] or image.height() != frame[3] - frame[1]:
                    frame = (frame[0], frame[1], frame[0] + image.width(), frame[1] + image.height())
            else:
                image = None
        if image is None:   # last resort: PrintWindow of the whole frame
            image, source = _print(hwnd, width, height), "printwindow"
        if image is None or _blank(image):
            return Thumb(FAILED, hwnd=hwnd, title=title)
        left, top, right, bottom = content_rect(frame, client)
        image = image.copy(QRect(left - frame[0], top - frame[1], right - left, bottom - top))
        thumb = fit_image(image, box, ratio)
        return Thumb(OK if thumb is not None else FAILED, thumb, hwnd, title, source)

    class DwmLiveThumbnail:
        """A live DWM thumbnail of `source` drawn in our top-level window `dest`: client area only,
        cover anchored at the top, inside `rect` (dest client pixels). DWM composes it; close()
        releases it (also when the source closes, DWM just stops drawing)."""

        def __init__(self, dest, source):
            self._id = ctypes.c_void_p()
            result = _dwmapi.DwmRegisterThumbnail(int(dest), int(source), ctypes.byref(self._id))
            if result != 0:
                self._id = None
                raise OSError(result, "DwmRegisterThumbnail")
            self.source = int(source)

        def source_size(self):
            size = wintypes.SIZE()
            if self._id is None or _dwmapi.DwmQueryThumbnailSourceSize(self._id, ctypes.byref(size)) != 0:
                return 0, 0
            return size.cx, size.cy

        def place(self, rect, visible=True):
            """Shows it in `rect` (left, top, right, bottom) of dest; the source part is cover_top of
            the source's client area. Returns the HRESULT (0 = done)."""
            if self._id is None:
                return -1
            client = wintypes.RECT()
            _user32.GetClientRect(self.source, ctypes.byref(client))
            left, top, right, bottom = rect
            x, y, w, h = cover_top((client.right, client.bottom), (right - left, bottom - top))
            props = _DWM_THUMBNAIL_PROPERTIES()
            props.dwFlags = (_DWM_TNP_RECTDESTINATION | _DWM_TNP_RECTSOURCE | _DWM_TNP_OPACITY
                             | _DWM_TNP_VISIBLE | _DWM_TNP_SOURCECLIENTAREAONLY)
            props.rcDestination = wintypes.RECT(left, top, right, bottom)
            props.rcSource = wintypes.RECT(x, y, x + w, y + h)
            props.opacity = 255
            props.fVisible = bool(visible)
            props.fSourceClientAreaOnly = True
            return _dwmapi.DwmUpdateThumbnailProperties(self._id, ctypes.byref(props))

        def close(self):
            if self._id is not None:
                _dwmapi.DwmUnregisterThumbnail(self._id)
                self._id = None

else:  # off Windows: no window is read, every tile shows its icon and name

    def protected(hwnd):
        return False

    def window_thumb(hwnd, box=TIMELINE_BOX, ratio=1.0, title=""):
        return Thumb(FAILED, hwnd=int(hwnd or 0), title=title)

    class DwmLiveThumbnail:
        def __init__(self, dest, source):
            raise OSError("DWM thumbnails need Windows")
