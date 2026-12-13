"""File transfer between the PC and the Mac (Fase 4): messages, safe names, inbox, state machines.

Pure Python, no AppKit, no Qt, no ctypes, no sockets: the link is any `post(message_dict)`
callable, so the whole protocol runs and is tested on any machine.

- Messages: `offer_msg`, `want_msg`, `cancel_msg`, `chunk_msg`, `ack_msg`, `done_msg` build the
  dicts that go in the frame; `read` validates a received dict strictly and never raises.
- `safe_name`: the name comes from the other side, so only a plain last component passes.
- `Inbox`: the folder the files land in (`.parte` while partial, `.falhou` on failure, never deletes).
- `Sender` / `Receiver`: the two state machines. At most `WINDOW` chunks in flight, 32 KiB each,
  sha256 per file checked before anything is published.
"""

import base64
import binascii
import hashlib
import re
import secrets
import shutil
import time
from collections import deque
from pathlib import Path
from typing import Callable, Deque, Dict, List, Optional, Tuple

CAPABILITY = "wos_files"

MSG_OFFER = "wos_file_offer"
MSG_WANT = "wos_file_want"
MSG_CANCEL = "wos_file_cancel"
MSG_CHUNK = "wos_file_chunk"
MSG_ACK = "wos_file_ack"
MSG_DONE = "wos_file_done"

CHUNK_BYTES = 32 * 1024
WINDOW = 2
MAX_FILES = 256
DEFAULT_LIMIT = 512 * 1024 * 1024
FREE_MARGIN = 64 * 1024 * 1024  # disk space kept free beyond the transfer

CANCEL_REASONS = ("too_big", "no_space", "off", "declined", "bad_chunk", "bad_hash", "io", "gone", "too_many")

_MAX_INT = 2 ** 53
_ID_RE = re.compile(r"[0-9a-f]{16}")
_HASH_RE = re.compile(r"[0-9a-f]{64}")
_BAD_CHARS = set('/\\:<>"|?*')
_RESERVED = {"CON", "PRN", "AUX", "NUL"}
_RESERVED |= {"COM%d" % i for i in range(1, 10)} | {"LPT%d" % i for i in range(1, 10)}
_RESERVED |= {"COM¹", "COM²", "COM³", "LPT¹", "LPT²", "LPT³"}
_B64_MAX_CHARS = 4 * ((CHUNK_BYTES + 2) // 3)


def new_id() -> str:
    """A fresh transfer id: 16 lowercase hex characters."""
    return secrets.token_hex(8)


# ---------------------------------------------------------------- names

def safe_name(name) -> Optional[str]:
    """Return `name` if it is a plain, safe file name on every platform, else None."""
    if not isinstance(name, str) or name in ("", ".", ".."):
        return None
    for ch in name:
        if ch in _BAD_CHARS or ord(ch) < 0x20 or ord(ch) == 0x7F:
            return None
    if name[-1] in (".", " "):
        return None
    try:
        if len(name.encode("utf-8")) > 255:
            return None
    except UnicodeEncodeError:
        return None
    if name.split(".", 1)[0].rstrip(" ").upper() in _RESERVED:
        return None
    return name


# ---------------------------------------------------------------- messages

def offer_msg(id: str, files: List[Tuple[str, int]]) -> dict:
    """Offer `files` (a list of (name, size)); only metadata travels."""
    return {"type": MSG_OFFER, "id": id,
            "files": [{"name": n, "size": s} for n, s in files],
            "total": sum(s for _, s in files)}


def want_msg(id: str) -> dict:
    """The receiver accepts the offer and asks for the data."""
    return {"type": MSG_WANT, "id": id}


def cancel_msg(id: str, why: str) -> dict:
    """Either side stops the transfer; `why` is one of CANCEL_REASONS."""
    return {"type": MSG_CANCEL, "id": id, "why": why}


def chunk_msg(id: str, index: int, seq: int, data: bytes) -> dict:
    """One piece (<= CHUNK_BYTES) of file number `index`; `seq` counts over the whole transfer."""
    return {"type": MSG_CHUNK, "id": id, "index": index, "seq": seq,
            "b64": base64.b64encode(data).decode("ascii")}


def ack_msg(id: str, seq: int) -> dict:
    """The receiver stored chunk `seq`; frees one slot of the window."""
    return {"type": MSG_ACK, "id": id, "seq": seq}


def done_msg(id: str, hashes: List[str]) -> dict:
    """The sender is finished; `hashes` is the sha256 hex of each file, in offer order."""
    return {"type": MSG_DONE, "id": id, "sha256": list(hashes)}


def _int(v, lo=0, hi=_MAX_INT) -> Optional[int]:
    if isinstance(v, bool) or not isinstance(v, int) or v < lo or v > hi:
        return None
    return v


def _read_offer(m: dict, out: dict) -> Optional[dict]:
    files = m.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        return None
    clean = []
    for f in files:
        if not isinstance(f, dict):
            return None
        name = safe_name(f.get("name"))
        size = _int(f.get("size"))
        if name is None or size is None:
            return None
        clean.append({"name": name, "size": size})
    total = _int(m.get("total"))
    if total is None or total != sum(f["size"] for f in clean):
        return None
    out["files"] = clean
    out["total"] = total
    return out


def read(message) -> Optional[dict]:
    """Validate a received message strictly; return a clean dict (chunk `data` as bytes) or None.

    Never raises, whatever the input looks like.
    """
    try:
        return _read(message)
    except Exception:
        return None


def _read(m) -> Optional[dict]:
    if not isinstance(m, dict):
        return None
    kind = m.get("type")
    tid = m.get("id")
    if not isinstance(kind, str) or not isinstance(tid, str) or not _ID_RE.fullmatch(tid):
        return None
    out = {"type": kind, "id": tid}
    if kind == MSG_OFFER:
        return _read_offer(m, out)
    if kind == MSG_WANT:
        return out
    if kind == MSG_CANCEL:
        why = m.get("why")
        if not isinstance(why, str) or why not in CANCEL_REASONS:
            return None
        out["why"] = why
        return out
    if kind == MSG_CHUNK:
        index = _int(m.get("index"), 0, MAX_FILES - 1)
        seq = _int(m.get("seq"))
        data = m.get("b64")
        if index is None or seq is None or not isinstance(data, str):
            return None
        if not data or len(data) > _B64_MAX_CHARS:
            return None
        raw = base64.b64decode(data.encode("ascii"), validate=True)
        if not 1 <= len(raw) <= CHUNK_BYTES:
            return None
        out.update(index=index, seq=seq, data=raw)
        return out
    if kind == MSG_ACK:
        seq = _int(m.get("seq"))
        if seq is None:
            return None
        out["seq"] = seq
        return out
    if kind == MSG_DONE:
        hashes = m.get("sha256")
        if not isinstance(hashes, list) or not 1 <= len(hashes) <= MAX_FILES:
            return None
        if not all(isinstance(h, str) and _HASH_RE.fullmatch(h) for h in hashes):
            return None
        out["sha256"] = list(hashes)
        return out
    return None


# ---------------------------------------------------------------- inbox

def _numbered(path: Path, n: int) -> Path:
    """`dir/name.ext` -> `dir/name (n).ext`."""
    return path.with_name("%s (%d)%s" % (path.stem, n, path.suffix))


class Inbox:
    """The folder one transfer lands in: `root/<YYYY-MM-DD HH.MM.SS>/`. Never deletes anything."""

    def __init__(self, root, now: Callable[[], float] = time.time):
        self.root = Path(root)
        self._now = now
        self.dir: Optional[Path] = None
        self.transfer_id: Optional[str] = None
        self._open: Dict[str, object] = {}

    def begin(self, id: str) -> Path:
        """Create the dated folder (` (2)` suffix if it exists) and return it."""
        stamp = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(self._now()))
        self.root.mkdir(parents=True, exist_ok=True)
        n = 1
        while True:
            d = self.root / (stamp if n == 1 else "%s (%d)" % (stamp, n))
            try:
                d.mkdir()
                break
            except FileExistsError:
                n += 1
        self.dir, self.transfer_id = d, id
        return d

    def _part(self, name: str) -> Path:
        return self.dir / (name + ".parte")

    def open_part(self, name: str):
        """Open `<name>.parte` for binary writing (it must not exist yet)."""
        f = open(self._part(name), "xb")
        self._open[name] = f
        return f

    def close(self, name: str) -> None:
        """Close the partial file of `name` if it is still open."""
        f = self._open.pop(name, None)
        if f is not None:
            f.close()

    def finish(self, name: str) -> Path:
        """Rename `<name>.parte` to its final name (`name (2).ext` if taken); return the Path."""
        self.close(name)
        target = self.dir / name
        n = 1
        while target.exists():
            n += 1
            target = _numbered(self.dir / name, n)
        self._part(name).rename(target)
        return target

    def fail(self, name: str) -> Optional[Path]:
        """Rename `<name>.parte` to `<name>.falhou`; None if there is no partial file."""
        self.close(name)
        part = self._part(name)
        if not part.exists():
            return None
        target = self.dir / (name + ".falhou")
        n = 1
        while target.exists():
            n += 1
            target = self.dir / ("%s.falhou (%d)" % (name, n))
        part.rename(target)
        return target


# ---------------------------------------------------------------- sender

class Sender:
    """Sends files: offer, then chunks under a window, then `done` with the sha256 of each file.

    `files` is a list of (path, name, size). Files are read piece by piece, never whole.
    `read_chunk(path, offset, n) -> bytes` can be replaced for tests.
    """

    def __init__(self, id: str, files, post: Callable[[dict], None], read_chunk=None,
                 window: int = WINDOW, chunk: int = CHUNK_BYTES):
        files = list(files)
        if not 1 <= len(files) <= MAX_FILES:
            raise ValueError("bad file count")
        for _, name, size in files:
            if safe_name(name) is None or _int(size) is None:
                raise ValueError("bad file entry: %r" % (name,))
        if window < 1 or not 1 <= chunk <= CHUNK_BYTES:
            raise ValueError("bad window/chunk")
        self.id = id
        self.files = files
        self._post = post
        self._read = read_chunk or self._default_read
        self._window = window
        self._chunk = chunk
        self.state = "offered"
        self.sent_bytes = 0  # bytes the receiver has confirmed
        self.why: Optional[str] = None
        self._hashes = [hashlib.sha256() for _ in files]
        self._fi = 0
        self._off = 0
        self._seq = 0
        self._inflight: Deque[Tuple[int, int]] = deque()  # (seq, nbytes)
        self._handle = None
        self._handle_path = None

    def _default_read(self, path, offset: int, n: int) -> bytes:
        if self._handle is None or self._handle_path != path:
            self._close()
            self._handle = open(path, "rb")
            self._handle_path = path
        self._handle.seek(offset)
        return self._handle.read(n)

    def _close(self) -> None:
        if self._handle is not None:
            self._handle.close()
        self._handle = self._handle_path = None

    def start(self) -> None:
        """Post the offer."""
        self._post(offer_msg(self.id, [(n, s) for _, n, s in self.files]))

    def on_want(self) -> None:
        """The receiver accepted: begin sending."""
        if self.state != "offered":
            return
        self.state = "sending"
        self._pump()

    def on_ack(self, seq: int) -> None:
        """The receiver stored chunk `seq`; it must be the oldest one in flight."""
        if self.state != "sending":
            return
        if not self._inflight or self._inflight[0][0] != seq:
            self.cancel("bad_chunk")
            return
        self.sent_bytes += self._inflight.popleft()[1]
        self._pump()

    def on_cancel(self, why: str = "gone") -> None:
        """The other side cancelled: stop, post nothing."""
        if self.state in ("done", "cancelled"):
            return
        self.state, self.why = "cancelled", why
        self._close()

    def cancel(self, why: str) -> None:
        """Cancel from here: tell the receiver and stop."""
        if self.state in ("done", "cancelled"):
            return
        if why not in CANCEL_REASONS:
            why = "gone"
        self._post(cancel_msg(self.id, why))
        self.on_cancel(why)

    def _pump(self) -> None:
        while self.state == "sending" and len(self._inflight) < self._window:
            while self._fi < len(self.files) and self._off >= self.files[self._fi][2]:
                self._fi += 1
                self._off = 0
            if self._fi >= len(self.files):
                break
            path, _, size = self.files[self._fi]
            n = min(self._chunk, size - self._off)
            try:
                data = self._read(path, self._off, n)
            except OSError:
                self.cancel("io")
                return
            if len(data) != n:
                self.cancel("io")
                return
            self._hashes[self._fi].update(data)
            self._post(chunk_msg(self.id, self._fi, self._seq, data))
            self._inflight.append((self._seq, n))
            self._seq += 1
            self._off += n
        if self.state == "sending" and not self._inflight and self._fi >= len(self.files):
            self._close()
            self.state = "done"
            self._post(done_msg(self.id, [h.hexdigest() for h in self._hashes]))


# ---------------------------------------------------------------- receiver

def _default_free_space(path) -> int:
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free


class Receiver:
    """Receives one offer: checks limits, takes chunks in order, verifies sha256, publishes.

    `offer` is the dict `read` returned for the offer message.
    """

    def __init__(self, offer: dict, inbox: Inbox, post: Callable[[dict], None],
                 limit: int = DEFAULT_LIMIT, free_space: Optional[Callable[[Path], int]] = None):
        self.id = offer["id"]
        self.inbox = inbox
        self._post = post
        self.limit = limit
        self._free_space = free_space or _default_free_space
        self.total = offer["total"]
        self.sizes = [f["size"] for f in offer["files"]]
        self.names: List[str] = []
        taken = set()
        for f in offer["files"]:  # two files with one name get ` (2)` before they hit the inbox
            name, n = f["name"], 1
            while name.lower() in taken:
                n += 1
                name = _numbered(Path(f["name"]), n).name
            taken.add(name.lower())
            self.names.append(name)
        self.state = "offered"
        self.why: Optional[str] = None
        self.received_bytes = 0
        self._written = [0] * len(self.sizes)
        self._hashes = [hashlib.sha256() for _ in self.sizes]
        self._opened = [False] * len(self.sizes)
        self._handles: List[object] = [None] * len(self.sizes)
        self._seq = 0
        self._cur = -1  # file whose handle is open

    def accept(self) -> bool:
        """Check the limits and post `want` (True) or a cancel (False)."""
        if self.state != "offered":
            return False
        if self.total > self.limit:
            self.cancel("too_big")
            return False
        try:
            free = self._free_space(self.inbox.root)
        except OSError:
            self.cancel("io")
            return False
        if free < self.total + FREE_MARGIN:
            self.cancel("no_space")
            return False
        try:
            self.inbox.begin(self.id)
        except OSError:
            self.cancel("io")
            return False
        self.state = "receiving"
        self._post(want_msg(self.id))
        return True

    def _expected_index(self) -> Optional[int]:
        for i, size in enumerate(self.sizes):
            if self._written[i] < size:
                return i
        return None

    def _fail_all(self) -> None:
        for i, name in enumerate(self.names):
            if self._opened[i]:
                self.inbox.fail(name)

    def on_chunk(self, msg: dict) -> None:
        """Store one chunk: seq contiguous, file index in order, never past the declared size."""
        if self.state != "receiving" or msg.get("id") != self.id:
            return
        data, index = msg["data"], msg["index"]
        if msg["seq"] != self._seq or index != self._expected_index() \
                or self._written[index] + len(data) > self.sizes[index]:
            self.cancel("bad_chunk")
            return
        try:
            if self._cur != index:
                if self._cur >= 0:
                    self.inbox.close(self.names[self._cur])
                self.inbox.open_part(self.names[index])
                self._opened[index] = True
                self._cur = index
            self.inbox._open[self.names[index]].write(data)
        except OSError:
            self.cancel("io")
            return
        self._hashes[index].update(data)
        self._written[index] += len(data)
        self.received_bytes += len(data)
        self._seq += 1
        self._post(ack_msg(self.id, msg["seq"]))

    def on_done(self, msg: dict) -> Optional[List[Path]]:
        """Verify every sha256, then publish all files; return their Paths (None on failure)."""
        if self.state != "receiving" or msg.get("id") != self.id:
            return None
        if self._expected_index() is not None or len(msg["sha256"]) != len(self.sizes):
            self.cancel("bad_chunk")
            return None
        if any(h.hexdigest() != want for h, want in zip(self._hashes, msg["sha256"])):
            self.cancel("bad_hash")
            return None
        paths = []
        try:
            for i, name in enumerate(self.names):
                if not self._opened[i]:  # a file of size 0 has no chunk
                    self.inbox.open_part(name)
                    self._opened[i] = True
                paths.append(self.inbox.finish(name))
        except OSError:
            self.cancel("io")
            return None
        self.state = "done"
        return paths

    def on_cancel(self, why: str = "gone") -> None:
        """The sender cancelled: keep what arrived as `.falhou`, post nothing."""
        if self.state in ("done", "cancelled"):
            return
        self.state, self.why = "cancelled", why
        self._fail_all()

    def cancel(self, why: str) -> None:
        """Cancel from here: tell the sender, keep partials as `.falhou`."""
        if self.state in ("done", "cancelled"):
            return
        if why not in CANCEL_REASONS:
            why = "gone"
        self._post(cancel_msg(self.id, why))
        self.on_cancel(why)
