"""Cartão de miniatura sem permissão de Gravação de Tela (SPEC-NATIVO "Sem permissão ou sem imagem";
mockup gen/mac.py:257-259): ícone + nome + aviso + "Abrir Ajustes…", que só abre o painel.
A parte pura roda no PC; a parte AppKit (cartão de verdade, offscreen) só no Mac."""
import ast
import sys
import unittest
from pathlib import Path

MAC_APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAC_APP))

import nativo_mac as N  # noqa: E402

try:
    import AppKit  # noqa: F401
except ImportError:  # PC: sem AppKit
    AppKit = None

MOCKUP = (240.0, 150.0)       # nop do mockup gen/mac.py:257
TIMELINE = (360.0, 225.0)     # miniatura da tela Janelas (SPEC, alinhamento 05:05)
NAME_H, WARNING_H, BUTTON_W = 15.0, 28.0, 112.0


def _center_x(rect):
    return rect[0] + rect[2] / 2


class LayoutPuro(unittest.TestCase):
    def test_column_centered_with_mockup_gaps(self):
        for box in (MOCKUP, TIMELINE):
            f = N.no_permission_layout(box, NAME_H, WARNING_H, BUTTON_W)
            self.assertEqual(set(f), {"card", "icon", "name", "warning", "button"})
            self.assertEqual(f["icon"][2:], (32, 32))
            for key in ("icon", "name", "warning", "button"):
                self.assertLessEqual(abs(_center_x(f[key]) - box[0] / 2), 1, key)
            self.assertEqual(f["name"][1] - (f["icon"][1] + 32), 6)
            self.assertEqual(f["warning"][1] - (f["name"][1] + NAME_H), 6)
            self.assertEqual(f["button"][1] - (f["warning"][1] + WARNING_H), 8)
            self.assertEqual(f["name"][2], box[0] - 24)     # padding 12 dos dois lados
            top = f["icon"][1]
            bottom = box[1] - (f["button"][1] + f["button"][3])
            self.assertLessEqual(abs(top - bottom), 1)      # centrado na vertical

    def test_mockup_card_fits_everything(self):
        f = N.no_permission_layout(MOCKUP, NAME_H, WARNING_H, BUTTON_W)
        self.assertGreaterEqual(f["icon"][1], 12)
        self.assertLessEqual(f["button"][1] + f["button"][3], MOCKUP[1] - 12)

    def test_button_then_warning_leave_first_name_never(self):
        # 120: cabem ícone+nome+aviso (87 em 96 úteis), não o botão (+36)
        tight = N.no_permission_layout((240, 120), NAME_H, WARNING_H, BUTTON_W)
        self.assertNotIn("button", tight)
        self.assertIn("warning", tight)
        tiny = N.no_permission_layout((240, 64), NAME_H, WARNING_H, BUTTON_W)
        self.assertEqual(set(tiny), {"card", "icon", "name"})

    def test_without_button_width_there_is_no_button(self):
        self.assertNotIn("button", N.no_permission_layout(TIMELINE, NAME_H, WARNING_H))

    def test_button_never_wider_than_the_card(self):
        f = N.no_permission_layout(MOCKUP, NAME_H, WARNING_H, 500)
        self.assertEqual(f["button"][2], MOCKUP[0] - 24)

    def test_whole_points(self):
        f = N.no_permission_layout((241, 151), 15.5, 27.3, BUTTON_W)
        for key in ("icon", "name", "warning", "button"):
            self.assertEqual(f[key][0], int(f[key][0]))
            self.assertEqual(f[key][1], int(f[key][1]))


class SoAbreOPainel(unittest.TestCase):
    def test_opens_the_screen_recording_pane_once(self):
        opened = []
        self.assertTrue(N.open_screen_recording_settings(lambda url: opened.append(url) or True))
        self.assertEqual(opened, [N.SCREEN_RECORDING_PANE])
        self.assertTrue(N.SCREEN_RECORDING_PANE.startswith("x-apple.systempreferences:"))
        self.assertIn("Privacy_ScreenCapture", N.SCREEN_RECORDING_PANE)

    def test_same_pane_as_the_capture(self):
        source = (MAC_APP / "capture_mac.py").read_text(encoding="utf-8")
        self.assertIn(f'SCREEN_RECORDING_PANE = "{N.SCREEN_RECORDING_PANE}"', source)

    @staticmethod
    def _calls(source, names):
        tree = ast.parse(source)
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef,)) and node.name in names:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Attribute):
                        found.add(sub.attr)
                    elif isinstance(sub, ast.Name):
                        found.add(sub.id)
        return found

    def test_never_asks_for_the_permission(self):
        source = (MAC_APP / "nativo_mac.py").read_text(encoding="utf-8")
        used = self._calls(source, {"open_screen_recording_settings", "no_permission_card"})
        self.assertIn("openURL_", used)
        self.assertNotIn("CGRequestScreenCaptureAccess", used)

    def test_control_positive_the_check_bites(self):
        planted = ("def open_screen_recording_settings(open_url=None):\n"
                   "    import Quartz\n    Quartz.CGRequestScreenCaptureAccess()\n")
        self.assertIn("CGRequestScreenCaptureAccess",
                      self._calls(planted, {"open_screen_recording_settings"}))


class Textos(unittest.TestCase):
    def test_strings_translated_in_the_branch_catalogs(self):
        from core import i18n
        for lang, warning, button in (
                ("pt", "Sem permissão de Gravação de Tela.\nAtive em Ajustes do Sistema › Privacidade.",
                 "Abrir Ajustes…"),
                ("it", "Nessun permesso di Registrazione schermo.\nAttivalo in Impostazioni di Sistema › Privacy.",
                 "Apri Impostazioni…")):
            i18n.install(lang)
            try:
                self.assertEqual(i18n.tr(N.NO_PERMISSION_TEXT), warning)
                self.assertEqual(i18n.tr(N.NO_PERMISSION_BUTTON), button)
            finally:
                i18n.install("en")


@unittest.skipIf(AppKit is None, "AppKit só no Mac")
class CartaoAppKit(unittest.TestCase):
    def _card(self, size, opened):
        return N.no_permission_card(size, "Editor de Texto", lambda s: s, None,
                                    lambda url: opened.append(url) or True)

    def test_card_frames_follow_the_layout(self):
        opened = []
        card = self._card(TIMELINE, opened)
        views = {v.accessibilityIdentifier(): v for v in card.subviews()}
        for key in ("icon", "name", "warning", "button"):
            self.assertIn("beamer.thumb-no-permission." + key, views)
        button = views["beamer.thumb-no-permission.button"]
        self.assertEqual(button.frame().size.height, 28)
        self.assertEqual(round(button.frame().origin.x + button.frame().size.width / 2), TIMELINE[0] / 2)
        button.button.performClick_(None)
        self.assertEqual(opened, [N.SCREEN_RECORDING_PANE])


if __name__ == "__main__":
    unittest.main()
