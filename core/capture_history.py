"""WindowsOS 1.1: the capture history both apps keep, and what the Timeline (Alt-Tab grid) reads from it.

Every capture is a PNG under `<root>/AAAA-MM-DD/` with one index, `<root>/indice.json`, holding what
the Timeline shows: kind, time, size, the machine it came from, the window title, whether it is
pinned and the text read from it (OCR). Nothing here uploads, logs or reads the screen: it only
files what the capture UI hands it.

Removing a capture never deletes it: the PNG moves to `<root>/_desligado/AAAA-MM-DD/` with a note
next to it saying how to bring it back, and the entry leaves the index. A broken index is moved
aside (never deleted) and rebuilt from the PNGs on disk.

Pure Python: the same module runs on the PC and on the Mac, and is tested with synthetic bytes.
"""

import datetime
import json
import os
import re
import tempfile

INDEX_NAME = "indice.json"
DISABLED_DIR = "_desligado"
SCHEMA = 1
KINDS = ("area", "window", "screen", "text")
MACHINES = ("PC", "MAC")
# What the Timeline gets of the read text: enough to recognise a capture, not the whole page.
PREVIEW_CHARS = 120
TITLE_CHARS = 120
_ID = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_\d{3}(?:-\d+)?$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def default_root(home=None):
    """`~/Pictures/Capturas/WindowsOS` on both machines (the spec's `Capturas/WindowsOS/AAAA-MM-DD/`)."""
    home = home if home is not None else os.path.expanduser("~")
    return os.path.join(home, "Pictures", "Capturas", "WindowsOS")


def capture_id(moment, taken=()):
    """`AAAA-MM-DD_HH-MM-SS_mmm`, with `-2`, `-3`... when two captures land on the same millisecond."""
    base = moment.strftime("%Y-%m-%d_%H-%M-%S_") + "%03d" % (moment.microsecond // 1000)
    if base not in taken:
        return base
    n = 2
    while "%s-%d" % (base, n) in taken:
        n += 1
    return "%s-%d" % (base, n)


def day_of(capture):
    """The `AAAA-MM-DD` folder an id lives in."""
    return capture[:10]


def day_bucket(moment, today):
    """"today", "yesterday" or the ISO date: the Timeline's bands (HOJE / ONTEM / data)."""
    day = moment.date()
    if day == today:
        return "today"
    if day == today - datetime.timedelta(days=1):
        return "yesterday"
    return day.isoformat()


def _clean_text(text, limit):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _write_atomic(path, data):
    folder = os.path.dirname(path)
    handle, temp = tempfile.mkstemp(prefix=".tmp-", dir=folder)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.replace(temp, path)
    except BaseException:
        if os.path.exists(temp):
            os.replace(temp, temp + ".falhou")  # kept for a look, never deleted
        raise


def _free_path(path):
    """`path`, or `path` with ` (2)`, ` (3)`... before the extension when it is taken."""
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists("%s (%d)%s" % (stem, n, ext)):
        n += 1
    return "%s (%d)%s" % (stem, n, ext)


class CaptureHistory:
    """The capture folder and its index. `clock` returns the local time of a new capture."""

    def __init__(self, root, machine="PC", clock=datetime.datetime.now):
        if machine not in MACHINES:
            raise ValueError("machine must be one of %r" % (MACHINES,))
        self.root = os.path.abspath(root)
        self.machine = machine
        self.clock = clock
        self._entries = None
        self._loaded = None

    # -- index ---------------------------------------------------------------------------------

    @property
    def index_path(self):
        return os.path.join(self.root, INDEX_NAME)

    def _stamp(self):
        """What the index on disk is now (mtime in ns and size), or None when there is none."""
        try:
            info = os.stat(self.index_path)
        except OSError:
            return None
        return info.st_mtime_ns, info.st_size

    def _load(self):
        """The entries, read again when another instance (the Timeline's, another process) wrote
        the index since: each change starts from what is on disk. Two writers at the same instant
        are not locked out; the later wins (documented limit)."""
        if self._entries is not None and self._stamp() == self._loaded:
            return self._entries
        self._loaded = self._stamp()
        entries = {}
        if os.path.exists(self.index_path):
            # A read that fails (antivirus, Syncthing holding it) is raised, not taken for a broken
            # index: moving the index aside would lose every read text and pin.
            with open(self.index_path, "rb") as source:
                raw = source.read()
            try:
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict) or not isinstance(data.get("captures"), list):
                    raise ValueError("not an index")
                for item in data["captures"]:
                    if isinstance(item, dict) and _ID.match(str(item.get("id", ""))):
                        kind = item.get("kind") if item.get("kind") in KINDS else "area"
                        machine = item.get("machine") if item.get("machine") in MACHINES else self.machine
                        try:
                            width, height = int(item.get("width", 0)), int(item.get("height", 0))
                        except (TypeError, ValueError):
                            width = height = 0
                        entries[item["id"]] = self._entry(item["id"], kind, width, height, machine,
                                                          item.get("title", ""), item.get("text", ""),
                                                          item.get("pinned", False))
            except (ValueError, UnicodeDecodeError):
                aside = _free_path(self.index_path + ".corrompido")
                os.replace(self.index_path, aside)
                entries = self._scan()
        else:
            entries = self._scan()
        self._entries = entries
        return entries

    def _scan(self):
        """Entries for the PNGs on disk, for a missing or broken index (their text is lost)."""
        entries = {}
        if not os.path.isdir(self.root):
            return entries
        for day in sorted(os.listdir(self.root)):
            folder = os.path.join(self.root, day)
            if not _DAY.match(day) or not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                stem, ext = os.path.splitext(name)
                if ext.lower() != ".png" or stem.endswith(".thumb") or not _ID.match(stem):
                    continue
                entries[stem] = self._entry(stem, "area", 0, 0, self.machine)
        return entries

    def _save(self):
        os.makedirs(self.root, exist_ok=True)
        captures = sorted(self._load().values(), key=lambda e: e["id"])
        data = json.dumps({"schema": SCHEMA, "captures": captures}, ensure_ascii=False, indent=1)
        _write_atomic(self.index_path, data.encode("utf-8"))
        self._loaded = self._stamp()

    @staticmethod
    def _entry(capture, kind, width, height, machine, title="", text="", pinned=False):
        return {"id": capture, "kind": kind, "width": int(width), "height": int(height),
                "machine": machine, "title": _clean_text(title, TITLE_CHARS), "text": str(text or ""),
                "pinned": bool(pinned)}

    # -- files ---------------------------------------------------------------------------------

    def path_of(self, capture):
        """The PNG of a capture in the index (KeyError otherwise)."""
        self._require(capture)
        return os.path.join(self.root, day_of(capture), capture + ".png")

    def thumb_of(self, capture):
        """Its thumbnail when the capture UI made one, else None (the Timeline then scales the PNG)."""
        path = os.path.join(self.root, day_of(self._require(capture)["id"]), capture + ".thumb.png")
        return path if os.path.exists(path) else None

    def _require(self, capture):
        entries = self._load()
        if capture not in entries:
            raise KeyError(capture)
        return entries[capture]

    # -- changes -------------------------------------------------------------------------------

    def add(self, png, kind, width, height, title="", text="", thumb=None, machine=None):
        """Files a new capture (PNG bytes) and returns its entry."""
        if kind not in KINDS:
            raise ValueError("kind must be one of %r" % (KINDS,))
        if not isinstance(png, (bytes, bytearray)) or not bytes(png).startswith(b"\x89PNG"):
            raise ValueError("png must be PNG bytes")
        entries = self._load()
        moment = self.clock()
        capture = capture_id(moment, entries)
        folder = os.path.join(self.root, day_of(capture))
        os.makedirs(folder, exist_ok=True)
        _write_atomic(os.path.join(folder, capture + ".png"), bytes(png))
        if thumb:
            _write_atomic(os.path.join(folder, capture + ".thumb.png"), bytes(thumb))
        entry = self._entry(capture, kind, width, height, machine or self.machine, title, text)
        entries[capture] = entry
        self._save()
        return dict(entry)

    def set_text(self, capture, text):
        self._require(capture)["text"] = str(text or "")
        self._save()

    def set_pinned(self, capture, pinned):
        self._require(capture)["pinned"] = bool(pinned)
        self._save()

    def replace_png(self, capture, png, width, height, thumb=None):
        """The annotated image replaces the capture's PNG (the editor's OK on an old capture)."""
        entry = self._require(capture)
        if not bytes(png).startswith(b"\x89PNG"):
            raise ValueError("png must be PNG bytes")
        folder = os.path.join(self.root, day_of(capture))
        _write_atomic(os.path.join(folder, capture + ".png"), bytes(png))
        if thumb:
            _write_atomic(os.path.join(folder, capture + ".thumb.png"), bytes(thumb))
        entry["width"], entry["height"] = int(width), int(height)
        self._save()

    def disable(self, capture):
        """Takes a capture off the Timeline by moving its files to `_desligado/AAAA-MM-DD/`, next to
        a note on how to bring them back. Returns where the PNG went. Nothing is deleted."""
        entry = self._require(capture)
        day = day_of(capture)
        source = os.path.join(self.root, day)
        target = os.path.join(self.root, DISABLED_DIR, day)
        os.makedirs(target, exist_ok=True)
        moved = None
        for suffix in (".png", ".thumb.png"):
            path = os.path.join(source, capture + suffix)
            if os.path.exists(path):
                destination = _free_path(os.path.join(target, capture + suffix))
                os.replace(path, destination)
                if suffix == ".png":
                    moved = destination
        note = os.path.join(target, capture + ".json")
        # How to bring it back: CaptureHistory(root).restore(id) puts the PNG back in its day folder.
        record = dict(entry, religar={"metodo": "CaptureHistory.restore", "id": capture, "pasta": day})
        _write_atomic(_free_path(note), json.dumps(record, ensure_ascii=False, indent=1).encode("utf-8"))
        del self._load()[capture]
        self._save()
        return moved

    def restore(self, capture):
        """Brings a disabled capture back (the reverse of `disable`). Refuses an id that is not a
        capture's or one already on the Timeline, so nothing standing is overwritten."""
        if not _ID.match(str(capture)):
            raise ValueError("not a capture id")
        if capture in self._load():
            raise ValueError("already on the timeline")
        day = day_of(capture)
        target = os.path.join(self.root, DISABLED_DIR, day)
        note = os.path.join(target, capture + ".json")
        with open(note, "rb") as source:
            record = json.loads(source.read().decode("utf-8"))
        folder = os.path.join(self.root, day)
        os.makedirs(folder, exist_ok=True)
        for suffix in (".png", ".thumb.png"):
            path = os.path.join(target, capture + suffix)
            if os.path.exists(path):
                os.replace(path, os.path.join(folder, capture + suffix))
        os.replace(note, _free_path(note + ".religado"))
        record.pop("religar", None)
        self._load()[capture] = self._entry(record["id"], record.get("kind", "area"), record.get("width", 0),
                                            record.get("height", 0), record.get("machine", self.machine),
                                            record.get("title", ""), record.get("text", ""),
                                            record.get("pinned", False))
        self._save()

    # -- reading -------------------------------------------------------------------------------

    def entries(self):
        """Every capture, newest first (copies: changing them changes nothing)."""
        return [dict(e) for e in sorted(self._load().values(), key=lambda e: e["id"], reverse=True)]

    def search(self, query):
        """Captures whose title or read text holds every word of `query` (case and accents as typed
        are folded with casefold)."""
        words = str(query or "").casefold().split()
        found = []
        for entry in self.entries():
            haystack = (entry["title"] + " " + entry["text"]).casefold()
            if all(word in haystack for word in words):
                found.append(entry)
        return found

    def timeline_items(self, today=None, query="", limit=None):
        """What the Timeline grid shows of each capture, newest first: no absolute path and only a
        preview of the read text. `open`/`thumb` are resolved through `path_of`/`thumb_of` by id."""
        today = today or self.clock().date()
        items = []
        if limit is not None and limit <= 0:
            return items  # limit=0 asks for nothing (the check used to run only after an append)
        for entry in (self.search(query) if query else self.entries()):
            if limit is not None and len(items) >= limit:
                break
            moment = datetime.datetime.strptime(entry["id"][:23], "%Y-%m-%d_%H-%M-%S_%f")
            items.append({"id": entry["id"], "source": "capture", "kind": entry["kind"],
                          "machine": entry["machine"], "band": day_bucket(moment, today),
                          "time": moment.strftime("%H:%M"), "width": entry["width"],
                          "height": entry["height"], "title": entry["title"],
                          "has_text": bool(entry["text"].strip()),
                          "text_preview": _clean_text(entry["text"], PREVIEW_CHARS),
                          "pinned": entry["pinned"]})
        return items
