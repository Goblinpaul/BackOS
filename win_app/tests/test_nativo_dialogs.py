"""Dialogs of the nativo UI: geometry (padding 24, buttons right aligned 8 apart), keys, render."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


def _x(w, ref):
    return w.mapTo(ref, QPoint(0, 0)).x()


class DialogsTest(unittest.TestCase):
    def setUp(self):
        self.app = _app()
        from nativo import dialogs, tokens
        self.d, self.tokens = dialogs, tokens

    def _shown(self, dlg):
        dlg.adjustSize()
        dlg.show()
        self.app.processEvents()
        return dlg

    def test_geometry_on_the_grid(self):
        for dark in (False, True):
            p = self.tokens.palette(dark, "#8e3aa7")
            for dlg in (self.d.about("1.5.21", p, portable=True), self.d.save_failed("disk full", p),
                        self.d.passphrase("Portable settings", "Type the passphrase.", p), self.d.rename("Office PC", p)):
                self._shown(dlg)
                W = dlg.width()
                self.assertEqual(W, 400)
                self.assertEqual(_x(dlg.icon, dlg), 24)
                self.assertEqual(dlg.icon.mapTo(dlg, QPoint(0, 0)).y(), 24)
                self.assertEqual(_x(dlg.title, dlg), 24 + 36 + 16)
                bs = sorted(dlg.buttons.values(), key=lambda b: _x(b, dlg))
                self.assertEqual(_x(bs[-1], dlg) + bs[-1].width(), W - 24)
                for a, b in zip(bs, bs[1:]):
                    self.assertEqual(_x(b, dlg) - (_x(a, dlg) + a.width()), 8)
                self.assertEqual(dlg.height() - (bs[0].mapTo(dlg, QPoint(0, 0)).y() + bs[0].height()), 24)
                if dlg.field is not None:
                    self.assertEqual(_x(dlg.field, dlg), 24)
                    self.assertEqual(dlg.field.width(), W - 48)
                    self.assertEqual(dlg.field.height(), 32)  # Win11 TextBox
                for b in bs:
                    self.assertEqual(b.height(), 32)  # Win11 Button (23/11 14:27)
                dlg.close()

    def test_enter_is_primary_and_esc_cancels(self):
        dlg = self._shown(self.d.rename("Office PC"))
        dlg.field.setText("Escritorio")
        dlg.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
        self.assertEqual((dlg.result_id, dlg.value()), ("ok", "Escritorio"))
        dlg = self._shown(self.d.passphrase("t", "p"))
        self.assertEqual(dlg.field.echoMode(), dlg.field.EchoMode.Password)
        dlg.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(dlg.result_id, "cancel")
        dlg = self._shown(self.d.save_failed("x"))
        dlg.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(dlg.result_id, "ok")  # only button

    def test_clicking_a_button_returns_its_id(self):
        # the click goes through _on_button + sender() (no lambda holding the dialog)
        for bid in ("cancel", "ok"):
            dlg = self._shown(self.d.rename("Office PC"))
            dlg.buttons[bid].click()
            self.assertEqual(dlg.result_id, bid)
            self.assertFalse(dlg.isVisible())

    def test_render_light_and_dark(self):
        out = os.environ.get("NATIVO_SHOTS") or tempfile.mkdtemp()
        bg = {}
        for theme, dark in (("light", False), ("dark", True)):
            p = self.tokens.palette(dark, "#8e3aa7")
            for name, dlg in (("about", self.d.about("1.5.21", p)), ("save-failed", self.d.save_failed("disk full", p)),
                              ("passphrase", self.d.passphrase("Portable settings", "Type the passphrase.", p)),
                              ("rename", self.d.rename("Office PC", p))):
                img = self._shown(dlg).grab().toImage()
                img.save(os.path.join(out, f"pc-dialog-{name}-{theme}.png"))
                bg.setdefault(theme, img.pixelColor(4, img.height() - 4).lightness())
                dlg.close()
        self.assertGreater(bg["light"], bg["dark"] + 100)


if __name__ == "__main__":
    unittest.main()
