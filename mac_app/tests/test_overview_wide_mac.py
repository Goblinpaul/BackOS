"""Visão Geral Nativa em janela larga (iter 15, 400bf5c), no AppKit offscreen: a coluna enche o host
(documento = janela − lateral 200) e os cartões ficam com 24/24 (cartão = documento − 48), sem a
pilha antiga prender a largura em 1220. Só roda no Mac (AppKit); no PC sai como skip."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import AppKit  # noqa: F401
except ImportError:  # PC: sem AppKit
    AppKit = None

SIDEBAR = 200
MARGINS = 2 * 24


@unittest.skipIf(AppKit is None, "AppKit só no Mac")
class VisaoGeralLarga(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._before = os.environ.get("BEAMER_NATIVO")
        os.environ["BEAMER_NATIVO"] = "1"
        import test_window_geometry as tg
        cls.control = tg.offscreen_control_window()
        if not cls.control.nativo:
            raise unittest.SkipTest("janela sem o Nativo")

    @classmethod
    def tearDownClass(cls):
        if cls._before is None:
            os.environ.pop("BEAMER_NATIVO", None)
        else:
            os.environ["BEAMER_NATIVO"] = cls._before

    def _measure(self, width):
        from Foundation import NSDate, NSRunLoop
        win = self.control.window
        win.setFrame_display_(((100000, 100000), (width, 900)), False)
        NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.25))
        self.control._select_page("overview")
        win.contentView().layoutSubtreeIfNeeded()
        cards = [v.frame() for v in self.control.overview_page.view.subviews()
                 if str(v.accessibilityIdentifier() or "").startswith("nativo.card.")]
        self.assertTrue(cards, "controle positivo: a varredura acha os cartões")
        return (self.control.overview_document.frame().size.width,
                self.control.overview_body.frame().size.width, cards)

    def test_document_fills_host_and_cards_keep_24(self):
        for width in (900, 1366, 1440, 1920):
            doc, body, cards = self._measure(width)
            with self.subTest(window=width):
                self.assertAlmostEqual(doc, width - SIDEBAR, delta=1)
                self.assertAlmostEqual(body, doc - MARGINS, delta=1)
                for card in cards:
                    self.assertAlmostEqual(card.size.width, doc - MARGINS, delta=1)
                    # Cartão dentro do documento: nada cortado à direita.
                    self.assertLessEqual(card.origin.x + card.size.width, doc + 1)


if __name__ == "__main__":
    unittest.main()
