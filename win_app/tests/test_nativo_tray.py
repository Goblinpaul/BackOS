"""Tray menu of the nativo UI: items, catalogue labels, handlers and a light/dark offscreen render."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core import i18n  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


class TrayMenuTest(unittest.TestCase):
    def setUp(self):
        _app()
        from nativo import tokens, tray_menu
        self.tm, self.tokens = tray_menu, tokens
        # Give back the language found, not AUTOMATIC: on a pt-BR PC "auto" is Portuguese and
        # leaked into later modules that read English labels (test_pair_nearby_ui).
        self._language = i18n.language()

    def tearDown(self):
        i18n.install(self._language)

    def test_items_follow_the_current_tray(self):
        m = self.tm.build_tray_menu(self.tokens.palette(False, None), status="Linked to Mac Studio")
        ids = list(m.actions_by_id)
        self.assertEqual(ids, ["status", "redirect", "pause", "send", "drive", "timeline", "settings", "about", "quit"])
        self.assertFalse(m.actions_by_id["status"].isEnabled())
        self.assertEqual(m.actions_by_id["status"].text(), "Linked to Mac Studio")
        self.assertEqual(sum(a.isSeparator() for a in m.actions()), 4)

    def test_handlers_and_checks(self):
        hits = []
        m = self.tm.build_tray_menu(self.tokens.palette(True, None),
                                    handlers={"timeline": lambda: hits.append("t"), "quit": lambda: hits.append("q")},
                                    checked={"pause": True})
        m.actions_by_id["timeline"].trigger()
        m.actions_by_id["quit"].trigger()
        self.assertEqual(hits, ["t", "q"])
        self.assertTrue(m.actions_by_id["pause"].isChecked())
        self.assertFalse(m.actions_by_id["send"].isChecked())

    def test_labels_come_from_the_catalogue(self):
        i18n.install("pt")
        m = self.tm.build_tray_menu(self.tokens.palette(False, None))
        self.assertEqual(m.actions_by_id["quit"].text(), i18n.tr("Quit BackOS"))
        # positive control: every label goes through tr() (marker shows on all but the status line)
        # ("Windows…" of the section goes through trc("section") in nativo.texts, 22/11 09:20)
        real, real_c = self.tm.tr, self.tm.texts.trc
        self.tm.tr = lambda s: "«" + s + "»"
        self.tm.texts.trc = lambda c, s: "«" + s + "»"
        try:
            m = self.tm.build_tray_menu(self.tokens.palette(False, None), status="x")
        finally:
            self.tm.tr, self.tm.texts.trc = real, real_c
        for iid, a in m.actions_by_id.items():
            if iid != "status":
                self.assertTrue(a.text().startswith("«"), iid)

    def test_settings_and_tray_share_one_menu_qss(self):
        from nativo.settings_window import stylesheet
        p = self.tokens.palette(False, "#8e3aa7")
        self.assertIn(self.tm.menu_qss(p).strip(), stylesheet(p))

    def test_render_light_and_dark(self):
        out = os.environ.get("NATIVO_SHOTS") or tempfile.mkdtemp()
        bg = {}
        for theme, dark in (("light", False), ("dark", True)):
            p = self.tokens.palette(dark, "#8e3aa7")
            m = self.tm.build_tray_menu(p, status="Linked to Mac Studio", checked={"send": True})
            m.adjustSize()
            img = m.grab().toImage()
            self.assertGreater(img.width(), 150)
            self.assertGreater(img.height(), 9 * 24)
            img.save(os.path.join(out, f"pc-tray-{theme}.png"))
            bg[theme] = img.pixelColor(img.width() // 2, img.height() - 4).lightness()
        self.assertGreater(bg["light"], bg["dark"] + 60)


if __name__ == "__main__":
    unittest.main()
