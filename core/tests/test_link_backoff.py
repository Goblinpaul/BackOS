"""Redesign 07 (auto-conexao), item 1: a link that is down dials again after 2 s, doubling to a 30 s
ceiling with up to 20 % jitter, and starts again from 2 s when it comes up or is woken on purpose.
Timed with a recording event and a fixed random source: nothing here waits for real."""

import errno
import threading
import unittest

from core.backoff import CEILING_SECONDS, FIRST_SECONDS, Backoff
from core.tests.responder_harness import wait_for
from core.tests.test_link import Side, machine_with_peer


class Fixed:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


class BackoffTests(unittest.TestCase):
    def test_doubles_from_two_seconds_to_a_thirty_second_ceiling(self):
        backoff = Backoff(rng=Fixed(0.0))
        self.assertEqual([backoff.failed() for _ in range(7)], [2.0, 4.0, 8.0, 16.0, 30.0, 30.0, 30.0])
        self.assertEqual((FIRST_SECONDS, CEILING_SECONDS), (2.0, 30.0))

    def test_jitter_shortens_by_at_most_twenty_percent_and_never_passes_the_ceiling(self):
        longest = Backoff(rng=Fixed(0.0))
        shortest = Backoff(rng=Fixed(0.999999))
        for _ in range(10):
            high, low = longest.failed(), shortest.failed()
            self.assertLessEqual(high, CEILING_SECONDS)
            self.assertGreaterEqual(low, high * 0.8 - 1e-6)
            self.assertLess(low, high)

    def test_reset_starts_again_from_the_first_step(self):
        backoff = Backoff(rng=Fixed(0.0))
        for _ in range(5):
            backoff.failed()
        self.assertEqual(backoff.upcoming, 30.0)
        backoff.reset()
        self.assertEqual(backoff.failed(), 2.0)

    def test_a_short_test_interval_keeps_the_same_shape(self):
        backoff = Backoff(0.05, rng=Fixed(0.0))
        waits = [backoff.failed() for _ in range(6)]
        self.assertAlmostEqual(waits[0], 0.05)
        self.assertAlmostEqual(max(waits), 0.75)

    def test_a_wait_of_zero_is_refused(self):
        with self.assertRaises(ValueError):
            Backoff(0)


class RecordingWake:
    """Stands in for the link's wake event: records each wait and stops the link after `limit`."""

    def __init__(self, link, limit):
        self.link, self.limit, self.waits = link, limit, []
        self.done = threading.Event()

    def wait(self, seconds=None):
        self.waits.append(seconds)
        if len(self.waits) >= self.limit:
            self.link._stop.set()
            self.done.set()
        return False

    def clear(self):
        pass

    def set(self):
        pass


def refused(address, timeout=None):
    raise ConnectionRefusedError(errno.ECONNREFUSED, "refused")


class LinkBackoffTests(unittest.TestCase):
    def test_a_refused_peer_is_dialled_with_a_growing_wait(self):
        side = Side()
        link = side.link(reconnect_seconds=2.0, socket_factory=refused, rng=Fixed(0.0))
        wake = RecordingWake(link, 7)
        link._wake = wake
        self.addCleanup(link.stop)
        link.start()
        self.assertTrue(wake.done.wait(5.0))
        self.assertEqual(wake.waits, [2.0, 4.0, 8.0, 16.0, 30.0, 30.0, 30.0])

    def test_the_jitter_is_applied_to_every_wait(self):
        side = Side()
        link = side.link(reconnect_seconds=2.0, socket_factory=refused, rng=Fixed(0.5))
        wake = RecordingWake(link, 3)
        link._wake = wake
        self.addCleanup(link.stop)
        link.start()
        self.assertTrue(wake.done.wait(5.0))
        self.assertEqual(wake.waits, [1.8, 3.6, 7.2])

    def test_wake_now_starts_the_backoff_again(self):
        side = Side()
        link = side.link(reconnect_seconds=2.0)
        for _ in range(4):
            link._backoff.failed()
        self.assertEqual(link.next_wait, 30.0)
        link.wake_now()
        self.assertEqual(link.next_wait, 2.0)
        self.assertTrue(link._wake.is_set())

    def test_refresh_starts_the_backoff_again(self):
        side = Side()
        link = side.link(reconnect_seconds=2.0)
        for _ in range(3):
            link._backoff.failed()
        link.refresh()
        self.assertEqual(link.next_wait, 2.0)

    def test_a_link_that_comes_up_goes_back_to_the_first_wait(self):
        machine = machine_with_peer()
        self.addCleanup(machine.stop)
        side = Side(machine)
        link = side.link(reconnect_seconds=0.05)
        for _ in range(4):
            link._backoff.failed()
        self.assertAlmostEqual(link.next_wait, 0.75)
        self.addCleanup(link.stop)
        link.start()
        self.assertTrue(wait_for(lambda: side.ups), side.states)
        self.assertTrue(link.live())
        self.assertAlmostEqual(link.next_wait, 0.05)


if __name__ == "__main__":
    unittest.main()
