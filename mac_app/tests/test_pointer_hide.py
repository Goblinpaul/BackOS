"""Hiding the Mac's pointer while it drives the other machine. The invariant is one line: the
pointer is visible whenever input is local, by whichever path it came home, so a hide is never
left behind. A fake Quartz counts the hide and show calls, which must balance."""

import dataclasses
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pointer_hide
from bridge import KVMController
from pointer_hide import PointerHider
from bridge_fakes import PAIRED_TOKEN, FakeClipboard, FakeClock, FakeQuartz, make_config, quiet_logger
from fake_link import FakeLink, bring_up


class CountingQuartz(FakeQuartz):
    hide_calls = []
    show_calls = []
    hide_status = 0

    @classmethod
    def reset_cursor_spies(cls):
        super().reset_cursor_spies()
        cls.hide_calls = []
        cls.show_calls = []
        cls.hide_status = 0

    @staticmethod
    def CGMainDisplayID():
        return 7

    @classmethod
    def CGDisplayHideCursor(cls, display):
        cls.hide_calls.append(display)
        return cls.hide_status

    @classmethod
    def CGDisplayShowCursor(cls, display):
        cls.show_calls.append(display)
        return 0


class PointerHiderTests(unittest.TestCase):
    def setUp(self):
        CountingQuartz.reset_cursor_spies()
        self.background = []
        self.hider = PointerHider(CountingQuartz, background=lambda: self.background.append(True), logger=quiet_logger())

    def test_hiding_twice_hides_once_so_one_show_undoes_it(self):
        self.hider.hide()
        self.hider.hide()
        self.hider.show()
        self.assertEqual((len(CountingQuartz.hide_calls), len(CountingQuartz.show_calls)), (1, 1))

    def test_show_without_a_hide_does_nothing(self):
        self.hider.show()
        self.assertEqual(CountingQuartz.show_calls, [])

    def test_the_background_permission_is_asked_for_before_every_hide_and_show(self):
        # From the background a show only takes while the connection has the property, and the
        # window server does not promise to keep it: asked again each time (as Deskflow does).
        self.hider.hide()
        self.hider.show()
        self.hider.hide()
        self.assertEqual(self.background, [True, True, True])

    def test_a_show_with_nothing_hidden_asks_for_nothing(self):
        self.hider.show()
        self.assertEqual(self.background, [])

    def test_a_hide_the_system_refused_is_not_counted_as_hidden(self):
        CountingQuartz.hide_status = 1001
        self.hider.hide()
        self.hider.show()
        self.assertEqual(CountingQuartz.show_calls, [])

    def test_a_failing_background_call_still_tries_to_hide_and_never_raises(self):
        def broken():
            raise OSError("no such symbol")

        hider = PointerHider(CountingQuartz, background=broken, logger=quiet_logger())
        hider.hide()
        hider.show()
        self.assertEqual((len(CountingQuartz.hide_calls), len(CountingQuartz.show_calls)), (1, 1))

    def test_many_hides_and_shows_from_several_threads_stay_balanced(self):
        def churn():
            for _ in range(200):
                self.hider.hide()
                self.hider.show()

        threads = [threading.Thread(target=churn) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.hider.show()
        self.assertFalse(self.hider.hidden)
        self.assertEqual(len(CountingQuartz.hide_calls), len(CountingQuartz.show_calls))


class RevealQuartz(CountingQuartz):
    """CountingQuartz that also answers CGCursorIsVisible, as the real window server does."""
    visible = True

    @classmethod
    def CGCursorIsVisible(cls):
        return cls.visible


class RevealTests(unittest.TestCase):
    """A peer moves this Mac's pointer while the front app has it obscured (typing does that).
    The obscure is cleared by this connection's own obscure-then-reveal, after the background
    property; the hide counts are never touched (measured on the Mac, see pointer_hide)."""

    def setUp(self):
        RevealQuartz.reset_cursor_spies()
        RevealQuartz.visible = True
        pointer_hide._reveal_state.update(checked=-1e9, logged=-1e9, count=0)
        self.addCleanup(pointer_hide._reveal_state.update, checked=0.0, logged=0.0, count=0)
        self.events = []
        self.clock = [100.0]

    def calls(self):
        return (lambda: self.events.append("connection") or 77,
                lambda cid: self.events.append(("obscure", cid)) or 0,
                lambda cid: self.events.append(("reveal", cid)) or 0)

    def reveal(self, background=None):
        pointer_hide.reveal_if_hidden(
            RevealQuartz, quiet_logger(), now=lambda: self.clock[0], calls=self.calls,
            background=background or (lambda: self.events.append("background")))

    def test_an_obscured_pointer_is_obscured_and_revealed_by_this_connection_after_the_property(self):
        RevealQuartz.visible = False
        self.reveal()
        self.assertEqual(self.events, ["background", "connection", ("obscure", 77), ("reveal", 77)])

    def test_it_never_touches_the_hide_count(self):
        # A show here would undo a hide made on purpose (or go below none): never.
        RevealQuartz.visible = False
        self.reveal()
        self.assertEqual((RevealQuartz.hide_calls, RevealQuartz.show_calls), ([], []))

    def test_a_visible_pointer_is_left_alone(self):
        self.reveal()
        self.assertEqual(self.events, [])

    def test_a_fake_quartz_that_cannot_say_is_left_alone(self):
        pointer_hide.reveal_if_hidden(CountingQuartz, quiet_logger(), now=lambda: 100.0, calls=self.calls,
                                      background=lambda: self.events.append("background"))
        self.assertEqual(self.events, [])

    def test_checked_a_few_times_a_second_not_on_every_move(self):
        RevealQuartz.visible = False
        self.reveal()
        self.clock[0] += pointer_hide.REVEAL_CHECK_SECONDS / 2
        self.reveal()
        self.assertEqual(self.events.count(("reveal", 77)), 1)
        self.clock[0] += pointer_hide.REVEAL_CHECK_SECONDS
        self.reveal()
        self.assertEqual(self.events.count(("reveal", 77)), 2)

    def test_a_failing_property_still_tries_and_never_raises(self):
        def broken():
            raise OSError("no such symbol")

        RevealQuartz.visible = False
        self.reveal(background=broken)
        self.assertEqual(self.events[-2:], [("obscure", 77), ("reveal", 77)])

    def test_missing_private_calls_never_raise(self):
        def missing():
            raise OSError("no CoreGraphics")

        RevealQuartz.visible = False
        pointer_hide.reveal_if_hidden(RevealQuartz, quiet_logger(), now=lambda: 100.0, calls=missing,
                                      background=lambda: None)

    def test_an_idle_hide_with_a_reveal_in_between_still_balances(self):
        hider = PointerHider(RevealQuartz, background=lambda: None, logger=quiet_logger(), name="idle")
        hider.hide()
        RevealQuartz.visible = False
        self.reveal()
        hider.show()
        self.assertEqual((len(RevealQuartz.hide_calls), len(RevealQuartz.show_calls)), (1, 1))

    def test_the_unobscure_order_matters_reveal_alone_is_not_enough(self):
        # The model behind it: an obscure made by another connection only goes with obscure+reveal here.
        class Server:
            obscured_by = "front-app"

            def obscure(self, cid):
                self.obscured_by = cid
                return 0

            def reveal(self, cid):
                if self.obscured_by == cid:
                    self.obscured_by = None
                return 0

        alone = Server()
        alone.reveal(77)
        self.assertEqual(alone.obscured_by, "front-app")
        server = Server()
        done = pointer_hide.unobscure(lambda: (lambda: 77, server.obscure, server.reveal), lambda: None)
        self.assertIsNone(server.obscured_by)
        self.assertIn("obscure 0 reveal 0", done)


class ControllerPointerTests(unittest.TestCase):
    def setUp(self):
        CountingQuartz.reset_cursor_spies()
        self.controller = KVMController(make_config(PAIRED_TOKEN), logger=quiet_logger(), quartz=CountingQuartz, clock=FakeClock(),
                                        clipboard=FakeClipboard(""), link_factory=FakeLink, desktop_bounds=lambda: (0, 0, 1920, 1080))
        self.controller.pointer = PointerHider(CountingQuartz, background=lambda: None, logger=quiet_logger())
        self.link = bring_up(self.controller)

    def hidden(self):
        return len(CountingQuartz.hide_calls) - len(CountingQuartz.show_calls)

    def test_redirecting_hides_the_pointer(self):
        self.assertTrue(self.controller.set_redirecting(True))
        self.assertEqual(self.hidden(), 1)

    def test_switching_home_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller.set_redirecting(False)
        self.assertEqual(self.hidden(), 0)

    def test_a_dropped_link_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller._connection_failed("the link dropped")
        self.assertEqual(self.hidden(), 0)

    def test_the_peer_going_silent_shows_it(self):
        self.controller.set_redirecting(True)
        self.link.down(self.controller)
        self.assertEqual(self.hidden(), 0)

    def test_a_forced_local_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller._force_local("the tap died")
        self.assertEqual(self.hidden(), 0)

    def test_a_settings_change_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller.update_config(self.controller.cfg)
        self.assertEqual(self.hidden(), 0)

    def test_the_pc_taking_this_mac_over_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller.set_receiving(True)
        self.assertEqual(self.hidden(), 0)

    def test_stopping_shows_it(self):
        self.controller.set_redirecting(True)
        self.controller.stop()
        self.assertEqual(self.hidden(), 0)

    def test_going_local_by_any_assignment_shows_it(self):
        # The handshake-failure branches clear the flag directly; the flag itself is the gate.
        self.controller.set_redirecting(True)
        self.controller.redirecting = False
        self.assertEqual(self.hidden(), 0)

    def test_a_link_failing_as_the_hide_runs_leaves_it_shown(self):
        # The owner's effects run under one lock in the order they were decided, so a link going
        # down on its own thread waits for the hide and its show comes after it.
        real_hide = self.controller.pointer.hide
        failing = threading.Thread(target=lambda: self.link.down(self.controller))

        def hide_as_the_link_drops():
            failing.start()
            failing.join(0.05)
            real_hide()

        self.controller.pointer.hide = hide_as_the_link_drops
        self.controller.set_redirecting(True)
        failing.join(5)
        self.assertFalse(failing.is_alive())
        self.assertFalse(self.controller.redirecting)
        self.assertEqual(self.hidden(), 0)

    def test_a_refused_redirect_hides_nothing(self):
        self.controller.cfg = self.controller.cfg.__class__(**{**self.controller.cfg.__dict__, "send_to_windows": False})
        self.assertFalse(self.controller.set_redirecting(True))
        self.assertEqual(CountingQuartz.hide_calls, [])

    def test_redirect_and_return_many_times_keeps_the_counts_equal(self):
        for _ in range(5):
            self.controller.set_redirecting(True)
            self.controller.set_redirecting(False)
        self.assertEqual((len(CountingQuartz.hide_calls), len(CountingQuartz.show_calls)), (5, 5))


class DrivenPointerTests(unittest.TestCase):
    """Once a driver lets go of this Mac its pointer is hidden, until it moves or a driver returns."""

    def setUp(self):
        CountingQuartz.reset_cursor_spies()
        CountingQuartz.cursor_pin_location = (300.0, 400.0)
        self.controller = KVMController(make_config(PAIRED_TOKEN), logger=quiet_logger(), quartz=CountingQuartz, clock=FakeClock(),
                                        clipboard=FakeClipboard(""), link_factory=FakeLink, desktop_bounds=lambda: (0, 0, 1920, 1080))
        self.idle = self.controller.idle_pointer
        self.idle._poll, self.idle._settle = 0.01, 0.02

    def tearDown(self):
        self.idle.cancel()
        CountingQuartz.cursor_pin_location = FakeQuartz.cursor_pin_location

    def hidden(self):
        return len(CountingQuartz.hide_calls) - len(CountingQuartz.show_calls)

    def wait_shown(self):
        for _ in range(200):
            if self.hidden() == 0 and not self.idle.hidden:
                return True
            threading.Event().wait(0.005)
        return False

    def test_the_driver_letting_go_hides_it(self):
        self.controller.set_receiving(True)
        self.assertEqual(self.hidden(), 0)
        self.controller.set_receiving(False)
        self.assertEqual(self.hidden(), 1)

    def test_a_driver_arriving_shows_it(self):
        self.controller.set_receiving(True)
        self.controller.set_receiving(False)
        self.controller.set_receiving(True)
        self.assertEqual(self.hidden(), 0)

    def test_moving_the_pointer_shows_it(self):
        self.controller.set_receiving(True)
        self.controller.set_receiving(False)
        threading.Event().wait(0.06)
        self.assertEqual(self.hidden(), 1)
        CountingQuartz.cursor_pin_location = (301.0, 400.0)
        self.assertTrue(self.wait_shown())

    def test_switched_off_the_driver_letting_go_leaves_it(self):
        self.controller.cfg = dataclasses.replace(self.controller.cfg, hide_idle_pointer=False)
        self.controller.set_receiving(True)
        self.controller.set_receiving(False)
        self.assertEqual(self.hidden(), 0)

    def test_stopping_shows_it(self):
        self.controller.set_receiving(True)
        self.controller.set_receiving(False)
        self.controller.stop()
        self.assertEqual(self.hidden(), 0)


if __name__ == "__main__":
    unittest.main()
