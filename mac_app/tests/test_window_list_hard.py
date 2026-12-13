"""Fase 2, peca 7: minimized windows, other Spaces and full screen in window_list_mac (fakes only)."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import window_list_mac as wl
from core.window_switcher import Window
from test_window_list_mac import FakeAX, FakeApp, appkit, info, OWN

SCREEN = (0.0, 0.0, 1440.0, 900.0)


def offscreen(wid, pid, app, title="", **kw):
    d = info(wid, pid, app, title, **kw)
    d["kCGWindowIsOnscreen"] = False
    return d


def onscreen(wid, pid, app, title="", **kw):
    d = info(wid, pid, app, title, **kw)
    d["kCGWindowIsOnscreen"] = True
    return d


def quartz_with(copy):
    return SimpleNamespace(kCGWindowListOptionAll=0, kCGWindowListExcludeDesktopElements=16,
                           kCGWindowListOptionOnScreenOnly=1, kCGNullWindowID=0, CGWindowListCopyWindowInfo=copy)


class HardCaseTests(unittest.TestCase):
    def test_offscreen_kept_only_in_wide_mode_and_once(self):
        infos = [onscreen(1, 10, "Safari", "Docs"), offscreen(2, 11, "Mail", "Inbox"),
                 offscreen(2, 11, "Mail", "Inbox")]
        wide = wl.windows_from_info(infos, OWN, include_offscreen=True)
        self.assertEqual([(w.wid, w.other_space) for w in wide], [(1, False), (2, True)])
        narrow = wl.windows_from_info(infos, OWN)
        self.assertEqual([(w.wid, w.other_space) for w in narrow], [(1, False), (2, False)])

    def test_mark_minimized_needs_a_matching_minimized_ax_window(self):
        win = Window(2, 11, "Mail", "Inbox", other_space=True, bounds=(10.0, 20.0, 800.0, 600.0))
        mins = {"a": True, "b": False}
        got = wl.mark_minimized(win, [("a", "Inbox", (10, 20, 800, 600))], mins.get)
        self.assertTrue(got.minimized)
        self.assertFalse(got.other_space)
        self.assertFalse(wl.mark_minimized(win, [("b", "Inbox", (10, 20, 800, 600))], mins.get).minimized)
        # an unrelated lone AX window (other title, other frame) is not this window
        self.assertFalse(wl.mark_minimized(win, [("a", "Other", (0, 0, 5, 5))], mins.get).minimized)
        self.assertFalse(wl.mark_minimized(win, [], mins.get).minimized)

    def test_drop_unusable_offscreen(self):
        keep = [Window(1, 1, "A"), Window(2, 1, "B", "t", other_space=True), Window(3, 1, "C", minimized=True)]
        drop = [Window(4, 1, "D", "", other_space=True), Window(5, 1, "E", "  ", other_space=True)]
        self.assertEqual(wl.drop_unusable_offscreen(keep + drop), keep)

    def test_fullscreen_by_display_frame(self):
        self.assertTrue(wl.is_fullscreen((0, 0, 1440, 900), [SCREEN]))
        self.assertTrue(wl.is_fullscreen((1, 0, 1439, 901), [SCREEN]))
        self.assertFalse(wl.is_fullscreen((0, 25, 1440, 875), [SCREEN]))
        self.assertFalse(wl.is_fullscreen((), [SCREEN]))
        got = wl.mark_fullscreen([Window(1, 1, "A", bounds=SCREEN), Window(2, 1, "B")], [SCREEN])
        self.assertEqual([w.fullscreen for w in got], [True, False])

    def test_list_end_to_end_with_fakes(self):
        infos = [onscreen(1, 10, "Safari", "Docs"),
                 offscreen(2, 11, "Mail", "Inbox"),             # other Space
                 offscreen(3, 12, "Notes", ""),                 # minimized, untitled in CG
                 offscreen(4, 13, "Helper"),                    # hidden helper: dropped
                 onscreen(5, 14, "Keynote", "Show", x=0, y=0, w=1440, h=900)]  # full screen

        class AX(FakeAX):
            def AXUIElementCopyAttributeValue(self, element, attribute, _):
                if element[0] == "app" and attribute == "AXWindows":
                    return 0, [("w", 12)] if element[1] == 12 else []
                return super().AXUIElementCopyAttributeValue(element, attribute, _)

        ax = AX({("w", 12): {"AXTitle": "Draft", "AXPosition": (10, 20), "AXSize": (800, 600),
                             "AXMinimized": True}})
        got = wl.MacWindows(quartz=quartz_with(lambda *a: infos), ax=ax, own_pid=OWN,
                            screen_frames=lambda: [SCREEN]).list()
        self.assertEqual([(w.wid, w.other_space, w.minimized, w.fullscreen) for w in got],
                         [(1, False, False, False), (2, True, False, False), (3, False, True, False),
                          (5, False, False, True)])

    def test_wide_listing_failure_falls_back_to_this_space(self):
        calls = []

        def copy(opts, wid):
            calls.append(opts)
            if len(calls) == 1:
                raise RuntimeError("refused")
            return [info(1, 10, "Safari")]
        got = wl.MacWindows(quartz=quartz_with(copy), own_pid=OWN, screen_frames=lambda: []).list()
        self.assertEqual(([w.wid for w in got], calls), ([1], [16, 17]))

    def test_focus_unminimizes_before_raise_and_activate(self):
        order = []

        class AX(FakeAX):
            def AXUIElementSetAttributeValue(self, element, attribute, value):
                order.append(("set", attribute, value))

            def AXUIElementPerformAction(self, element, action):
                order.append(("act", action))

        class App(FakeApp):
            def activateWithOptions_(self, options):
                order.append(("activate",))
        ax = AX({("w", 1): {"AXTitle": "Inbox", "AXPosition": (10, 20), "AXSize": (800, 600),
                            "AXMinimized": True}})
        win = Window(2, 11, "Mail", "Inbox", minimized=True, bounds=(10.0, 20.0, 800.0, 600.0))
        self.assertTrue(wl.MacWindows(appkit=appkit(App()), ax=ax, own_pid=OWN).focus(win))
        self.assertEqual(order, [("set", "AXMinimized", False), ("set", "AXMain", True), ("act", "AXRaise"),
                                 ("activate",)])


if __name__ == "__main__":
    unittest.main()
