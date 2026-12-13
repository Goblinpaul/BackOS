"""Janelas (rodada 13:45, itens 4 e 5), with fictitious windows and captures only.

4. The Mac's windows join the grid when a provider sends them: subtitle "2 neste PC, 2 no Meu Mac",
   badge "Meu Mac" on the Mac tiles, origin chips shown. Positive control: without a provider the
   same grid has no badge, no Mac part in the subtitle and no origin chips.
5. The captures panel reads "Capturas  Hoje ...... Ontem · 12", like Photos: the row is the newest
   day, the next day is a count at the right. Control: with only yesterday's captures the row says
   "Ontem" and the right side is empty.
"""

import os
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core import i18n  # noqa: E402
from nativo import thumbnails as th  # noqa: E402
from nativo import timeline_app as ta  # noqa: E402

MODEL = ta.load_model()

try:
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None

PC_BLUE = "#336699"
MAC_RED = "#cc3300"


class FakeApp:
    _config = None


def solid(color):
    img = QImage(1600, 1000, QImage.Format.Format_RGB32)
    img.fill(QColor(color))
    return img


class FakeMac:
    """The contract timeline_app documents: name, windows(), thumb(item)."""
    name = "Meu Mac"

    def __init__(self, fail=False):
        self.fail = fail

    def windows(self):
        if self.fail:
            raise OSError("link down")
        return [MODEL.WindowItem("win:mac:1", "Roteiro", "Notas", "mac"),
                MODEL.WindowItem("win:mac:2", "Capas", "Figma", "mac"),
                MODEL.WindowItem("win:pc:99", "Intrusa", "Nao e do Mac", "pc")]  # wrong origin: left out

    def thumb(self, item):
        return solid(MAC_RED)


@unittest.skipIf(QApplication is None or MODEL is None, "PySide6 or core.timeline_model missing")
class JanelasMacCapturasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n.install("en")

    def open(self, remote=None, captures=()):
        pc = [MODEL.WindowItem("win:pc:11", "Documento", "Bloco de Notas", "pc"),
              MODEL.WindowItem("win:pc:12", "Planilha", "Calculadora", "pc")]
        thumbs = th.PcThumbs(capture_fn=lambda hwnd: th.Shot(solid(PC_BLUE), ""))
        v = ta.open_timeline(FakeApp(), model=MODEL, windows=lambda: pc, thumbs=thumbs, full_screen=False,
                             remote=remote, captures=list(captures))
        v.live_enabled = False
        v.resize(1440, 900)
        self.qapp.processEvents()
        self.addCleanup(v.close)
        return v

    def caps(self, today: int, yesterday: int):
        now = datetime.now().replace(hour=12, minute=0)
        out = []
        for i in range(today):
            out.append(MODEL.CaptureItem("t%d" % i, "", "print", now - timedelta(minutes=i), "pc"))
        for i in range(yesterday):
            out.append(MODEL.CaptureItem("y%d" % i, "", "print", now - timedelta(days=1, minutes=i), "pc"))
        return out

    # ---------------------------------------------------------------- item 4
    def test_mac_windows_with_badge_and_subtitle(self):
        i18n.install("pt")
        v = self.open(remote=FakeMac())
        wins = v.windows()
        self.assertEqual([w.id for w in wins], ["win:pc:11", "win:pc:12", "win:mac:1", "win:mac:2"])
        self.assertEqual(v.windows_subtitle(), "2 neste PC, 2 no Meu Mac")
        self.assertEqual(v.chips(), ["all", "windows", "captures", "pc", "mac"])
        img = v.grab().toImage()
        g = v.geometry_now()
        mac_tile, pc_tile = g.windows[2], g.windows[0]
        # the Mac frame is the provider's pixels
        cx, cy = mac_tile[0] + mac_tile[2] / 2, mac_tile[1] + mac_tile[3] / 2
        self.assertEqual(img.pixelColor(int(cx), int(cy)).name(), MAC_RED)
        # badge: top-right 8 px in, darker than the frame under it; the PC tile has none (control)
        from PySide6.QtCore import QRectF

        b = v.badge_rect(QRectF(*mac_tile), "Meu Mac")
        self.assertAlmostEqual(b.right(), mac_tile[0] + mac_tile[2] - 8, delta=0.5)
        self.assertAlmostEqual(b.top(), mac_tile[1] + 8, delta=0.5)
        inside = img.pixelColor(int(b.left() + 3), int(b.center().y()))
        self.assertLess(inside.red(), QColor(MAC_RED).red() - 60)
        pb = v.badge_rect(QRectF(*pc_tile), "Meu Mac")
        self.assertEqual(img.pixelColor(int(pb.left() + 3), int(pb.center().y())).name(), PC_BLUE)

    def test_without_provider_only_this_pc(self):
        i18n.install("pt")
        v = self.open()
        self.assertEqual(len(v.windows()), 2)
        self.assertEqual(v.windows_subtitle(), "2 neste PC")
        self.assertEqual(v.chips(), ["all", "windows", "captures"])

    def test_failing_provider_shows_this_pc(self):
        v = self.open(remote=FakeMac(fail=True))
        self.assertEqual([w.origin for w in v.windows()], ["pc", "pc"])

    # ---------------------------------------------------------------- item 5
    def test_captures_heading_today_and_yesterday(self):
        i18n.install("pt")
        v = self.open(captures=self.caps(3, 12))
        self.assertEqual(v.captures_heading(), ("Hoje", "Ontem · 12"))
        self.assertEqual(len(v.shown_captures()), 3)  # the row is today only
        self.assertEqual([c.time_label for c in v.shown_captures()], ["12:00", "11:59", "11:58"])
        i18n.install("en")
        self.assertEqual(v.captures_heading(), ("Today", "Yesterday · 12"))
        v.grab()  # paints without error with the heading

    def test_captures_heading_control_only_yesterday(self):
        i18n.install("pt")
        v = self.open(captures=self.caps(0, 4))
        self.assertEqual(v.captures_heading(), ("Ontem", ""))
        v2 = self.open(captures=())
        self.assertEqual(v2.captures_heading(), ("", ""))


if __name__ == "__main__":
    unittest.main()
