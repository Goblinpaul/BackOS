"""Window list and focus for the window switcher (Fase 2, piece 3), macOS.

`MacWindows.list()` gives the normal windows, front to back, from CGWindowListCopyWindowInfo
(layer 0, not transparent, not tiny, not this app's own): first this Space's, then those the window
server lists as off screen (other Spaces, full-screen apps elsewhere; `other_space`), then the
minimized ones (`minimized`, told apart by the app's AXMinimized). Off-screen entries that are not
minimized and have no title are hidden helpers and are dropped. A window as big as a display is
marked `fullscreen`. Titles need Screen Recording, which the app already has for the capture;
without it the panel shows the app name and off-screen windows that are not minimized are dropped.

`MacWindows.focus(window)` brings one window forward: the Accessibility API has no
kCGWindowNumber, so the AX window is matched to the CG one by frame and title (`pick_ax_window`),
un-minimized, made main and raised, and then its app is activated. Two identical windows of one
app (same title, same frame) can swap: the plan's known limit.

Quartz, AppKit and ApplicationServices are imported only when first needed, and each can be
injected, so the logic here is tested with fakes on any machine.
"""

import logging
import os
from dataclasses import replace
from typing import Iterable, List, Optional, Sequence, Tuple

from core.window_switcher import Window

LOGGER = logging.getLogger(__name__)

MIN_SIDE = 40          # windows narrower or shorter than this are toolbars, badges, popovers
FRAME_SLACK = 2.0      # points of difference still counted as the same frame
ACTIVATE_IGNORING_OTHER_APPS = 1 << 1  # NSApplicationActivateIgnoringOtherApps
# Accessibility attribute and action names (system identifiers, not text a person reads).
AX_POSITION, AX_SIZE, AX_TITLE, AX_WINDOWS = "AXPosition", "AXSize", "AXTitle", "AXWindows"
AX_MINIMIZED, AX_MAIN, AX_RAISE = "AXMinimized", "AXMain", "AXRaise"


def _bounds(info) -> Tuple[float, ...]:
    raw = info.get("kCGWindowBounds") or {}
    try:
        return (float(raw.get("X", 0)), float(raw.get("Y", 0)),
                float(raw.get("Width", 0)), float(raw.get("Height", 0)))
    except (TypeError, ValueError, AttributeError):
        return ()


def windows_from_info(infos: Iterable, own_pid: int, min_side: float = MIN_SIDE,
                      include_offscreen: bool = False) -> List[Window]:
    """The switchable windows in CGWindowList order (front to back), each id once.

    With `include_offscreen` (a kCGWindowListOptionAll listing) the entries the window server does
    not show right now are kept too, marked `other_space=True`: the caller then tells the minimized
    ones apart (`mark_minimized`) and drops what is neither (`drop_unusable_offscreen`)."""
    found, seen = [], set()
    for info in infos or ():
        try:
            if int(info.get("kCGWindowLayer", -1)) != 0:
                continue
            if float(info.get("kCGWindowAlpha", 1.0)) <= 0:
                continue
            pid = int(info.get("kCGWindowOwnerPID", -1))
            app = str(info.get("kCGWindowOwnerName") or "").strip()
            if pid <= 0 or pid == own_pid or not app:
                continue
            bounds = _bounds(info)
            if len(bounds) != 4 or bounds[2] < min_side or bounds[3] < min_side:
                continue
            offscreen = include_offscreen and not info.get("kCGWindowIsOnscreen", False)
            wid = int(info.get("kCGWindowNumber", 0))
            if wid in seen:
                continue
            seen.add(wid)
            found.append(Window(wid=wid, pid=pid, app=app, title=str(info.get("kCGWindowName") or ""),
                                other_space=bool(offscreen), bounds=bounds))
        except Exception:
            LOGGER.debug("skipping an unreadable window entry", exc_info=True)
    return found


def is_fullscreen(bounds: Sequence[float], screens: Iterable[Sequence[float]]) -> bool:
    """A window whose frame is a whole display (the menu bar and Dock gone) is in full screen.
    NOTE (not measured on a Mac): a borderless window sized to a display reads the same."""
    return len(bounds) == 4 and any(_same_frame(bounds, screen) for screen in screens)


def mark_minimized(window: Window, ax_candidates: Sequence[tuple], minimized_of) -> Window:
    """`window` (off screen) with `minimized=True` when the app's matching AX window is minimized.

    `ax_candidates` are `(handle, title, frame)`; `minimized_of(handle)` reads AXMinimized. The match
    needs the frame or a non-empty title to agree: an app's lone AX window is not taken for a hidden
    helper window. The `other_space` mark goes when it is minimized (a minimized window is not on a
    Space the user can be elsewhere from)."""
    title = window.title or ""
    related = [c for c in ax_candidates if _same_frame(c[2], window.bounds) or (title and (c[1] or "") == title)]
    handle = pick_ax_window(related, title, window.bounds)
    if handle is not None and minimized_of(handle):
        return replace(window, minimized=True, other_space=False)
    return window


def drop_unusable_offscreen(windows: Iterable[Window]) -> List[Window]:
    """Off-screen windows that are not minimized and have no title are helpers an app keeps hidden
    (or, without Screen Recording, unreadable): left out. Everything on screen stays."""
    return [w for w in windows if not w.other_space or w.minimized or (w.title or "").strip()]


def mark_fullscreen(windows: Iterable[Window], screens: Sequence[Sequence[float]]) -> List[Window]:
    return [replace(w, fullscreen=True) if is_fullscreen(w.bounds, screens) else w for w in windows]


def _same_frame(a: Sequence[float], b: Sequence[float]) -> bool:
    return len(a) == 4 and len(b) == 4 and all(abs(x - y) <= FRAME_SLACK for x, y in zip(a, b))


def pick_ax_window(candidates: Sequence[tuple], title: str, bounds: Sequence[float]):
    """The AX window handle that is `title`/`bounds`, from `(handle, title, frame)` candidates.

    Frame and title both match > frame only > title only (a window moved since the listing) >
    the app's only window. None when it stays ambiguous."""
    title = title or ""
    both = [c for c in candidates if _same_frame(c[2], bounds) and (c[1] or "") == title]
    frame = [c for c in candidates if _same_frame(c[2], bounds)]
    named = [c for c in candidates if title and (c[1] or "") == title]
    for group in (both, frame, named):
        if group:
            return group[0][0]
    return candidates[0][0] if len(candidates) == 1 else None


class MacWindows:
    def __init__(self, quartz=None, appkit=None, ax=None, own_pid: Optional[int] = None,
                 all_spaces: bool = True, screen_frames=None) -> None:
        self._all_spaces = all_spaces
        self._screen_frames = screen_frames  # callable -> [(x, y, w, h)], injected by tests
        self._quartz = quartz
        self._appkit = appkit
        self._ax = ax
        self._own_pid = os.getpid() if own_pid is None else own_pid

    def _q(self):
        if self._quartz is None:
            import Quartz
            self._quartz = Quartz
        return self._quartz

    def _a(self):
        if self._appkit is None:
            import AppKit
            self._appkit = AppKit
        return self._appkit

    def _x(self):
        if self._ax is None:
            import ApplicationServices
            self._ax = ApplicationServices
        return self._ax

    def list(self) -> List[Window]:
        """Windows on this Space front to back, then those on other Spaces (and in full screen
        elsewhere), then minimized ones. With `all_spaces` off, or when the window server refuses the
        wide listing, only the current Space is read."""
        q = self._q()
        exclude = q.kCGWindowListExcludeDesktopElements
        infos, wide = None, False
        if self._all_spaces:
            try:
                infos = q.CGWindowListCopyWindowInfo(getattr(q, "kCGWindowListOptionAll", 0) | exclude,
                                                     q.kCGNullWindowID)
                wide = infos is not None
            except Exception:
                LOGGER.debug("wide window listing failed", exc_info=True)
        if infos is None:
            infos = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly | exclude, q.kCGNullWindowID)
        windows = windows_from_info(infos, self._own_pid, include_offscreen=wide)
        if wide:
            windows = drop_unusable_offscreen(self._mark_minimized(windows))
        try:
            return mark_fullscreen(windows, self._screens())
        except Exception:
            LOGGER.debug("could not read the display frames", exc_info=True)
            return windows

    def _screens(self) -> List[Tuple[float, ...]]:
        if self._screen_frames is not None:
            return list(self._screen_frames())
        q = self._q()
        error, ids, _count = q.CGGetActiveDisplayList(16, None, None)
        frames = []
        for display in ids or ():
            r = q.CGDisplayBounds(display)
            frames.append((float(r.origin.x), float(r.origin.y), float(r.size.width), float(r.size.height)))
        return frames

    def _mark_minimized(self, windows: List[Window]) -> List[Window]:
        """Ask each app with off-screen windows (once) which of its AX windows are minimized."""
        by_pid = {}
        for window in windows:
            if window.other_space:
                by_pid.setdefault(window.pid, None)
        for pid in by_pid:
            try:
                application = self._x().AXUIElementCreateApplication(pid)
                by_pid[pid] = [(element, str(self._get(element, AX_TITLE) or ""), self._frame(element))
                               for element in (self._get(application, AX_WINDOWS) or ())]
            except Exception:
                LOGGER.debug("could not read the AX windows of %s", pid, exc_info=True)
        return [mark_minimized(w, by_pid[w.pid], lambda h: bool(self._get(h, AX_MINIMIZED)))
                if w.other_space and by_pid.get(w.pid) else w for w in windows]

    # -- Accessibility helpers: every AX read is (error, value); a non-zero error reads as None.
    def _get(self, element, attribute):
        try:
            error, value = self._x().AXUIElementCopyAttributeValue(element, attribute, None)
        except Exception:
            return None
        return value if error == 0 else None

    def _point(self, value, kind):
        if value is None:
            return None
        try:
            ok, point = self._x().AXValueGetValue(value, kind, None)
        except Exception:
            return None
        return point if ok else None

    def _frame(self, element) -> Tuple[float, ...]:
        ax = self._x()
        position = self._point(self._get(element, AX_POSITION), ax.kAXValueCGPointType)
        size = self._point(self._get(element, AX_SIZE), ax.kAXValueCGSizeType)
        if position is None or size is None:
            return ()
        try:
            return float(position.x), float(position.y), float(size.width), float(size.height)
        except Exception:
            return ()

    def _raise(self, window: Window) -> bool:
        ax = self._x()
        application = ax.AXUIElementCreateApplication(window.pid)
        candidates = [(element, str(self._get(element, AX_TITLE) or ""), self._frame(element))
                      for element in (self._get(application, AX_WINDOWS) or ())]
        element = pick_ax_window(candidates, window.title, window.bounds)
        if element is None:
            return False
        if self._get(element, AX_MINIMIZED):
            ax.AXUIElementSetAttributeValue(element, AX_MINIMIZED, False)
        ax.AXUIElementSetAttributeValue(element, AX_MAIN, True)
        ax.AXUIElementPerformAction(element, AX_RAISE)
        return True

    def focus(self, window: Window) -> bool:
        """Bring `window` forward. False when its app is gone; the app is still activated when the
        exact window could not be matched (the app's front window then wins)."""
        appkit = self._a()
        app = appkit.NSRunningApplication.runningApplicationWithProcessIdentifier_(window.pid)
        if app is None:
            return False
        try:
            raised = self._raise(window)
        except Exception:
            LOGGER.debug("could not raise the AX window", exc_info=True)
            raised = False
        app.activateWithOptions_(getattr(appkit, "NSApplicationActivateIgnoringOtherApps",
                                         ACTIVATE_IGNORING_OTHER_APPS))
        if not raised:
            LOGGER.info("window switcher: %s activated without matching window %s", window.app, window.wid)
        return True
