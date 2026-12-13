"""No text of the native settings window is cut, in all 10 languages, at the compact 900x640.

Measured with real fonts (QT_QPA_PLATFORM=windows: Segoe UI Variable, CJK fallback); offscreen has
no font families on this PC and would measure nothing. en/pt/it come from this branch's catalogues;
de/es/fr/ja/ko/ru/zh from front 05's .po merged (in a temp dir) with this front's fragment
(locales/frente02-nativo). The 200 px sidebar cuts "Appearance and Language" (157 > 140 px, MEDIDO)
and "Verbunden mit Meu Mac": those labels end in "…" as on the Mac, tooltip = the whole text.
"""
import gettext
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QScrollArea

from core import i18n

ROOT = Path(__file__).resolve().parents[2]
FRONT05 = ROOT.parent / "beamer-redesign-05-i18n" / "locales"
CODES = ("en", "pt", "it", "de", "es", "fr", "ru", "ja", "ko", "zh")
spec = importlib.util.spec_from_file_location("nativo_po_fragment", ROOT / "tools" / "nativo_po_fragment.py")
frag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frag)


def catalogue(code, tmp):
    if code == "en":
        return gettext.NullTranslations()
    own = ROOT / "locales" / f"{code}.po"
    path = Path(tmp) / f"{code}.po"
    shutil.copyfile(own if own.is_file() else FRONT05 / f"{code}.po", path)
    fragment = ROOT / "locales" / "frente02-nativo" / f"{code}.po"
    if fragment.is_file():  # pt too: shared strings the native UI uses that this branch's pt.po leaves empty
        frag.merge(str(fragment), str(path))
    entries = i18n.parse_po(path.read_text(encoding="utf-8"))
    return gettext.GNUTranslations(io.BytesIO(i18n._mo_bytes(entries)))


def cut_texts(w):
    """Plain one-line labels/buttons whose text is wider than the room they got, and any sideways scroll."""
    from nativo.settings_window import ThemeThumb
    from nativo.widgets import ElidedLabel

    out = []
    for lab in w.findChildren(QLabel) + w.findChildren(QAbstractButton):
        txt = lab.text() if lab.isVisible() else ""
        if (not txt or "<" in txt or isinstance(lab, (ElidedLabel, ThemeThumb))
                or (isinstance(lab, QLabel) and lab.wordWrap())):
            continue
        pad = 16 if isinstance(lab, QAbstractButton) else 0
        if lab.fontMetrics().horizontalAdvance(txt.replace("&", "")) > lab.contentsRect().width() - pad + 1:
            out.append(txt)
    out += ["hscroll:" + sa.objectName() for sa in w.findChildren(QScrollArea)
            if sa.isVisible() and sa.horizontalScrollBar().maximum() > 0]
    return out


@unittest.skipUnless(FRONT05.is_dir(), "front 05's worktree (de/es/fr/ja/ko/ru/zh .po) missing")
class TextsFitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if QGuiApplication.platformName() != "windows":
            raise unittest.SkipTest("needs real fonts: QT_QPA_PLATFORM=windows")
        cls.tmp = tempfile.mkdtemp()

    def tearDown(self):
        i18n.install("en")

    def window(self, code):
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        i18n._translations, i18n._language = catalogue(code, self.tmp), code
        link = LinkState(peers=[Peer("Meu Mac", "macOS", "right", True)], cursor_on="Meu Mac")
        w = NativeSettingsWindow(link, accent="#007aff", system_dark=lambda: False)
        w.resize(900, 640)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_nothing_cut_in_ten_languages(self):
        from nativo import tokens
        from nativo.widgets import ElidedLabel

        for code in CODES:
            with self.subTest(code=code):
                w = self.window(code)
                for pid in [x[0] for x in tokens.SIDEBAR if x]:
                    w.show_page(pid)
                    self.app.processEvents()
                    self.assertEqual([], cut_texts(w), pid)
                for lab in w.findChildren(ElidedLabel):  # cut ones say the whole text
                    self.assertEqual(lab.toolTip(), lab.text() if lab.is_elided() else "")
                w.close()

    def test_long_sidebar_name_ends_in_ellipsis(self):
        w = self.window("de")
        item = w.items["appearance"]
        self.assertEqual("Erscheinungsbild und Sprache", item.label.text())  # text() stays whole
        self.assertTrue(item.label.is_elided())
        self.assertTrue(item.label.shown_text().endswith("…"))
        self.assertEqual("Erscheinungsbild und Sprache", item.label.toolTip())
        self.assertEqual("Erscheinungsbild und Sprache", item.accessibleName())
        self.assertEqual(200, w.sidebar.width())  # the fix did not widen the sidebar

    def test_detector_bites(self):
        """Positive control: a plain label too narrow for its text is caught."""
        w = self.window("en")
        planted = QLabel("A label far too long for forty pixels", w.content if hasattr(w, "content") else w)
        planted.setFixedWidth(40)
        planted.show()
        self.app.processEvents()
        self.assertIn("A label far too long for forty pixels", cut_texts(w))

    def test_elided_label_paints_like_a_label(self):
        """Same text that fits: ElidedLabel's pixels = QLabel's (stylesheet colour and font kept)."""
        from nativo import tokens
        from nativo.widgets import _label

        w = self.window("en")
        a, b = _label("Overview", elide=True), _label("Overview")
        for lab in (a, b):
            lab.setParent(w.sidebar)
            lab.setFixedSize(140, tokens.ITEM_H)
            lab.show()
        self.app.processEvents()
        self.assertFalse(a.is_elided())
        self.assertEqual(a.grab().toImage(), b.grab().toImage())
        a.setText("Overview " * 6)  # and it does cut, with the tooltip
        self.app.processEvents()
        self.assertNotEqual(a.grab().toImage(), b.grab().toImage())
        self.assertEqual("Overview " * 6, a.toolTip())


if __name__ == "__main__":
    unittest.main()
