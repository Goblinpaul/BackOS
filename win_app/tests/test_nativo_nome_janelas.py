"""Section name "Windows" (pt Janelas), owner's note 22/11 09:20: only the VISIBLE text changes.

Sidebar, page title, Overview row, button, tray entry, the Alt+Tab view's title and the
"Open" filter chip, in all 10 languages from the real catalogues; no visible "Timeline"/"Linha do Tempo"
left in the settings window; ids keep "timeline" (contract between fronts).
"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel  # noqa: E402

from core import i18n  # noqa: E402

EXPECTED = {  # language -> (section, tray, button, chip)
    "en": ("Windows", "Windows…", "Show Windows", "Open"),
    "pt": ("Janelas", "Janelas…", "Mostrar Janelas", "Abertas"),
    "it": ("Finestre", "Finestre…", "Mostra Finestre", "Aperte"),
    # the 7 languages of front 05 (glossary of the orchestrator's note 22/11 10:20)
    "es": ("Ventanas", "Ventanas…", "Mostrar ventanas", "Abiertas"),
    "fr": ("Fenêtres", "Fenêtres…", "Afficher les fenêtres", "Ouvertes"),
    "de": ("Fenster", "Fenster…", "Fenster anzeigen", "Geöffnet"),
    "ja": ("ウィンドウ", "ウィンドウ…", "ウィンドウを表示", "開いている"),
    "zh": ("窗口", "窗口…", "显示窗口", "已打开"),
    "ko": ("창", "창…", "창 보기", "열린 창"),
    "ru": ("Окна", "Окна…", "Показать окна", "Открытые"),
}
OLD = ("Timeline", "Linha do Tempo", "Cronologia", "Línea de tiempo", "Chronologie", "Zeitleiste",
       "タイムライン", "时间线", "타임라인", "Хронология", "Лента времени")


def visible_texts(w) -> list:
    out = [w.windowTitle()]
    for cls in (QLabel, QAbstractButton):
        out += [x.text() for x in w.findChildren(cls)]
    return [t for t in out if t]


# "Cronologia degli appunti" is the clipboard history in it, not the section (note 09:20: keep it)
KEEP = ("cronologia degli appunti",)


def old_names(texts) -> list:
    return [t for t in texts if any(o.lower() in t.lower() for o in OLD)
            and not any(k in t.lower() for k in KEEP)]


class NomeJanelasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n.install("en")

    def make(self):
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        link = LinkState(peers=[Peer("Meu Mac", "macOS", "right", True)], cursor_on="Meu Mac")
        w = NativeSettingsWindow(link, accent="#007aff", system_dark=lambda: False)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_names_in_every_language(self):
        from nativo import texts, tokens, tray_menu
        from nativo.timeline_view import chip_text

        self.assertEqual(set(EXPECTED), set(i18n.LANGUAGES))  # all 10, none forgotten
        for code, (section, tray, button, chip) in EXPECTED.items():
            with self.subTest(code=code):
                i18n.install(code)
                w = self.make()
                self.assertEqual(w.items["timeline"].label.text(), section)
                w.show_page("timeline")
                self.assertEqual(w.title.text(), section)
                shown = visible_texts(w)
                self.assertIn(button, shown)
                self.assertEqual(old_names(shown), [])
                m = tray_menu.build_tray_menu(tokens.palette(False, None))
                self.assertEqual(m.actions_by_id["timeline"].text(), tray)
                self.assertEqual(chip_text("windows"), chip)
                self.assertNotEqual(chip_text("windows"), texts.windows_section())  # never repeats the section
        # the OS name keeps its own msgid: the section did not translate "Windows" the platform
        i18n.install("pt")
        self.assertEqual(i18n.tr("Windows"), "Windows")

    def test_overview_row_uses_the_new_name(self):
        i18n.install("pt")
        w = self.make()
        w.show_page("overview")
        self.assertEqual(w.title.text(), "Visão Geral")
        self.assertIn("Janelas", visible_texts(w))
        # section nouns carry context "section": the Capture page is "Captura", not the verb "Capturar"
        w.show_page("capture")
        self.assertEqual(w.title.text(), "Captura")
        self.assertEqual(w.items["capture"].label.text(), "Captura")

    def test_old_name_detector_bites(self):
        """Positive control: a planted "Linha do Tempo" label is caught by the same rule."""
        i18n.install("pt")
        w = self.make()
        planted = QLabel("Linha do Tempo", w)
        planted.show()
        self.assertEqual(old_names(visible_texts(w)), ["Linha do Tempo"])
        # the clipboard-history exemption does not let the it section name through
        self.assertEqual(old_names(["Cronologia", "Conserva la cronologia degli appunti"]), ["Cronologia"])

    def test_ids_unchanged(self):
        from nativo import tokens, tray_menu

        self.assertIn("timeline", [x[0] for x in tokens.SIDEBAR if x])
        self.assertIn("timeline", [x[0] for x in tray_menu.TRAY_ITEMS if x])


if __name__ == "__main__":
    unittest.main()
