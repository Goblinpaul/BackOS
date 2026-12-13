"""WindowsOS 1.1: one capture on the PC, as a model any UI can drive (no widget, no look here).

A session starts from frames frozen at one instant (one per screen, only on the user's explicit
action), lets the UI pick Area / Window / Screen / Text, draw on the selection (core.annotation),
and finishes with Copy, Save (to the shared history), Save as, Pin or Read text. The UI paints
with screenshot_paint and shows what this model holds; fonts, colours and controls are the UI's.

Coordinates: a selection lives on ONE screen, in that screen's view points (origin at its top
left); the frame is in device pixels, `ratio` pixels a point. Window rectangles come in physical
pixels (window_list_win) and are converted with the ratio of the screen holding their centre.
Real limits (documented in docs/redesign/captura-win-plano.md): a selection does not span two
screens; a window straddling two screens is cut at the edge of the screen holding its centre.
Nothing is uploaded, nothing is logged; window titles stay in memory unless saved with the capture.
"""

import os
from typing import NamedTuple

from core.annotation import Drawing
from core.capture_history import KINDS

MODES = KINDS  # area, window, screen, text: the same words the history files
MIN_SELECTION = 4.0
HANDLE_REACH = 6.0  # how near a side a press grabs it, in points (the Mac's)

class ScreenFrame(NamedTuple):
    """physical: (x, y, w, h) in physical pixels on the virtual desktop; logical: (x, y, w, h) in Qt
    points; ratio: device pixels a point; image: the frozen QImage (w*ratio x h*ratio pixels)."""
    name: str
    physical: tuple
    logical: tuple
    ratio: float
    image: object


def _monitors_physical():
    """{device name: (x, y, w, h)} in physical pixels from Win32; {} off Windows or on failure."""
    if os.name != "nt":
        return {}
    import ctypes
    from ctypes import wintypes

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]

    user32 = ctypes.WinDLL("user32")
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)
    user32.EnumDisplayMonitors.argtypes = (wintypes.HDC, ctypes.POINTER(wintypes.RECT), proc, wintypes.LPARAM)
    user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW))
    found = {}

    def visit(monitor, _dc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            r = info.rcMonitor
            found[info.szDevice] = (r.left, r.top, r.right - r.left, r.bottom - r.top)
        return True

    try:
        user32.EnumDisplayMonitors(None, None, proc(visit), 0)
    except OSError:
        return {}
    return found


def freeze(screens=None, physical=None):
    """Every screen grabbed now, in Qt's order. Call only on the user's action (shortcut, button):
    this reads the desktop. `physical` maps a screen name to its physical rectangle (Win32 by
    default); without a match the logical top left and the grabbed size stand in."""
    from PySide6.QtGui import QGuiApplication

    screens = QGuiApplication.screens() if screens is None else screens
    physical = _monitors_physical() if physical is None else physical
    frames = []
    for screen in screens:
        image = screen.grabWindow(0).toImage()
        g = screen.geometry()
        logical = (g.x(), g.y(), g.width(), g.height())
        ratio = image.width() / g.width() if g.width() else screen.devicePixelRatio()
        rect = physical.get(screen.name(), (g.x(), g.y(), image.width(), image.height()))
        frames.append(ScreenFrame(screen.name(), rect, logical, ratio, image))
    return frames


def screen_of_physical(frames, point):
    """Index of the frame whose physical rectangle holds `point`; None off every screen."""
    for index, frame in enumerate(frames):
        x, y, w, h = frame.physical
        if x <= point[0] < x + w and y <= point[1] < y + h:
            return index
    return None


def physical_to_local(frames, rect):
    """A physical (left, top, right, bottom) rectangle as (screen index, (x, y, w, h) view points of
    that screen), clipped to it. The screen is the one holding the centre; None off every screen."""
    left, top, right, bottom = rect
    index = screen_of_physical(frames, ((left + right) / 2, (top + bottom) / 2))
    if index is None:
        return None
    frame = frames[index]
    sx, sy, sw, sh = frame.physical
    left, top = max(left, sx), max(top, sy)
    right, bottom = min(right, sx + sw), min(bottom, sy + sh)
    r = frame.ratio
    return index, ((left - sx) / r, (top - sy) / r, (right - left) / r, (bottom - top) / r)


def normalised(start, end):
    (x1, y1), (x2, y2) = start, end
    return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)


def hit_test(selection, point, reach=HANDLE_REACH):
    """Which part of a standing selection a press lands on: a side or corner ("n", "se", ...; north
    is up, view origin top left), "inside", or None outside. As capture_mac.hit_test, y flipped."""
    x, y, width, height = selection
    px, py = point
    if not (x - reach <= px <= x + width + reach and y - reach <= py <= y + height + reach):
        return None
    left, right = abs(px - x), abs(px - (x + width))
    top, bottom = abs(py - y), abs(py - (y + height))
    vertical = ""
    if top <= reach or bottom <= reach:
        vertical = "n" if top <= bottom else "s"
    horizontal = ""
    if left <= reach or right <= reach:
        horizontal = "w" if left <= right else "e"
    return (vertical + horizontal) or "inside"


def adjust_selection(before, part, origin, point, bounds):
    """`before` moved ("inside") or with the grabbed sides following the pointer from `origin` to
    `point`, kept inside `bounds` (width, height). Past the opposite side the rectangle flips."""
    x, y, width, height = before
    bound_w, bound_h = bounds
    dx, dy = point[0] - origin[0], point[1] - origin[1]
    if part == "inside":
        return (min(max(x + dx, 0.0), bound_w - width), min(max(y + dy, 0.0), bound_h - height), width, height)
    left, right, top, bottom = x, x + width, y, y + height
    if "w" in part:
        left = min(max(left + dx, 0.0), bound_w)
    if "e" in part:
        right = min(max(right + dx, 0.0), bound_w)
    if "n" in part:
        top = min(max(top + dy, 0.0), bound_h)
    if "s" in part:
        bottom = min(max(bottom + dy, 0.0), bound_h)
    return normalised((left, top), (right, bottom))


class Session:
    """One capture from frozen frames to a finished image. `windows` is window_list_win.windows()
    taken at the same instant (front to back, physical pixels)."""

    def __init__(self, frames, windows=(), mode="area"):
        if not frames:
            raise ValueError("no frame to capture")
        self.frames = list(frames)
        self.windows = list(windows)
        self.drawing = Drawing()
        self.screen = 0
        self.selection = None  # (x, y, w, h) in view points of self.screen
        self.title = ""
        self.text = ""
        self.set_mode(mode)

    # -- picking -------------------------------------------------------------------------------

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError("mode must be one of %r" % (MODES,))
        self.mode = mode

    def view_size(self, index=None):
        logical = self.frames[self.screen if index is None else index].logical
        return logical[2], logical[3]

    def _clip(self, rect, index):
        width, height = self.view_size(index)
        x, y, w, h = rect
        left, top = max(x, 0.0), max(y, 0.0)
        right, bottom = min(x + w, width), min(y + h, height)
        if right - left < MIN_SELECTION or bottom - top < MIN_SELECTION:
            return None
        return left, top, right - left, bottom - top

    def select_area(self, index, start, end):
        """A dragged rectangle on screen `index` (view points). False, and nothing kept, when too small."""
        rect = self._clip(normalised(start, end), index)
        if rect is None:
            return False
        self.screen, self.selection, self.title, self.text = index, rect, "", ""
        self.drawing = Drawing()
        return True

    def select_screen(self, index):
        width, height = self.view_size(index)
        self.screen, self.selection, self.title, self.text = index, (0.0, 0.0, float(width), float(height)), "", ""
        self.drawing = Drawing()
        return True

    def window_under(self, physical_point):
        from window_list_win import window_at

        return window_at(self.windows, physical_point)

    def select_window(self, physical_point):
        """The front-most window under the pointer (physical pixels); over the desktop, the screen
        under it (as the Mac does). False off every screen."""
        window = self.window_under(physical_point)
        if window is not None:
            placed = physical_to_local(self.frames, window["rect"])
            if placed is not None and self._clip(placed[1], placed[0]) is not None:
                self.screen, self.selection = placed[0], self._clip(placed[1], placed[0])
                self.title, self.text = window.get("title", ""), ""
                self.drawing = Drawing()
                return True
        index = screen_of_physical(self.frames, physical_point)
        return False if index is None else self.select_screen(index)

    def move_selection(self, dx, dy):
        """Drags the selection, kept whole inside its screen."""
        if self.selection is None:
            return False
        width, height = self.view_size()
        x, y, w, h = self.selection
        self.selection = (min(max(x + dx, 0.0), width - w), min(max(y + dy, 0.0), height - h), w, h)
        return True

    def part_at(self, point):
        """What a press at `point` (view points) grabs of the selection: see hit_test."""
        return None if self.selection is None else hit_test(self.selection, point)

    def adjust(self, before, part, origin, point):
        """A drag of a side, a corner or the inside (part_at) from `origin` to `point`, the selection
        being `before` when it began. The drawing stays (it is in screen points). False when the
        result would be too small, and the selection is left as it was."""
        if part is None or before is None:
            return False
        rect = adjust_selection(before, part, origin, point, self.view_size())
        if rect[2] < MIN_SELECTION or rect[3] < MIN_SELECTION:
            return False
        self.selection = rect
        return True

    # -- keys ----------------------------------------------------------------------------------

    def undo(self):
        return self.drawing.undo()

    def redo(self):
        return self.drawing.redo()

    def perform(self, action, history=None, clipboard=None):
        """Runs an action of capture_keys_win.editor_action (or a toolbar button of the same name).
        Returns (done, close): what it gave back (True/False, the history entry, ...) and whether
        the capture's screens should now go. "close" is Esc: nothing is saved."""
        if action == "close":
            self.drawing.cancel()
            return True, True
        if action == "undo":
            return self.undo(), False
        if action == "redo":
            return self.redo(), False
        if action == "copy_close":
            done = self.copy(clipboard)
            return done, done
        if action == "save":
            if history is None:
                raise ValueError("save needs the history")
            entry = self.save(history)
            return entry, entry is not None
        raise ValueError("unknown action %r" % (action,))

    # -- result --------------------------------------------------------------------------------

    @property
    def frame(self):
        return self.frames[self.screen]

    def image(self):
        """The finished capture at full resolution with the drawing on it; None with no selection."""
        if self.selection is None:
            return None
        from screenshot_paint import render

        shapes = self.drawing.translated(0, 0)
        return render(self.frame.image, self.selection, shapes, self.frame.ratio)

    def pick_colour(self, point):
        """Eyedropper: `#RRGGBB` under a view point of the current screen."""
        from screenshot_paint import pick_colour

        return pick_colour(self.frame.image, point, self.view_size())

    # -- actions -------------------------------------------------------------------------------

    def copy(self, clipboard=None):
        """Puts the image on the clipboard (the text too, after Read text). False with nothing to copy."""
        image = self.image()
        if image is None:
            return False
        if clipboard is None:
            from PySide6.QtGui import QGuiApplication

            clipboard = QGuiApplication.clipboard()
        if self.mode == "text" and self.text:
            clipboard.setText(self.text)
        else:
            clipboard.setImage(image)
        return True

    def save(self, history):
        """Files the capture in the shared history (core.capture_history); its entry, or None."""
        from screenshot_paint import png_bytes, thumbnail

        image = self.image()
        if image is None:
            return None
        return history.add(png_bytes(image), self.mode, image.width(), image.height(), title=self.title,
                           text=self.text, thumb=png_bytes(thumbnail(image)))

    def save_as(self, path):
        """Writes the PNG where the user chose (the dialog is the UI's). False on failure."""
        image = self.image()
        return image is not None and bool(image.save(path, "PNG"))

    def pin(self):
        """What a pinned capture window needs: the image, its size in points and where it sat, so the
        UI opens it frameless and on top exactly over the selection. None with no selection."""
        image = self.image()
        if image is None:
            return None
        x, y, w, h = self.selection
        lx, ly = self.frame.logical[:2]
        return {"image": image, "position": (lx + x, ly + y), "size": (w, h), "ratio": self.frame.ratio}

    def read_text(self, recognise=None, language=None):
        """Read text on the selection (Windows OCR). (status, text) as ocr_win.recognise; the text is
        kept for copy/save. The image read is the frame without the drawing."""
        if self.selection is None:
            return "failed", ""
        if recognise is None:
            from ocr_win import recognise
        from screenshot_paint import render

        status, text = recognise(render(self.frame.image, self.selection, [], self.frame.ratio), language)
        self.text = text if status == "ok" else ""  # never a previous selection's text
        return status, text
