"""Live DWM thumbnails (DwmRegisterThumbnail). Pure logic over a fake dwmapi anywhere; on the real
Windows platform a fictitious window changes color after the Timeline opened: the screen must show
the NEW color in its tile (live), and the old still frame once the live layer is stopped (control)."""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nativo import live_thumbs as lt  # noqa: E402
from nativo import thumbnails as th  # noqa: E402


class FakeApi:
    def __init__(self, sizes):
        self.sizes, self.n, self.live, self.updates = dict(sizes), 0, {}, []

    def register(self, dest, src):
        if src not in self.sizes:
            return None
        self.n += 1
        self.live[self.n] = src
        return self.n

    def unregister(self, t):
        self.live.pop(t, None)

    def client_size(self, hwnd):
        return self.sizes.get(hwnd)

    def update(self, t, dest, src):
        self.updates.append((self.live[t], dest, src))
        return True


class PureTest(unittest.TestCase):
    def test_source_rect_is_cover_top(self):
        # 1600x900 client into 354x219: full height kept, centered across, anchored at the top
        x, y, w, h = lt.source_rect(1600, 900, 354, 219)
        self.assertEqual(y, 0)
        self.assertEqual(h, 900)
        self.assertLess(abs(w / h - 354 / 219) / (354 / 219), .01)
        self.assertLessEqual(abs(x - (1600 - w) / 2), 1)  # centered (each side rounded on its own)
        # tall client: full width, top kept
        self.assertEqual(lt.source_rect(800, 2000, 354, 219)[:3], (0, 0, 800))

    def test_inset_clears_the_rounded_corner(self):
        r = 10.0  # tile radius in timeline_view
        self.assertGreater(lt.LIVE_INSET, r * (1 - 2 ** -.5))
        self.assertEqual(lt.inset((100, 50, 360, 225)), (103, 53, 354, 219))

    def test_sync_registers_moves_and_drops(self):
        api = FakeApi({11: (800, 500), 22: (1200, 750)})
        live = lt.LiveThumbs(1, api)
        out = live.sync({11: (0, 0, 360, 225), 22: (392, 0, 360, 225), 33: (784, 0, 360, 225)})
        self.assertEqual(set(out), {11, 22})          # 33 has no window: keeps its still frame
        self.assertEqual(len(live), 2)
        n = len(api.updates)
        live.sync({11: (0, 0, 360, 225), 22: (392, 0, 360, 225)})
        self.assertEqual(len(api.updates), n)         # same place: no DWM call on every repaint
        live.sync({11: (0, 249, 360, 225)})
        self.assertEqual(set(api.live.values()), {11})  # 22 left the grid: unregistered
        self.assertEqual(api.updates[-1][1], (3, 252, 354, 219))
        live.close()
        self.assertEqual(api.live, {})

    def test_protected_and_offpanel_tiles_never_go_live(self):
        try:
            from PySide6.QtGui import QColor, QImage
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 missing")
        QApplication.instance() or QApplication([])
        from nativo import timeline_layout as tl
        from nativo.timeline_view import TimelineView

        img = QImage(800, 500, QImage.Format.Format_RGB32)
        img.fill(QColor("#ff0000"))

        def fake(hwnd):
            return th.Shot(None, th.PROTECTED) if hwnd == 2 else th.Shot(img, "")

        class It:
            def __init__(self, n):
                self.id, self.app, self.title = "win:pc:%d" % n, "App", "T"

        class State:
            lanes, selected, query, chip = [], None, "", "all"

            def set_columns(self, _c):
                pass

        v = TimelineView(State(), th.PcThumbs(capture_fn=fake), live=False)
        v.resize(1440, 900)
        self.assertFalse(v.live_enabled)
        wins = [It(n) for n in range(1, 8)]  # 7 windows: the 3rd row runs into the captures panel
        g = tl.layout(1440, 900, len(wins), 0)
        tiles = v.live_tiles(g, wins)
        self.assertNotIn(2, tiles)                    # PROTECTED: the notice stays, no black DWM layer
        self.assertIn(1, tiles)
        self.assertTrue(all(g.windows[n - 1][1] + 225 <= g.panel[1] for n in tiles))
        self.assertNotIn(7, tiles)                    # row 3 overlaps the panel
        # DWM only on the real platform (offscreen has no window to compose into)
        self.assertEqual(lt.available(), sys.platform == "win32" and QApplication.platformName() == "windows")


try:
    from nativo import timeline_app as ta
    HERE = os.path.dirname(os.path.abspath(__file__))
    MODEL = ta.load_model([os.path.join(HERE, "..", "..", "mac_app", "timeline_model.py"),  # this repo
                           os.path.join(HERE, "..", "..", "..", "beamer-redesign-03-mac-ui", "mac_app",
                                        "timeline_model.py")])
except ImportError:  # pragma: no cover
    MODEL = None


@unittest.skipUnless(MODEL is not None and sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "windows",
                     "needs the real Windows platform and the shared model")
class RealLiveTest(unittest.TestCase):
    def test_tile_follows_the_window_then_falls_back_to_the_still(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtGui import QColor, QGuiApplication, QPainter
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QWidget

        qapp = QApplication.instance() or QApplication([])

        class Known(QWidget):  # top 40 px green band, the rest in `color`
            color = "#ff0000"

            def paintEvent(self, _e):
                qp = QPainter(self)
                qp.fillRect(self.rect(), QColor(self.color))
                qp.fillRect(0, 0, self.width(), 40, QColor("#00ff00"))

        scr = QGuiApplication.primaryScreen().availableGeometry()
        k = Known()
        k.setWindowTitle("Janela ficticia")
        k.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        k.setGeometry(scr.right() - 420, scr.bottom() - 280, 400, 250)  # clear of the first tile
        k.show()
        self.addCleanup(k.close)
        QTest.qWait(600)
        item = MODEL.WindowItem("win:pc:%d" % int(k.winId()), "Janela ficticia", "Bloco de Notas", "pc")
        thumbs = th.PcThumbs()
        v = ta.open_timeline(type("A", (), {"_config": None})(), model=MODEL, windows=lambda: [item],
                             thumbs=thumbs, focus=lambda _h: True, full_screen=False)
        self.addCleanup(lambda: v.close())
        v.setGeometry(scr.left(), scr.top(), min(1440, scr.width() - 440), min(900, scr.height()))
        QTest.qWait(600)
        self.assertTrue(v.live_enabled)
        hwnd = int(k.winId())
        self.assertIn(hwnd, v.live_rects)             # registered with DWM

        k.color = "#0000ff"                           # the window changes AFTER the still was taken
        k.update()
        QTest.qWait(600)
        x, y, w, h = v.geometry_now().windows[0]

        def at(px, py):
            p = v.mapToGlobal(QPoint(int(px), int(py)))
            s = QGuiApplication.primaryScreen()
            geo = s.geometry()  # composed desktop (DWM layers included), screen-relative coords
            img = s.grabWindow(0, p.x() - geo.left(), p.y() - geo.top(), 1, 1).toImage()
            return img.pixelColor(0, 0).name()

        self.assertEqual(at(x + w / 2, y + h * .7), "#0000ff")   # live: the new color
        self.assertEqual(at(x + w / 2, y + 3 + 8), "#00ff00")    # first row is content, no caption
        v.stop_live()
        v.live_enabled = False
        v.update()
        QTest.qWait(600)
        self.assertEqual(at(x + w / 2, y + h * .7), "#ff0000")   # control: only the old still frame
        qapp.processEvents()


if __name__ == "__main__":
    unittest.main()
