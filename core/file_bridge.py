"""Fase 4, peça 5b: one `FileLink` per peer, shared by both bridges (PC and Mac).

The bridge gives it, all keyed by the peer's id (bytes or its `b64` text; both name the same peer):
- `enabled()`: this machine's own `files` setting;
- `caps_of(peer)`: what the peer announced, on whichever link is up (empty when none);
- `post(peer, message) -> bool`: the message on that peer's link;
- `read_list()`: the file paths on the local clipboard (`get_file_list`), [] when none;
- `publish(paths)`: puts received files on the local clipboard (`set_file_list`);
- `mark(path)`: marks a received file as downloaded (raises on failure).

With `files` off nothing is read from the clipboard, sent or kept.
"""

import logging
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Callable, Iterable, Optional

from core import file_transfer as ft
from core import protocol
from core.file_link import BUSY, FileLink, Progress  # noqa: F401
from core.i18n import tr

LOGGER = logging.getLogger("Beamer")


def inbox_root() -> Path:
    """`~/Downloads/WindowsOS` on both systems."""
    return Path.home() / "Downloads" / "WindowsOS"


def _key(peer) -> str:
    return protocol.id_text(peer) if isinstance(peer, (bytes, bytearray)) else str(peer)


class FileLinks:
    def __init__(self, *, enabled: Callable[[], bool], caps_of: Callable[[str], Iterable[str]],
                 post: Callable[[str, dict], bool], read_list: Callable[[], list],
                 publish: Callable[[list], object], mark: Optional[Callable[[Path], None]] = None,
                 root=None, limit: int = ft.DEFAULT_LIMIT, free_space=None,
                 on_change: Optional[Callable[[], None]] = None, clock: Callable[[], float] = time.monotonic):
        self._enabled = enabled
        self._caps_of = caps_of
        self._post = post
        self._read_list = read_list
        self._publish = publish
        self._mark = mark
        self._root = root
        self._limit = limit
        self._free_space = free_space
        self._links = {}
        self._lock = threading.Lock()
        self._on_change = on_change   # may run on the link's thread: the UI must hop to its own
        self._clock = clock
        self._busy = False
        self._last_notice = 0.0

    def on(self) -> bool:
        try:
            return bool(self._enabled())
        except Exception:
            return False

    def link(self, peer) -> FileLink:
        key = _key(peer)
        link = self._links.get(key)
        if link is None:
            link = self._links.setdefault(key, FileLink(
                lambda message, key=key: self._post(key, message),
                self._root if self._root is not None else inbox_root(),
                enabled=self._enabled, peer_caps=lambda key=key: self._caps_of(key),
                publish=self._publish, limit=self._limit, free_space=self._free_space, mark=self._mark,
                on_change=self._changed))
        return link

    def on_message(self, peer, message) -> None:
        """A `wos_file_*` message from `peer`, over either link."""
        if self.on():
            self.link(peer).on_message(message)

    def offer(self, peer) -> Optional[str]:
        """The local clipboard is being synced to `peer`: offer the files on it, if any."""
        if not self.on() or ft.CAPABILITY not in set(self._caps_of(_key(peer)) or ()):
            return None
        try:
            paths = self._read_list()
        except Exception:
            LOGGER.exception("The file list on the clipboard could not be read")
            return None
        return self.link(peer).on_local_files(paths) if paths else None

    def forget(self, peer) -> None:
        """A link to the peer went down: a transfer in flight is cancelled here (partials become
        `.falhou`, nothing is published) and the state is dropped; the next copy starts clean."""
        link = self._links.pop(_key(peer), None)
        if link is not None:
            link.drop()

    # ------------------------------------------------------------ progress (the UI)

    def progress(self) -> list:
        """Immutable snapshots of the transfers in flight, every peer; [] when none. Any thread."""
        with self._lock:
            links = list(self._links.items())
        out = []
        for key, link in links:
            out.extend(replace(item, peer=key) for item in link.progress())
        return out

    def cancel(self, peer=None) -> bool:
        """Cancel the transfers in flight with `peer`, or with every peer. The peer is told
        (wos_file_cancel); partial files become `.falhou`, nothing is deleted."""
        with self._lock:
            links = [l for k, l in self._links.items() if peer is None or k == _key(peer)]
        hit = False
        for link in links:
            hit = link.cancel() or hit
        return hit

    def _changed(self) -> None:
        """Tells `on_change` when a transfer starts or ends, and at most every 0.25 s while bytes move."""
        if self._on_change is None:
            return
        busy = bool(self.progress())
        now = self._clock()
        with self._lock:
            flipped = busy != self._busy
            self._busy = busy   # every call, so a start the throttle held back still makes the end a flip
            if not flipped and now - self._last_notice < 0.25:
                return
            self._last_notice = now
        try:
            self._on_change()
        except Exception:
            LOGGER.exception("The file progress listener failed")


def menu_text(items) -> Optional[tuple]:
    """(progress line, cancel line) for a tray or menu-bar menu, or None when nothing is moving.
    One transfer shows its name; several show how many."""
    items = list(items)
    if not items:
        return None
    if len(items) > 1:
        done, total = sum(i.done for i in items), sum(i.total for i in items)
        pct = 100 if total <= 0 else min(100, done * 100 // total)
        return tr("Files: {percent}% ({count} transfers)").format(percent=pct, count=len(items)),             tr("Cancel transfer")
    item = items[0]
    return tr("Files: {percent}% — {name}").format(percent=item.percent, name=item.name), tr("Cancel transfer")
