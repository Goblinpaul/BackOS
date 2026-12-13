"""Window switcher (Fase 2, Alt-Tab on the Mac): the model, with no AppKit and no Qt.

Two parts, both pure Python so they run and are tested on any machine:

- `Switcher`: the list of windows the panel shows and which one is selected. It opens on the
  second window (the one behind the front window, as Windows' Alt-Tab does), moves forward and
  back with wrap-around, takes a direct pick (a mouse click), and on commit hands back the
  window to focus. With a single window it opens on that one; with none it does not open.
- `ChordTracker`: turns a key stream (key id, down/up) into switcher actions. Holding the
  modifier and pressing the trigger opens the switcher; each further trigger moves forward,
  with Shift held it moves back; releasing the modifier commits; Escape cancels. Keys that are
  not part of an open chord pass through, so normal typing is never eaten.

The key ids are whatever the caller uses (keycodes or names); the tracker only compares them.
"""

from dataclasses import dataclass
from typing import Callable, FrozenSet, Iterable, List, Optional, Tuple

# Actions ChordTracker.feed returns.
PASS = "pass"        # not ours: inject/handle the key as usual
SWALLOW = "swallow"  # ours, nothing to do on screen (a repeat, the modifier going down)
OPEN = "open"
NEXT = "next"
PREV = "prev"
COMMIT = "commit"
CANCEL = "cancel"


@dataclass(frozen=True)
class Window:
    wid: int               # the window server's id (kCGWindowNumber on the Mac)
    pid: int               # owning process
    app: str               # owning application's name
    title: str = ""
    minimized: bool = False
    other_space: bool = False
    fullscreen: bool = False
    bounds: Tuple[float, ...] = ()  # (x, y, width, height), top-left global points; () when unknown

    def label(self) -> str:
        """`App — Title`, or just the app when the title is empty or repeats it."""
        title = " ".join((self.title or "").split())
        if not title or title == self.app:
            return self.app
        return "%s — %s" % (self.app, title)


def switchable(windows: Iterable[Window], *, minimized: bool = True, other_spaces: bool = True) -> List[Window]:
    """The windows the switcher offers: those on this Space first (the given front-to-back order),
    then those on other Spaces, then the minimized ones last, each group in its own order. Either
    of the last two can be left out. A window is listed once (the first entry for its id wins)."""
    front, spaces, mins, seen = [], [], [], set()
    for window in windows:
        if window.wid in seen:
            continue
        seen.add(window.wid)
        if window.minimized:
            if minimized:
                mins.append(window)
        elif window.other_space:
            if other_spaces:
                spaces.append(window)
        else:
            front.append(window)
    return front + spaces + mins


class Switcher:
    def __init__(self) -> None:
        self._windows: List[Window] = []
        self._index = 0
        self._open = False

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def windows(self) -> List[Window]:
        return list(self._windows)

    @property
    def index(self) -> int:
        return self._index

    @property
    def selected(self) -> Optional[Window]:
        return self._windows[self._index] if self._open and self._windows else None

    def open(self, windows: Iterable[Window], reverse: bool = False) -> bool:
        """Show `windows` (front first). False, and stays closed, when there are none."""
        self._windows = list(windows)
        if not self._windows:
            self._open = False
            return False
        self._open = True
        count = len(self._windows)
        self._index = (count - 1 if reverse else 1) % count
        return True

    def step(self, delta: int) -> None:
        if self._open and self._windows:
            self._index = (self._index + delta) % len(self._windows)

    def next(self) -> None:
        self.step(1)

    def prev(self) -> None:
        self.step(-1)

    def pick(self, index: int) -> bool:
        """Select `index` (a mouse hover or click). False when it is out of range."""
        if self._open and 0 <= index < len(self._windows):
            self._index = index
            return True
        return False

    def commit(self) -> Optional[Window]:
        """Close and return the window to focus (None if it was not open)."""
        chosen = self.selected
        self._close()
        return chosen

    def cancel(self) -> None:
        self._close()

    def _close(self) -> None:
        self._open = False
        self._windows = []
        self._index = 0


class ChordTracker:
    """Modifier + trigger chord (Alt+Tab, Cmd+Tab, ...). `feed(key, down)` returns an action."""

    def __init__(self, modifiers: Iterable, trigger, shift: Iterable = (), escape=None,
                 back: Iterable = (), forward: Iterable = (),
                 enabled: Callable[[], bool] = lambda: True) -> None:
        self._modifiers: FrozenSet = frozenset(modifiers)
        self._trigger = trigger
        self._shift: FrozenSet = frozenset(shift)
        self._escape = escape
        self._back: FrozenSet = frozenset(back)        # e.g. the left/up arrows
        self._forward: FrozenSet = frozenset(forward)  # e.g. the right/down arrows
        self._enabled = enabled
        self._held_mods: set = set()
        self._held_shift: set = set()
        self._eaten: set = set()  # pressed while open and not injected: their release is eaten too
        self._active = False      # the switcher is open from this chord

    @property
    def active(self) -> bool:
        return self._active

    def reset(self) -> None:
        """Forget every held key (the link dropped, focus left this machine)."""
        self._held_mods.clear()
        self._held_shift.clear()
        self._eaten.clear()
        self._active = False

    @property
    def shift_held(self) -> bool:
        """Shift is down: an OPEN starts from the last window instead of the second."""
        return bool(self._held_shift)

    def feed(self, key, down: bool) -> str:
        """The action for one key event.

        The modifier and Shift are never eaten (PASS), so the target's modifier state never sticks;
        the release that ends an open chord returns COMMIT, and the caller forwards that release
        too. The trigger, Escape and the arrows are eaten (never injected) while a chord is open,
        and so is the release of a key whose press was eaten."""
        if key in self._modifiers:
            if down:
                self._held_mods.add(key)
                return PASS
            self._held_mods.discard(key)
            if self._active and not self._held_mods:
                self._close()
                return COMMIT
            return PASS
        if key in self._shift:
            (self._held_shift.add if down else self._held_shift.discard)(key)
            return PASS
        if not down:
            if key in self._eaten:
                self._eaten.discard(key)
                return SWALLOW
            return PASS
        if key == self._trigger:
            if not self._active:
                if not self._held_mods or not self._enabled():
                    return PASS
                self._active = True
                self._eaten.add(key)
                return OPEN
            self._eaten.add(key)  # a further press or autorepeat moves on, as on Windows
            return PREV if self._held_shift else NEXT
        if not self._active:
            return PASS
        self._eaten.add(key)
        if self._escape is not None and key == self._escape:
            self._close()
            return CANCEL
        if key in self._back:
            return PREV
        if key in self._forward:
            return NEXT
        return SWALLOW

    def abandon(self, key) -> None:
        """The chord opened on `key` but nothing could be shown: forget it, so the caller injects
        `key` after all and its release passes too."""
        self._active = False
        self._eaten.discard(key)

    def end(self) -> None:
        """The switcher closed by itself (a click): the next modifier release is a plain one."""
        self._active = False

    def _close(self) -> None:
        self._active = False


# Log diagnostics (English, never shown).
_UI_FAILED = "window switcher: ui.%s failed"
_LIST_FAILED = "window switcher: listing the windows failed"
_FOCUS_FAILED = "window switcher: focusing the window failed"


class SwitcherInjector:
    """Proxy over an injector module (`inject_key(name, down=, us=)`, `release_all()`, ...): keys from
    the peer pass through unchanged unless they belong to an open switcher chord.

    `list_windows()` gives the windows front-to-back; `focus(window)` brings one forward; `ui` has
    `show(windows, index)`, `select(index)` and `hide()`, called from the link thread, so a real
    panel marshals them to its own thread and returns at once. Any failure in those falls back to
    passing the key on, so a broken switcher never costs a keystroke."""

    MODIFIERS = ("cmd", "cmd_r")
    SHIFT = ("shift", "shift_r")
    TRIGGER = "tab"
    ESCAPE = "esc"
    BACK = ("left", "up")
    FORWARD = ("right", "down")

    def __init__(self, module, list_windows: Callable[[], Iterable[Window]], focus: Callable[[Window], None],
                 ui, enabled: Callable[[], bool] = lambda: False, logger=None) -> None:
        import threading
        self._module = module
        self._list_windows = list_windows
        self._focus = focus
        self._ui = ui
        self._logger = logger
        self._lock = threading.RLock()
        self.switcher = Switcher()
        self.tracker = ChordTracker(self.MODIFIERS, self.TRIGGER, shift=self.SHIFT, escape=self.ESCAPE,
                                    back=self.BACK, forward=self.FORWARD, enabled=enabled)

    def __getattr__(self, name):
        return getattr(self._module, name)

    def _log(self, message: str) -> None:
        if self._logger is not None:
            try:
                self._logger.exception(message)
            except Exception:
                pass

    def _call_ui(self, name: str, *args) -> None:
        try:
            getattr(self._ui, name)(*args)
        except Exception:
            self._log(_UI_FAILED % name)

    def inject_key(self, name, down=True, us=None):
        with self._lock:
            action = self.tracker.feed(name, down)
            if action == PASS:
                return self._module.inject_key(name, down=down, us=us)
            if action == SWALLOW:
                return None
            if action == OPEN:
                try:
                    windows = switchable(self._list_windows())
                except Exception:
                    self._log(_LIST_FAILED)
                    windows = []
                if not self.switcher.open(windows, reverse=self.tracker.shift_held):
                    self.tracker.abandon(name)
                    return self._module.inject_key(name, down=down, us=us)
                self._call_ui("show", self.switcher.windows, self.switcher.index)
                return None
            if action in (NEXT, PREV):
                self.switcher.step(1 if action == NEXT else -1)
                self._call_ui("select", self.switcher.index)
                return None
            if action == CANCEL:
                self.switcher.cancel()
                self._call_ui("hide")
                return None
            # COMMIT: the modifier's release goes through, then the chosen window comes forward.
            chosen = self.switcher.commit()
            self._call_ui("hide")
            result = self._module.inject_key(name, down=down, us=us)
            self._bring(chosen)
            return result

    def choose(self, index: int) -> None:
        """A click on the panel's row `index` (any thread): focus that window now."""
        with self._lock:
            if not self.switcher.pick(index):
                return
            chosen = self.switcher.commit()
            self.tracker.end()
            self._call_ui("hide")
            self._bring(chosen)

    def _bring(self, window: Optional[Window]) -> None:
        if window is None:
            return
        try:
            self._focus(window)
        except Exception:
            self._log(_FOCUS_FAILED)

    # -- The Mac's own keyboard (Option+Tab through the event tap, see LocalSwitchKey). Same model, panel
    # and focus as the PC's chord; these run on the main thread (the tap only schedules them).
    def local_open(self, reverse: bool = False) -> bool:
        with self._lock:
            try:
                windows = switchable(self._list_windows())
            except Exception:
                self._log(_LIST_FAILED)
                windows = []
            if not self.switcher.open(windows, reverse=reverse):
                return False
            self._call_ui("show", self.switcher.windows, self.switcher.index)
            return True

    def local_step(self, delta: int) -> None:
        with self._lock:
            if self.switcher.is_open:
                self.switcher.step(delta)
                self._call_ui("select", self.switcher.index)

    def local_commit(self) -> None:
        with self._lock:
            if not self.switcher.is_open:
                return
            chosen = self.switcher.commit()
            self._call_ui("hide")
            self._bring(chosen)

    def local_cancel(self) -> None:
        with self._lock:
            if self.switcher.is_open:
                self.switcher.cancel()
                self._call_ui("hide")

    def local_action(self, action: str, arg=None) -> None:
        """Dispatch one LocalSwitchKey action ("open", "step", "commit", "cancel")."""
        if action == "open":
            self.local_open(bool(arg))
        elif action == "step":
            self.local_step(int(arg or 0))
        elif action == "commit":
            self.local_commit()
        elif action == "cancel":
            self.local_cancel()

    def release_all(self, *args, **kwargs):
        with self._lock:
            self.tracker.reset()
            if self.switcher.is_open:
                self.switcher.cancel()
                self._call_ui("hide")
        return self._module.release_all(*args, **kwargs)


# macOS virtual key codes and CGEventFlags masks used by the Mac's own Option+Tab.
KEY_TAB, KEY_ESC = 48, 53
KEY_STEP = {123: -1, 126: -1, 124: 1, 125: 1}  # left/up back, right/down forward
FLAG_SHIFT, FLAG_CTRL, FLAG_ALT, FLAG_CMD = 0x20000, 0x40000, 0x80000, 0x100000
_FLAGS_OF_INTEREST = FLAG_SHIFT | FLAG_CTRL | FLAG_ALT | FLAG_CMD


class LocalSwitchKey:
    """Option+Tab on this Mac's own keyboard, fed by the event tap. Pure: the tap passes each key
    event's kind ("down", "up", "flags"), key code and modifier flags; `handle` answers whether to
    swallow it and reports what to do through `on_action(action, arg)`, which only schedules (the
    tap callback must stay fast; listing windows and showing the panel run on the main thread).

    Option+Tab (Shift too: from the last window) opens; Tab again, Shift+Tab and the arrows move;
    releasing Option commits, Escape cancels. Modifier changes are never swallowed, so a modifier
    cannot stick. The panel closes (cancel) when the setting turns off, when another machine takes
    or is driven by this Mac, or on `reset()` (tap disabled): nothing is left open and no key left
    unpaired. Events with the injected mark (the PC's keys) are never touched."""

    def __init__(self, enabled: Callable[[], bool], on_action: Callable[[str, object], None]) -> None:
        self._enabled = enabled
        self._on_action = on_action
        self.active = False
        self._swallowed: set = set()  # key codes pressed while ours: their release (and repeats) are ours

    def _emit(self, action: str, arg=None) -> None:
        try:
            self._on_action(action, arg)
        except Exception:
            pass  # a broken hook never costs a keystroke

    def reset(self) -> None:
        if self.active:
            self._emit("cancel")
        self.active = False
        self._swallowed.clear()

    def handle(self, kind: str, keycode: int, flags: int, autorepeat: bool = False, injected: bool = False,
               redirecting: bool = False, receiving: bool = False) -> bool:
        if injected:
            return False
        try:
            on = bool(self._enabled())
        except Exception:
            on = False
        if self.active and (redirecting or receiving or not on):
            self.reset()
        mods = int(flags) & _FLAGS_OF_INTEREST
        if self.active and not mods & FLAG_ALT:
            self.active = False  # Option let go (seen on any event): commit
            self._emit("commit")
        if kind == "flags":
            return False
        keycode = int(keycode)
        if kind == "up":
            if keycode in self._swallowed:
                self._swallowed.discard(keycode)
                return True
            return False
        if kind != "down":
            return False
        if self.active:
            self._swallowed.add(keycode)
            if keycode == KEY_TAB:
                self._emit("step", -1 if mods & FLAG_SHIFT else 1)
            elif keycode == KEY_ESC:
                self.active = False
                self._emit("cancel")
            elif keycode in KEY_STEP:
                self._emit("step", KEY_STEP[keycode])
            return True
        if keycode in self._swallowed:
            return True  # a repeat of a key already eaten (Escape held after the cancel)
        if (keycode == KEY_TAB and not autorepeat and on and not redirecting and not receiving
                and mods in (FLAG_ALT, FLAG_ALT | FLAG_SHIFT)):
            self.active = True
            self._swallowed.add(keycode)
            self._emit("open", bool(mods & FLAG_SHIFT))
            return True
        return False
