"""Real thumbnails (criterion c): a fictitious window with known content -> the thumbnail holds
those pixels, no empty title bar, proportion kept (error < 1 %). The capture test needs the real
Windows platform (QT_QPA_PLATFORM=windows); the geometry tests run anywhere."""

import os
import sys
import unittest

from nativo import thumbnails as th


class GeometryTest(unittest.TestCase):
    def test_cover_top_keeps_proportion_and_top(self):
        for sw, sh, dw, dh in ((1600, 900, 360, 225), (800, 1200, 360, 225), (1000, 625, 184, 115)):
            x, y, w, h = th.cover_top(sw, sh, dw, dh)
            self.assertEqual(y, 0)                                   # anchored at the top
            self.assertLess(abs(w / h - dw / dh) / (dw / dh), .01)    # proportion error < 1 %
            self.assertAlmostEqual(x, (sw - w) / 2)                  # centered across
            self.assertTrue(w <= sw + 1e-6 and h <= sh + 1e-6)

    def test_client_crop_drops_title_bar(self):
        # window at (100, 50) 816x639, client origin (108, 81) 800x600: 31 px caption, 8 px borders
        self.assertEqual(th.client_crop((100, 50, 816, 639), (108, 81), (800, 600)), (8, 31, 800, 600))

    def test_flat_image_is_protected(self):
        try:
            from PySide6.QtGui import QColor, QImage
        except ImportError:
            self.skipTest("PySide6 missing")
        img = QImage(40, 30, QImage.Format.Format_RGB32)
        img.fill(QColor("#000000"))
        self.assertTrue(th.looks_blank(img))
        img.setPixelColor(20, 15, QColor("#ff0000"))  # control: one different pixel bites
        self.assertFalse(th.looks_blank(img, samples=40 * 30))
        self.assertEqual(th.capture(0).reason, th.UNAVAILABLE)


class ProviderTest(unittest.TestCase):
    def test_pc_windows_only_and_reason_kept(self):
        try:
            from PySide6.QtGui import QColor, QImage
        except ImportError:
            self.skipTest("PySide6 missing")

        class It:
            def __init__(self, iid):
                self.id, self.app, self.title = iid, "Bloco de Notas", "Sem titulo"

        img = QImage(1600, 900, QImage.Format.Format_RGB32)
        img.fill(QColor("#336699"))
        calls = []

        def fake(hwnd):
            calls.append(hwnd)
            return th.Shot(None, th.PROTECTED) if hwnd == 7 else th.Shot(img, "")

        p = th.PcThumbs(capture_fn=fake)
        t = p(It("win:pc:42"))
        self.assertEqual((t.width(), t.height()), (360, 225))
        self.assertEqual(p.reason(It("win:pc:42")), "")
        self.assertIsNone(p(It("win:pc:7")))
        self.assertEqual(p.reason(It("win:pc:7")), th.PROTECTED)
        self.assertIsNone(p(It("win:mac:9")))       # remote: never captured here
        self.assertIsNone(p(It("cap:1")))
        self.assertEqual(calls, [42, 7])

    def test_protected_notice_drawn(self):
        try:
            from PySide6.QtCore import QRectF
            from PySide6.QtGui import QColor, QImage, QPainter
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 missing")
        QApplication.instance() or QApplication([])
        from PySide6.QtGui import QFontDatabase

        arial = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf")
        if os.path.isfile(arial):
            QFontDatabase.addApplicationFont(arial)  # offscreen ships no fonts
        from nativo.timeline_view import TimelineView

        class It:
            id, app, title = "win:pc:7", "Bloco de Notas", "Sem titulo"

        class State:
            lanes, selected, query = [], None, ""

        def draw(reason):
            p = th.PcThumbs(capture_fn=lambda _h: th.Shot(None, reason))
            v = TimelineView.__new__(TimelineView)
            v.thumbs, v.p = p, {"dark": False, "t1": "#1d1d1f", "t2": "#6e6e73"}
            p(It())
            out = QImage(360, 225, QImage.Format.Format_RGB32)
            out.fill(QColor("#ffffff"))
            qp = QPainter(out)
            try:
                TimelineView._placeholder(v, qp, It(), QRectF(0, 0, 360, 225))
            finally:
                qp.end()
            dark_rows = {y for y in range(225) for x in range(0, 360, 3)
                         if out.pixelColor(x, y).lightness() < 150}
            return dark_rows

        prot, plain = draw(th.PROTECTED), draw(th.UNAVAILABLE)
        # control: the plain glyph never reaches the notice band below the center; the protected one does
        self.assertTrue(any(y > 130 for y in prot))
        self.assertFalse(any(y > 140 for y in plain))


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "windows",
                     "needs the real Windows platform")
class CaptureTest(unittest.TestCase):
    def test_fictitious_window(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPainter
        from PySide6.QtWidgets import QApplication, QWidget

        app = QApplication.instance() or QApplication([])

        class Known(QWidget):  # top 40 px green band, left half red, right half blue
            def paintEvent(self, _e):
                qp = QPainter(self)
                qp.fillRect(0, 0, self.width() // 2, self.height(), QColor("#ff0000"))
                qp.fillRect(self.width() // 2, 0, self.width(), self.height(), QColor("#0000ff"))
                qp.fillRect(0, 0, self.width(), 40, QColor("#00ff00"))

        w = Known()
        w.setWindowTitle("Janela ficticia")
        w.resize(800, 500)
        w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        w.show()
        from PySide6.QtTest import QTest
        QTest.qWait(600)  # painted and composed before PrintWindow (else a flat frame = "protected")
        for _ in range(1):
            app.processEvents()
        shot = th.capture(int(w.winId()))
        w.close()
        self.assertEqual(shot.reason, "")
        img = shot.image
        d = w.devicePixelRatioF()
        self.assertEqual((img.width(), img.height()), (round(800 * d), round(500 * d)))  # client only
        self.assertEqual(img.pixelColor(5, 2).name(), "#00ff00")    # first row is content, not caption
        self.assertEqual(img.pixelColor(int(100 * d), int(300 * d)).name(), "#ff0000")
        self.assertEqual(img.pixelColor(int(700 * d), int(300 * d)).name(), "#0000ff")
        t = th.scaled(img, 360, 225, 1.0)
        self.assertEqual((t.width(), t.height()), (360, 225))
        self.assertEqual(t.pixelColor(180, 5).name(), "#00ff00")    # top kept (anchored at the top)
        self.assertEqual(t.pixelColor(60, 150).name(), "#ff0000")
        self.assertEqual(t.pixelColor(300, 150).name(), "#0000ff")


_HERE = os.path.dirname(os.path.abspath(__file__))
# this repo's win_app first (front 04 is merged in); the sibling 04 worktree only as a fallback
WIN_04 = next((d for d in (os.path.normpath(os.path.join(_HERE, "..")),
                           os.path.normpath(os.path.join(_HERE, "..", "..", "..",
                                                         "beamer-redesign-04-captura-win", "win_app")))
               if os.path.isfile(os.path.join(d, "window_thumbs_win.py"))),
              os.path.normpath(os.path.join(_HERE, "..")))


def load_04():
    """Front 04's real window_thumbs_win (not a copy), from its worktree; None without it."""
    if not os.path.isfile(os.path.join(WIN_04, "window_thumbs_win.py")):
        return None
    sys.path.insert(0, WIN_04)
    try:
        import window_thumbs_win
        return window_thumbs_win
    finally:
        sys.path.remove(WIN_04)


class SharedProviderTest(unittest.TestCase):
    """One behaviour with front 04: its window_thumb (WGC -> PrintWindow) is the still frame."""

    class FakeWt:
        OK, PROTECTED, FAILED = "ok", "protected", "failed"

        class T:
            def __init__(self, status, image=None, source=""):
                self.status, self.image, self.source = status, image, source

        def __init__(self, img):
            self.img, self.calls = img, []

        def window_thumb(self, hwnd, box=(360, 225), ratio=1.0, title=""):
            self.calls.append((hwnd, box, ratio))
            if hwnd == 7:
                return self.T(self.PROTECTED)
            if hwnd == 8:
                return self.T(self.FAILED)
            return self.T(self.OK, self.img, "wgc")

    def test_04_statuses_map_and_source_kept(self):
        try:
            from PySide6.QtGui import QColor, QImage
        except ImportError:
            self.skipTest("PySide6 missing")
        img = QImage(720, 450, QImage.Format.Format_RGB32)
        img.fill(QColor("#225588"))
        wt = self.FakeWt(img)

        class It:
            def __init__(self, iid):
                self.id = iid

        p = th.PcThumbs(dpr=2.0, shared=wt)
        t = p(It("win:pc:42"))
        self.assertEqual((t.width(), t.height(), t.devicePixelRatio()), (720, 450, 2.0))
        self.assertEqual(t.pixelColor(10, 10).name(), "#225588")
        self.assertEqual(p.sources["win:pc:42"], "wgc")
        self.assertIsNone(p(It("win:pc:7")))
        self.assertEqual(p.reason(It("win:pc:7")), th.PROTECTED)
        self.assertIsNone(p(It("win:pc:8")))          # FAILED shows the same notice as in 04
        self.assertEqual(p.reason(It("win:pc:8")), th.PROTECTED)
        self.assertEqual(wt.calls, [(42, (360, 225), 2.0), (7, (360, 225), 2.0), (8, (360, 225), 2.0)])

    def test_fallback_without_04(self):
        def boom():
            raise ImportError("no window_thumbs_win")

        self.assertIsNone(th.load_shared(importer=boom))
        p = th.PcThumbs(shared=False)                 # 04 absent: this module's PrintWindow
        self.assertIs(p.capture_fn, th.capture)
        self.assertTrue(th.PcThumbs(shared=self.FakeWt(None)).capture_fn.shared)  # control


@unittest.skipIf(load_04() is None, "front 04's worktree (window_thumbs_win) missing")
class ContractWith04Test(unittest.TestCase):
    def test_window_thumb_signature_and_statuses(self):
        import inspect

        wt = load_04()
        params = inspect.signature(wt.window_thumb).parameters
        self.assertTrue({"hwnd", "box", "ratio"} <= set(params))
        self.assertEqual((wt.OK, wt.PROTECTED), ("ok", th.PROTECTED))
        self.assertTrue(hasattr(wt, "FAILED"))
        self.assertEqual(wt.TIMELINE_BOX, (360, 225))  # same tile as this view
        self.assertIn("source", wt.Thumb.__slots__)
        self.assertEqual(wt.window_thumb(0).status, wt.FAILED)   # no window: nothing read


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "windows"
                     and load_04() is not None, "needs the real Windows platform and front 04")
class SharedCaptureTest(unittest.TestCase):
    def test_fictitious_window_through_04(self):
        """The Timeline's provider with 04's module: WGC frame when Windows has it, real pixels,
        no caption, 16:10 kept."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPainter
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QWidget

        QApplication.instance() or QApplication([])
        wt = load_04()

        class Known(QWidget):
            def paintEvent(self, _e):
                qp = QPainter(self)
                qp.fillRect(0, 0, self.width() // 2, self.height(), QColor("#ff0000"))
                qp.fillRect(self.width() // 2, 0, self.width(), self.height(), QColor("#0000ff"))
                qp.fillRect(0, 0, self.width(), 40, QColor("#00ff00"))

        w = Known()
        w.setWindowTitle("Janela ficticia")
        w.resize(800, 500)
        w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        w.show()
        QTest.qWait(600)

        class It:
            id = "win:pc:%d" % int(w.winId())

        p = th.PcThumbs(shared=wt)
        t = p(It())
        w.close()
        self.assertEqual(p.reason(It()), "")
        self.assertEqual(p.sources[It.id], "wgc" if wt.WGC else "printwindow")
        self.assertLess(abs(t.width() / t.height() - 1.6) / 1.6, .01)
        d = t.devicePixelRatio()
        self.assertEqual(t.pixelColor(int(180 * d), 1).name(), "#00ff00")   # content, not caption
        self.assertEqual(t.pixelColor(int(60 * d), int(150 * d)).name(), "#ff0000")
        self.assertEqual(t.pixelColor(int(300 * d), int(150 * d)).name(), "#0000ff")


if __name__ == "__main__":
    unittest.main()
