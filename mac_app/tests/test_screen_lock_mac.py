"""ScreenLock (WindowsOS 1b): the lock state comes from macOS's two notifications, and from the
fallback only until the first one arrives. Runs off macOS: the notifications are fed by name."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen_lock_mac  # noqa: E402
from screen_lock_mac import LOCKED, UNLOCKED, ScreenLock  # noqa: E402


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class ScreenLockTest(unittest.TestCase):
    def test_before_any_notification_it_answers_as_the_fallback(self):
        for value in (True, False, None):
            self.assertIs(ScreenLock(fallback=lambda value=value: value).state(), value)

    def test_without_a_fallback_it_cannot_tell(self):
        self.assertIsNone(ScreenLock().state())

    def test_a_fallback_that_raises_is_cannot_tell(self):
        def broken():
            raise OSError("no session")
        with self.assertLogs(screen_lock_mac.LOGGER, "ERROR"):
            self.assertIsNone(ScreenLock(fallback=broken).state())

    def test_the_notifications_win_over_the_fallback(self):
        lock = ScreenLock(fallback=lambda: False)
        lock.note(LOCKED)
        self.assertIs(lock.state(), True)
        lock.note(UNLOCKED)
        self.assertIs(lock.state(), False)

    def test_other_notifications_are_ignored(self):
        lock = ScreenLock(fallback=lambda: None)
        lock.note("com.apple.screensaver.didstart")
        self.assertIsNone(lock.state())

    def test_listeners_hear_each_change_once(self):
        lock = ScreenLock()
        heard = []
        lock.add_listener(heard.append)
        for name in (LOCKED, LOCKED, UNLOCKED, UNLOCKED, LOCKED):
            lock.note(name)
        self.assertEqual(heard, [True, False, True])

    def test_a_failing_listener_does_not_stop_the_others(self):
        lock = ScreenLock()
        heard = []
        lock.add_listener(lambda locked: 1 / 0)
        lock.add_listener(heard.append)
        with self.assertLogs(screen_lock_mac.LOGGER, "ERROR"):
            lock.note(LOCKED)
        self.assertEqual(heard, [True])
        self.assertIs(lock.state(), True)

    def test_locked_for_counts_from_the_lock(self):
        clock = Clock()
        lock = ScreenLock(clock=clock)
        self.assertIsNone(lock.locked_for())
        lock.note(LOCKED)
        clock.now += 7.5
        self.assertEqual(lock.locked_for(), 7.5)
        lock.note(UNLOCKED)
        self.assertIsNone(lock.locked_for())

    def test_names_can_be_chosen_for_a_probe(self):
        lock = ScreenLock(locked_name="probe.locked", unlocked_name="probe.unlocked")
        lock.note(LOCKED)
        self.assertIsNone(lock.state())
        lock.note("probe.locked")
        self.assertIs(lock.state(), True)


if __name__ == "__main__":
    unittest.main()
