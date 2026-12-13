"""Global shortcut that opens the WindowsOS screen capture. Pure logic, no AppKit: the event tap
in bridge.py feeds it key events and it answers whether to swallow them. The tap only detects;
opening the capture is the caller's job, handed to the main thread, never done in the callback.

The shortcut is one text, "cmd+shift+2" ("" = off), the machine's own setting `capture_hotkey`."""

DEFAULT = "cmd+shift+2"

# Quartz CGEventFlags masks for the four modifiers that count. Caps lock, fn and the numeric-pad
# bits are ignored on purpose: they are not part of anyone's chord.
FLAG_MASKS = {"ctrl": 0x40000, "alt": 0x80000, "shift": 0x20000, "cmd": 0x100000}
_ALL_MODS = 0x40000 | 0x80000 | 0x20000 | 0x100000
_ORDER = ("ctrl", "alt", "shift", "cmd")
_ALIASES = {"control": "ctrl", "option": "alt", "opt": "alt", "command": "cmd", "super": "cmd"}

# macOS virtual key codes (kVK_ANSI_*), main block: letters and digits.
KEY_CODES = {
    "a": 0x00, "s": 0x01, "d": 0x02, "f": 0x03, "h": 0x04, "g": 0x05, "z": 0x06, "x": 0x07,
    "c": 0x08, "v": 0x09, "b": 0x0B, "q": 0x0C, "w": 0x0D, "e": 0x0E, "r": 0x0F, "y": 0x10,
    "t": 0x11, "1": 0x12, "2": 0x13, "3": 0x14, "4": 0x15, "6": 0x16, "5": 0x17, "9": 0x19,
    "7": 0x1A, "8": 0x1C, "0": 0x1D, "o": 0x1F, "u": 0x20, "i": 0x22, "p": 0x23, "l": 0x25,
    "j": 0x26, "k": 0x28, "n": 0x2D, "m": 0x2E,
}
_NAMES = {code: name for name, code in KEY_CODES.items()}


def parse(text):
    """"cmd+shift+2" -> (flag mask, keycode); None when off, empty or not a usable shortcut.
    A shortcut needs at least one modifier, or it would swallow a plain key."""
    if not isinstance(text, str):
        return None
    parts = [p.strip().lower() for p in text.split("+")]
    if len(parts) < 2 or any(not p for p in parts):
        return None
    key = parts[-1]
    if key not in KEY_CODES:
        return None
    mask = 0
    for name in parts[:-1]:
        name = _ALIASES.get(name, name)
        if name not in FLAG_MASKS:
            return None
        mask |= FLAG_MASKS[name]
    return mask, KEY_CODES[key]


def format_hotkey(spec):
    """The inverse of parse: (mask, keycode) -> "ctrl+alt+shift+cmd+key" in a fixed order, "" for None."""
    if spec is None:
        return ""
    mask, code = spec
    return "+".join([name for name in _ORDER if mask & FLAG_MASKS[name]] + [_NAMES[code]])


def matches(spec, keycode, flags):
    """Whether this key with these modifier flags is exactly the shortcut."""
    if spec is None:
        return False
    return int(keycode) == spec[1] and (int(flags) & _ALL_MODS) == spec[0]


class CaptureHotkey:
    """Holds the configured shortcut and the key codes whose release is still owed to the swallow."""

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

    def handle(self, is_down, keycode, flags, autorepeat=False, injected=False, redirecting=False, receiving=False):
        """Returns "fire" (swallow, open the capture), "swallow" (swallow only) or None (let it pass).
        Never fires while this Mac drives the peer (redirecting): the keys then belong to the other
        machine. While the peer drives this Mac (receiving) its keys arrive injected and are meant for
        this Mac, so the shortcut fires on them too; outside receiving an injected event never fires.
        One press fires once: the key's repeats and its release are swallowed until the release."""
        keycode = int(keycode)
        if keycode in self.swallowed:
            if not is_down:
                self.swallowed.discard(keycode)
            return "swallow"
        if self.spec is None or not is_down or autorepeat or redirecting:
            return None
        if injected and not receiving:
            return None
        if not matches(self.spec, keycode, flags):
            return None
        self.swallowed.add(keycode)
        return "fire"
