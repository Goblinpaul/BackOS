"""GlassButton / glass keycaps (SPEC-NATIVO "Botões de vidro padronizados", 22/11 06:25), offscreen.

Measures geometry on the real widgets, the action row inside the card, the AA table, the states
and the solid / high-contrast fallbacks by pixels. Each ruler proves first that it bites on a
planted deviation (positive control).
"""

import os
import re
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None


def button_deviations(buttons, tokens):
    """[(text, what, got, want)] for every GlassButton off the SPEC geometry (tolerance 0 / 1 px)."""
    out = []
    for b in buttons:
        if b.height() != tokens.BTN_H:
            out.append((b.text(), "height", b.height(), tokens.BTN_H))
        want_w = b.fontMetrics().horizontalAdvance(b.text()) + 2 * tokens.BTN_PAD
        if getattr(b, "glyph", None):
            want_w += tokens.BTN_ICON + tokens.BTN_ICON_GAP
        if getattr(b, "trailing_glyph", None):
            want_w += tokens.BTN_ICON + tokens.BTN_ICON_GAP
        if abs(b.width() - want_w) > 1:
            out.append((b.text(), "padding", b.width(), want_w))
        f = b.font()
        if f.pixelSize() != tokens.BTN_FONT or f.weight() != f.Weight.Normal:
            out.append((b.text(), "font", (f.pixelSize(), int(f.weight())), (14, 400)))
    return out


@unittest.skipIf(QApplication is None, "PySide6 missing")
class GlassTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from nativo import glass, style, tokens
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        style.init_fonts()
        cls.glass, cls.style, cls.tokens = glass, style, tokens
        cls.W, cls.Link, cls.Peer = NativeSettingsWindow, LinkState, Peer
        # Other modules leave the legacy app-wide sheet (theme.apply_stylesheet) on the shared
        # QApplication; it repaints the bare host in render() and hides the shadow/disabled pixels.
        # In the app the buttons sit inside the native window, whose own sheet wins, so the glass
        # ruler measures with no app sheet and gives back whatever was there. Swapped once per
        # class: every app.setStyleSheet repolishes every live widget, including windows other
        # modules left behind, and doing it twice per test crashed the suite with glass run last.
        cls.previous_sheet = cls.app.styleSheet()
        if cls.previous_sheet:
            cls.app.setStyleSheet("")

    @classmethod
    def tearDownClass(cls):
        if cls.previous_sheet and cls.app.styleSheet() != cls.previous_sheet:
            cls.app.setStyleSheet(cls.previous_sheet)

    def setUp(self):
        if self.app.styleSheet():  # only a test that planted a sheet pays the repolish
            self.app.setStyleSheet("")

    def test_a_leaked_app_sheet_does_not_reach_the_ruler(self):
        # win_app/theme.py by path: in a full discover another module may have put the repo root
        # (whose theme.py is the Mac one, AppKit) ahead of win_app on sys.path
        import importlib.util
        from pathlib import Path

        spec = importlib.util.spec_from_file_location("win_theme", Path(__file__).resolve().parents[1] / "theme.py")
        theme = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(theme)

        self.app.setStyleSheet(theme.stylesheet())
        self.setUp()  # what every test gets: the leak is cleared before measuring
        self.assertEqual(self.app.styleSheet(), "")
        self.test_states()
        self.test_solid_and_high_contrast_fallbacks()

    def test_a_clean_test_does_not_repolish_the_whole_app(self):
        from unittest import mock

        real = self.app.setStyleSheet
        with mock.patch.object(self.app, "setStyleSheet", side_effect=real) as spy:
            self.setUp()
            self.test_states()
            w = self.window()
            self._destroy(w)
        self.assertEqual(spy.call_count, 0)
        # positive control: a planted sheet is swapped, and only once
        real("QWidget { color: red; }")
        with mock.patch.object(self.app, "setStyleSheet", side_effect=real) as spy:
            self.setUp()
            self.setUp()
        self.assertEqual(spy.call_count, 1)
        self.assertEqual(self.app.styleSheet(), "")

    def test_a_closed_window_is_gone_not_hidden(self):
        from shiboken6 import Shiboken

        w = self.window()
        self._destroy(w)
        self.assertFalse(Shiboken.isValid(w))
        # positive control: close() alone leaves it alive among the top-level widgets
        v = self.W(self.Link(peers=[], this_name="PC"), accent="#8e3aa7", system_dark=lambda: False)
        v.show()
        v.close()
        self.assertTrue(Shiboken.isValid(v))
        self.assertIn(v, self.app.topLevelWidgets())
        self._destroy(v)

    def window(self, dark=False, material="glass"):
        link = self.Link(peers=[self.Peer("Meu Mac", "macOS", "right", True)], this_name="Meu PC")
        w = self.W(link, accent="#8e3aa7", system_dark=lambda: dark, material=material)
        w.resize(1020, 720)
        w.show()
        self.app.processEvents()
        self.addCleanup(self._destroy, w)
        return w

    def _destroy(self, w):
        # deleteLater alone never runs without an event loop; flush it so windows do not pile up
        from PySide6.QtCore import QCoreApplication, QEvent
        from shiboken6 import Shiboken

        if not Shiboken.isValid(w):
            return
        w.close()
        w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    # ---------------------------------------------------------------- geometry
    def test_every_button_is_the_glass_button(self):
        from nativo.glass import GlassButton, GlassKeycaps
        from nativo.widgets import PopupButton

        for dark in (False, True):
            w = self.window(dark)
            seen = 0
            for pid in w.pages:
                w.show_page(pid)
                self.app.processEvents()
                bs = [b for b in w.findChildren(GlassButton) if b.isVisible()]
                seen += len(bs)
                self.assertEqual(button_deviations(bs, self.tokens), [], pid)
                for k in [k for k in w.findChildren(GlassKeycaps) if k.isVisible()]:
                    self.assertEqual(k.height(), 22)
                    rects = list(k.key_rects())
                    self.assertTrue(all(r.width() >= 22 for r in rects))
                    for a, b in zip(rects, rects[1:]):
                        self.assertEqual(b.left() - a.right(), 4)
                for pop in [p for p in w.findChildren(PopupButton) if p.isVisible()]:
                    self.assertEqual(pop.height(), 32)
            self.assertGreaterEqual(seen, 4)  # Enter Code, Pair Nearby, Rename, Show Windows
        # positive control: a 24 px button with 11 px padding is caught twice (Win11: 32 px, padding 12)
        bad = GlassButton("Rename…")
        bad.setFixedHeight(24)
        bad.setFixedWidth(bad.fontMetrics().horizontalAdvance("Rename…") + 22)
        self.assertEqual({d[1] for d in button_deviations([bad], self.tokens)}, {"height", "padding"})

    def test_pair_actions_under_the_cards(self):
        from PySide6.QtCore import QPoint
        from nativo.widgets import Foot, Group

        w = self.window()
        w.show_page("overview")
        self.app.processEvents()
        foot = w.pair_foot
        self.assertIsInstance(foot, Foot)
        card = foot.parentWidget()
        self.assertIsInstance(card, Group)
        self.assertIs(card.rows[-1], foot)
        self.assertEqual(foot.height(), 40)
        # Win11: the actions stand on the page under the cards (no card behind them), right-aligned
        self.assertNotIn(foot.geometry(), [r.toRect() for r in card.card_rects()])
        a, b = foot.buttons
        right = b.mapTo(card, QPoint(b.width(), 0)).x()
        bottom = b.mapTo(card, QPoint(0, b.height())).y()
        self.assertEqual(right, card.width())
        self.assertEqual(bottom, card.height() - 4)
        self.assertEqual(b.mapTo(card, QPoint(0, 0)).x() - a.mapTo(card, QPoint(a.width(), 0)).x(), 8)
        # no button sits loose between cards: every visible one has a card (Group) ancestor
        from nativo.glass import GlassButton
        for btn in [x for x in w.findChildren(GlassButton) if x.isVisible()]:
            p = btn.parentWidget()
            while p is not None and not isinstance(p, Group):
                p = p.parentWidget()
            self.assertIsNotNone(p, btn.text())

    # ---------------------------------------------------------------- tokens / contrast
    def test_no_loose_color_in_the_component(self):
        import inspect

        src = inspect.getsource(self.glass)
        loose = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", src)
        self.assertEqual(loose, [])
        self.assertTrue(re.findall(r"#[0-9a-fA-F]{6}", "x = '#8e3aa7'"))  # the regex bites

    def test_text_contrast_is_aa(self):
        import os
        from unittest import mock

        t = self.tokens

        def over(c, bg):  # rgba text composited on the card, for the contrast math
            q, g = self.style.qcolor(c), self.style.qcolor(bg)
            a = q.alphaF()
            return "#%02x%02x%02x" % tuple(round(x * a + y * (1 - a)) for x, y in
                                          ((q.red(), g.red()), (q.green(), g.green()), (q.blue(), g.blue())))

        for dark in (False, True):
            for accent in ("#8e3aa7", "#0078d4", "#ffb900", "#00cc6a", "#e3e3e3", None):
                p = t.palette(dark, accent)
                # the mockup blue on any OS accent (22/11 06:48), its own text color
                self.assertEqual(p["accent"], t.ACCENT_FALLBACK[dark], (dark, accent))
                self.assertEqual(p["pri_text"], t.ACCENT_TEXT_ON[dark])
                self.assertGreaterEqual(t.contrast(p["pri"], p["pri_text"]), 4.5, (dark, accent))
                self.assertGreaterEqual(t.contrast(p["acctxt"], p["group"]), 4.5, (dark, accent))
                self.assertGreaterEqual(t.contrast(p["accent"], p["group"]), 3.0, (dark, accent))
            with mock.patch.dict(os.environ, {"BEAMER_DESTAQUE": "sistema"}):
                for accent in ("#8e3aa7", "#ffb900", "#00cc6a", "#e3e3e3"):
                    p = t.palette(dark, accent)
                    self.assertNotEqual(p["accent"], t.ACCENT_FALLBACK[dark], accent)
                    self.assertGreaterEqual(t.contrast(p["accent"], p["group"]), 3.0, (dark, accent))
                    self.assertGreaterEqual(t.contrast(p["pri"], p["pri_text"]), 3.0, (dark, accent))
            for role in ("t1", "t2"):
                p = t.palette(dark)
                self.assertGreaterEqual(t.contrast(over(p[role], p["group"]), p["group"]), 4.5, (dark, role))
                self.assertGreaterEqual(t.contrast(over(p[role], p["win"]), p["win"]), 4.5, (dark, role))
        self.assertEqual((t.palette(True)["pri"], t.palette(False)["pri"]), ("#4cc2ff", "#0067c0"))
        self.assertAlmostEqual(t.contrast("#4cc2ff", "#001a33"), 8.76, delta=.05)
        self.assertAlmostEqual(t.contrast("#0067c0", "#ffffff"), 5.67, delta=.05)
        # control: white on #4CC2FF fails AA (why the dark primary has dark text)
        self.assertLess(t.contrast("#4cc2ff", "#ffffff"), 4.5)
        self.assertTrue(t.is_blue("#0078d4"))
        for c in ("#8e3aa7", "#e3008c", "#00b7c3", "#69797e"):
            self.assertFalse(t.is_blue(c), c)

    # ---------------------------------------------------------------- pixels
    def render(self, dark=False, material="glass", variant="secondary", enabled=True, down=False,
               focus_reason=None):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QWidget
        from nativo.widgets import Button

        p = self.tokens.palette(dark, "#8e3aa7", material)
        host = QWidget()
        host.setAutoFillBackground(True)
        pal = host.palette()
        pal.setColor(host.backgroundRole(), self.style.qcolor(p["group"]))
        host.setPalette(pal)
        host.resize(220, 64)
        b = Button("Pair Nearby…", variant=variant)
        b.setParent(host)
        b.move(24, 18)
        b.resize(b.sizeHint())
        b.setEnabled(enabled)
        b.set_palette(p)
        host.show()
        self.app.processEvents()
        if down:
            b.setDown(True)
        if focus_reason is not None:
            # offscreen windows never become active, so deliver the focus event itself
            from PySide6.QtCore import QEvent
            from PySide6.QtGui import QFocusEvent

            QApplication.sendEvent(b, QFocusEvent(QEvent.Type.FocusIn, focus_reason))
            self.app.processEvents()
        img = host.grab().toImage()
        b.kbd_at_grab = b.kbd_focus
        host.close()
        return img, b, p

    def px(self, img, x, y):
        c = img.pixelColor(x, y)
        return c.red(), c.green(), c.blue()

    def test_solid_and_high_contrast_fallbacks(self):
        t = self.tokens
        for dark in (False, True):
            img, b, p = self.render(dark, "solid")
            cx, cy = 24 + 5, 18 + 16  # inside the 12 px padding, clear of the text
            self.assertEqual("#%02x%02x%02x" % self.px(img, cx, cy), t.GLASS[dark]["solid"])
            g_img, _, _ = self.render(dark, "glass")
            # Fluent: the 1 px darker bottom stroke (ControlElevationBorder); solid has none
            self.assertNotEqual(self.px(g_img, cx, 18 + 4), self.px(g_img, cx, 18 + 31))
            self.assertEqual(self.px(img, cx, 18 + 4), self.px(img, cx, 18 + 24))  # solid: flat
            h_img, _, hp = self.render(dark, "hc")
            self.assertEqual("#%02x%02x%02x" % self.px(h_img, cx, cy), hp["hc"]["face"])
            self.assertEqual("#%02x%02x%02x" % self.px(h_img, cx, 18), hp["hc"]["border"])
            # hairline shadow only on glass: just under the button
            below = (cx, 18 + 32)
            self.assertNotEqual(self.px(g_img, *below), self.px(img, *below))
            self.assertEqual("#%02x%02x%02x" % self.px(img, *below), p["group"])

    def test_states(self):
        cx, cy = 24 + 5, 18 + 16
        base, _, p = self.render()
        down, _, _ = self.render(down=True)
        self.assertLess(sum(self.px(down, cx, cy)), sum(self.px(base, cx, cy)))  # brightness x0.92
        dis, _, _ = self.render(enabled=False)
        bg = self.style.qcolor(p["group"])
        d = self.px(dis, cx, cy)
        self.assertLess(abs(d[0] - bg.red()) + abs(d[2] - bg.blue()),
                        abs(self.px(base, cx, cy)[0] - bg.red()) + abs(self.px(base, cx, cy)[2] - bg.blue()) + 1)
        pri, _, _ = self.render(variant="primary")
        r, g, b = self.px(pri, cx, cy)
        self.assertGreater(b, r)  # Win11 blue #0067C0 (never the purple OS accent)
        self.assertGreater(b, g)

    def test_focus_ring_only_from_keyboard(self):
        from PySide6.QtCore import Qt

        ring_at = (24 + 40, 18 - 2)  # 1 px away + inside the 2 px ring
        plain, _, _ = self.render()
        kbd, b, _ = self.render(focus_reason=Qt.FocusReason.TabFocusReason)
        self.assertTrue(b.kbd_at_grab)
        self.assertNotEqual(self.px(kbd, *ring_at), self.px(plain, *ring_at))
        mouse, b2, _ = self.render(focus_reason=Qt.FocusReason.MouseFocusReason)
        self.assertFalse(b2.kbd_at_grab)


if __name__ == "__main__":
    unittest.main()
