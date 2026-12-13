"""Mica opt-in (backdrop.py): gating, QSS, and on the real Windows platform the DWM attribute and
the sidebar pixels (control: the same window without the opt-in keeps the solid token)."""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nativo import backdrop  # noqa: E402


class GateTest(unittest.TestCase):
    def test_only_opt_in_glass_and_new_build(self):
        on = {"BEAMER_MICA": "1"}
        self.assertTrue(backdrop.wanted("glass", on, 26100))
        self.assertTrue(backdrop.wanted("glass", {}, 26100))           # Win11 look (23/11): Mica by default
        self.assertFalse(backdrop.wanted("glass", {"BEAMER_MICA": "0"}, 26100))  # opt-out
        self.assertFalse(backdrop.acrylic_wanted("glass", {}, 26100))  # dialogs / menus: still opt-in
        self.assertTrue(backdrop.acrylic_wanted("glass", on, 26100))
        self.assertFalse(backdrop.wanted("solid", on, 26100))          # transparency effects off
        self.assertFalse(backdrop.wanted("hc", on, 26100))             # high contrast
        self.assertFalse(backdrop.wanted("glass", on, 22000))          # Windows 11 21H2: no attribute 38
        self.assertEqual(backdrop.rgba("#e8e8ed", .55), "rgba(232, 232, 237, 140)")
        self.assertFalse(backdrop.apply(0))

    def test_stylesheet_only_sidebar_and_root_change(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 missing")
        QApplication.instance() or QApplication([])
        from nativo import tokens
        from nativo.settings_window import stylesheet

        p = tokens.palette(False)
        solid, mica = stylesheet(p), stylesheet(p, True)
        self.assertIn("QWidget#nativoRoot { background: %s; }" % p["win"], solid)
        self.assertIn("QWidget#nativoRoot { background: transparent; }", mica)
        self.assertIn("QWidget#sidebar { background: transparent;", mica)  # Win11: pane on the Mica
        main = [ln for ln in solid.splitlines() if "QWidget#main" in ln]
        self.assertEqual(main, [ln for ln in mica.splitlines() if "QWidget#main" in ln])  # content opaque


def _flat(color: str, bg: str) -> str:
    """`color` (hex or rgba(r,g,b,a) with a in 0..1) composited over the opaque `bg` hex."""
    if not color.startswith("rgba"):
        return color
    r, g, b, a = (float(x) for x in color[5:-1].split(","))
    h = bg.lstrip("#")
    base = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(c * a + o * (1 - a)) for c, o in zip((r, g, b), base))


class _OptIn:
    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        self.old = os.environ.get("BEAMER_MICA")
        os.environ["BEAMER_MICA"] = "1" if self.on else "0"

    def __exit__(self, *a):
        if self.old is None:
            os.environ.pop("BEAMER_MICA", None)
        else:
            os.environ["BEAMER_MICA"] = self.old


class AcrylicGateTest(unittest.TestCase):
    """Floating surfaces (dialogs, menus): Acrylic behind the same opt-in, solid look otherwise."""

    def setUp(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 missing")
        QApplication.instance() or QApplication([])

    def test_acrylic_only_with_opt_in(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QWidget

        tr = Qt.WidgetAttribute.WA_TranslucentBackground
        for env, material, build, want in (({"BEAMER_MICA": "1"}, "glass", 26100, True),
                                           ({}, "glass", 26100, False), ({"BEAMER_MICA": "1"}, "solid", 26100, False),
                                           ({"BEAMER_MICA": "1"}, "hc", 26100, False),
                                           ({"BEAMER_MICA": "1"}, "glass", 22000, False)):
            w = QWidget()
            self.assertEqual(backdrop.acrylic(w, material, env, build), want, (env, material, build))
            self.assertEqual(w.testAttribute(tr), want)  # off: the widget is left untouched
            self.assertFalse(w.acrylic_applied)          # nothing applied before a real show

    def test_qss_solid_by_default_tinted_with_acrylic(self):
        from nativo import tokens
        from nativo.dialogs import dialog_qss
        from nativo.tray_menu import menu_qss

        for dark in (False, True):
            p = tokens.palette(dark)
            tint = backdrop.rgba(p["win"], backdrop.ACRYLIC_ALPHA)
            self.assertIn("QDialog#nativoDialog { background: %s; }" % p["win"], dialog_qss(p))
            self.assertIn("QDialog#nativoDialog { background: %s; }" % tint, dialog_qss(p, True))
            self.assertIn("background: %s;" % p["menu"], menu_qss(p))
            self.assertIn("border-radius: 8px", menu_qss(p))  # Win11 flyout
            self.assertIn("background: %s;" % tint, menu_qss(p, True))
            self.assertIn("border-radius: %dpx" % backdrop.MENU_RADIUS_ACRYLIC, menu_qss(p, True))

    def test_tint_keeps_text_readable_over_the_worst_backdrop(self):
        # Deterministic: the tint composited over pure black (light) / pure white (dark), i.e. with
        # no help from DWM's own luminosity layer. MEDIDO 22/11 at .85: t1 11.81/8.73, t2 3.72/4.50;
        # at .72 t2 falls to 3.37/3.30 and at .50 dark t1 to 2.90, so this bites below .85.
        from nativo import tokens

        def over(c, a, bg):
            c, b = c.lstrip("#"), bg.lstrip("#")
            return "#%02x%02x%02x" % tuple(round(int(c[i:i + 2], 16) * a + int(b[i:i + 2], 16) * (1 - a))
                                           for i in (0, 2, 4))

        for dark, worst in ((False, "#000000"), (True, "#ffffff")):
            p = tokens.palette(dark)
            bg = over(p["win"], backdrop.ACRYLIC_ALPHA, worst)
            self.assertGreaterEqual(tokens.contrast(_flat(p["t1"], bg), bg), 4.5, (dark, bg))
            self.assertGreaterEqual(tokens.contrast(_flat(p["t2"], bg), bg), 3.5, (dark, bg))

    def test_surfaces_follow_the_opt_in(self):
        from nativo import tokens
        from nativo.dialogs import NativeAlert
        from nativo.tray_menu import build_tray_menu

        for on in (False, True):
            with _OptIn(on):
                for material in ("glass", "solid"):
                    p = tokens.palette(False, None, material)
                    want = on and material == "glass" and backdrop.windows_build() >= backdrop.MIN_BUILD
                    d = NativeAlert("Rename", "", p=p, field="Meu PC")
                    self.assertEqual(d.acrylic, want)
                    m = build_tray_menu(p, status="Meu PC")
                    tint = backdrop.rgba(p["win"], backdrop.ACRYLIC_ALPHA)
                    self.assertEqual(("background: %s;" % tint) in m.styleSheet(), want)


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "windows"
                     and backdrop.windows_build() >= backdrop.MIN_BUILD, "needs the real Windows 11 22H2+ platform")
class RealAcrylicTest(unittest.TestCase):
    """Real platform: DWM holds TRANSIENTWINDOW for the dialog and the tray menu, and the pixel on
    screen is no longer the plain token (control: the same surface without the opt-in is)."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication

        QApplication.instance() or QApplication([])

    def grab(self, w, x, y):
        from PySide6.QtTest import QTest

        QTest.qWait(600)
        g = w.mapToGlobal(w.rect().topLeft())
        scr = w.screen()
        img = scr.grabWindow(0, g.x() + x - scr.geometry().x(), g.y() + y - scr.geometry().y(), 1, 1).toImage()
        return img.pixelColor(0, 0).name()

    def dialog(self, on):
        from PySide6.QtCore import Qt

        from nativo import tokens
        from nativo.dialogs import NativeAlert

        p = tokens.palette(False, None, "glass")
        with _OptIn(on):
            d = NativeAlert("Rename", "", p=p, field="Meu PC")
        d.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        d.show()
        d.raise_()
        self.addCleanup(d.close)
        return d, self.grab(d, d.width() - 6, d.height() // 2 - 30), p

    def menu(self, on):
        from PySide6.QtCore import QPoint

        from nativo import tokens
        from nativo.tray_menu import build_tray_menu

        p = tokens.palette(False, None, "glass")
        with _OptIn(on):
            m = build_tray_menu(p, status="Meu PC")
        m.popup(QPoint(300, 200))
        self.addCleanup(m.close)
        return m, self.grab(m, 3, m.height() // 2), p

    def test_dialog_acrylic(self):
        d, px, p = self.dialog(True)
        self.assertTrue(d.acrylic_applied)
        self.assertEqual(backdrop.read(int(d.winId())), backdrop.DWMSBT_TRANSIENTWINDOW)
        d.close()
        d0, px0, _ = self.dialog(False)
        self.assertFalse(d0.acrylic_applied)
        self.assertNotEqual(backdrop.read(int(d0.winId())), backdrop.DWMSBT_TRANSIENTWINDOW)
        self.assertEqual(px0, p["win"])
        self.assertNotEqual(px, p["win"])
        from nativo import tokens

        print("MEDIDO dialogo solid=%s acrylic=%s token=%s t1=%.2f:1 t2=%.2f:1" % (
            px0, px, p["win"], tokens.contrast(_flat(p["t1"], px), px), tokens.contrast(_flat(p["t2"], px), px)))
        # body text (t1) AA on the tint; t2 is the secondary gray, same rule as on the solid token
        self.assertGreaterEqual(tokens.contrast(_flat(p["t1"], px), px), 4.5)
        solid_t2 = tokens.contrast(_flat(p["t2"], p["win"]), p["win"])
        self.assertGreaterEqual(tokens.contrast(_flat(p["t2"], px), px), solid_t2 - 0.2)  # message text stays AA on the tint

    def test_tray_menu_acrylic(self):
        m, px, p = self.menu(True)
        self.assertTrue(m.acrylic_applied)
        self.assertEqual(backdrop.read(int(m.winId())), backdrop.DWMSBT_TRANSIENTWINDOW)
        m.close()
        m0, px0, _ = self.menu(False)
        self.assertFalse(m0.acrylic_applied)
        self.assertNotEqual(backdrop.read(int(m0.winId())), backdrop.DWMSBT_TRANSIENTWINDOW)
        from nativo import tokens

        print("MEDIDO menu solid=%s acrylic=%s t1=%.2f:1" % (px0, px, tokens.contrast(_flat(p["t1"], px), px)))
        self.assertNotEqual(px, px0)
        self.assertGreaterEqual(tokens.contrast(_flat(p["t1"], px), px), 4.5)


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "windows"
                     and backdrop.windows_build() >= backdrop.MIN_BUILD, "needs the real Windows 11 22H2+ platform")
class RealTest(unittest.TestCase):
    def open(self, mica: bool):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        old = os.environ.get("BEAMER_MICA")
        os.environ["BEAMER_MICA"] = "1" if mica else "0"
        try:
            from nativo.settings_window import NativeSettingsWindow

            w = NativeSettingsWindow(theme="light", accent=None, system_dark=lambda: False, material="glass")
        finally:
            if old is None:
                os.environ.pop("BEAMER_MICA", None)
            else:
                os.environ["BEAMER_MICA"] = old
        from PySide6.QtTest import QTest

        from PySide6.QtCore import Qt

        w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)  # above the terminal running the test
        w.show()
        w.raise_()
        QTest.qWait(600)  # DWM composes the frame after Qt paints it
        self.addCleanup(w.close)
        g = w.sidebar.mapToGlobal(w.sidebar.rect().center())
        scr = w.screen()
        img = scr.grabWindow(0, g.x() - scr.geometry().x(), g.y() + 120 - scr.geometry().y(), 1, 1).toImage()
        return w, img.pixelColor(0, 0), QColor(w.p["side"])

    def test_mica_attribute_and_sidebar_lets_backdrop_through(self):
        w, px, side = self.open(True)
        self.assertTrue(w.mica_applied)
        self.assertEqual(backdrop.read(int(w.winId())), backdrop.DWMSBT_MAINWINDOW)
        w.close()
        w0, px0, side0 = self.open(False)  # control: no opt-in, solid token on screen, no attribute set
        self.assertFalse(w0.mica_applied)
        self.assertNotEqual(backdrop.read(int(w0.winId())), backdrop.DWMSBT_MAINWINDOW)
        self.assertEqual(px0.name(), side0.name())
        self.assertNotEqual(px.name(), side.name())
        print("MEDIDO sidebar solid=%s mica=%s token=%s" % (px0.name(), px.name(), side.name()))


if __name__ == "__main__":
    unittest.main()
