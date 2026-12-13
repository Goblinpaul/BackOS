"""nativo settings window (Windows 11 Settings look, 23/11 14:27), offscreen with synthetic data."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 missing")
class NativoUiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        cls.W, cls.Link, cls.Peer = NativeSettingsWindow, LinkState, Peer

    def make(self, **kw):
        link = self.Link(peers=[self.Peer("Mac Studio", "macOS", "right", True)], cursor_on="Mac Studio")
        w = self.W(link, accent="#8e3aa7", system_dark=lambda: False, **kw)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_geometry_matches_win11_mockups(self):
        from nativo import tokens
        from nativo.widgets import Row, Switch

        w = self.make()
        self.assertEqual((w.width(), w.height()), (1000, 720))
        self.assertEqual(w.sidebar.width(), tokens.SIDEBAR_W)
        self.assertEqual(tokens.SIDEBAR_W, 280)
        self.assertEqual(w.titlebar.height(), 48)
        for pid in w.pages:
            w.show_page(pid)
            self.app.processEvents()
            rows = w.pages[pid].findChildren(Row)
            self.assertTrue(rows, pid)
            self.assertGreaterEqual(min(r.height() for r in rows), 56, pid)
            for s in w.pages[pid].findChildren(Switch):
                self.assertEqual(s.height(), 20)
                self.assertEqual((s.track_rect().width(), s.track_rect().height()), (40, 20))
        f = w.title.font()
        self.assertEqual((f.pixelSize(), f.weight()), (28, f.Weight.DemiBold))

    def test_title_bar_logo_and_centered_name(self):
        # pedido 23/11 14:50: "a barra de cima ta sem a logo e centraliza o nome do app"
        from PySide6.QtCore import QPoint
        from nativo import widgets

        w = self.make()
        tb = w.titlebar
        self.assertIsInstance(tb.icon, widgets.BrandMark)
        self.assertEqual(tb.name.text(), "BackOS")
        left = tb.icon.mapTo(w, QPoint(0, 0)).x()
        right = tb.name.mapTo(w, QPoint(tb.name.width(), 0)).x()
        self.assertLessEqual(abs((left + right) / 2 - w.width() / 2), 2)
        self.assertTrue(tb.is_caption(w.width() / 2, 24))  # the name drags the window
        self.assertFalse(tb.is_caption(w.width() - 10, 24))  # close button
        # the search heads the NavigationView, under the profile
        self.assertIs(w.search.parentWidget(), w.sidebar)
        self.assertGreater(w.search.mapTo(w.sidebar, QPoint(0, 0)).y(), w.account.geometry().bottom() - 1)

    def test_alignment_rules_win11(self):
        """Win11 Settings metrics, measured on widget geometry: nav items 36 with the glyph column
        at x 28, page title and cards 36 from the content edge, rows 56 / 60."""
        from PySide6.QtCore import QPoint
        from nativo import tokens
        from nativo.widgets import Group, Row

        w = self.make()
        sb = w.sidebar
        at = lambda wid, ref: wid.mapTo(ref, QPoint(0, 0))  # noqa: E731
        for item in w.items.values():
            self.assertEqual(item.height(), 36)
            self.assertEqual(at(item.tile, sb).x() + item.tile.width() / 2, tokens.ICON_COL_X)
        main = w.stack.parentWidget()
        self.assertEqual(at(w.title, main).x() + w.title.contentsMargins().left(), 36)
        for pid in w.pages:
            w.show_page(pid)
            self.app.processEvents()
            for g in w.pages[pid].findChildren(Group):
                self.assertEqual(at(g, main).x(), 36, pid)
                self.assertEqual(main.width() - at(g, main).x() - g.width(), 36, pid)
            for r in w.pages[pid].findChildren(Row):
                if r.top or r.height() == tokens.ROW_TALL_H:  # hero / theme thumbnails: taller cards
                    self.assertGreaterEqual(r.height(), 64, (pid, r.title.text()))
                    continue
                self.assertIn(r.height(), (56, 60), (pid, r.title.text()))
                for t in r.trailing:
                    self.assertLessEqual(abs(at(t, r).y() + t.height() / 2 - r.height() / 2), 1, (pid, r.title.text()))
        w.show_page("appearance")
        self.app.processEvents()
        self.assertIn(tokens.ROW_TALL_H, [r.height() for r in w.pages["appearance"].findChildren(Row)])

    def test_pixels_light_and_dark(self):
        from nativo import tokens

        for theme, pal in (("light", tokens.LIGHT), ("dark", tokens.DARK)):
            w = self.make(theme=theme)
            img = w.grab().toImage()
            self.assertEqual(img.pixelColor(100, 700).name(), pal["side"], theme)  # solid fallback
            self.assertEqual(img.pixelColor(700, 5).name(), pal["win"], theme)

    def test_theme_switch_is_live(self):
        w = self.make(theme="system")
        self.assertFalse(w.dark)
        w.set_theme("dark")
        self.assertTrue(w.dark)
        self.assertEqual(w.grab().toImage().pixelColor(700, 5).name(), "#202020")  # Win11 dark

    def test_accent_is_the_mockup_blue(self):
        # 22/11 06:48 "preferi os botoes azuis" + the approved mockups: #0067C0 / #4CC2FF
        w = self.make()
        self.assertEqual(w.palette()["accent"], "#0067c0")  # given accent is purple
        w.set_theme("dark")
        self.assertEqual(w.palette()["accent"], "#4cc2ff")

    def test_brand_symbol_heads_sidebar_and_about(self):
        # BackOS (23/11): the sidebar head and the About show the icon (assets/backos/icon-1024.png)
        from nativo import dialogs, widgets

        def cyan_pixels(widget):
            img = widget.grab().toImage()
            n = 0
            for x in range(img.width()):
                for y in range(img.height()):
                    c = img.pixelColor(x, y)
                    n += c.red() < 60 and c.green() > 190 and c.blue() > 210
            return n

        self.assertIsNotNone(widgets.brand_icon_path())
        w = self.make(theme="dark")
        self.assertIsInstance(w.app_icon, widgets.BrandMark)
        self.assertGreater(cyan_pixels(w.app_icon), 0)
        box = dialogs.about("1.0", w.palette())
        self.assertIsInstance(box.icon, widgets.BrandMark)
        # control: a glyph tile of another alert has no brand cyan, so the ruler bites
        other = dialogs.save_failed("x", w.palette())
        self.assertNotIsInstance(other.icon, widgets.BrandMark)
        self.assertEqual(cyan_pixels(other.icon), 0)

    def test_language_popup_lists_automatic_and_catalogue(self):
        from core import i18n

        w = self.make()
        opts = [v for v, _ in w.language_options() if v]
        self.assertEqual(opts[0], i18n.AUTOMATIC)
        self.assertEqual(set(opts[1:]), set(i18n.LANGUAGES))
        w.set_language("pt")
        self.addCleanup(i18n.install, "en")
        self.assertEqual(w.lang_popup.current, "pt")

    def test_navigation_back_forward(self):
        w = self.make()
        w.show_page("timeline")
        w.show_page("capture")
        w.go_back()
        self.assertEqual(w.current, "timeline")
        w.go_forward()
        self.assertEqual(w.current, "capture")

    def test_sidebar_search_all_words_no_accents(self):
        w = self.make()
        w.filter_sidebar("APPEARANCE language")
        visible = [k for k, it in w.items.items() if not it.isHidden()]
        self.assertEqual(visible, ["appearance"])
        w.filter_sidebar("")
        self.assertEqual(len([1 for it in w.items.values() if not it.isHidden()]), len(w.items))


class SearchTest(unittest.TestCase):
    def test_words_any_order_no_accent_case(self):
        from nativo.search import matches

        self.assertTrue(matches("hoje captura", "Capturas de Hoje"))
        self.assertTrue(matches("acao", "Ação"))
        self.assertFalse(matches("hoje ontem", "Capturas de Hoje"))
        self.assertTrue(matches("", "x"))


class AccentTest(unittest.TestCase):
    def test_unreadable_accent_is_darkened(self):
        from nativo import tokens

        a = tokens.accessible_accent("#ffff00", False)
        self.assertGreaterEqual(tokens.contrast(a, "#ffffff"), 3.0)
        self.assertEqual(tokens.accessible_accent("#8e3aa7", False), "#8e3aa7")
        self.assertEqual(tokens.accessible_accent("bad", True), tokens.ACCENT_FALLBACK[True])


if __name__ == "__main__":
    unittest.main()
