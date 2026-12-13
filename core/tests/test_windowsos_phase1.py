import unittest

from core import home_key, lock_all, protocol


class TripleTapTests(unittest.TestCase):
    def setUp(self):
        self.tap = home_key.TripleTap()
        self.home = []

    def press(self, now, is_esc=True, away=True):
        down = self.tap.handle(is_esc, True, now, away, lambda: self.home.append(now))
        up = self.tap.handle(is_esc, False, now + 0.05, away, lambda: self.home.append(now))
        return down, up

    def test_three_quick_taps_go_home_and_swallow_last_press(self):
        self.assertEqual(self.press(0.0), (False, False))
        self.assertEqual(self.press(0.3), (False, False))
        self.assertEqual(self.press(0.6), (True, True))
        self.assertEqual(self.home, [0.6])

    def test_slow_taps_do_not(self):
        for now in (0.0, 0.7, 1.4, 2.1):
            self.press(now)
        self.assertEqual(self.home, [])

    def test_held_esc_repeat_does_not(self):
        for now in (0.0, 0.03, 0.06, 0.09):
            self.tap.handle(True, True, now, True, lambda: self.home.append(now))
        self.assertEqual(self.home, [])

    def test_other_key_between_resets(self):
        self.press(0.0)
        self.press(0.2)
        self.press(0.3, is_esc=False)
        self.press(0.4)
        self.assertEqual(self.home, [])

    def test_not_away_passes_everything(self):
        results = [self.press(now, away=False) for now in (0.0, 0.2, 0.4)]
        self.assertEqual(results, [(False, False)] * 3)
        self.assertEqual(self.home, [])


class LockAllTests(unittest.TestCase):
    def setUp(self):
        self.state = [False]
        self.now = [0.0]
        self.sent = []
        self.locks = []

        def lock_screen():
            self.locks.append(self.now[0])
            self.state[0] = True

        self.lock = lock_all.LockAll(lambda: self.state[0], lock_screen, lambda: self.sent.append(self.now[0]),
                                     clock=lambda: self.now[0])

    def _gated(self, on):
        flag = [on]
        lock = lock_all.LockAll(lambda: self.state[0], lambda: self.locks.append(1),
                                lambda: self.sent.append(1), clock=lambda: self.now[0], enabled=lambda: flag[0])
        return lock, flag

    def test_lock_all_off_does_not_broadcast(self):
        lock, _flag = self._gated(False)
        lock.poll_once()
        self.state[0] = True
        lock.poll_once()
        self.assertEqual(self.sent, [])

    def test_lock_all_off_ignores_a_received_lock(self):
        lock, flag = self._gated(False)
        lock.poll_once()
        lock.lock_requested("peer")
        self.assertEqual(self.locks, [])
        flag[0] = True
        lock.lock_requested("peer")
        self.assertEqual(self.locks, [1])

    def test_own_lock_broadcasts_once(self):
        self.lock.poll_once()
        self.state[0] = True
        self.lock.poll_once()
        self.lock.poll_once()
        self.assertEqual(self.sent, [0.0])

    def test_locked_at_start_does_not_broadcast(self):
        self.state[0] = True
        self.lock.poll_once()
        self.assertEqual(self.sent, [])

    def test_requested_lock_does_not_echo(self):
        self.lock.poll_once()
        self.lock.lock_requested()
        self.now[0] = 1.0
        self.lock.poll_once()
        self.assertEqual(self.locks, [0.0])
        self.assertEqual(self.sent, [])

    def test_request_while_locked_is_ignored(self):
        self.state[0] = True
        self.lock.poll_once()
        self.lock.lock_requested()
        self.assertEqual(self.locks, [])

    def test_unknown_state_changes_nothing(self):
        self.lock.poll_once()
        self.state[0] = None
        self.lock.poll_once()
        self.state[0] = True
        self.lock.poll_once()
        self.assertEqual(self.sent, [0.0])


class LockMessageTests(unittest.TestCase):
    def test_round_trip(self):
        message = protocol.parse_message(protocol.dumps_message(protocol.lock_msg()))
        self.assertTrue(protocol.read_lock(message))

    def test_other_message_is_not_lock(self):
        self.assertFalse(protocol.read_lock(protocol.gesture_msg("x")))

    def test_capability_gated(self):
        from core import link
        self.assertEqual(link._CAP_FOR[protocol.MSG_LOCK], lock_all.CAPABILITY)


if __name__ == "__main__":
    unittest.main()
