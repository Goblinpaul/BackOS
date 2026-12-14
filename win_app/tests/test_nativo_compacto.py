"""Window size and placement (D-KEY-2). Win11 Settings look (pedido 23/11 14:27): 1000x720 by default
(the mockup window is 1000x740), NavigationView 280 / 240 / 56 px rail; the 22/11 06:53 compact rules
(900x640, sidebar 200) were for the Mac-like look."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None

from nativo import geometry, tokens

A = (0, 0, 1920, 1040, 1.0)          # available area of the main screen (taskbar 40)
B = (1920, 0, 2560, 1400, 1.5)       # a second screen at 150 %


class PlaceTest(unittest.TestCase):
    def test_first_open_centered_1000x720(self):
        self.assertEqual(geometry.place("", [A], A), ((1920 - 1000) // 2, (1040 - 720) // 2, 1000, 720))

    def test_saved_frame_restored(self):
        s = geometry.encode(100, 80, 760, 520, 1.0)
        self.assertEqual(geometry.place(s, [A, B], A), (100, 80, 760, 520))

    def test_saved_frame_pulled_inside_the_area(self):
        s = geometry.encode(1200, 600, 900, 640, 1.0)  # center (1650, 920) on A, edge past it
        self.assertEqual(geometry.place(s, [A], A), (1920 - 900, 1040 - 640, 900, 640))

    def test_monitor_gone_recenters_with_saved_size(self):
        s = geometry.encode(2400, 300, 820, 600, 1.5)  # was on B
        self.assertEqual(geometry.place(s, [A], A), ((1920 - 820) // 2, (1040 - 600) // 2, 820, 600))

    def test_dpi_changed_recenters(self):
        s = geometry.encode(2400, 300, 820, 600, 1.0)  # B is now 150 %
        x, y, w, h = geometry.place(s, [A, B], A)
        self.assertEqual((w, h), (820, 600))
        self.assertEqual((x, y), ((1920 - 820) // 2, (1040 - 600) // 2))

    def test_minimum_and_too_big(self):
        self.assertEqual(geometry.place(geometry.encode(10, 10, 100, 100, 1.0), [A], A)[2:], tokens.WINDOW_MIN)
        small = (0, 0, 1280, 680, 1.0)
        self.assertEqual(geometry.place(geometry.encode(0, 0, 3000, 2000, 1.0), [small], small), (0, 0, 1280, 680))

    def test_garbage_is_first_open(self):
        for s in ("x", "1,2,3", "1,2,-5,4,1", None):
            self.assertEqual(geometry.place(s, [A], A)[2:], tokens.WINDOW_DEFAULT)

    def test_sidebar_breakpoints(self):
        self.assertEqual([geometry.sidebar_width(w) for w in (1000, 900, 899, 720, 719, 560)],
                         [280, 280, 240, 240, 56, 56])

    def test_default_within_10_percent_of_the_mockup(self):
        w, h = tokens.WINDOW_DEFAULT  # win11-final mockups: window 1000x740
        self.assertTrue(900 <= w <= 1100 and 666 <= h <= 814)
        self.assertEqual(tokens.WINDOW_MIN, (560, 400))


@unittest.skipIf(QApplication is None, "PySide6 missing")
class CompactWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        cls.W, cls.Link, cls.Peer = NativeSettingsWindow, LinkState, Peer

    def setUp(self):
        # Other suites in the same process leave the app font at theme.TYPE["body"] (13 px); the
        # native window inherits it, so each test starts from the system font and puts the old one back.
        from PySide6.QtGui import QFontDatabase

        previous = self.app.font()
        self.app.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
        self.addCleanup(self.app.setFont, previous)

    def make(self):
        link = self.Link(peers=[self.Peer("Meu Mac", "macOS", "right", True)], cursor_on="Meu Mac")
        w = self.W(link, theme="light", system_dark=lambda: False)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_rail_below_720_and_back(self):
        w = self.make()
        self.assertEqual((w.width(), w.height()), (1000, 720))
        self.assertEqual(w.sidebar.width(), 280)
        w.resize(740, 640)
        self.app.processEvents()
        self.assertEqual(w.sidebar.width(), 240)
        self.assertFalse(w.rail)
        w.resize(700, 500)
        self.app.processEvents()
        self.assertEqual(w.sidebar.width(), 56)
        self.assertTrue(w.rail)
        self.assertFalse(w.search.isVisible())  # rail: glyphs only (the search heads the full pane)
        self.assertFalse(w.account_text.isVisible())
        item = w.items["overview"]
        self.assertFalse(item.label.isVisible())
        self.assertEqual(item.toolTip(), item.label.text())
        # tile centered on x 28 of the rail
        c = item.tile.mapTo(w.sidebar, item.tile.rect().center())
        self.assertAlmostEqual(c.x() + .5, 28, delta=1)
        w.resize(1000, 720)
        self.app.processEvents()
        self.assertEqual(w.sidebar.width(), 280)
        self.assertTrue(w.search.isVisible())
        c = item.tile.mapTo(w.sidebar, item.tile.rect().center())
        self.assertAlmostEqual(c.x() + .5, tokens.ICON_COL_X, delta=1)

    def test_minimum_and_scroll_not_shrink(self):
        w = self.make()
        w.resize(100, 100)
        self.app.processEvents()
        self.assertEqual((w.width(), w.height()), (560, 400))
        w.show_page("appearance")
        self.app.processEvents()
        sc = w.pages["appearance"]
        self.assertGreater(sc.verticalScrollBar().maximum(), 0)  # scrolls instead of cutting
        self.assertEqual(sc.widget().font().pixelSize() if sc.widget().font().pixelSize() > 0 else 14, 14)

    def test_normal_frame_only(self):
        w = self.make()
        self.assertTrue(geometry.decode(w.normal_frame()))
        w.showMaximized()
        self.app.processEvents()
        self.assertIsNone(w.normal_frame())

    def test_geometry_signal_debounced_then_restored(self):
        w = self.make()
        got = []
        w.geometryChanged.connect(got.append)
        w.setGeometry(120, 90, 780, 560)
        self.app.processEvents()
        self.assertEqual(got, [])  # debounce 500 ms
        w._geo_timer.timeout.emit()
        self.assertEqual(len(got), 1)
        x, y, ww, hh, _ = geometry.decode(got[0])
        self.assertEqual((ww, hh), (780, 560))
        w.close()  # close also saves (unchanged frame: no duplicate)
        w2 = self.make()
        w2.place(got[0])
        self.app.processEvents()
        self.assertEqual((w2.width(), w2.height()), (780, 560))


class ConfigTest(unittest.TestCase):
    def test_config_roundtrip(self):
        import app_config

        self.assertIn("settings_window_geometry", app_config.Config.__dataclass_fields__)
        self.assertEqual(app_config.Config.__dataclass_fields__["settings_window_geometry"].default, "")


if __name__ == "__main__":
    unittest.main()
