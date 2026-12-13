"""This Mac's answer to the PC's `windows_ask` (front 09): its open windows, with small thumbnails.

The list is window_list_mac.MacWindows.list(). Thumbnails come from a window_thumbs_mac
WindowThumbnails of their own, and only when Screen Recording is already granted
(CGPreflightScreenCaptureAccess): it is never requested from here, and without it the list goes
with `thumbs` "denied" (the PC shows the card without permission). ScreenCaptureKit answers
asynchronously, so an ask with thumbnails sends what is cached and schedules a capture on the main
thread; the PC asks again while Janelas is open and the next answer carries them. Each thumbnail
is re-encoded as JPEG within protocol.WINDOWS_THUMB_BYTES and WINDOWS_THUMB_SIDE.

`answer(message)` runs on a link's thread and returns the reply (or None for anything else); the
caller posts it on the link the ask came on. Plain Python apart from `encode`/`size_of`, which
default to AppKit and are replaced by fakes in the tests.
"""

import logging
import threading
from typing import Callable, Dict, Optional

from core import protocol, remote_windows

LOGGER = logging.getLogger(__name__)

QUALITIES = (0.7, 0.5, 0.35, 0.2)


def fit_thumb(encode: Callable[[float, float], Optional[bytes]], size, side=protocol.WINDOWS_THUMB_SIDE,
              limit=protocol.WINDOWS_THUMB_BYTES) -> Optional[bytes]:
    """The first encoding within `limit` bytes: `encode(scale, quality)` at the scale that keeps each
    side within `side`, lowering the quality, then halving the scale once. None when none fits."""
    width, height = size
    if width <= 0 or height <= 0:
        return None
    scale = min(1.0, side / float(max(width, height)))
    for factor in (1.0, 0.5):
        for quality in QUALITIES:
            try:
                data = encode(scale * factor, quality)
            except Exception:
                return None
            if data and len(data) <= limit and protocol.thumb_fits(data):
                return bytes(data)
    return None


def _size_of(image):
    size = image.size()
    return float(size.width), float(size.height)


def _encode_jpeg(image, scale: float, quality: float) -> Optional[bytes]:
    import AppKit

    size = image.size()
    width, height = max(1, int(size.width * scale)), max(1, int(size.height * scale))
    rep = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, width, height, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0)
    if rep is None:
        return None
    AppKit.NSGraphicsContext.saveGraphicsState()
    try:
        AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
        image.drawInRect_fromRect_operation_fraction_(((0, 0), (width, height)), AppKit.NSZeroRect,
                                                      AppKit.NSCompositingOperationCopy, 1.0)
    finally:
        AppKit.NSGraphicsContext.restoreGraphicsState()
    data = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypeJPEG,
                                                   {AppKit.NSImageCompressionFactor: quality})
    return bytes(data) if data is not None else None


class MacWindowsAnswer:
    def __init__(self, windows: Callable[[], list], thumbnails=None, preflight: Optional[Callable[[], bool]] = None,
                 schedule: Optional[Callable] = None, encode: Optional[Callable] = None,
                 size_of: Optional[Callable] = None, logger=None):
        """`thumbnails`: a WindowThumbnails (request/available) or None (no thumbnails at all)."""
        self._windows = windows
        self._thumbnails = thumbnails
        if preflight is None:
            import window_thumbs_mac
            preflight = window_thumbs_mac._preflight
        self._preflight = preflight
        self._schedule = schedule or (lambda f, *a: f(*a))
        self._encode = encode or _encode_jpeg
        self._size_of = size_of or _size_of
        self.logger = logger or LOGGER
        self._lock = threading.Lock()
        self._jpegs: Dict[int, bytes] = {}

    def state(self) -> str:
        if self._thumbnails is None:
            return "off"
        try:
            granted = bool(self._preflight())
        except Exception:
            granted = False
        return "ok" if granted else "denied"

    def thumb(self, window) -> Optional[bytes]:
        with self._lock:
            return self._jpegs.get(getattr(window, "wid", None))

    def _ready(self, wid, image) -> None:
        try:
            data = fit_thumb(lambda scale, quality: self._encode(image, scale, quality), self._size_of(image))
        except Exception:
            data = None
        if data is not None:
            with self._lock:
                self._jpegs[wid] = data

    def _capture(self, listed) -> None:
        try:
            if self._thumbnails is not None and self._thumbnails.available():
                self._thumbnails.request(listed, self._ready)
        except Exception:
            self.logger.debug("Janelas thumbnails could not be requested", exc_info=True)

    def answer(self, message):
        ask = protocol.read_windows_ask(message)
        if ask is None:
            return None
        listed = []

        def windows():
            listed.extend(self._windows())
            return listed

        reply = remote_windows.answer(message, windows, self.thumb, self.state)
        if ask["thumbs"] and reply["data"]["thumbs"] == "ok":
            with self._lock:
                alive = {getattr(w, "wid", None) for w in listed}
                self._jpegs = {wid: data for wid, data in self._jpegs.items() if wid in alive}
            self._schedule(self._capture, listed[:protocol.WINDOWS_MAX])
        return reply
