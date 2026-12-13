"""The window switcher's panel on the Mac (Fase 2, piece 4).

A borderless, non-activating panel with one tile per window (app icon + `App — Title`), the
selected tile lit. `WindowSwitcherUI.show/select/hide` are called from the link thread by
`core.window_switcher.SwitcherInjector`; each only schedules the AppKit work on the main thread
(`AppHelper.callAfter`) and returns, so the injector never waits on the UI. A click on a tile calls
`on_choose(index)` on the main thread.

The geometry (`grid`, `page`, `centred`, `hit`) is plain Python and tested off the Mac.
"""

import math
from typing import List, Optional, Sequence, Tuple

TILE = (176.0, 132.0)   # width, height
ICON = 64.0
GAP = 10.0
PADDING = 18.0
LABEL_HEIGHT = 34.0     # two lines of 12pt text
BADGE = 28.0            # the app icon drawn on a thumbnail's corner (piece 6)
SCREEN_SHARE = 0.9      # the panel never takes more than this much of the screen's width/height


def grid(count: int, screen_size: Tuple[float, float]) -> Tuple[int, int, int]:
    """(columns, rows, capacity) for `count` tiles on a screen of `screen_size` points."""
    if count <= 0:
        return 0, 0, 0
    width, height = screen_size
    fit_cols = max(1, int((width * SCREEN_SHARE - 2 * PADDING + GAP) // (TILE[0] + GAP)))
    fit_rows = max(1, int((height * SCREEN_SHARE - 2 * PADDING + GAP) // (TILE[1] + GAP)))
    columns = min(count, fit_cols)
    rows = min(fit_rows, math.ceil(count / columns))
    return columns, rows, columns * rows


def page(count: int, capacity: int, index: int) -> Tuple[int, int]:
    """[start, end) of the windows shown: the whole list when it fits, else the page holding `index`."""
    if capacity <= 0 or count <= capacity:
        return 0, max(0, count)
    start = (index // capacity) * capacity
    return start, min(count, start + capacity)


def panel_size(columns: int, rows: int) -> Tuple[float, float]:
    return (2 * PADDING + columns * TILE[0] + max(0, columns - 1) * GAP,
            2 * PADDING + rows * TILE[1] + max(0, rows - 1) * GAP)


def tile_rect(slot: int, columns: int) -> Tuple[float, float, float, float]:
    """The slot's rectangle in the panel's flipped (top-left origin) coordinates."""
    row, column = divmod(slot, columns)
    return (PADDING + column * (TILE[0] + GAP), PADDING + row * (TILE[1] + GAP), TILE[0], TILE[1])


def hit(point: Tuple[float, float], shown: int, columns: int) -> Optional[int]:
    """The slot under `point` (flipped coordinates), None between tiles or outside."""
    x, y = point
    for slot in range(shown):
        left, top, width, height = tile_rect(slot, columns)
        if left <= x < left + width and top <= y < top + height:
            return slot
    return None


def thumb_rect(tile: Tuple[float, float, float, float],
               image_size: Tuple[float, float]) -> Tuple[float, float, float, float]:
    """Where a thumbnail of `image_size` is drawn in `tile` (flipped): fitted above the label, centred."""
    from window_thumbs_mac import fit
    left, top, width, height = tile
    box = (width - 16.0, height - LABEL_HEIGHT - 20.0)
    w, h = fit(image_size, box)
    return left + (width - w) / 2.0, top + 8.0 + (box[1] - h) / 2.0, w, h


def centred(size: Tuple[float, float], screen: Sequence[float]) -> Tuple[float, float]:
    """Origin (Cocoa, bottom-left) that centres `size` on the `screen` frame (x, y, w, h)."""
    x, y, width, height = screen
    return x + (width - size[0]) / 2.0, y + (height - size[1]) / 2.0


try:
    import AppKit
    import objc
    from PyObjCTools import AppHelper
except ImportError:  # the geometry above is tested off the Mac
    AppKit = None


if AppKit is not None:
    import theme

    class SwitcherPanel(AppKit.NSPanel):
        def canBecomeKeyWindow(self):
            return False

        def canBecomeMainWindow(self):
            return False

    class SwitcherView(AppKit.NSView):
        def initWithFrame_(self, frame):
            self = objc.super(SwitcherView, self).initWithFrame_(frame)
            if self is None:
                return None
            self.items = []      # (icon NSImage or None, label[, thumbnail NSImage or None])
            self.selected = -1   # slot, not window index
            self.columns = 1
            self.on_click = None
            return self

        def isFlipped(self):
            return True

        def acceptsFirstMouse_(self, event):
            return True

        def drawRect_(self, rect):
            bounds = self.bounds()
            theme.colour("panel").setFill()
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                bounds, theme.RADIUS["keycap"], theme.RADIUS["keycap"]).fill()
            style = AppKit.NSMutableParagraphStyle.alloc().init()
            style.setAlignment_(AppKit.NSTextAlignmentCenter)
            style.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
            for slot, item in enumerate(self.items):
                icon, label = item[0], item[1]
                thumb = item[2] if len(item) > 2 else None
                left, top, width, height = tile_rect(slot, self.columns)
                tile = AppKit.NSMakeRect(left, top, width, height)
                if slot == self.selected:
                    theme.colour("signal_dim").setFill()
                    path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(tile, 8.0, 8.0)
                    path.fill()
                    theme.colour("signal").setStroke()
                    path.setLineWidth_(2.0)
                    path.stroke()
                if thumb is not None:
                    size = thumb.size()
                    x, y, w, h = thumb_rect((left, top, width, height), (size.width, size.height))
                    thumb.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
                        AppKit.NSMakeRect(x, y, w, h),
                        AppKit.NSZeroRect, AppKit.NSCompositingOperationSourceOver, 1.0, True, None)
                    if icon is not None:
                        icon.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
                            AppKit.NSMakeRect(x + w - BADGE + 6.0, y + h - BADGE + 6.0, BADGE, BADGE),
                            AppKit.NSZeroRect, AppKit.NSCompositingOperationSourceOver, 1.0, True, None)
                elif icon is not None:
                    icon.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
                        AppKit.NSMakeRect(left + (width - ICON) / 2.0, top + 12.0, ICON, ICON),
                        AppKit.NSZeroRect, AppKit.NSCompositingOperationSourceOver, 1.0, True, None)
                attributes = {AppKit.NSFontAttributeName: theme.font(12.0, 500),
                              AppKit.NSForegroundColorAttributeName: theme.colour("ink"),
                              AppKit.NSParagraphStyleAttributeName: style}
                AppKit.NSString.stringWithString_(label).drawWithRect_options_attributes_(
                    AppKit.NSMakeRect(left + 8.0, top + height - LABEL_HEIGHT - 8.0, width - 16.0, LABEL_HEIGHT),
                    AppKit.NSStringDrawingUsesLineFragmentOrigin | AppKit.NSStringDrawingTruncatesLastVisibleLine,
                    attributes)

        def mouseDown_(self, event):
            point = self.convertPoint_fromView_(event.locationInWindow(), None)
            slot = hit((point.x, point.y), len(self.items), self.columns)
            if slot is not None and self.on_click is not None:
                self.on_click(slot)


class WindowSwitcherUI:
    """`show(windows, index)`, `select(index)`, `hide()` from any thread; AppKit only on the main one."""

    def __init__(self, logger, on_choose=None, schedule=None, thumbnails=None) -> None:
        self.logger = logger
        self.on_choose = on_choose
        self._schedule = schedule or (AppHelper.callAfter if AppKit is not None else (lambda f, *a: f(*a)))
        self._panel = None
        self._view = None
        self._windows: List = []
        self._index = 0
        self._start = 0
        self._capacity = 0
        self._icons = {}
        # Piece 6: a window_thumbs_mac.WindowThumbnails, or None. Without it, or without the
        # permission, the tiles keep the app icon.
        self.thumbnails = thumbnails

    # -- any thread
    def show(self, windows, index):
        self._schedule(self._show, list(windows), index)

    def select(self, index):
        self._schedule(self._select, index)

    def hide(self):
        self._schedule(self._hide)

    # -- main thread
    def _screen(self):
        mouse = AppKit.NSEvent.mouseLocation()
        for screen in AppKit.NSScreen.screens() or ():
            if AppKit.NSMouseInRect(mouse, screen.frame(), False):
                return screen
        return AppKit.NSScreen.mainScreen()

    def _icon(self, pid):
        if pid not in self._icons:
            app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            self._icons[pid] = app.icon() if app is not None else None
        return self._icons[pid]

    def _ensure(self):
        if self._panel is not None:
            return
        panel = SwitcherPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            AppKit.NSMakeRect(0, 0, 100, 100),
            AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel,
            AppKit.NSBackingStoreBuffered, False)
        panel.setReleasedWhenClosed_(False)
        panel.setLevel_(AppKit.NSPopUpMenuWindowLevel)
        panel.setOpaque_(False)
        panel.setHasShadow_(True)
        panel.setBackgroundColor_(AppKit.NSColor.clearColor())
        panel.setHidesOnDeactivate_(False)
        panel.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
            | AppKit.NSWindowCollectionBehaviorIgnoresCycle
            | AppKit.NSWindowCollectionBehaviorTransient)
        view = SwitcherView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, 100, 100))
        view.on_click = self._clicked
        panel.setContentView_(view)
        self._panel, self._view = panel, view

    def _layout(self):
        """Fill the view with the page holding the selection; resize and centre the panel."""
        frame = self._screen().visibleFrame()
        columns, rows, self._capacity = grid(len(self._windows), (frame.size.width, frame.size.height))
        self._start, end = page(len(self._windows), self._capacity, self._index)
        shown = self._windows[self._start:end]
        rows = max(1, math.ceil(len(shown) / max(1, columns)))
        size = panel_size(columns, rows)
        origin = centred(size, (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height))
        self._ask_thumbs(shown)   # first: it drops the pictures that must not show (key off, no permission)
        self._view.items = [(self._icon(w.pid), w.label(), self._thumb(w)) for w in shown]
        self._view.columns = max(1, columns)
        self._view.selected = self._index - self._start
        self._panel.setFrame_display_(AppKit.NSMakeRect(origin[0], origin[1], size[0], size[1]), True)
        self._view.setNeedsDisplay_(True)

    def _thumb(self, window):
        if self.thumbnails is None:
            return None
        try:
            return self.thumbnails.cached(window.wid)
        except Exception:
            return None

    def _ask_thumbs(self, shown):
        if self.thumbnails is None:
            return
        try:
            self.thumbnails.request(shown, self._thumb_ready)
        except Exception:
            self.logger.exception("could not ask for the window thumbnails")

    def _thumb_ready(self, wid, image):
        """Main thread: a thumbnail arrived; redraw its tile if it is still on the page shown."""
        if self._view is None or not self._windows:
            return
        end = min(len(self._windows), self._start + max(1, self._capacity))
        items = list(self._view.items)
        for slot, window in enumerate(self._windows[self._start:end]):
            if window.wid == wid and slot < len(items):
                items[slot] = (items[slot][0], items[slot][1], image)
                self._view.items = items
                self._view.setNeedsDisplay_(True)
                return

    def _show(self, windows, index):
        try:
            self._windows, self._index = windows, index
            self._icons = {}
            self._ensure()
            self._layout()
            self._panel.orderFrontRegardless()
        except Exception:
            self.logger.exception("could not show the window switcher")
            self._hide()

    def _select(self, index):
        if self._panel is None or not self._windows:
            return
        try:
            previous_start = self._start
            self._index = index
            if page(len(self._windows), self._capacity, index)[0] != previous_start:
                self._layout()
            else:
                self._view.selected = index - self._start
                self._view.setNeedsDisplay_(True)
        except Exception:
            self.logger.exception("could not move the window switcher's selection")

    def _hide(self):
        self._windows = []
        if self.thumbnails is not None:
            try:
                self.thumbnails.cancel()
            except Exception:
                pass
        if self._panel is not None:
            self._panel.orderOut_(None)

    def _clicked(self, slot):
        if self.on_choose is not None:
            try:
                self.on_choose(self._start + slot)
            except Exception:
                self.logger.exception("could not focus the clicked window")
