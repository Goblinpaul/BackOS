import importlib.util
import sys
import unittest

from nativo import windows_pc
from nativo.windows_pc import WS_EX_APPWINDOW, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, list_windows


class FakeApi:
    def __init__(self, rows):
        # hwnd -> dict(visible, owner, ex, cloaked, title, iconic, pid, name)
        self.rows = rows
        self.focused = []

    def enum(self):
        return list(self.rows)

    def _r(self, h, k, d=None):
        return self.rows[h].get(k, d)

    def visible(self, h): return self._r(h, "visible", True)
    def owner(self, h): return self._r(h, "owner", 0)
    def exstyle(self, h): return self._r(h, "ex", 0)
    def cloaked(self, h): return self._r(h, "cloaked", False)
    def title(self, h): return self._r(h, "title", "")
    def iconic(self, h): return self._r(h, "iconic", False)
    def pid(self, h): return self._r(h, "pid", 1)
    def process_name(self, pid): return {1: "chrome", 2: "Code"}.get(pid, "")
    def rect(self, h): return (0.0, 0.0, 800.0, 600.0)

    def restore_and_focus(self, h):
        self.focused.append(h)
        return True


class ListWindows(unittest.TestCase):
    def test_keeps_what_alt_tab_keeps_in_z_order(self):
        api = FakeApi({
            10: {"title": "Notion"},
            11: {"title": "hidden", "visible": False},
            12: {"title": "tool", "ex": WS_EX_TOOLWINDOW},
            13: {"title": "tool but app", "ex": WS_EX_TOOLWINDOW | WS_EX_APPWINDOW, "pid": 2},
            14: {"title": "owned dialog", "owner": 10},
            15: {"title": "other desktop", "cloaked": True},
            16: {"title": ""},
            17: {"title": "noactivate", "ex": WS_EX_NOACTIVATE},
            18: {"title": "min", "iconic": True, "pid": 2},
        })
        found = list_windows(api)
        self.assertEqual([w.wid for w in found], [10, 13, 18])  # positive control: real ones survive
        self.assertEqual(found[0].app, "chrome")
        self.assertEqual(found[0].label(), "chrome — Notion")
        self.assertTrue(found[2].minimized)

    def test_skip_own_windows(self):
        api = FakeApi({10: {"title": "WindowsOS"}, 11: {"title": "Other"}})
        self.assertEqual([w.wid for w in list_windows(api, skip={10})], [11])

    def test_focus_goes_through_api(self):
        api = FakeApi({10: {"title": "x"}})
        self.assertTrue(windows_pc.focus(10, api))
        self.assertEqual(api.focused, [10])

    def test_timeline_source_items(self):
        from test_nativo_timeline import load_model

        model = load_model()
        if model is None:
            self.skipTest("shared timeline_model (frente 03) ausente")
        api = FakeApi({10: {"title": "Notion"}})
        original = windows_pc.list_windows
        windows_pc.list_windows = lambda skip=None: original(api, skip)
        try:
            items = windows_pc.timeline_source(model)()
        finally:
            windows_pc.list_windows = original
        self.assertEqual([(i.id, i.title, i.origin) for i in items], [("win:pc:10", "Notion", "pc")])
        self.assertIsInstance(items[0], model.WindowItem)

    @unittest.skipUnless(sys.platform == "win32", "Win32 only")
    def test_live_listing_is_read_only_and_well_formed(self):
        for w in list_windows():
            self.assertGreater(w.wid, 0)
            self.assertTrue(w.title.strip())


if __name__ == "__main__":
    unittest.main()
