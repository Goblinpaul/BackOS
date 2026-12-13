"""Achados do print real 22/11 10:16 (pt): (1) Visão Geral mostrava "Connected", "Offline", "This PC"
e "On Meu Mac" em inglês; (2) a tela Janelas não tinha o título "Janelas" + keycap Alt Tab no x da
grade (SPEC, "Nome da seção: Janelas": top 22, altura 32, 20 px bold, gap 10).

(1) As strings são compartilhadas e o pt.po desta branch as deixa vazias; a 05 já as traduz, mas
os catálogos são dela. O conserto desta frente: locales/frente02-nativo/pt.po (preenchido da 05) e
"Disconnected" (pt Desconectado) no lugar de "Offline", que a 05 mantém "Offline" em pt.
Controle positivo: sem o fragmento, a mesma régua acha o inglês.
"""
import gettext
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from core import i18n  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import nativo_po_fragment as frag  # noqa: E402

ENGLISH = ("Connected", "Offline", "Disconnected", "This PC", "On Meu Mac")
PT = ("Conectado", "Fora da rede", "Este PC", "Em Meu Mac")  # rodada 13:45: mockup diz Fora da rede


def pt(with_fragment: bool, tmp: str):
    path = Path(tmp) / ("pt-frag.po" if with_fragment else "pt.po")
    shutil.copyfile(ROOT / "locales" / "pt.po", path)
    if with_fragment:
        frag.merge(str(ROOT / "locales" / "frente02-nativo" / "pt.po"), str(path))
    return gettext.GNUTranslations(io.BytesIO(i18n._mo_bytes(i18n.parse_po(path.read_text(encoding="utf-8")))))


class OverviewPtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.tmp = tempfile.mkdtemp()

    def tearDown(self):
        i18n.install("en")

    def texts(self, with_fragment):
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        i18n._translations, i18n._language = pt(with_fragment, self.tmp), "pt"
        link = LinkState(peers=[Peer("Meu Mac", "macOS", connected=True, side="right"), Peer("Notebook", "macOS", seen_at="22:10")],
                         cursor_on="Meu Mac")
        w = NativeSettingsWindow(link, accent="#007aff", system_dark=lambda: False)
        w.resize(900, 640)
        w.show_page("overview")
        self.app.processEvents()
        self.addCleanup(w.close)
        return {lab.text() for lab in w.findChildren(QLabel) if lab.text()}

    def test_overview_pt_has_no_english_status(self):
        seen = self.texts(True)
        self.assertEqual([], [t for t in ENGLISH if t in seen])
        for t in PT:
            self.assertIn(t, seen)

    def test_main_catalog_alone_has_no_english_status(self):
        # integracao 22/11: os catalogos da 05 entram no merge e cobrem o que o fragmento da 02 cobria
        seen = self.texts(False)
        self.assertEqual([], [t for t in ENGLISH if t in seen])

    def test_fragment_complete(self):
        self.assertEqual(0, frag.check(str(ROOT / "locales" / "frente02-nativo" / "pt.po")))


class JanelasTitleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        i18n.install("en")  # another module may leave pt installed

    def view(self, w=1440, h=900, paint_title=True):
        from datetime import datetime

        from nativo import texts
        from nativo.timeline_view import TimelineView
        from test_nativo_timeline import load_model

        model = load_model()
        if model is None:
            self.skipTest("shared timeline model (front 03) missing")

        items = [model.WindowItem("win:pc:%d" % i, "Janela %d" % i, "App %d" % i, "pc") for i in range(1, 4)]
        v = TimelineView(model.TimelineState(model.build_lanes(items, [], datetime.now())), live=False)
        if not paint_title:
            v._paint_title = lambda *_a: None
        v.resize(w, h)
        self.assertEqual("Windows", texts.windows_section())  # en here: trc("section", "Windows")
        return v

    def test_title_centered_at_the_top(self):
        """Win11 Task View heading (23/11 14:27): "Janelas" centered, 36 from the top, line 36."""
        from nativo import timeline_layout as tl

        v = self.view()
        g = v.geometry_now()
        title, f, r, caps = v.title_parts(g)
        self.assertEqual("Windows", title)
        self.assertLessEqual(abs(r.center().x() - 720), 1)
        self.assertEqual((tl.TOP_PAD, tl.TITLE_H), (r.y(), r.height()))
        self.assertEqual((28, f.Weight.DemiBold), (f.pixelSize(), f.weight()))
        self.assertEqual([], caps)
        self.assertLess(r.bottom(), g.labels[0][1])  # above the first row of window names

    def test_title_is_painted(self):
        """Pixels na cor do título (#1a1a1a no claro) no retângulo; controle: sem _paint_title, zero."""
        def ink(v):
            img = v.grab().toImage()
            _t, _f, r, _c = v.title_parts()
            return sum(img.pixelColor(x, y).name() == "#1a1a1a"
                       for x in range(int(r.x()), int(r.right())) for y in range(int(r.y()), int(r.bottom())))
        self.assertGreater(ink(self.view()), 0)
        self.assertEqual(0, ink(self.view(paint_title=False)))

    def test_narrow_screen_keeps_title_inside(self):
        v = self.view(w=820, h=700)
        _t, _f, r, _c = v.title_parts()
        self.assertGreaterEqual(r.left(), 0)
        self.assertLessEqual(r.right(), 820)


if __name__ == "__main__":
    unittest.main()
