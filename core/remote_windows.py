"""Janelas across the link (front 09): the Mac's open windows on the PC's Janelas screen.

Wire: protocol.windows_ask_msg / windows_msg (WIRE.md section 10, `windows`). No capability
exists for it (MAX_CAPS is full), so:
- the PC asks every linked Mac (`platform` "macos") once when the link comes up, without thumbnails,
  and again with thumbnails while Janelas is open (`ask`);
- a Mac that knows the message answers on the same link; an older one drops it and never answers;
- the PC offers a provider (`RemoteWindowsHub.provider()`) only after a valid answer arrived, so
  with an older Mac Janelas stays "this PC" only, at once, with no timeout to wait out.

The provider follows front 02's contract (win_app/nativo/timeline_app.py): `name`, `windows()`
(WindowItem with origin "mac", ids "win:mac:<n>") and `thumb(item)`, the image `decode` makes of
the thumbnail bytes (QImage on the PC), or None.

Nothing here touches a socket, Qt or the Mac's window server: the apps hand in `post`, the peer's
name and platform, the window list and the thumbnail bytes.
"""

import logging
import threading
from typing import Callable, Dict, Iterable, Optional

from core import protocol
from core.timeline_model import WindowItem

LOGGER = logging.getLogger("Beamer")

ORIGIN = "mac"
MAC_PLATFORM = "macos"


def item_id(wid: int) -> str:
    return "win:mac:%d" % wid


class RemoteWindows:
    """One Mac's windows as its last answer gave them (front 02's provider)."""

    def __init__(self, name: str, decode: Optional[Callable[[bytes], object]] = None):
        self.name = name
        self._decode = decode
        self._lock = threading.Lock()
        self._items = []
        self._thumbs: Dict[str, bytes] = {}
        self.thumbs_state = "off"
        self.answers = 0

    def update(self, read: dict) -> None:
        items, thumbs = [], {}
        for window in read["windows"]:
            ident = item_id(window["id"])
            items.append(WindowItem(ident, window["title"], window["app"], ORIGIN))
            if window.get("thumb"):
                thumbs[ident] = window["thumb"]
        with self._lock:
            self._items = items
            # An answer without thumbnails (the probe at link-up) keeps the ones already shown.
            if read["thumbs"] == "ok" or not self._thumbs:
                self._thumbs = thumbs
            else:
                self._thumbs = {k: v for k, v in self._thumbs.items() if any(i.id == k for i in items)}
            if read["thumbs"] != "off" or self.thumbs_state == "off":
                self.thumbs_state = read["thumbs"]
            self.answers += 1

    def windows(self) -> list:
        with self._lock:
            return list(self._items)

    def thumb_bytes(self, item) -> Optional[bytes]:
        with self._lock:
            return self._thumbs.get(getattr(item, "id", None))

    def thumb(self, item):
        data = self.thumb_bytes(item)
        if data is None or self._decode is None:
            return None
        try:
            return self._decode(data)
        except Exception:  # a thumbnail that does not decode shows the glyph
            return None


class RemoteWindowsHub:
    """The PC's side: which Macs answered, and the provider Janelas reads.

    `post(peer, message) -> bool` puts a message on that peer's link; `changed()` is called (on the
    link's thread) after each valid answer. Peers are the 16-byte ids the links use."""

    def __init__(self, post: Callable[[bytes, dict], bool], decode: Optional[Callable[[bytes], object]] = None,
                 changed: Optional[Callable[[], None]] = None):
        self._post = post
        self._decode = decode
        self._changed = changed
        self._lock = threading.Lock()
        self._linked: Dict[bytes, str] = {}           # Macs whose link is up -> name
        self._answered: Dict[bytes, RemoteWindows] = {}

    def link(self, peer: bytes, up: bool, name: str = "", platform: str = "") -> None:
        """A link came up or went down. Up with a Mac: the probe (no thumbnails) goes out."""
        with self._lock:
            if not up:
                self._linked.pop(peer, None)
                gone = self._answered.pop(peer, None) is not None
            else:
                gone = False
                if platform != MAC_PLATFORM:
                    return
                self._linked[peer] = name
        if up:
            self._send(peer, protocol.windows_ask_msg(thumbs=False))
        elif gone:
            self._notify()

    def ask(self, thumbs: bool = True) -> int:
        """Ask every linked Mac again (Janelas opened, or its refresh). How many were asked."""
        with self._lock:
            peers = list(self._linked)
        return sum(1 for peer in peers if self._send(peer, protocol.windows_ask_msg(thumbs=thumbs)))

    def on_message(self, peer: bytes, message) -> bool:
        """A `windows` from `peer`; True when it was valid and taken."""
        read = protocol.read_windows(message)
        with self._lock:
            name = self._linked.get(peer)
            if read is None or name is None:
                return False
            provider = self._answered.get(peer)
            if provider is None:
                provider = self._answered[peer] = RemoteWindows(name, self._decode)
            provider.name = name
        provider.update(read)
        self._notify()
        return True

    def provider(self) -> Optional[RemoteWindows]:
        """The first linked Mac that answered, or None (Janelas then shows this PC only)."""
        with self._lock:
            for peer in self._linked:
                if peer in self._answered:
                    return self._answered[peer]
        return None

    def _send(self, peer, message) -> bool:
        try:
            return bool(self._post(peer, message))
        except Exception:
            LOGGER.debug("Could not ask for windows", exc_info=True)
            return False

    def _notify(self) -> None:
        if self._changed is not None:
            try:
                self._changed()
            except Exception:
                LOGGER.exception("Janelas could not be refreshed")


def answer(message, windows: Callable[[], Iterable], thumb: Callable[[object], Optional[bytes]],
           thumbs_state: Callable[[], str]):
    """The Mac's side: the `windows` reply to a `windows_ask`, or None for anything else.

    `windows()` lists this Mac's windows (core.window_switcher.Window: wid, title, app);
    `thumb(window)` gives a small PNG/JPEG or None; `thumbs_state()` is "ok", "denied" (Screen
    Recording not granted; never requested from here) or "off". Thumbnails only when asked and "ok"."""
    ask = protocol.read_windows_ask(message)
    if ask is None:
        return None
    try:
        listed = list(windows())
    except Exception:
        LOGGER.exception("The window list could not be read")
        listed = []
    state = thumbs_state() if ask["thumbs"] else "off"
    entries = []
    for window in listed[:protocol.WINDOWS_MAX]:
        picture = None
        if state == "ok":
            try:
                picture = thumb(window)
            except Exception:
                picture = None
        entries.append({"id": getattr(window, "wid", None), "title": getattr(window, "title", ""),
                        "app": getattr(window, "app", ""), "thumb": picture})
    return protocol.windows_msg(entries, state)
