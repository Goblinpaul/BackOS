"""The capture shortcut's pure logic: match, parse, off, injected input, redirecting (never fires)
and receiving (the peer's injected keys fire, once per press). No AppKit."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capture_hotkey as ch

CMD = ch.FLAG_MASKS["cmd"]
SHIFT = ch.FLAG_MASKS["shift"]
ALT = ch.FLAG_MASKS["alt"]
KEY_2 = 0x13
CAPS = 0x10000  # caps lock bit: must not matter


class ParseTest(unittest.TestCase):
    def test_default(self):
        self.assertEqual(ch.parse("cmd+shift+2"), (CMD | SHIFT, KEY_2))

    def test_roundtrip_and_aliases(self):
        self.assertEqual(ch.format_hotkey(ch.parse("Command + Shift + 2")), "shift+cmd+2")
        self.assertEqual(ch.parse(ch.format_hotkey(ch.parse("option+cmd+a"))), ch.parse("option+cmd+a"))

    def test_invalid_is_none(self):
        for text in ("", "2", "cmd+", "cmd+shift", "foo+2", "cmd+shift+f1", None, 5):
            self.assertIsNone(ch.parse(text), text)
        self.assertEqual(ch.format_hotkey(None), "")


class MatchTest(unittest.TestCase):
    def test_match(self):
        spec = ch.parse("cmd+shift+2")
        self.assertTrue(ch.matches(spec, KEY_2, CMD | SHIFT))
        self.assertTrue(ch.matches(spec, KEY_2, CMD | SHIFT | CAPS))

    def test_flags_must_be_exact(self):
        spec = ch.parse("cmd+shift+2")
        self.assertFalse(ch.matches(spec, KEY_2, CMD))
        self.assertFalse(ch.matches(spec, KEY_2, CMD | SHIFT | ALT))
        self.assertFalse(ch.matches(spec, KEY_2, 0))
        self.assertFalse(ch.matches(spec, 0x14, CMD | SHIFT))  # Cmd+Shift+3 is the macOS one
        self.assertFalse(ch.matches(None, KEY_2, CMD | SHIFT))


class HandleTest(unittest.TestCase):
    def press(self, hotkey, **kw):
        return hotkey.handle(True, KEY_2, CMD | SHIFT, **kw)

    def test_fires_and_swallows_release(self):
        hotkey = ch.CaptureHotkey()
        self.assertEqual(self.press(hotkey), "fire")
        self.assertEqual(self.press(hotkey), "swallow")  # repeat while held, still owed
        self.assertEqual(hotkey.handle(False, KEY_2, CMD | SHIFT), "swallow")
        self.assertIsNone(hotkey.handle(False, KEY_2, CMD | SHIFT))  # nothing owed any more

    def test_other_key_passes(self):
        self.assertIsNone(ch.CaptureHotkey().handle(True, 0x14, CMD | SHIFT))

    def test_off_never_fires(self):
        for text in ("", "garbage"):
            hotkey = ch.CaptureHotkey(text)
            self.assertFalse(hotkey.enabled)
            self.assertIsNone(self.press(hotkey))

    def test_configure_turns_on_and_off(self):
        hotkey = ch.CaptureHotkey("")
        hotkey.configure("cmd+shift+2")
        self.assertEqual(self.press(hotkey), "fire")
        hotkey.configure("")
        self.assertIsNone(self.press(hotkey))

    def test_injected_outside_receiving_does_not_fire(self):
        self.assertIsNone(self.press(ch.CaptureHotkey(), injected=True))

    def test_mac_driving_peer_does_not_fire(self):
        self.assertIsNone(self.press(ch.CaptureHotkey(), redirecting=True))
        self.assertIsNone(self.press(ch.CaptureHotkey(), redirecting=True, injected=True))

    def test_peer_driving_mac_fires_on_its_keys(self):
        # The PC drives this Mac: its Cmd+Shift+2 arrives injected and opens the capture here.
        self.assertEqual(self.press(ch.CaptureHotkey(), receiving=True, injected=True), "fire")

    def test_own_hand_while_receiving_fires(self):
        self.assertEqual(self.press(ch.CaptureHotkey(), receiving=True), "fire")

    def test_receiving_fires_once_per_press(self):
        # The PC repeats a held key as plain key downs: one fire, then swallow until the release.
        hotkey = ch.CaptureHotkey()
        kw = {"receiving": True, "injected": True}
        self.assertEqual(self.press(hotkey, **kw), "fire")
        self.assertEqual(self.press(hotkey, **kw), "swallow")
        self.assertEqual(self.press(hotkey, autorepeat=True, **kw), "swallow")
        self.assertEqual(hotkey.handle(False, KEY_2, CMD | SHIFT, **kw), "swallow")
        self.assertIsNone(hotkey.handle(False, KEY_2, CMD | SHIFT, **kw))
        self.assertEqual(self.press(hotkey, **kw), "fire")  # a new press fires again

    def test_receiving_flags_must_be_exact(self):
        hotkey = ch.CaptureHotkey()
        self.assertIsNone(hotkey.handle(True, KEY_2, CMD, receiving=True, injected=True))
        self.assertIsNone(hotkey.handle(True, KEY_2, CMD | SHIFT | ALT, receiving=True, injected=True))

    def test_receiving_off_never_fires(self):
        self.assertIsNone(self.press(ch.CaptureHotkey(""), receiving=True, injected=True))

    def test_autorepeat_does_not_fire(self):
        self.assertIsNone(self.press(ch.CaptureHotkey(), autorepeat=True))


if __name__ == "__main__":
    unittest.main()
