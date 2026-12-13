"""Pure-Python model for the "Linha do tempo" (timeline) view.

Merges the Alt-Tab window list and the capture history into lanes
(NOW / TODAY / YESTERDAY / dated), with chip filters, text search and
keyboard navigation. No AppKit/objc here: importable and testable anywhere.
The model only returns action names; the app performs them (and "retire"
means moving the file to the captures folder's `_desligado`, never deleting).
"""

import json
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Union

CHIP_ALL = "all"
CHIP_WINDOWS = "windows"
CHIP_CAPTURES = "captures"
CHIP_PC = "pc"
CHIP_MAC = "mac"
CHIPS = (CHIP_ALL, CHIP_WINDOWS, CHIP_CAPTURES, CHIP_PC, CHIP_MAC)

CAPTURE_KINDS = ("print", "recorte", "ocr")
CAPTURE_QUICK_ACTIONS = ("annotate", "copy", "pin", "reveal")

LANE_NOW = "now"
LANE_TODAY = "today"
LANE_YESTERDAY = "yesterday"


@dataclass(frozen=True)
class WindowItem:
    id: str
    title: str
    app: str
    origin: str  # "pc" or "mac"


@dataclass(frozen=True)
class CaptureItem:
    id: str
    path: str
    kind: str  # print / recorte / ocr
    taken_at: datetime
    origin: str
    ocr_text: str = ""
    pinned: bool = False

    @property
    def time_label(self) -> str:
        """HH:MM, shown in mono."""
        return self.taken_at.strftime("%H:%M")


Item = Union[WindowItem, CaptureItem]


@dataclass(frozen=True)
class Lane:
    key: str  # "now", "today", "yesterday" or "YYYY-MM-DD"
    label_key: str  # i18n key; for dated lanes the date itself is in `key`
    items: tuple = ()


def normalize(text: str) -> str:
    """Case-insensitive, accent-insensitive form used for searching."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold()


def build_lanes(windows, captures, now: datetime) -> List[Lane]:
    """NOW lane (windows, received order) then capture lanes, newest first."""
    lanes: List[Lane] = []
    if windows:
        lanes.append(Lane(LANE_NOW, "timeline.lane.now", tuple(windows)))
    by_day = {}
    for cap in sorted(captures, key=lambda c: c.taken_at, reverse=True):
        by_day.setdefault(cap.taken_at.date(), []).append(cap)
    today = now.date()
    for day in sorted(by_day, reverse=True):
        delta = (today - day).days
        if delta <= 0:  # today (future stamps, e.g. clock skew, count as today)
            key, label = LANE_TODAY, "timeline.lane.today"
        elif delta == 1:
            key, label = LANE_YESTERDAY, "timeline.lane.yesterday"
        else:
            key, label = day.isoformat(), "timeline.lane.date"
        if lanes and lanes[-1].key == key:  # several future days merge into today
            lanes[-1] = Lane(key, label, lanes[-1].items + tuple(by_day[day]))
        else:
            lanes.append(Lane(key, label, tuple(by_day[day])))
    return lanes


def query_words(query: str) -> tuple:
    """The normalized words of a search; every one must appear, in any order."""
    return tuple(normalize(query or "").split())


def _matches(item: Item, chip: str, words: tuple) -> bool:
    if chip == CHIP_WINDOWS and not isinstance(item, WindowItem):
        return False
    if chip == CHIP_CAPTURES and not isinstance(item, CaptureItem):
        return False
    if chip in (CHIP_PC, CHIP_MAC) and item.origin != chip:
        return False
    if words:
        if isinstance(item, WindowItem):
            hay = normalize(item.title) + "\n" + normalize(item.app)
        else:
            hay = normalize(item.ocr_text)
        if not all(word in hay for word in words):
            return False
    return True


def apply_filter(lanes, chip: str = CHIP_ALL, query: str = "") -> List[Lane]:
    """Filter by chip and search text (all words, any order, no case or accents); empty lanes
    are dropped."""
    chip = (chip or CHIP_ALL).lower()
    words = query_words(query)
    out = []
    for lane in lanes:
        kept = tuple(i for i in lane.items if _matches(i, chip, words))
        if kept:
            out.append(Lane(lane.key, lane.label_key, kept))
    return out


def capture_index_entry(raw) -> Optional[CaptureItem]:
    """Build a CaptureItem from one index dict; None when malformed."""
    try:
        taken = datetime.fromisoformat(str(raw["taken_at"]))
        if taken.tzinfo is not None:
            taken = taken.astimezone().replace(tzinfo=None)
        kind = str(raw["kind"])
        if kind not in CAPTURE_KINDS:
            return None
        cid, path = str(raw["id"]), str(raw["path"])
        if not cid or not path:
            return None
        origin = str(raw.get("origin", "pc"))
        if origin not in ("pc", "mac"):
            return None
        return CaptureItem(cid, path, kind, taken, origin,
                           str(raw.get("ocr_text") or ""), bool(raw.get("pinned", False)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def load_capture_index(json_text: str) -> List[CaptureItem]:
    """Parse {"items": [...]}; malformed JSON or entries are skipped."""
    try:
        data = json.loads(json_text)
        entries = data["items"]
        if not isinstance(entries, list):
            return []
    except (ValueError, TypeError, KeyError):
        return []
    return [c for c in map(capture_index_entry, entries) if c is not None]


class TimelineState:
    """Selection + keyboard navigation over the (filtered) lanes."""

    def __init__(self, lanes, columns: int = 3):
        self._all = list(lanes)
        self.columns = max(1, int(columns))
        self.chip = CHIP_ALL
        self.query = ""
        self.lanes: List[Lane] = list(self._all)
        self._sel: Optional[Item] = self._first()

    # -- helpers ---------------------------------------------------------
    def _flat(self) -> List[Item]:
        return [i for lane in self.lanes for i in lane.items]

    def _first(self) -> Optional[Item]:
        flat = self._flat()
        return flat[0] if flat else None

    def _locate(self):
        for li, lane in enumerate(self.lanes):
            for pos, item in enumerate(lane.items):
                if item == self._sel:
                    return li, pos
        return None

    @property
    def selected(self) -> Optional[Item]:
        return self._sel

    # -- state changes ---------------------------------------------------
    def refilter(self, chip: str = CHIP_ALL, query: str = "") -> None:
        """Re-apply filters; keep the selection if still visible."""
        self.chip, self.query = chip, query
        self.lanes = apply_filter(self._all, chip, query)
        if self._sel is None or self._locate() is None:
            self._sel = self._first()

    def set_columns(self, n: int) -> None:
        self.columns = max(1, int(n))

    # -- navigation ------------------------------------------------------
    def _step(self, delta: int) -> None:
        flat = self._flat()
        if not flat or self._sel is None:
            return
        idx = flat.index(self._sel) + delta
        if 0 <= idx < len(flat):  # no wrap at the ends
            self._sel = flat[idx]

    def _vertical(self, down: bool) -> None:
        loc = self._locate()
        if loc is None:
            return
        li, pos = loc
        cols = self.columns
        n = len(self.lanes[li].items)
        row, col = divmod(pos, cols)
        last_row = (n - 1) // cols
        if down:
            if row < last_row:
                new_li, new_pos = li, min(pos + cols, n - 1)
            elif li + 1 < len(self.lanes):
                m = len(self.lanes[li + 1].items)
                new_li, new_pos = li + 1, min(col, m - 1)
            else:
                return
        else:
            if row > 0:
                new_li, new_pos = li, pos - cols
            elif li > 0:
                m = len(self.lanes[li - 1].items)
                new_li = li - 1
                new_pos = min(((m - 1) // cols) * cols + col, m - 1)
            else:
                return
        self._sel = self.lanes[new_li].items[new_pos]

    def handle_key(self, key: str, shift: bool = False, command: bool = False) -> Optional[str]:
        """Process a key; returns an action name or None (navigation / no-op)."""
        key = (key or "").lower()
        sel = self._sel
        is_capture = isinstance(sel, CaptureItem)
        if key == "tab":
            self._step(-1 if shift else 1)
        elif key == "right":
            self._step(1)
        elif key == "left":
            self._step(-1)
        elif key == "down":
            self._vertical(True)
        elif key == "up":
            self._vertical(False)
        elif key == "enter" and sel is not None:
            return "open_editor" if is_capture else "focus_window"
        elif key == "c" and command and is_capture:
            return "copy"
        elif key in ("delete", "backspace") and is_capture:
            return "retire"
        elif key == "escape":
            return "close"
        return None

    def quick_action(self, name: str) -> Optional[str]:
        """Quick action on the selected capture (annotate/copy/pin/reveal)."""
        if isinstance(self._sel, CaptureItem) and name in CAPTURE_QUICK_ACTIONS:
            return name
        return None


KIND_04_TO_03 = {"screen": "print", "window": "print", "area": "recorte", "text": "ocr"}


def captures_from_history(history) -> list:
    """Entradas do CaptureHistory (frente 04, core.capture_history) como CaptureItem: hora pelo id
    (AAAA-MM-DD_HH-MM-SS_mmm), PNG por path_of, maquina PC/MAC -> origem pc/mac, texto lido em ocr_text.
    Entrada que nao encaixa fica de fora, nunca e adivinhada."""
    out = []
    for e in history.entries():
        try:
            taken = datetime.strptime(e["id"][:23], "%Y-%m-%d_%H-%M-%S_%f")
            kind = KIND_04_TO_03[e["kind"]]
            origin = {"PC": "pc", "MAC": "mac"}[e["machine"]]
            path = history.path_of(e["id"])
        except (KeyError, ValueError, TypeError):
            continue
        out.append(CaptureItem(e["id"], path, kind, taken, origin, str(e.get("text") or ""),
                               bool(e.get("pinned", False))))
    return out
