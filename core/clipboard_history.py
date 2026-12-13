"""Clipboard history: the last copies, text and image, kept in memory only.

Pure Python (no Qt, no AppKit). Nothing is ever written to disk: a clipboard holds
passwords. The ring is newest-first; a copy equal to an older one moves that one to
the top instead of duplicating; a byte budget drops the oldest entries first.
`ObservedClipboard` wraps a platform clipboard module and only watches it: what the
peer writes (`set_contents`) and what the app reads to send (`get_contents` and kin)
are recorded, and every call passes through unchanged.

Sensitive copies are not recorded: when the platform module has a callable
`last_read_sensitive()` and it says the read just made was marked sensitive (a password
manager's copy), `_read` skips the history and counts `skipped_sensitive`. The result still
goes to the caller untouched, so the sync with the peer is the same. A peer copy arriving
through `set_contents(..., sensivel=True)` is also skipped and counted, so a marked item is
not written into this machine's history.
"""

import hashlib
import inspect
import threading
import time
from dataclasses import dataclass
from typing import List, Optional

DEFAULT_MAX_ENTRIES = 25
DEFAULT_MAX_BYTES = 64 * 1024 * 1024
PREVIEW_CHARS = 60

LOCAL = "local"
PEER = "peer"


@dataclass(frozen=True)
class Entry:
    kind: str            # "text" or "image"
    text: Optional[str]  # set for text
    data: Optional[bytes]  # PNG bytes, set for image
    sha256: str
    size: int            # bytes (utf-8 for text)
    origin: str          # LOCAL, or the peer's id
    when: float          # time.time() of the first sighting

    def preview(self) -> str:
        return preview(self)


def preview(entry: Entry) -> str:
    """One line, at most PREVIEW_CHARS characters, for a menu."""
    if entry.kind == "image":
        return "[image %d KB]" % max(1, (entry.size + 1023) // 1024)
    line = " ".join((entry.text or "").split())
    if len(line) > PREVIEW_CHARS:
        line = line[:PREVIEW_CHARS - 1] + "…"
    return line


def menu_rows(entries, limit: int = DEFAULT_MAX_ENTRIES) -> List[tuple]:
    """(index, label) per entry for a menu, newest first, at most `limit`. `index` is the
    position in `entries`, which is what `ClipboardHistory.pick` takes. Pure."""
    return [(i, preview(e)) for i, e in enumerate(list(entries)[:max(0, int(limit))])]


class ClipboardHistory:
    def __init__(self, max_entries: int = DEFAULT_MAX_ENTRIES, max_bytes: int = DEFAULT_MAX_BYTES,
                 clock=time.time) -> None:
        self._max_entries = max(1, int(max_entries))
        self._max_bytes = max(1, int(max_bytes))
        self._clock = clock
        self._lock = threading.Lock()
        self._items: List[Entry] = []  # newest first
        self._enabled = True

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, on: bool) -> None:
        with self._lock:
            self._enabled = bool(on)
            if not self._enabled:
                self._items.clear()  # turning it off forgets, so nothing lingers

    def add_text(self, text, origin: str = LOCAL) -> bool:
        if not isinstance(text, str) or not text.strip():
            return False
        raw = text.encode("utf-8", "replace")
        return self._add("text", text, None, raw, origin)

    def add_image(self, png, origin: str = LOCAL) -> bool:
        if not png:
            return False
        png = bytes(png)
        return self._add("image", None, png, png, origin)

    def add_contents(self, text, image, origin: str = LOCAL) -> None:
        """A clipboard read or write: both parts when both are there (text last, so it stays on top)."""
        if image:
            self.add_image(image, origin)
        if text:
            self.add_text(text, origin)

    def _add(self, kind, text, data, raw, origin) -> bool:
        digest = hashlib.sha256(raw).hexdigest()
        size = len(raw)
        with self._lock:
            if not self._enabled or size > self._max_bytes:
                return False
            for index, old in enumerate(self._items):
                if old.kind == kind and old.sha256 == digest:
                    if index:
                        self._items.insert(0, self._items.pop(index))  # keeps its first origin and time
                    return True
            self._items.insert(0, Entry(kind, text, data, digest, size, str(origin), self._clock()))
            while len(self._items) > self._max_entries or sum(e.size for e in self._items) > self._max_bytes:
                self._items.pop()
            return True

    def entries(self) -> List[Entry]:
        with self._lock:
            return list(self._items)

    def pick(self, index: int) -> Optional[Entry]:
        """The entry at `index` (0 is the newest); None when there is none."""
        with self._lock:
            if 0 <= index < len(self._items):
                return self._items[index]
            return None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)


_SHARED = ClipboardHistory()


def shared() -> ClipboardHistory:
    """The one history of this process, which the clipboard wrapper and the menu both use."""
    return _SHARED



def _accepts_sensivel(fn) -> bool:
    """True when calling `fn(..., sensivel=...)` is safe. A unittest mock is accepted only
    when its side_effect (if it is a function) also takes the keyword; a bare `*args`
    wrapper must not see it."""
    candidates = []
    effect = getattr(fn, "side_effect", None)
    if callable(effect) and not isinstance(effect, type):
        candidates.append(effect)
    candidates.append(fn)
    for cand in candidates:
        try:
            params = inspect.signature(cand).parameters
        except (TypeError, ValueError):
            continue
        if "sensivel" in params:
            return True
        if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return True
        # A concrete `*args` (or explicit two-arg) function was inspected; stop.
        if cand is effect:
            return False
    return False


def write_contents(module, text, png, *, sensivel=False):
    """Call `module.set_contents`, passing `sensivel` only when that function accepts it.
    An older module (or a test fake with `*args` only) is called with the two payloads."""
    fn = module.set_contents
    if _accepts_sensivel(fn):
        try:
            return fn(text, png, sensivel=sensivel)
        except TypeError as exc:
            if "sensivel" not in str(exc):
                raise
    return fn(text, png)


class ObservedClipboard:
    """Proxy over a platform clipboard module. Behaviour is the module's own; the history only
    watches. An observer failure never reaches the caller."""

    def __init__(self, module, history: Optional[ClipboardHistory] = None, peer_origin: str = PEER) -> None:
        self._module = module
        self._history = history if history is not None else shared()
        self._peer_origin = peer_origin
        self.skipped_sensitive = 0

    def __getattr__(self, name):
        return getattr(self._module, name)

    def _seen(self, text, image, origin) -> None:
        try:
            self._history.add_contents(text, image, origin)
        except Exception:
            pass

    def _sensitive(self) -> bool:
        check = getattr(self._module, "last_read_sensitive", None)
        if not callable(check):
            return False
        try:
            return check() is True
        except Exception:
            return False

    def set_contents(self, text, png, *, sensivel=False):
        written = write_contents(self._module, text, png, sensivel=sensivel)
        if written:
            if sensivel:
                self.skipped_sensitive += 1
            else:
                self._seen(text, png, self._peer_origin)
        return written

    def _read(self, name, *args, **kwargs):
        result = getattr(self._module, name)(*args, **kwargs)
        try:
            text, image = result
        except (TypeError, ValueError):
            return result
        if self._sensitive():
            self.skipped_sensitive += 1
            return result
        self._seen(text, image, LOCAL)
        return result

    def get_contents(self, *args, **kwargs):
        return self._read("get_contents", *args, **kwargs)

    def read_contents(self, *args, **kwargs):
        return self._read("read_contents", *args, **kwargs)

    def changed_contents(self, *args, **kwargs):
        return self._read("changed_contents", *args, **kwargs)
