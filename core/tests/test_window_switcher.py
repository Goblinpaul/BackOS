import unittest

from core import window_switcher as ws


def wins(n, **flags):
    return [ws.Window(wid=i, pid=100 + i, app="App%d" % i, title="T%d" % i, **flags) for i in range(n)]


class WindowTests(unittest.TestCase):
    def test_label(self):
        self.assertEqual(ws.Window(1, 1, "Safari", "Docs").label(), "Safari — Docs")
        self.assertEqual(ws.Window(1, 1, "Safari", "  ").label(), "Safari")
        self.assertEqual(ws.Window(1, 1, "Notes", "Notes").label(), "Notes")

    def test_switchable_puts_minimized_and_other_spaces_last(self):
        a, b, c, d = ws.Window(1, 1, "A"), ws.Window(2, 1, "B", minimized=True), ws.Window(3, 1, "C"), \
            ws.Window(4, 1, "D", other_space=True)
        self.assertEqual(ws.switchable([a, b, c, d]), [a, c, d, b])  # other Spaces, then minimized last
        self.assertEqual(ws.switchable([a, b, c, d], minimized=False), [a, c, d])
        self.assertEqual(ws.switchable([a, a, c]), [a, c])  # a window id is listed once
        self.assertEqual(ws.switchable([a, b, c, d], minimized=False, other_spaces=False), [a, c])


class SwitcherTests(unittest.TestCase):
    def test_opens_on_second_and_wraps(self):
        s = ws.Switcher()
        self.assertTrue(s.open(wins(3)))
        self.assertEqual(s.index, 1)
        s.next(); s.next()
        self.assertEqual(s.index, 0)
        s.prev()
        self.assertEqual(s.index, 2)
        self.assertEqual(s.commit().wid, 2)
        self.assertFalse(s.is_open)
        self.assertIsNone(s.selected)

    def test_reverse_opens_on_last(self):
        s = ws.Switcher()
        s.open(wins(4), reverse=True)
        self.assertEqual(s.index, 3)

    def test_single_and_empty(self):
        s = ws.Switcher()
        self.assertTrue(s.open(wins(1)))
        self.assertEqual(s.index, 0)
        self.assertFalse(ws.Switcher().open([]))
        self.assertIsNone(ws.Switcher().commit())

    def test_pick_range(self):
        s = ws.Switcher()
        s.open(wins(3))
        self.assertTrue(s.pick(2))
        self.assertFalse(s.pick(3))
        self.assertFalse(s.pick(-1))
        self.assertEqual(s.index, 2)


def tracker(enabled=True):
    return ws.ChordTracker(("cmd", "cmd_r"), "tab", shift=("shift",), escape="esc",
                           back=("left",), forward=("right",), enabled=lambda: enabled)


class ChordTests(unittest.TestCase):
    def run_keys(self, t, keys):
        return [t.feed(k, d) for k, d in keys]

    def test_plain_tab_and_typing_pass(self):
        t = tracker()
        self.assertEqual(self.run_keys(t, [("tab", True), ("tab", False), ("a", True), ("a", False)]),
                         [ws.PASS] * 4)

    def test_chord_open_next_commit(self):
        t = tracker()
        got = self.run_keys(t, [("cmd", True), ("tab", True), ("tab", False), ("tab", True), ("tab", False),
                                ("cmd", False)])
        self.assertEqual(got, [ws.PASS, ws.OPEN, ws.SWALLOW, ws.NEXT, ws.SWALLOW, ws.COMMIT])
        self.assertFalse(t.active)

    def test_autorepeat_moves_on(self):
        t = tracker()
        self.assertEqual(self.run_keys(t, [("cmd", True), ("tab", True), ("tab", True), ("tab", True)]),
                         [ws.PASS, ws.OPEN, ws.NEXT, ws.NEXT])

    def test_shift_goes_back_and_always_passes(self):
        t = tracker()
        got = self.run_keys(t, [("cmd", True), ("shift", True), ("tab", True), ("tab", False), ("tab", True),
                                ("shift", False)])
        self.assertEqual(got, [ws.PASS, ws.PASS, ws.OPEN, ws.SWALLOW, ws.PREV, ws.PASS])
        self.assertTrue(t.shift_held is False)

    def test_escape_cancels_and_its_release_is_eaten(self):
        t = tracker()
        got = self.run_keys(t, [("cmd", True), ("tab", True), ("esc", True), ("esc", False), ("tab", False),
                                ("cmd", False)])
        self.assertEqual(got, [ws.PASS, ws.OPEN, ws.CANCEL, ws.SWALLOW, ws.SWALLOW, ws.PASS])

    def test_arrows_and_other_keys_while_open(self):
        t = tracker()
        got = self.run_keys(t, [("cmd", True), ("tab", True), ("right", True), ("right", False), ("left", True),
                                ("q", True), ("q", False), ("cmd", False)])
        self.assertEqual(got, [ws.PASS, ws.OPEN, ws.NEXT, ws.SWALLOW, ws.PREV, ws.SWALLOW, ws.SWALLOW, ws.COMMIT])

    def test_two_modifiers_commit_on_last_release(self):
        t = tracker()
        got = self.run_keys(t, [("cmd", True), ("cmd_r", True), ("tab", True), ("cmd", False), ("cmd_r", False)])
        self.assertEqual(got, [ws.PASS, ws.PASS, ws.OPEN, ws.PASS, ws.COMMIT])

    def test_disabled_passes_everything(self):
        t = tracker(enabled=False)
        got = self.run_keys(t, [("cmd", True), ("tab", True), ("tab", False), ("cmd", False)])
        self.assertEqual(got, [ws.PASS] * 4)

    def test_reset_forgets(self):
        t = tracker()
        self.run_keys(t, [("cmd", True), ("tab", True)])
        t.reset()
        self.assertFalse(t.active)
        self.assertEqual(self.run_keys(t, [("tab", False), ("tab", True)]), [ws.PASS, ws.PASS])


class FakeModule:
    def __init__(self):
        self.keys = []
        self.released = 0
        self.other = "kept"

    def inject_key(self, name, down=True, us=None):
        self.keys.append((name, down))

    def release_all(self):
        self.released += 1


class FakeUI:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def show(self, windows, index):
        if self.fail:
            raise RuntimeError("no panel")
        self.calls.append(("show", len(windows), index))

    def select(self, index):
        self.calls.append(("select", index))

    def hide(self):
        self.calls.append(("hide",))


def proxy(windows=None, enabled=True, ui=None, list_fails=False):
    module, ui = FakeModule(), ui or FakeUI()
    focused = []

    def listing():
        if list_fails:
            raise OSError("window server")
        return wins(3) if windows is None else windows

    p = ws.SwitcherInjector(module, listing, focused.append, ui, enabled=lambda: enabled)
    return p, module, ui, focused


class ProxyTests(unittest.TestCase):
    def press(self, p, keys):
        for name, down in keys:
            p.inject_key(name, down=down, us=None)

    def test_off_is_transparent(self):
        p, m, ui, focused = proxy(enabled=False)
        keys = [("cmd", True), ("tab", True), ("tab", False), ("cmd", False)]
        self.press(p, keys)
        self.assertEqual(m.keys, keys)
        self.assertEqual(ui.calls, [])
        self.assertEqual(p.other, "kept")  # other attributes reach the module

    def test_chord_shows_moves_and_focuses(self):
        p, m, ui, focused = proxy()
        self.press(p, [("cmd", True), ("tab", True), ("tab", False), ("tab", True), ("tab", False), ("cmd", False)])
        self.assertEqual(m.keys, [("cmd", True), ("cmd", False)])  # the Tabs never reach the Mac
        self.assertEqual(ui.calls, [("show", 3, 1), ("select", 2), ("hide",)])
        self.assertEqual([w.wid for w in focused], [2])

    def test_escape_focuses_nothing(self):
        p, m, ui, focused = proxy()
        self.press(p, [("cmd", True), ("tab", True), ("esc", True), ("esc", False), ("cmd", False)])
        self.assertEqual(focused, [])
        self.assertEqual(m.keys, [("cmd", True), ("cmd", False)])

    def test_no_windows_lets_the_native_switcher_have_it(self):
        for kwargs in ({"windows": []}, {"list_fails": True}):
            p, m, ui, focused = proxy(**kwargs)
            keys = [("cmd", True), ("tab", True), ("tab", False), ("cmd", False)]
            self.press(p, keys)
            self.assertEqual(m.keys, keys, kwargs)
            self.assertEqual(ui.calls, [])

    def test_ui_failure_never_eats_keys_or_raises(self):
        p, m, ui, focused = proxy(ui=FakeUI(fail=True))
        self.press(p, [("cmd", True), ("tab", True), ("tab", False), ("cmd", False)])
        self.assertEqual(m.keys[0], ("cmd", True))
        self.assertEqual(m.keys[-1], ("cmd", False))

    def test_click_chooses_and_release_is_plain(self):
        p, m, ui, focused = proxy()
        self.press(p, [("cmd", True), ("tab", True)])
        p.choose(0)
        self.assertEqual([w.wid for w in focused], [0])
        self.press(p, [("tab", False), ("cmd", False)])
        self.assertEqual([w.wid for w in focused], [0])  # no second focus on the release
        self.assertEqual(m.keys, [("cmd", True), ("cmd", False)])

    def test_release_all_closes_and_forwards(self):
        p, m, ui, focused = proxy()
        self.press(p, [("cmd", True), ("tab", True)])
        p.release_all()
        self.assertEqual(m.released, 1)
        self.assertIn(("hide",), ui.calls)
        self.assertFalse(p.switcher.is_open)
        self.press(p, [("tab", True)])
        self.assertEqual(m.keys[-1], ("tab", True))  # after the drop, a bare Tab is plain again


if __name__ == "__main__":
    unittest.main()
