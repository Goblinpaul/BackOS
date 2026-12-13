"""Caps Lock from the peer on a Mac: a lock that latches on the first press, not a modifier held
only while the PC's key is down. Native frameworks are blocked before the module loads, so this
runs anywhere, and a fake Quartz never reaches the Mac's real lock through IOKit."""

import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ALPHA_SHIFT = 1 << 16
FLAGS_CHANGED = 12


def load_injector():
    directory = Path(__file__).resolve().parents[2] / "mac_app"
    spec = importlib.util.spec_from_file_location("mac_caps_injector", directory / "input_injector_mac.py")
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"Quartz": None, "AppKit": None, "Foundation": None}), \
            patch.object(sys, "path", [str(directory)] + sys.path):
        spec.loader.exec_module(module)
    return module


class QuartzRecorder:
    kCGKeyboardEventAutorepeat = 8
    kCGEventSourceUserData = 42
    kCGHIDEventTap = 0
    kCGEventFlagsChanged = FLAGS_CHANGED
    kCGEventFlagMaskShift = 1 << 17
    kCGEventFlagMaskControl = 1 << 18
    kCGEventFlagMaskAlternate = 1 << 19
    kCGEventFlagMaskCommand = 1 << 20
    kCGEventFlagMaskAlphaShift = ALPHA_SHIFT
    kCGEventFlagMaskSecondaryFn = 1 << 23
    kCGEventFlagMaskNumericPad = 1 << 21

    def __init__(self):
        self.events = []

    def CGEventCreateKeyboardEvent(self, source, code, down):
        return {"code": code, "down": down, "type": "key", 8: 0}

    def CGEventSetType(self, event, kind):
        event["type"] = kind

    def CGEventSetIntegerValueField(self, event, field, value):
        event[field] = value

    def CGEventSetFlags(self, event, flags):
        event["flags"] = flags

    def CGEventKeyboardSetUnicodeString(self, event, length, text):
        event["text"] = text

    def CGEventPost(self, tap, event):
        self.events.append(event)


class FakeSystemLock:
    """The Mac's own Caps Lock: `takes` is whether a write lands, `lag` how many reads still see
    the old state after one does."""

    def __init__(self, on=False, takes=True, lag=0):
        self.on, self.takes, self.lag, self._pending = on, takes, lag, None
        self.writes = []

    def read(self):
        if self._pending is not None:
            if self.lag:
                self.lag -= 1
                return self.on
            self.on, self._pending = self._pending, None
        return self.on

    def write(self, on):
        self.writes.append(on)
        if self.takes:
            self._pending = on
        return self.takes


class CapsLockLatchTests(unittest.TestCase):
    def setUp(self):
        self.injector = load_injector()

    def latch(self, system):
        return self.injector.CapsLockLatch(system.read, system.write)

    def test_first_press_toggles_and_held_repeats_and_release_do_not(self):
        system = FakeSystemLock()
        latch = self.latch(system)
        self.assertFalse(latch.is_on())
        self.assertIs(latch.press(True), True)
        self.assertIsNone(latch.press(True))  # Windows repeats a held Caps Lock
        self.assertIsNone(latch.press(True))
        self.assertIsNone(latch.press(False))
        self.assertTrue(latch.is_on())
        self.assertIs(latch.press(True), False)
        latch.press(False)
        self.assertFalse(latch.is_on())
        self.assertEqual(system.writes, [True, False])

    def test_the_real_lock_is_set_and_then_leads_so_the_macs_own_key_counts(self):
        system = FakeSystemLock()
        latch = self.latch(system)
        latch.press(True)
        latch.press(False)
        self.assertTrue(system.on or system.read())
        self.assertTrue(latch.is_on())
        system.on = False  # Caps Lock pressed on the Mac's own keyboard
        self.assertFalse(latch.is_on())
        system.on = True
        self.assertTrue(latch.is_on())

    def test_a_lock_already_on_at_the_mac_is_turned_off_by_the_peer(self):
        system = FakeSystemLock(on=True)
        latch = self.latch(system)
        self.assertTrue(latch.is_on())
        self.assertIs(latch.press(True), False)
        self.assertEqual(system.writes, [False])

    def test_a_write_that_fails_still_capitalises_in_software(self):
        system = FakeSystemLock(takes=False)
        latch = self.latch(system)
        latch.press(True)
        latch.press(False)
        for _ in range(3):
            self.assertTrue(latch.is_on())
        latch.press(True)
        self.assertFalse(latch.is_on())

    def test_a_slow_write_is_trusted_until_the_real_lock_agrees(self):
        system = FakeSystemLock(lag=2)
        latch = self.latch(system)
        latch.press(True)
        self.assertTrue(latch.is_on())
        self.assertTrue(latch.is_on())
        self.assertTrue(latch.is_on())

    def test_no_readable_lock_is_a_plain_software_latch(self):
        latch = self.injector.CapsLockLatch(lambda: None, lambda on: False)
        states = []
        for _ in range(3):
            latch.press(True)
            latch.press(False)
            states.append(latch.is_on())
        self.assertEqual(states, [True, False, True])

    def test_a_reader_or_writer_that_raises_never_breaks_typing(self):
        def boom(*_):
            raise OSError("no IOKit")
        latch = self.injector.CapsLockLatch(boom, boom)
        self.assertFalse(latch.is_on())
        with self.assertLogs("Beamer", "ERROR"):
            self.assertIs(latch.press(True), True)
        self.assertTrue(latch.is_on())


class InjectedCapsLockTests(unittest.TestCase):
    """The PC swallows its Caps Lock while it drives the Mac, so its own lock stays off and it keeps
    sending small letters: the Mac has to latch the lock and capitalise them."""

    def setUp(self):
        self.injector = load_injector()
        layout = self.injector.keyboard_layout
        self.enterContext(patch.multiple(layout, _chars=dict(layout._chars), _codes=dict(layout._codes)))
        self.quartz = QuartzRecorder()
        self.injector.Quartz = self.quartz

    def press(self, name, *states):
        for down in states:
            self.injector.inject_key(name, down)

    def letters(self):
        return [event for event in self.quartz.events if event["type"] == "key"]

    def toggles(self):
        return [event for event in self.quartz.events if event["type"] == FLAGS_CHANGED]

    def test_control_without_caps_lock_a_small_letter_has_no_alpha_shift(self):
        self.press("a", True, False)
        self.assertEqual([event["flags"] & ALPHA_SHIFT for event in self.letters()], [0, 0])

    def test_caps_lock_from_the_pc_capitalises_the_letters_that_follow(self):
        self.press("caps_lock", True, True, True, False)
        self.press("a", True, False)
        self.press("b", True, False)
        self.assertEqual([bool(event["flags"] & ALPHA_SHIFT) for event in self.letters()], [True] * 4)
        self.assertEqual([event["code"] for event in self.letters()], [0, 0, 11, 11])

    def test_one_flags_changed_per_toggle_like_the_macs_own_key(self):
        self.press("caps_lock", True, True, False)
        self.press("caps_lock", True, False)
        toggles = self.toggles()
        self.assertEqual([event["code"] for event in toggles], [0x39, 0x39])
        self.assertEqual([event["flags"] & ALPHA_SHIFT for event in toggles], [ALPHA_SHIFT, 0])
        self.assertTrue(all(event[42] == self.injector.INJECTED_MARK for event in toggles))

    def test_a_second_press_turns_it_off(self):
        self.press("caps_lock", True, False, True, False)
        self.press("a", True, False)
        self.assertEqual([event["flags"] & ALPHA_SHIFT for event in self.letters()], [0, 0])

    def test_shift_and_chords_keep_their_flags_with_caps_lock_on(self):
        self.press("caps_lock", True, False)
        self.press("cmd", True)
        self.press("c", True, False)
        self.press("cmd", False)
        letter = [event for event in self.letters() if event["code"] == 8]
        self.assertEqual(letter[0]["flags"], (1 << 20) | ALPHA_SHIFT)

    def test_caps_lock_is_not_a_held_modifier_and_release_all_keeps_the_lock(self):
        self.press("caps_lock", True)
        self.assertNotIn("caps_lock", self.injector._mods_down)
        self.injector.release_all()  # link dropped before the PC's release arrived
        self.assertEqual(len(self.toggles()), 1)
        self.press("a", True, False)
        self.assertTrue(all(event["flags"] & ALPHA_SHIFT for event in self.letters()))
        self.press("caps_lock", True, False)  # the next press still toggles
        self.assertEqual(len(self.toggles()), 2)

    def test_a_fake_quartz_never_touches_the_real_lock(self):
        self.assertIsNone(self.injector._system_caps_lock.read())
        self.assertFalse(self.injector._system_caps_lock.write(True))


if __name__ == "__main__":
    unittest.main()
