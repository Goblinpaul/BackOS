"""WindowsOS 1b, the switch: windowsos_mac follows the lock-screen notices by default;
BEAMER_AVISO_TRANCADO=0 turns it off. Off, is_locked is the session-dictionary answer it always was.
Runs off macOS: the notices are fed by name, the session dictionary is patched."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import windowsos_mac  # noqa: E402
from screen_lock_mac import LOCKED, UNLOCKED  # noqa: E402


class AvisoTest(unittest.TestCase):
    def setUp(self):
        windowsos_mac._screen_lock = None
        self.addCleanup(setattr, windowsos_mac, "_screen_lock", None)

    def env(self, value):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop(windowsos_mac.AVISO_ENV, None)
        if value is not None:
            os.environ[windowsos_mac.AVISO_ENV] = value

    def test_on_by_default(self):
        self.env(None)
        self.assertTrue(windowsos_mac.aviso_trancado())
        self.assertIsNotNone(windowsos_mac.watch_screen_lock())

    def test_off_with_0_nothing_is_watched_and_is_locked_is_the_session_answer(self):
        self.env("0")
        self.assertFalse(windowsos_mac.aviso_trancado())
        self.assertIsNone(windowsos_mac.watch_screen_lock())
        for session in (True, False, None):
            with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=session):
                self.assertIs(windowsos_mac.is_locked(), session)

    def test_only_the_value_0_turns_it_off(self):
        for value in ("1", "", "true", "yes"):
            self.env(value)
            self.assertTrue(windowsos_mac.aviso_trancado(), value)
        self.env("0")
        self.assertFalse(windowsos_mac.aviso_trancado())

    def test_on_before_any_notice_it_answers_from_the_session_dictionary(self):
        self.env("1")
        lock = windowsos_mac.watch_screen_lock()
        self.assertIsNotNone(lock)
        with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=True):
            self.assertTrue(windowsos_mac.screen_locked())
        with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=False):
            self.assertFalse(windowsos_mac.screen_locked())

    def test_on_the_notices_decide_over_the_session_dictionary(self):
        self.env("1")
        lock = windowsos_mac.watch_screen_lock()
        with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=False):
            lock.note(LOCKED)
            self.assertIs(windowsos_mac.is_locked(), True)
            self.assertTrue(windowsos_mac.screen_locked())
        with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=True):
            lock.note(UNLOCKED)
            self.assertIs(windowsos_mac.is_locked(), False)
            self.assertFalse(windowsos_mac.screen_locked())

    def test_watch_runs_once(self):
        self.env("1")
        self.assertIs(windowsos_mac.watch_screen_lock(), windowsos_mac.watch_screen_lock())

    def test_cannot_tell_is_not_locked_for_the_ack(self):
        self.env("0")
        with mock.patch.object(windowsos_mac, "_session_is_locked", return_value=None):
            self.assertFalse(windowsos_mac.screen_locked())


if __name__ == "__main__":
    unittest.main()
