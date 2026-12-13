"""Fase 4, peça 5a: ties the file-transfer state machines (core/file_transfer) to one link.

One `FileLink` per peer. The app gives it:
- `post(message) -> bool`: puts a message on that peer's link;
- `enabled()`: this machine's own `files` setting;
- `peer_caps()`: the capabilities the peer announced;
- `publish(paths)`: puts received files on the local clipboard (clipboard_win / clipboard_mac `set_file_list`).

It never touches a socket, the clipboard or Qt itself. With the setting off, or without `wos_files`
on both sides, it sends nothing and ignores whatever arrives.
"""

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from core import file_transfer as ft

LOGGER = logging.getLogger("Beamer")


BUSY = ("offered", "sending", "receiving")


@dataclass(frozen=True)
class Progress:
    """One transfer in flight, frozen: safe to hand to another thread (the UI)."""
    peer: str = ""          # filled by FileLinks
    direction: str = ""     # "envio" (this machine sends) or "recebimento"
    name: str = ""          # the file being moved now
    index: int = 1          # 1-based number of that file
    count: int = 1          # files in the offer
    done: int = 0           # bytes confirmed
    total: int = 0          # bytes in the offer

    @property
    def percent(self) -> int:
        return 100 if self.total <= 0 else max(0, min(100, self.done * 100 // self.total))


def _current(names, sizes, done):
    """(1-based index, name) of the file the `done` bytes are in; the last one when all are done."""
    acc = 0
    for i, size in enumerate(sizes):
        acc += size
        if done < acc:
            return i + 1, names[i]
    return len(names), names[-1] if names else ""


class FileLink:
    def __init__(self, post: Callable[[dict], bool], inbox_root, *,
                 enabled: Callable[[], bool],
                 peer_caps: Callable[[], Iterable[str]],
                 publish: Callable[[list], object],
                 limit: int = ft.DEFAULT_LIMIT,
                 free_space=None,
                 now: Callable[[], float] = None,
                 mark: Optional[Callable[[Path], None]] = None,
                 on_change: Optional[Callable[[], None]] = None):
        self._post = post
        self._on_change = on_change
        self._enabled = enabled
        self._peer_caps = peer_caps
        self._publish = publish
        self._limit = limit
        self._free_space = free_space
        self._inbox_root = inbox_root
        self._now = now
        self._mark = mark  # marks one received file as downloaded (MotW / quarantine); raises on failure
        self._lock = threading.RLock()
        self._sender: Optional[ft.Sender] = None
        self._receiver: Optional[ft.Receiver] = None
        self._published: Optional[tuple] = None  # what we put on the clipboard: not sent back

    # ------------------------------------------------------------ gates

    def active(self) -> bool:
        """True when this machine has `files` on and the peer announced `wos_files`."""
        try:
            return bool(self._enabled()) and ft.CAPABILITY in set(self._peer_caps() or ())
        except Exception:
            return False

    def _send(self, message: dict) -> bool:
        try:
            return bool(self._post(message))
        except Exception:
            LOGGER.exception("A file message could not be posted")
            return False

    # ------------------------------------------------------------ sending

    def on_local_files(self, paths) -> Optional[str]:
        """The local clipboard now holds a list of files. Offer them; return the transfer id or None.

        Only plain files count: a folder, a missing path or an unsafe name drops the whole offer.
        """
        if not self.active():
            return None
        paths = [Path(p) for p in paths or ()]
        if not paths:
            return None
        if len(paths) > ft.MAX_FILES:
            LOGGER.warning("Files not offered: %d files copied, the limit is %d per offer (too_many)",
                           len(paths), ft.MAX_FILES)
            return None
        key = tuple(str(p) for p in paths)
        entries = []
        for p in paths:
            try:
                if p.is_dir():
                    LOGGER.warning("Files not offered: %r is a folder; this version sends loose files only, "
                                   "and a selection with a folder is refused whole", p.name)
                    return None
                if not p.is_file():
                    LOGGER.warning("Files not offered: %r is not a regular file or is gone", p.name)
                    return None
                size = p.stat().st_size
            except OSError:
                LOGGER.warning("Files not offered: %r could not be read", p.name)
                return None
            if ft.safe_name(p.name) is None:
                LOGGER.warning("Files not offered: %r is not a safe file name", p.name)
                return None
            entries.append((p, p.name, size))
        with self._lock:
            if self._published == key:
                return None  # these are the files we just received, not a new copy
            if self._sender is not None and self._sender.state in ("offered", "sending"):
                self._sender.cancel("gone")
            try:
                sender = ft.Sender(ft.new_id(), entries, self._send)
            except ValueError:
                return None
            self._sender = sender
            sender.start()
            tid = sender.id
        self._changed()
        return tid

    # ------------------------------------------------------------ receiving

    def on_message(self, message) -> None:
        """A `wos_file_*` message from the peer; anything unreadable or out of place is ignored."""
        try:
            self._on_message(message)
        finally:
            self._changed()

    def _on_message(self, message) -> None:
        if not self.active():
            return
        read = ft.read(message)
        if read is None:
            self._decline_unreadable_offer(message)
            return
        published = None
        with self._lock:
            kind, tid = read["type"], read["id"]
            if kind == ft.MSG_OFFER:
                self._on_offer(read)
                return
            sender = self._sender if self._sender is not None and self._sender.id == tid else None
            receiver = self._receiver if self._receiver is not None and self._receiver.id == tid else None
            if kind == ft.MSG_WANT and sender is not None:
                sender.on_want()
            elif kind == ft.MSG_ACK and sender is not None:
                sender.on_ack(read["seq"])
            elif kind == ft.MSG_CANCEL:
                if sender is not None or receiver is not None:
                    LOGGER.warning("File transfer %s cancelled by the peer: %s", tid, read["why"])
                if sender is not None:
                    sender.on_cancel(read["why"])
                if receiver is not None:
                    receiver.on_cancel(read["why"])
            elif kind == ft.MSG_CHUNK and receiver is not None:
                receiver.on_chunk(read)
            elif kind == ft.MSG_DONE and receiver is not None:
                paths = receiver.on_done(read)
                if paths and self._marked(paths):
                    published = tuple(str(p) for p in paths)
                    self._published = published
        if published is not None:
            try:
                self._publish([Path(p) for p in published])
            except Exception:
                LOGGER.exception("Received files could not be put on the clipboard")

    def drop(self) -> None:
        """The peer's link is gone: whatever is in flight is cancelled (partials stay as `.falhou`)."""
        self.cancel()

    def cancel(self, why: str = "gone") -> bool:
        """Cancel whatever is in flight: the peer is told (wos_file_cancel), partials stay as
        `.falhou`, nothing is deleted. True when something was cancelled."""
        hit = False
        with self._lock:
            for side in (self._sender, self._receiver):
                if side is not None and side.state in BUSY:
                    side.cancel(why)
                    hit = True
        if hit:
            self._changed()
        return hit

    def progress(self):
        """Snapshots (`Progress`, peer left empty) of the transfers moving bytes now."""
        out = []
        with self._lock:
            s = self._sender
            if s is not None and s.state == "sending":
                names, sizes = [n for _, n, _ in s.files], [z for _, _, z in s.files]
                i, name = _current(names, sizes, s.sent_bytes)
                out.append(Progress("", "envio", name, i, len(names), s.sent_bytes, sum(sizes)))
            r = self._receiver
            if r is not None and r.state == "receiving":
                i, name = _current(r.names, r.sizes, r.received_bytes)
                out.append(Progress("", "recebimento", name, i, len(r.names), r.received_bytes, r.total))
        return out

    def _changed(self) -> None:
        if self._on_change is not None:
            try:
                self._on_change()
            except Exception:
                LOGGER.exception("The file progress listener failed")

    def _marked(self, paths) -> bool:
        """Marks every received file as downloaded. A failure is logged and the files stay in the
        inbox, unpublished: an unmarked file is never handed to the clipboard."""
        if self._mark is None:
            return True
        for path in paths:
            try:
                self._mark(Path(path))
            except Exception:
                LOGGER.exception("A received file could not be marked as downloaded; it stays in the inbox")
                return False
        return True

    def _on_offer(self, offer: dict) -> None:
        if self._receiver is not None and self._receiver.state in ("offered", "receiving"):
            self._receiver.cancel("declined")
        kwargs = {"limit": self._limit}
        if self._free_space is not None:
            kwargs["free_space"] = self._free_space
        inbox = ft.Inbox(self._inbox_root, **({"now": self._now} if self._now else {}))
        self._receiver = ft.Receiver(offer, inbox, self._send, **kwargs)
        if not self._receiver.accept():
            LOGGER.warning("File offer %s refused here: %s", offer["id"], self._receiver.why)

    def _decline_unreadable_offer(self, message) -> None:
        """An offer that fails validation (an unsafe name, say) is answered with a cancel, so the
        sender does not wait; nothing is written."""
        if not isinstance(message, dict) or message.get("type") != ft.MSG_OFFER:
            return
        tid = message.get("id")
        if isinstance(tid, str) and ft._ID_RE.fullmatch(tid):
            files = message.get("files")
            why = "too_many" if isinstance(files, list) and len(files) > ft.MAX_FILES else "declined"
            LOGGER.warning("File offer %s refused here: %s", tid, why)
            self._send(ft.cancel_msg(tid, why))
