"""Window thumbnails for the switcher's tiles (Fase 2, piece 6), with ScreenCaptureKit.

Behind `cfg.window_switcher_thumbnails` (off by default). Every step degrades to "no thumbnail",
and the tile keeps the app icon:
- the key is off, or `ScreenCaptureKit` (pyobjc-framework-ScreenCaptureKit) is not installed;
- the Screen Recording permission is missing: `CGPreflightScreenCaptureAccess()` is False. It is
  only *checked*, never requested: `CGRequestScreenCaptureAccess` is not called anywhere here, so a
  missing permission never brings up a prompt, once or in a loop;
- SCK refuses, errors or never answers: every call is asynchronous and nothing waits on it.

`request(windows, on_ready)` runs from the main thread and returns at once. SCK answers on its own
queues; each image found is cached by window id and handed to `on_ready(wid, image)` through
`schedule` (the main thread). A later `request` or `cancel` makes the answers still in flight stale.

`fit` is plain Python and tested off the Mac; the SCK side is tested with fakes.
"""

import logging
import threading
from typing import Callable, Dict, Iterable, Optional, Tuple

LOGGER = logging.getLogger(__name__)

# The picture asked of SCK, in pixels: twice the tile's drawing area (about 160x80 points), so
# it stays sharp on a Retina screen without capturing whole windows at full size.
MAX_PIXELS = (320, 180)
# A page of the panel holds a few dozen tiles at most; never ask SCK for more than this per show.
MAX_WINDOWS = 48
# Why there are no thumbnails, for the log only (never on screen).
NO_SCK = "ScreenCaptureKit missing"
NO_PERMISSION = "Screen Recording not granted"


def fit(size: Tuple[float, float], box: Tuple[float, float]) -> Tuple[float, float]:
    """`size` scaled to fit inside `box`, keeping its aspect; (0, 0) for an empty size or box."""
    width, height = size
    box_width, box_height = box
    if width <= 0 or height <= 0 or box_width <= 0 or box_height <= 0:
        return 0.0, 0.0
    scale = min(box_width / width, box_height / height)
    return width * scale, height * scale


TITLEBAR = 28.0                 # barra de título padrão (pt), cortada quando vazia
TIMELINE_THUMB = (360.0, 225.0)  # Linha do Tempo (16:10)
CAPTURE_THUMB = (184.0, 115.0)   # painel de capturas


def cover_source_rect(window_size: Tuple[float, float], box: Tuple[float, float],
                      titlebar_empty: bool = True) -> Tuple[float, float, float, float]:
    """Retângulo (x, y, w, h) da janela, em pt com origem no topo (SCStreamConfiguration.sourceRect),
    que cobre `box` sem esticar: tira a barra de título vazia, recorta a sobra (cover) com âncora no
    topo (o que importa fica em cima) e centra na horizontal. (0, 0, 0, 0) se não sobra conteúdo."""
    width, height = (float(v) for v in window_size)
    box_w, box_h = (float(v) for v in box)
    top = TITLEBAR if titlebar_empty and height > TITLEBAR else 0.0
    height -= top
    if width <= 0 or height <= 0 or box_w <= 0 or box_h <= 0:
        return 0.0, 0.0, 0.0, 0.0
    aspect = box_w / box_h
    if width / height > aspect:      # larga demais: corta os lados
        src_w, src_h = height * aspect, height
        return (width - src_w) / 2, top, src_w, src_h
    src_w, src_h = width, width / aspect  # alta demais: corta embaixo (âncora no topo)
    return 0.0, top, src_w, src_h


def capture_pixels(box: Tuple[float, float], scale: float, source: Tuple[float, float, float, float]
                   ) -> Tuple[int, int]:
    """Tamanho pedido ao SCK: a caixa na escala da tela (2x no Retina), nunca maior que a fonte em
    pixels (nunca ampliar); a redução fica com o filtro de qualidade do SCK/AppKit."""
    scale = max(float(scale), 1.0)
    want_w, want_h = box[0] * scale, box[1] * scale
    have_w, have_h = source[2] * scale, source[3] * scale
    k = min(1.0, have_w / want_w if want_w else 0.0, have_h / want_h if want_h else 0.0)
    return max(int(round(want_w * k)), 0), max(int(round(want_h * k)), 0)


def _load_sck():
    try:
        import ScreenCaptureKit
    except Exception:  # not installed (or broken): no thumbnails, icons only
        return None
    return ScreenCaptureKit


def _preflight() -> bool:
    try:
        import Quartz
        return bool(Quartz.CGPreflightScreenCaptureAccess())
    except Exception:
        return False


def _to_image(cgimage):
    import AppKit
    return AppKit.NSImage.alloc().initWithCGImage_size_(cgimage, AppKit.NSZeroSize)


class WindowThumbnails:
    def __init__(self, logger=None, enabled: Callable[[], bool] = lambda: False,
                 preflight: Optional[Callable[[], bool]] = None, sck=None,
                 to_image: Optional[Callable] = None, schedule: Optional[Callable] = None,
                 framing: Optional[Tuple[Tuple[float, float], float, bool]] = None) -> None:
        """`framing` = (caixa em pt, escala da tela, barra de título vazia): pede ao SCK só o recorte
        `cover_source_rect` na escala da tela. None = o comportamento do alternador (janela inteira)."""
        self.logger = logger or LOGGER
        self.framing = framing
        self._enabled = enabled
        self._preflight = preflight or _preflight
        self._sck = sck            # None: imported on the first request that needs it
        self._sck_loaded = sck is not None
        self._to_image = to_image or _to_image
        self._schedule = schedule or (lambda f, *a: f(*a))
        self._lock = threading.Lock()
        self._generation = 0
        self._cache: Dict[int, object] = {}
        self._said = None          # the last reason logged for having no thumbnails, logged once

    # -- state
    def _say(self, reason: Optional[str]) -> None:
        if reason != self._said:
            self._said = reason
            if reason:
                self.logger.info("window switcher: no thumbnails (%s), app icons only", reason)

    def _module(self):
        if not self._sck_loaded:
            self._sck_loaded = True
            self._sck = _load_sck()
        return self._sck

    def available(self) -> bool:
        """Key on, SCK importable and complete, Screen Recording granted. Never asks for it."""
        try:
            if not self._enabled():
                return False
        except Exception:
            return False
        sck = self._module()
        if sck is None or not all(hasattr(sck, name) for name in (
                "SCShareableContent", "SCContentFilter", "SCStreamConfiguration", "SCScreenshotManager")):
            self._say(NO_SCK)
            return False
        try:
            granted = bool(self._preflight())
        except Exception:
            granted = False
        if not granted:
            self._say(NO_PERMISSION)
            return False
        self._say(None)
        return True

    def cached(self, wid: int):
        """The last thumbnail of `wid`, or None; always None while the key is off."""
        try:
            if not self._enabled():
                return None
        except Exception:
            return None
        with self._lock:
            return self._cache.get(wid)

    def _forget(self) -> None:
        with self._lock:
            self._cache.clear()

    def cancel(self) -> None:
        with self._lock:
            self._generation += 1

    # -- main thread
    def request(self, windows: Iterable, on_ready: Callable) -> int:
        """Ask SCK for thumbnails of `windows` (not the minimized); returns this request's number."""
        wanted = [w for w in windows if not getattr(w, "minimized", False)][:MAX_WINDOWS]
        with self._lock:
            self._generation += 1
            generation = self._generation
            keep = {w.wid for w in wanted}
            for wid in [wid for wid in self._cache if wid not in keep]:
                del self._cache[wid]
        if not wanted:
            return generation
        if not self.available():
            self._forget()   # key off or permission gone: old pictures must not come back as current
            return generation
        sck = self._sck
        wids = {int(w.wid) for w in wanted}

        def content_ready(content, error):
            try:
                if error is not None or content is None or not self._current(generation):
                    if error is not None:
                        self.logger.debug("window switcher: shareable content failed: %s", error)
                    return
                windows = content.windows() or ()
            except Exception:
                self.logger.debug("window switcher: shareable content unusable", exc_info=True)
                return
            for scw in windows:
                try:   # one window SCK cannot capture must not cost the others their thumbnail
                    wid = int(scw.windowID())
                    if wid in wids:
                        self._capture(sck, scw, wid, generation, on_ready)
                except Exception:
                    self.logger.debug("window switcher: window unusable", exc_info=True)

        try:
            sck.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                True, False, content_ready)
        except Exception:
            self.logger.debug("window switcher: shareable content refused", exc_info=True)
        return generation

    # -- any thread (SCK's queues)
    def _current(self, generation: int) -> bool:
        with self._lock:
            return generation == self._generation

    def _deliver(self, generation: int, on_ready: Callable, wid: int, image) -> None:
        """Main thread: hand the picture over unless a newer show or a hide came in meanwhile, or the
        key went off / Screen Recording was taken back while SCK was busy (only checked, never asked)."""
        if not self._current(generation):
            return
        try:
            if not self._enabled() or not self._preflight():
                self._forget()
                return
        except Exception:
            return
        on_ready(wid, image)

    def _capture(self, sck, scw, wid: int, generation: int, on_ready: Callable) -> None:
        frame = scw.frame()
        size = (float(frame.size.width), float(frame.size.height))
        source = None
        if self.framing is not None:   # Linha do Tempo/Captura: cover sem barra vazia, na escala da tela
            box, scale, titlebar_empty = self.framing
            source = cover_source_rect(size, box, titlebar_empty)
            width, height = capture_pixels(box, scale, source)
        else:                          # alternador: a janela inteira, contida na caixa (como antes)
            width, height = fit(size, MAX_PIXELS)
        if width < 1 or height < 1:
            return
        content_filter = sck.SCContentFilter.alloc().initWithDesktopIndependentWindow_(scw)
        configuration = sck.SCStreamConfiguration.alloc().init()
        configuration.setWidth_(int(width))
        configuration.setHeight_(int(height))
        if source is not None:
            configuration.setSourceRect_(((source[0], source[1]), (source[2], source[3])))
        configuration.setShowsCursor_(False)

        def image_ready(cgimage, error):
            try:
                if error is not None or cgimage is None or not self._current(generation):
                    return
                image = self._to_image(cgimage)
                if image is None:
                    return
                with self._lock:
                    if generation != self._generation:
                        return
                    self._cache[wid] = image
                self._schedule(self._deliver, generation, on_ready, wid, image)
            except Exception:
                self.logger.debug("window switcher: thumbnail of %s unusable", wid, exc_info=True)

        sck.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(
            content_filter, configuration, image_ready)
