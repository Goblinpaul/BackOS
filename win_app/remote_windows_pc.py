"""The PC's side of Janelas across the link (front 09): the Mac's windows for the Janelas screen.

The app keeps one core.remote_windows.RemoteWindowsHub (`app.remote_windows_hub`); this module
feeds it from the app's link events and messages and turns thumbnail bytes into a QImage. The
provider Janelas reads is `app._remote_windows` (front 02's contract): None until a linked Mac
answered, so with an older Mac only this PC's windows are shown.
"""

import logging

from core import protocol, remote_windows

LOGGER = logging.getLogger("Beamer")


def decode_thumb(data):
    """A QImage of a thumbnail's bytes, checked again before decoding; None when not usable."""
    if not protocol.thumb_fits(data):
        return None
    from PySide6.QtGui import QImage

    image = QImage()
    if not image.loadFromData(bytes(data)) or image.isNull():
        return None
    return image


def refresh_open_view(app) -> bool:
    """Redraw the open Janelas with the hub's current answer (GUI thread only)."""
    from nativo import timeline_app

    return timeline_app.refresh_remote(app)


def gui_refresher(app, refresh=refresh_open_view):
    """`changed` for the hub: the hub calls it on the link's thread, so it only emits a signal of
    a QObject made here (the GUI thread, at app start) and the slot redraws Janelas there."""
    from PySide6.QtCore import QObject, Signal, Slot

    class _Bridge(QObject):
        poke = Signal()

        @Slot()
        def run(self):
            try:
                refresh(app)
            except Exception:
                LOGGER.exception("Janelas could not be refreshed")

    bridge = _Bridge()
    bridge.poke.connect(bridge.run)  # queued when emitted from another thread
    app._remote_windows_bridge = bridge  # kept alive with the app
    return bridge.poke.emit


def make_hub(app, changed=None) -> remote_windows.RemoteWindowsHub:
    """The app's hub; without `changed`, each valid answer redraws the open Janelas."""
    if changed is None:
        changed = gui_refresher(app)
    return remote_windows.RemoteWindowsHub(post=app._send_to, decode=decode_thumb, changed=changed)


def _entry(app, peer: bytes) -> dict:
    text = protocol.id_text(peer)
    return next((e for e in getattr(app, "_peer_entries", None) or () if e.get("id") == text), {})


def _still_linked(app, peer: bytes) -> bool:
    """Whether a link to `peer` is still up either way (the PC may hold one out and one in)."""
    try:
        return bool(app.sender.links.caps(peer)) or app.server.caps_of(peer) is not None
    except Exception:
        return False


def on_link(app, peer: bytes, up: bool) -> None:
    hub = getattr(app, "remote_windows_hub", None)
    if hub is None or not isinstance(peer, bytes):
        return
    if up:
        entry = _entry(app, peer)
        hub.link(peer, True, str(entry.get("name") or ""), str(entry.get("platform") or ""))
    elif not _still_linked(app, peer):
        hub.link(peer, False)


def on_message(app, peer: bytes, message) -> None:
    """A `windows` answer goes to the hub; a `windows_ask` gets no answer from the PC."""
    hub = getattr(app, "remote_windows_hub", None)
    if hub is None or not isinstance(message, dict) or message.get("type") != protocol.MSG_WINDOWS:
        return
    if not hub.on_message(peer, message):
        LOGGER.debug("A windows answer from a peer that is not a linked Mac, or malformed, was ignored")


def provider(app):
    hub = getattr(app, "remote_windows_hub", None)
    return hub.provider() if hub is not None else None


ASK_EVERY_MS = 3000  # while Janelas is open, each linked Mac is asked again this often (with thumbnails)


def watch(app, view, every_ms: int = ASK_EVERY_MS):
    """Janelas opened as `view`: ask every linked Mac now, with thumbnails, and again every
    `every_ms` while the view is shown. The timer is the view's child, so it ends with it.
    Returns the timer, or None when there is no view or no hub (nothing is asked)."""
    hub = getattr(app, "remote_windows_hub", None)
    if view is None or hub is None:
        return None
    from PySide6.QtCore import QTimer

    hub.ask(thumbs=True)
    timer = QTimer(view)
    timer.setInterval(int(every_ms))

    def again():
        try:
            if view.isVisible():
                hub.ask(thumbs=True)
        except RuntimeError:  # the view was already freed (WA_DeleteOnClose)
            timer.stop()

    timer.timeout.connect(again)
    timer.start()
    view._remote_windows_timer = timer
    return timer


def open_janelas(app, opener):
    """The tray's "Janelas…": `opener(app)` opens (or raises) the view, then `watch` asks the Mac."""
    view = opener(app)
    if view is not None and getattr(view, "_remote_windows_timer", None) is None:
        watch(app, view)
    return view
