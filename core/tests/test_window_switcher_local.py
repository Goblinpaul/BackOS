"""Fase 2, peca 7: the Mac's own Option+Tab (LocalSwitchKey) and the proxy's local_* entry points."""

import unittest

from core import window_switcher as ws
from core.tests.test_window_switcher import proxy


class LocalSwitchKeyTests(unittest.TestCase):
    ALT, SHIFT, CMD = ws.FLAG_ALT, ws.FLAG_SHIFT, ws.FLAG_CMD

    def make(self, enabled=True):
        self.log, self.on = [], [enabled]
        self.key = ws.LocalSwitchKey(lambda: self.on[0], lambda a, g=None: self.log.append((a, g)))
        return self.key

    def test_open_step_commit(self):
        k = self.make()
        self.assertFalse(k.handle("flags", 58, self.ALT))                 # Option down: never eaten
        self.assertTrue(k.handle("down", 48, self.ALT))                   # Tab: open
        self.assertTrue(k.handle("down", 48, self.ALT, autorepeat=True))  # repeat moves on
        self.assertTrue(k.handle("down", 48, self.ALT | self.SHIFT))      # Shift+Tab: back
        self.assertTrue(k.handle("up", 48, self.ALT))
        self.assertFalse(k.handle("flags", 58, 0))                        # Option up: commit, passes
        self.assertEqual(self.log, [("open", False), ("step", 1), ("step", -1), ("commit", None)])
        self.assertFalse(k.active)
        self.assertFalse(k.handle("up", 48, 0))                           # the release was paid once

    def test_shift_opens_from_the_last(self):
        k = self.make()
        self.assertTrue(k.handle("down", 48, self.ALT | self.SHIFT))
        self.assertEqual(self.log, [("open", True)])

    def test_escape_cancels_and_nothing_commits_after(self):
        k = self.make()
        k.handle("down", 48, self.ALT)
        self.assertTrue(k.handle("down", 53, self.ALT))
        self.assertTrue(k.handle("down", 53, self.ALT, autorepeat=True))  # a held Escape stays eaten
        self.assertTrue(k.handle("up", 53, self.ALT))
        self.assertFalse(k.handle("flags", 58, 0))
        self.assertEqual(self.log, [("open", False), ("cancel", None)])

    def test_arrows_and_other_keys_while_open(self):
        k = self.make()
        k.handle("down", 48, self.ALT)
        for code in (124, 125, 123, 126, 0):
            self.assertTrue(k.handle("down", code, self.ALT))
        self.assertEqual(self.log[1:], [("step", 1), ("step", 1), ("step", -1), ("step", -1)])

    def test_off_and_wrong_chords_pass(self):
        k = self.make(enabled=False)
        self.assertFalse(k.handle("down", 48, self.ALT))
        self.on[0] = True
        for flags in (0, self.CMD, self.ALT | self.CMD, ws.FLAG_CTRL | self.ALT):
            self.assertFalse(k.handle("down", 48, flags))
        self.assertFalse(k.handle("down", 48, self.ALT, autorepeat=True))  # a Tab already down: not a press
        self.assertFalse(k.handle("down", 48, self.ALT, injected=True))    # the PC's keys are not ours
        self.assertFalse(k.handle("down", 48, self.ALT, redirecting=True))
        self.assertFalse(k.handle("down", 48, self.ALT, receiving=True))
        self.assertEqual(self.log, [])

    def test_setting_off_or_peer_takes_the_mac_cancels(self):
        k = self.make()
        k.handle("down", 48, self.ALT)
        self.on[0] = False
        self.assertFalse(k.handle("flags", 58, self.ALT))
        self.assertEqual(self.log[-1], ("cancel", None))
        self.assertFalse(k.active)
        self.on[0] = True
        k.handle("down", 48, self.ALT)
        self.assertFalse(k.handle("flags", 58, self.ALT, receiving=True))
        self.assertEqual(self.log[-1], ("cancel", None))

    def test_reset_and_a_missed_option_release(self):
        k = self.make()
        k.handle("down", 48, self.ALT)
        k.reset()                                                          # tap disabled
        self.assertEqual(self.log[-1], ("cancel", None))
        self.assertFalse(k.active)
        k.handle("down", 48, self.ALT)
        k.handle("down", 0, 0)                                             # Option gone, seen on a key
        self.assertEqual(self.log[-1], ("commit", None))

    def test_hook_failure_never_raises(self):
        k = ws.LocalSwitchKey(lambda: True, lambda a, g=None: 1 / 0)
        self.assertTrue(k.handle("down", 48, self.ALT))


class LocalProxyTests(unittest.TestCase):
    def test_open_step_commit_focuses_and_hides(self):
        p, m, ui, focused = proxy()
        self.assertTrue(p.local_open())
        p.local_action("step", 1)
        p.local_action("commit")
        self.assertEqual([w.wid for w in focused], [2])
        self.assertEqual(ui.calls, [("show", 3, 1), ("select", 2), ("hide",)])
        self.assertEqual(m.keys, [])  # never injects anything
        p.local_action("commit")      # not open: nothing
        self.assertEqual(len(focused), 1)

    def test_cancel_focuses_nothing_and_no_windows_stays_closed(self):
        p, m, ui, focused = proxy()
        p.local_open(reverse=True)
        p.local_action("cancel")
        self.assertEqual((focused, ui.calls[-1]), ([], ("hide",)))
        q, _, qui, _ = proxy(windows=[])
        self.assertFalse(q.local_open())
        self.assertEqual(qui.calls, [])
        r, _, _, _ = proxy(list_fails=True)
        self.assertFalse(r.local_open())

    def test_minimized_come_last_and_focus_gets_them(self):
        w = [ws.Window(1, 1, "A"), ws.Window(2, 1, "B", minimized=True), ws.Window(3, 1, "C"),
             ws.Window(4, 1, "D", other_space=True, fullscreen=True)]
        p, m, ui, focused = proxy(windows=w)
        p.local_open()
        self.assertEqual([x.wid for x in p.switcher.windows], [1, 3, 4, 2])
        p.local_step(2)
        p.local_commit()
        self.assertTrue(focused[0].minimized)


if __name__ == "__main__":
    unittest.main()
