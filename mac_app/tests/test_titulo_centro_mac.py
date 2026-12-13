"""Pedido 23/11 14:50 ("a barra de cima ta sem a logo e centraliza o nome do app"): no Nativo do Mac,
ícone BackOS + "BackOS" centrados na janela inteira, na faixa 52 dos semáforos, sem cobrir o título
da página (à esquerda, depois da cápsula) nem a margem direita. Puro Python (nativo_layout)."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nativo_layout as L  # noqa: E402


class BrandTitleTest(unittest.TestCase):
    def test_centered_on_the_whole_window(self):
        for window in (960, 1100, 1400):
            side = L.sidebar_width_for(window)
            detail = window - side
            title, brand, msg = L.toolbar_brand_frames(detail, 86, 50, side)  # "Visão geral" ~85, "BackOS" 13 ~50
            self.assertGreater(brand[2], 0, window)
            self.assertAlmostEqual(side + brand[0] + brand[2] / 2, window / 2, places=3)
            self.assertEqual(brand[2], L.BRAND_ICON + L.BRAND_GAP + 50)
            self.assertAlmostEqual(brand[1] + brand[3] / 2, L.TOOLBAR_HEIGHT / 2)  # traffic-light band
            self.assertGreaterEqual(brand[0], title[0] + title[2] + L.BRAND_CLEAR)  # page title intact
            self.assertGreaterEqual(msg[0], brand[0] + brand[2])  # message right of the brand
            self.assertLessEqual(msg[0] + msg[2], detail - L.CONTENT_MARGIN)

    def test_default_960_gives_clear_room_at_13pt(self):
        """23/11 19:54: janela padrão 960 e marca de volta a 13 pt / ícone 16, centro real."""
        self.assertEqual(L.WINDOW_DEFAULT[0], 960)
        self.assertEqual((L.BRAND_SIZE, L.BRAND_ICON), (13, 16))
        window = L.WINDOW_DEFAULT[0]
        side = L.sidebar_width_for(window)
        title, brand, _ = L.toolbar_brand_frames(window - side, 86, 50, side)
        self.assertAlmostEqual(side + brand[0] + brand[2] / 2, 480, places=3)
        self.assertGreaterEqual(brand[0] - (title[0] + title[2]), 40)   # folga clara, não só os 20 mínimos

    def test_narrow_window_drops_brand_not_the_page_title(self):
        side = L.sidebar_width_for(600)
        title, brand, msg = L.toolbar_brand_frames(600 - side, 260, 50, side)
        self.assertEqual(brand, L.NO_RECT)
        self.assertEqual((title, msg), L.toolbar_message_frames(600 - side, 260))

    def test_no_brand_is_the_old_layout(self):
        self.assertEqual(L.toolbar_brand_frames(700, 90, 0, 200)[::2], L.toolbar_message_frames(700, 90))


class FooterMessageTest(unittest.TestCase):
    """23/11 16:07: a mensagem do _say saiu da barra 52; no rodapé só aparecem avisos de verdade."""

    def test_only_real_notices_show(self):
        self.assertFalse(L.footer_message_shown("As alterações valem assim que você as faz.", "ink_2"))
        self.assertFalse(L.footer_message_shown("", "fault"))
        for ink in ("fault", "amber", "signal"):
            self.assertTrue(L.footer_message_shown("Não deu para salvar", ink))

    def test_toolbar_keeps_only_arrows_title_and_brand(self):
        src = (Path(__file__).resolve().parents[1] / "kvm_bridge_app.py").read_text(encoding="utf-8")
        self.assertNotIn("self.toolbar_bar.addSubview_(self.message_label.view)", src)
        self.assertIn("widgets.add(pane, self.message_label.bar)", src)


if __name__ == "__main__":
    unittest.main()
