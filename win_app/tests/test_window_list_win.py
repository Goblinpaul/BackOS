"""Window mode's filter, hit test and DPI conversion, on described windows (no real window read)."""

import unittest

import window_list_win as wl


def info(**changes):
    base = {"hwnd": 1, "pid": 100, "title": "x", "visible": True, "iconic": False, "cloaked": False,
            "exstyle": 0, "rect": (0, 0, 400, 300)}
    base.update(changes)
    return base


class EligibleTests(unittest.TestCase):
    def test_a_normal_window_counts(self):
        self.assertTrue(wl.eligible(info(), own_pid=1))

    def test_hidden_minimised_cloaked_ours_tiny_do_not(self):
        for changes in ({"visible": False}, {"iconic": True}, {"cloaked": True}, {"pid": 1},
                        {"rect": (0, 0, 4, 300)}):
            with self.subTest(changes):
                self.assertFalse(wl.eligible(info(**changes), own_pid=1))

    def test_tool_window_only_when_it_asks_for_the_taskbar(self):
        self.assertFalse(wl.eligible(info(exstyle=wl.WS_EX_TOOLWINDOW), own_pid=1))
        self.assertTrue(wl.eligible(info(exstyle=wl.WS_EX_TOOLWINDOW | wl.WS_EX_APPWINDOW), own_pid=1))
        self.assertFalse(wl.eligible(info(exstyle=wl.WS_EX_NOACTIVATE), own_pid=1))


class HitTests(unittest.TestCase):
    def test_front_most_wins_and_desktop_is_none(self):
        front = info(hwnd=2, rect=(100, 100, 200, 200))
        back = info(hwnd=3, rect=(0, 0, 400, 300))
        self.assertIs(wl.window_at([front, back], (150, 150)), front)
        self.assertIs(wl.window_at([front, back], (50, 50)), back)
        self.assertIsNone(wl.window_at([front, back], (500, 500)))
        self.assertIsNone(wl.window_at([front, back], (400, 10)))  # right edge is outside


class ViewTests(unittest.TestCase):
    SCREENS = [((0, 0, 1920, 1080), (0, 0), 1.0), ((1920, 0, 2880, 1620), (1920, 0), 1.5)]

    def test_each_screen_uses_its_own_scale(self):
        self.assertEqual(wl.to_view((100, 100, 500, 400), self.SCREENS), (100, 100, 400, 300))
        self.assertEqual(wl.to_view((2070, 150, 2670, 750), self.SCREENS), (2020.0, 100.0, 400.0, 400.0))

    def test_off_every_screen_is_none(self):
        self.assertIsNone(wl.to_view((-900, -900, -800, -800), self.SCREENS))

    def test_enumeration_is_callable(self):
        self.assertIsInstance(wl.windows(), list)  # read-only; titles are not printed


if __name__ == "__main__":
    unittest.main()
