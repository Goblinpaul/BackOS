"""The Timeline opened from the app (BEAMER_UI=nativo): this PC's open windows with their real
frame (PcThumbs), full screen on the screen under the cursor.

Behavior stays in the shared timeline model (front 03: chips, search, keys, actions); this module
only feeds it and carries out the actions that belong to the PC:
- focus_window -> close the Timeline and bring that window forward (windows_pc.focus);
- close (Esc) -> close;
- capture actions (open_editor, copy, retire, preview) -> `capture_hook(action, item)`, which is
  front 04's capture API once integrated; without it they do nothing (never a second copy here).

The model is loaded from core.timeline_model (where integration puts it) or TIMELINE_MODEL (path to
timeline_model.py). With neither, the Timeline is not offered at all: no entry that opens nothing.
Remote windows: only from a real provider (`remote`, or app._remote_windows), an object with
  name            -> the paired machine's name as the user gave it ("Meu Mac" in tests),
  windows()       -> list of WindowItem with origin "mac" (ids "win:mac:<n>"),
  thumb(item)     -> QImage of that window's frame, or None (the tile then shows the plain glyph).
Front 09 (core/remote_windows.py, remote_windows_pc.py) sets that provider once a linked Mac
answers; until then the Mac lane and origin chips stay hidden: nothing is promised that is not sent.
Each later answer reaches the open view through refresh_remote (on the GUI thread).
"""

from __future__ import annotations

import importlib.util
import os
from datetime import datetime
from typing import Callable, Iterable, Optional

from core.i18n import tr

from . import texts, windows_pc
from .thumbnails import PcThumbs


def load_model(paths: Iterable[str] = ()):
    try:
        from core import timeline_model  # type: ignore[attr-defined]
        return timeline_model
    except ImportError:
        pass
    for path in [os.environ.get("TIMELINE_MODEL", ""), *paths]:
        if path and os.path.isfile(path):
            spec = importlib.util.spec_from_file_location("timeline_model_shared", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


# front 04 kind -> front 03 kind (contracts differ; this is the only place they meet on the PC)
KIND_04_TO_03 = {"screen": "print", "window": "print", "area": "recorte", "text": "ocr"}


def captures_from_history(history, model) -> list:
    """Front 04's CaptureHistory entries as front 03's CaptureItem: time from the id
    (AAAA-MM-DD_HH-MM-SS_mmm), the PNG through path_of, machine PC/MAC -> origin pc/mac, the read
    text as ocr_text. Entries that do not fit are left out, never guessed."""
    out = []
    for e in history.entries():
        try:
            taken = datetime.strptime(e["id"][:23], "%Y-%m-%d_%H-%M-%S_%f")
            kind = KIND_04_TO_03[e["kind"]]
            origin = {"PC": "pc", "MAC": "mac"}[e["machine"]]
            path = history.path_of(e["id"])
        except (KeyError, ValueError, TypeError):
            continue
        out.append(model.CaptureItem(e["id"], path, kind, taken, origin, str(e.get("text") or ""),
                                     bool(e.get("pinned", False))))
    return out


def own_hwnds() -> set:
    """Beamer's own top-level windows: never listed in its Timeline. internalWinId() is 0 for a
    widget with no native window, so nothing gets created just to be skipped."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return set()
    return {int(w.internalWinId()) for w in app.topLevelWidgets() if int(w.internalWinId() or 0)}


class MixedThumbs:
    """This PC's frames (PcThumbs) plus the remote provider's for origin "mac"; hwnd_of/reason stay
    the PC's (a Mac tile has no hwnd, so it never goes live and never says "protected")."""

    def __init__(self, pc, remote):
        self.pc = pc
        self.remote = remote
        self.hwnd_of = getattr(pc, "hwnd_of", None)
        self.reason = getattr(pc, "reason", None)

    def __call__(self, item):
        if getattr(item, "origin", "") == "mac" and hasattr(item, "app"):
            try:
                return self.remote.thumb(item)
            except Exception:  # a provider that fails shows the glyph, never breaks the grid
                return None
        return self.pc(item)


def remote_items(remote) -> list:
    """The provider's windows that fit the contract (origin "mac"); none on any failure."""
    if remote is None:
        return []
    try:
        return [w for w in remote.windows() if getattr(w, "origin", "") == "mac"]
    except Exception:
        return []


def on_action(view, action: str, item, focus: Callable[[int], bool] = windows_pc.focus,
              capture_hook: Optional[Callable[[str, object], None]] = None) -> str:
    if action == "close":
        view.close()
        return "closed"
    if action == "focus_window":
        hwnd = PcThumbs.hwnd_of(item)
        view.close()  # first, so the window comes forward above nothing of ours
        if hwnd is not None:
            focus(hwnd)
            return "focused"
        return "closed"
    if capture_hook is not None and item is not None:
        capture_hook(action, item)
        return "capture"
    return "ignored"


def _screen():
    from PySide6.QtGui import QCursor, QGuiApplication

    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def open_timeline(app, model=None, windows: Optional[Callable[[], list]] = None, captures: Iterable = (),
                  thumbs=None, focus: Callable[[int], bool] = windows_pc.focus,
                  capture_hook: Optional[Callable[[str, object], None]] = None, full_screen: bool = True,
                  history=None, remote=None):
    """Open (or raise) the Timeline; None when the shared model is missing. `history` = front 04's
    CaptureHistory (or app._capture_history once integrated); its captures join the grid.
    `remote` = the Mac's window provider (see the module doc); without one only this PC is shown."""
    model = model or load_model()
    if model is None:
        return None
    history = history if history is not None else getattr(app, "_capture_history", None)
    remote = remote if remote is not None else getattr(app, "_remote_windows", None)
    if history is not None and not captures:
        captures = captures_from_history(history, model)
    old = getattr(app, "_nativo_timeline", None)
    try:
        if old is not None and old.isVisible():
            old.raise_()
            old.activateWindow()
            return old
    except RuntimeError:  # closed earlier: WA_DeleteOnClose already freed it
        pass
    from PySide6.QtCore import Qt

    from . import style
    from .timeline_view import TimelineView

    source = windows or windows_pc.timeline_source(model, skip=own_hwnds)
    pc = list(source())
    captures = list(captures)
    mac = remote_items(remote)
    state = model.TimelineState(model.build_lanes(pc + mac, captures, datetime.now()))
    screen = _screen()
    dpr = screen.devicePixelRatio() if screen is not None else 1.0
    cfg = getattr(app, "_config", None)
    theme = getattr(cfg, "appearance", "system") or "system"
    pc_thumbs = thumbs or PcThumbs(dpr=dpr)
    still = None
    if full_screen and screen is not None:
        try:  # Task View shows the desktop, blurred, behind the windows: a still taken before opening
            still = screen.grabWindow(0).toImage()
        except Exception:
            still = None
    view = TimelineView(state, MixedThumbs(pc_thumbs, remote) if remote is not None else pc_thumbs,
                        dark=style.wants_dark(theme, style.system_dark()), accent=style.system_accent(),
                        remote_provider=remote is not None, remote_name=str(getattr(remote, "name", "") or ""),
                        backdrop=still)
    view.setWindowTitle(texts.windows_section())
    view.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
    view.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    view.action.connect(lambda act, item: on_action(view, act, item, focus, capture_hook))
    if screen is not None:
        view.setGeometry(screen.geometry())
    if full_screen:
        view.showFullScreen()
    else:
        view.show()
    view.raise_()
    view.activateWindow()
    view.setFocus()
    view._timeline_feed = (model, pc, captures, pc_thumbs)  # what refresh_remote rebuilds from
    app._nativo_timeline = view
    return view


def refresh_remote(app, remote=None) -> bool:
    """A Mac answered (front 09's hub called changed): the open Janelas swaps in the provider's
    current windows and thumbnails, keeping this PC's windows, the captures, the chip, the search
    and the selection. False (nothing done) when Janelas is not open."""
    view = getattr(app, "_nativo_timeline", None)
    try:
        if view is None or not view.isVisible():
            return False
    except RuntimeError:  # closed earlier: WA_DeleteOnClose already freed it
        return False
    feed = getattr(view, "_timeline_feed", None)
    if feed is None:
        return False
    model, pc, captures, pc_thumbs = feed
    remote = remote if remote is not None else getattr(app, "_remote_windows", None)
    old = view.state
    state = model.TimelineState(model.build_lanes(pc + remote_items(remote), captures, datetime.now()),
                                old.columns)
    state._sel = old.selected  # refilter keeps it while it is still listed, else the first item
    state.refilter(old.chip, old.query)
    view.state = state
    view.thumbs = MixedThumbs(pc_thumbs, remote) if remote is not None else pc_thumbs
    view.remote_provider = remote is not None
    view.remote_name = str(getattr(remote, "name", "") or "")
    view.update()
    return True


def add_tray_entry(app, menu, before=None, opener: Optional[Callable[[], object]] = None):
    """"Windows…" (pt "Janelas…") in the tray menu, above Settings…; only when the shared model is there."""
    if load_model() is None and opener is None:
        return None
    from PySide6.QtGui import QAction

    act = QAction(texts.windows_menu(), menu)
    act.triggered.connect(lambda _checked=False: (opener or (lambda: open_timeline(app)))())
    if before is not None:
        menu.insertAction(before, act)
    else:
        menu.addAction(act)
    return act
