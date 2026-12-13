import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import window_list_mac as wl
from core.window_switcher import Window

OWN = 999


def info(wid, pid, app, title="", layer=0, alpha=1.0, w=800, h=600, x=10, y=20):
    return {"kCGWindowNumber": wid, "kCGWindowOwnerPID": pid, "kCGWindowOwnerName": app, "kCGWindowName": title,
            "kCGWindowLayer": layer, "kCGWindowAlpha": alpha,
            "kCGWindowBounds": {"X": x, "Y": y, "Width": w, "Height": h}}


class ListTests(unittest.TestCase):
    def test_filters_and_keeps_order(self):
        infos = [info(1, 10, "Safari", "Docs"), info(2, 11, "Dock", layer=20), info(3, OWN, "Beamer"),
                 info(4, 12, "Mail", alpha=0), info(5, 13, "Badge", w=20, h=20), info(6, 14, ""),
                 {"kCGWindowLayer": "junk"}, info(7, 15, "Notes", "List")]
        got = wl.windows_from_info(infos, OWN)
        self.assertEqual([w.wid for w in got], [1, 7])
        self.assertEqual(got[0], Window(1, 10, "Safari", "Docs", bounds=(10.0, 20.0, 800.0, 600.0)))

    def test_list_calls_quartz(self):
        calls = []
        quartz = SimpleNamespace(kCGWindowListOptionOnScreenOnly=1, kCGWindowListExcludeDesktopElements=16,
                                 kCGNullWindowID=0,
                                 CGWindowListCopyWindowInfo=lambda opts, wid: calls.append((opts, wid)) or
                                 [dict(info(1, 10, "Safari"), kCGWindowIsOnscreen=True)])
        self.assertEqual([w.wid for w in wl.MacWindows(quartz=quartz, own_pid=OWN).list()], [1])
        self.assertEqual(calls, [(16, 0)])  # OptionAll (0 in the fake) + ExcludeDesktopElements
        calls.clear()
        narrow = wl.MacWindows(quartz=quartz, own_pid=OWN, all_spaces=False, screen_frames=lambda: [])
        self.assertEqual([w.wid for w in narrow.list()], [1])
        self.assertEqual(calls, [(17, 0)])
        none = SimpleNamespace(**dict(vars(quartz), CGWindowListCopyWindowInfo=lambda *a: None))
        self.assertEqual(wl.MacWindows(quartz=none, own_pid=OWN).list(), [])


class PickTests(unittest.TestCase):
    B = (10.0, 20.0, 800.0, 600.0)

    def test_frame_and_title_win(self):
        c = [("a", "Docs", (0, 0, 800, 600)), ("b", "Docs", (11, 21, 800, 600)), ("c", "Other", self.B)]
        self.assertEqual(wl.pick_ax_window(c, "Docs", self.B), "b")

    def test_fallbacks(self):
        self.assertEqual(wl.pick_ax_window([("a", "X", self.B), ("b", "Docs", ())], "Docs", self.B), "a")
        self.assertEqual(wl.pick_ax_window([("a", "X", ()), ("b", "Docs", ())], "Docs", self.B), "b")
        self.assertEqual(wl.pick_ax_window([("a", "X", ())], "Docs", self.B), "a")
        self.assertIsNone(wl.pick_ax_window([("a", "X", ()), ("b", "Y", ())], "Docs", self.B))
        self.assertIsNone(wl.pick_ax_window([("a", "", ()), ("b", "", ())], "", self.B))
        self.assertIsNone(wl.pick_ax_window([], "Docs", self.B))


class FakeAX:
    kAXValueCGPointType, kAXValueCGSizeType = "point", "size"

    def __init__(self, windows):
        self.windows = windows  # handle -> attributes
        self.set, self.actions = [], []

    def AXUIElementCreateApplication(self, pid):
        return ("app", pid)

    def AXUIElementCopyAttributeValue(self, element, attribute, _):
        if element[0] == "app":
            return (0, list(self.windows)) if attribute == "AXWindows" else (-25205, None)
        attrs = self.windows[element]
        return (0, attrs[attribute]) if attribute in attrs else (-25205, None)

    def AXValueGetValue(self, value, kind, _):
        x, y = value
        return True, (SimpleNamespace(x=x, y=y) if kind == "point" else SimpleNamespace(width=x, height=y))

    def AXUIElementSetAttributeValue(self, element, attribute, value):
        self.set.append((element, attribute, value))

    def AXUIElementPerformAction(self, element, action):
        self.actions.append((element, action))


class FakeApp:
    def __init__(self):
        self.activated = []

    def activateWithOptions_(self, options):
        self.activated.append(options)


def appkit(app):
    return SimpleNamespace(NSRunningApplication=SimpleNamespace(
        runningApplicationWithProcessIdentifier_=lambda pid: app))


class FocusTests(unittest.TestCase):
    W = Window(1, 10, "Safari", "Docs", bounds=(10.0, 20.0, 800.0, 600.0))

    def test_raises_the_matching_window_then_activates(self):
        ax = FakeAX({("w", 1): {"AXTitle": "Other", "AXPosition": (0, 0), "AXSize": (5, 5)},
                     ("w", 2): {"AXTitle": "Docs", "AXPosition": (10, 20), "AXSize": (800, 600),
                                "AXMinimized": True}})
        app = FakeApp()
        self.assertTrue(wl.MacWindows(appkit=appkit(app), ax=ax, own_pid=OWN).focus(self.W))
        self.assertEqual(ax.actions, [(("w", 2), "AXRaise")])
        self.assertEqual(ax.set, [(("w", 2), "AXMinimized", False), (("w", 2), "AXMain", True)])
        self.assertEqual(app.activated, [wl.ACTIVATE_IGNORING_OTHER_APPS])

    def test_ambiguous_still_activates_the_app(self):
        ax = FakeAX({("w", 1): {"AXTitle": "A"}, ("w", 2): {"AXTitle": "B"}})
        app = FakeApp()
        self.assertTrue(wl.MacWindows(appkit=appkit(app), ax=ax, own_pid=OWN).focus(self.W))
        self.assertEqual(ax.actions, [])
        self.assertEqual(len(app.activated), 1)

    def test_ax_failure_still_activates(self):
        class Broken(FakeAX):
            def AXUIElementCreateApplication(self, pid):
                raise RuntimeError("no AX")
        app = FakeApp()
        self.assertTrue(wl.MacWindows(appkit=appkit(app), ax=Broken({}), own_pid=OWN).focus(self.W))
        self.assertEqual(len(app.activated), 1)

    def test_gone_app(self):
        self.assertFalse(wl.MacWindows(appkit=appkit(None), ax=FakeAX({}), own_pid=OWN).focus(self.W))


@unittest.skipUnless(sys.platform == "darwin", "macOS window server")
class SmokeTests(unittest.TestCase):
    def test_real_listing_reads(self):
        windows = wl.MacWindows().list()  # a headless runner can have none; reading must not fail
        self.assertIsInstance(windows, list)


if __name__ == "__main__":
    unittest.main()
