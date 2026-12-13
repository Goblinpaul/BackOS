"""Real thumbnails on the PC: cover anchored at the top, content area, history from the real PNG,
and on Windows a real fictitious window (thumb_window_fixture.py, known pixels, own process):
its thumbnail holds those pixels without the empty caption, keeps the aspect (< 1 %), and a window
that set a display affinity is reported PROTECTED without being read."""

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import unittest

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

import window_thumbs_win as wt

HERE = os.path.dirname(os.path.abspath(__file__))
APP = QApplication.instance() or QApplication([])  # QApplication, as the other Qt suites share it


def near(pixel, color, tolerance=40):
    c = QColor(pixel)
    return all(abs(a - b) <= tolerance for a, b in zip((c.red(), c.green(), c.blue()),
                                                        (color.red(), color.green(), color.blue())))


class CoverTopTests(unittest.TestCase):
    def test_wide_source_cuts_the_sides_and_keeps_the_box_aspect(self):
        x, y, w, h = wt.cover_top((2000, 1000), (360, 225))
        self.assertEqual((y, h), (0, 1000))
        self.assertLess(abs(w / h - 360 / 225) / (360 / 225), 0.01)
        self.assertEqual(x, (2000 - w) // 2)

    def test_tall_source_keeps_the_top(self):
        x, y, w, h = wt.cover_top((800, 1600), (360, 225))
        self.assertEqual((x, y, w), (0, 0, 800))
        self.assertLess(abs(w / h - 1.6) / 1.6, 0.01)

    def test_empty(self):
        self.assertEqual(wt.cover_top((0, 10), (360, 225)), (0, 0, 0, 0))
        self.assertEqual(wt.cover_top((10, 10), (0, 225)), (0, 0, 0, 0))

    def test_content_rect_cuts_the_caption_and_borders(self):
        self.assertEqual(wt.content_rect((0, 0, 500, 340), (8, 31, 492, 332)), (8, 31, 492, 332))
        # a window drawing in its caption: client = frame, nothing cut
        self.assertEqual(wt.content_rect((0, 0, 500, 340), (0, 0, 500, 340)), (0, 0, 500, 340))
        self.assertEqual(wt.content_rect((0, 0, 500, 340), (10, 10, 10, 10)), (0, 0, 500, 340))


def known_window_image(width=960, height=640, caption=60):
    """A 2x 'window': empty grey caption, then the fixture's content (blue bar, red | green)."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(240, 240, 240))
    from PySide6.QtGui import QPainter
    p = QPainter(image)
    p.fillRect(0, caption, width, 80, QColor(0, 90, 200))
    p.fillRect(0, caption + 80, width // 2, height, QColor(220, 30, 30))
    p.fillRect(width // 2, caption + 80, width, height, QColor(30, 170, 60))
    p.end()
    return image


class FitImageTests(unittest.TestCase):
    def test_reduced_at_the_screen_scale_with_the_box_aspect(self):
        image = known_window_image().copy(0, 60, 960, 580)   # content only
        thumb = wt.fit_image(image, (360, 225), ratio=2.0)
        self.assertEqual((thumb.width(), thumb.height()), (720, 450))
        self.assertAlmostEqual(thumb.devicePixelRatio(), 2.0)
        self.assertTrue(near(thumb.pixel(360, 5), QColor(0, 90, 200)))     # top = the content's bar
        self.assertTrue(near(thumb.pixel(100, 300), QColor(220, 30, 30)))
        self.assertTrue(near(thumb.pixel(620, 300), QColor(30, 170, 60)))

    def test_never_enlarged(self):
        small = QImage(160, 100, QImage.Format.Format_RGB32)
        small.fill(QColor(10, 20, 30))
        thumb = wt.fit_image(small, (360, 225), ratio=2.0)
        self.assertEqual((thumb.width(), thumb.height()), (160, 100))
        self.assertAlmostEqual(thumb.devicePixelRatio(), 160 / 360)


class HistoryThumbTests(unittest.TestCase):
    def test_from_the_real_png_cached_until_it_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "c.png")
            known_window_image(1840, 1150, caption=0).save(path, "PNG")
            cache = {}
            thumb = wt.history_thumb(path, (184, 115), 2.0, cache)
            self.assertEqual((thumb.width(), thumb.height()), (368, 230))
            self.assertTrue(near(thumb.pixel(184, 2), QColor(0, 90, 200)))
            self.assertIs(wt.history_thumb(path, (184, 115), 2.0, cache), thumb)
            red = QImage(800, 500, QImage.Format.Format_RGB32)
            red.fill(QColor(220, 30, 30))
            red.save(path, "PNG")
            os.utime(path, ns=(1, 1))
            again = wt.history_thumb(path, (184, 115), 2.0, cache)
            self.assertIsNot(again, thumb)
            self.assertTrue(near(again.pixel(10, 10), QColor(220, 30, 30)))
            self.assertEqual(len(cache), 1)

    def test_missing_or_broken_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(wt.history_thumb(os.path.join(folder, "none.png"), cache={}))
            broken = os.path.join(folder, "b.png")
            with open(broken, "wb") as f:
                f.write(b"not a png")
            self.assertIsNone(wt.history_thumb(broken, cache={}))

    def test_protected_text_on_every_non_ok_status(self):
        self.assertEqual(wt.Thumb(wt.OK).warning, "")
        self.assertEqual(wt.Thumb(wt.PROTECTED).warning, wt.PROTECTED_TEXT)
        self.assertEqual(wt.Thumb(wt.FAILED).warning, wt.PROTECTED_TEXT)


@unittest.skipUnless(os.name == "nt", "real windows only on Windows")
class RealWindowTests(unittest.TestCase):
    """The fixture runs as its own process with a real window; nothing else on screen is read."""

    @classmethod
    def setUpClass(cls):
        try:   # rectangles and PrintWindow in physical pixels, like the app (Qt makes it PMv2)
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass

    def fixture(self, mode=""):
        env = dict(os.environ, QT_QPA_PLATFORM="windows")
        proc = subprocess.Popen([sys.executable, os.path.join(HERE, "thumb_window_fixture.py"), mode],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.addCleanup(self._stop, proc)
        line = proc.stdout.readline()
        self.assertTrue(line, "fixture window did not start")
        return json.loads(line)

    @staticmethod
    def _stop(proc):
        try:
            proc.stdin.write("\n")
            proc.stdin.flush()
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
            proc.wait(timeout=10)
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()
            except Exception:
                pass

    def test_thumbnail_holds_the_known_pixels_without_the_caption(self):
        """Default path: Windows.Graphics.Capture when present (Windows 10 1903+), as the SPEC asks."""
        info = self.fixture()
        thumb = wt.window_thumb(info["hwnd"], (360, 225), info["ratio"])
        self.assertEqual(thumb.source, "wgc" if wt.WGC else "printwindow")
        self.check_known_pixels(thumb)

    def test_printwindow_fallback_holds_the_same_pixels(self):
        info = self.fixture()
        thumb = wt.window_thumb(info["hwnd"], (360, 225), info["ratio"], wgc=False)
        self.assertEqual(thumb.source, "printwindow")
        self.check_known_pixels(thumb)

    @unittest.skipUnless(wt.WGC, "Windows.Graphics.Capture missing on this Windows")
    def test_wgc_raw_frame_has_the_caption_so_the_cut_matters(self):
        """Positive control: the raw WGC frame is the whole visible frame (caption included,
        #202020 in the fixture) at the client's pixel size plus the frame, and holds the content."""
        import wgc_win
        info = self.fixture()
        shot = wgc_win.capture(info["hwnd"])
        self.assertIsNotNone(shot)
        image, bounds = shot
        self.assertEqual((image.width(), image.height()), (bounds[2] - bounds[0], bounds[3] - bounds[1]))
        self.assertTrue(near(image.pixel(image.width() // 2, 5), QColor(32, 32, 32)),
                        QColor(image.pixel(image.width() // 2, 5)).name())
        self.assertTrue(near(image.pixel(image.width() * 3 // 4, image.height() - 20), QColor(30, 170, 60)))
        self.assertGreaterEqual(image.width(), round(480 * info["ratio"]))

    def check_known_pixels(self, thumb):
        self.assertEqual(thumb.status, wt.OK, thumb.warning)
        image = thumb.image
        # aspect kept: the box's 16:10, error < 1 %
        self.assertLess(abs(image.width() / image.height() - 1.6) / 1.6, 0.01)
        # first row is the content's blue bar, not an empty caption
        for x in (5, image.width() // 2, image.width() - 5):
            self.assertTrue(near(image.pixel(x, 1), QColor(0, 90, 200)), (x, QColor(image.pixel(x, 1)).name()))
        h = image.height()
        self.assertTrue(near(image.pixel(image.width() // 4, h * 3 // 4), QColor(220, 30, 30)))
        self.assertTrue(near(image.pixel(image.width() * 3 // 4, h * 3 // 4), QColor(30, 170, 60)))
        # the yellow square at client (40..80, 60..100) of 480 wide: x = 8..16 % across
        scale = image.width() / 480 / 1.0  # cover keeps the full width for this 480x300 (16:10) client
        self.assertTrue(near(image.pixel(round(40 * scale), round(80 * scale)), QColor(250, 220, 0)))

    def test_protected_window_is_not_read(self):
        info = self.fixture("protect")
        thumb = wt.window_thumb(info["hwnd"], (360, 225), info["ratio"], title="Janela fictícia")
        self.assertEqual(thumb.status, wt.PROTECTED)
        self.assertIsNone(thumb.image)
        self.assertEqual(thumb.warning, wt.PROTECTED_TEXT)
        self.assertTrue(wt.protected(info["hwnd"]))

    def test_unprotected_control(self):
        info = self.fixture()
        self.assertFalse(wt.protected(info["hwnd"]))

    def test_gone_window_fails_soft(self):
        self.assertEqual(wt.window_thumb(0).status, wt.FAILED)

    def test_live_dwm_thumbnail_registers_on_our_window(self):
        info = self.fixture("live")
        self.assertEqual(info["place"], 0)
        self.assertGreater(info["source_size"][0], 0)
        self.assertNotEqual(info["closed_place"], 0)


if __name__ == "__main__":
    unittest.main()
