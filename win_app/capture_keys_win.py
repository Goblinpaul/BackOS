"""WindowsOS 1.1: the capture's keys on the PC. Pure logic, no hook, no Qt: whoever listens to the
keyboard (the existing low-level hook, a QShortcut, a test) feeds key events in and gets an answer.

Two contracts, both the Mac's (mac_app/capture_hotkey.py and capture_mac.FreezeView.keyDown_):
- the global shortcut that opens a capture, one text "ctrl+shift+2" ("" = off), the machine's own
  setting `capture_hotkey`. It only detects; opening the capture is the caller's, on the UI thread,
  never inside a hook callback. Wiring it into win_app's input hook is NOT done in this front.
- the keys inside an open capture: Esc closes without saving, Enter copies and closes, Ctrl+C
  copies and closes, Ctrl+S saves, Ctrl+Z undoes, Ctrl+Y or Ctrl+Shift+Z redoes (the PC's redo;
  the Mac has Cmd+Z only). While a text shape is being typed the field keeps Ctrl+Z/Ctrl+C/Enter.
"""

DEFAULT = "ctrl+shift+2"

MODIFIERS = ("ctrl", "alt", "shift", "win")
_ALIASES = {"control": "ctrl", "option": "alt", "opt": "alt", "cmd": "win", "command": "win",
            "super": "win", "meta": "win"}

# Win32 virtual key codes: letters and digits of the main block.
KEY_CODES = {chr(c).lower(): c for c in range(0x41, 0x5B)}
KEY_CODES.update({str(d): 0x30 + d for d in range(10)})
_NAMES = {code: name for name, code in KEY_CODES.items()}

ACTIONS = ("close", "copy_close", "save", "undo", "redo")


def parse(text):
    """"ctrl+shift+2" -> (frozenset of modifiers, virtual key); None when off or not usable.
    A shortcut needs at least one modifier, or it would swallow a plain key."""
    if not isinstance(text, str):
        return None
    parts = [p.strip().lower() for p in text.split("+")]
    if len(parts) < 2 or any(not p for p in parts):
        return None
    key = parts[-1]
    if key not in KEY_CODES:
        return None
    mods = set()
    for name in parts[:-1]:
        name = _ALIASES.get(name, name)
        if name not in MODIFIERS or name in mods:
            return None
        mods.add(name)
    return frozenset(mods), KEY_CODES[key]


def format_hotkey(spec):
    """The inverse of parse, in a fixed order ("ctrl+alt+shift+win+key"); "" for None."""
    if spec is None:
        return ""
    mods, code = spec
    return "+".join([m for m in MODIFIERS if m in mods] + [_NAMES[code]])


def matches(spec, vk, held):
    """Whether key `vk` with exactly the modifiers in `held` is the shortcut."""
    if spec is None:
        return False
    return int(vk) == spec[1] and frozenset(held) == spec[0]


def clashes(capture_text, jump_keys):
    """The jump keys (peers' `jump_key`, same text form) that are the capture shortcut too: the
    settings UI must refuse one or the other, as core.ways.check_jump_key does between peers."""
    spec = parse(capture_text)
    if spec is None:
        return []
    return [key for key in jump_keys if parse(key) == spec]


class CaptureHotkey:
    """The configured shortcut and the keys whose release is still owed to the swallow."""

    def __init__(self, text=DEFAULT):
        self.swallowed = set()
        self.configure(text)

    def configure(self, text):
        self.text = text if isinstance(text, str) else ""
        self.spec = parse(self.text)
        self.swallowed.clear()

    @property
    def enabled(self):
        return self.spec is not None

    def handle(self, is_down, vk, held, autorepeat=False, injected=False, redirecting=False, receiving=False):
        """"fire" (swallow, open the capture), "swallow" (swallow only) or None (let it pass).
        Never fires while this PC drives the peer (redirecting): those keys are the other machine's.
        Keys injected by the peer count only while it drives this PC (receiving). One press fires
        once: its repeats and its release are swallowed until the release."""
        vk = int(vk)
        if vk in self.swallowed:
            if not is_down:
                self.swallowed.discard(vk)
            return "swallow"
        if self.spec is None or not is_down or autorepeat or redirecting:
            return None
        if injected and not receiving:
            return None
        if not matches(self.spec, vk, held):
            return None
        self.swallowed.add(vk)
        return "fire"


def editor_action(key, ctrl=False, shift=False, alt=False, typing=False, has_selection=True):
    """What a key does inside an open capture: one of ACTIONS or None (the key is not the capture's).
    `key` is a name: "escape", "return", "enter" or a letter. `typing`: a text shape's field has
    focus, so only Esc (which drops the line, then closes) is taken."""
    key = str(key).lower()
    if key == "escape":
        return "close"
    if typing or not has_selection or alt:
        return None
    if key in ("return", "enter") and not ctrl:
        return "copy_close"
    if not ctrl:
        return None
    if key == "z":
        return "redo" if shift else "undo"
    if key == "y" and not shift:
        return "redo"
    if key == "c" and not shift:
        return "copy_close"
    if key == "s" and not shift:
        return "save"
    return None
