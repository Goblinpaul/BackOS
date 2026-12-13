"""Read text on the PC: the result parsing always; a real Windows OCR run on a synthetic image when
the PC has a recogniser (skipped, and said so, otherwise). No screen is read."""

import os
import subprocess
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import ocr_win  # noqa: E402

_app = QApplication.instance() or QApplication([])
# MEDIDO 22/11: the offscreen platform has no font database on Windows (0 families), so text would
# come out as empty boxes and the OCR would read nothing. Load the system's Arial file explicitly.
_FONT_FILE = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf")
_FONT_ID = QFontDatabase.addApplicationFont(_FONT_FILE) if os.path.exists(_FONT_FILE) else -1
_FAMILY = QFontDatabase.applicationFontFamilies(_FONT_ID)[0] if _FONT_ID >= 0 else "Arial"


def synthetic(text):
    image = QImage(900, 160, QImage.Format.Format_ARGB32)
    image.fill(QColor(255, 255, 255))
    painter = QPainter(image)
    font = QFont(_FAMILY)
    font.setPixelSize(64)
    painter.setFont(font)
    painter.setPen(QColor(0, 0, 0))
    painter.drawText(QPointF(30, 105), text)
    painter.end()
    return image


class ParseTests(unittest.TestCase):
    def test_lines_are_joined_and_trimmed(self):
        self.assertEqual(ocr_win.read_result(0, "﻿um  \r\ndois\n".encode()), ("ok", "um\ndois"))

    def test_no_engine_and_failure(self):
        self.assertEqual(ocr_win.read_result(3, b"WOS_OCR_NO_ENGINE"), ("no_engine", ""))
        self.assertEqual(ocr_win.read_result(1, b"boom"), ("failed", ""))

    def test_command_has_no_policy_switch_and_decodes_back(self):
        import base64

        argv = ocr_win.command()
        self.assertNotIn("-ExecutionPolicy", argv)
        self.assertIn("Windows.Media.Ocr", base64.b64decode(argv[-1]).decode("utf-16-le"))

    def test_powershell_comes_from_system32_not_the_path(self):
        self.assertEqual(ocr_win.powershell_path({"SystemRoot": r"D:\Win"}),
                         os.path.join(r"D:\Win", "System32", "WindowsPowerShell", "v1.0", "powershell.exe"))
        self.assertTrue(os.path.isabs(ocr_win.command()[0]))
        if os.name == "nt":
            self.assertTrue(os.path.exists(ocr_win.powershell_path()))  # positive control on this PC

    def test_timeout_is_failed_and_language_goes_by_environment(self):
        seen = {}

        def run(argv, **kwargs):
            seen.update(kwargs["env"])
            raise subprocess.TimeoutExpired(argv, 1)

        if os.name == "nt":
            self.assertEqual(ocr_win.recognise(synthetic("x"), "pt-BR", run=run), ("failed", ""))
            self.assertEqual(seen["WOS_OCR_LANG"], "pt-BR")
            self.assertTrue(seen["WOS_OCR_PNG"].endswith("captura.png"))

    def test_big_image_is_fitted(self):
        fitted = ocr_win.fit(QImage(12000, 100, QImage.Format.Format_ARGB32))
        self.assertEqual(fitted.width(), ocr_win.MAX_SIDE)


@unittest.skipUnless(os.name == "nt", "Windows OCR only on Windows")
class RealOcrTests(unittest.TestCase):
    def test_synthetic_text_is_real_glyphs(self):
        # Positive control for the blank-image test: the font must really be loaded.
        self.assertGreaterEqual(_FONT_ID, 0, "arial.ttf not loaded; synthetic text would be boxes")

    def test_reads_a_synthetic_line(self):
        status, text = ocr_win.recognise(synthetic("CAPTURA 2026 TESTE"))
        if status == "no_engine":
            self.skipTest("no OCR language pack installed on this PC")
        self.assertEqual(status, "ok")
        self.assertIn("2026", text)
        self.assertIn("CAPTURA", text.upper())

    def test_blank_image_reads_nothing(self):
        image = QImage(200, 100, QImage.Format.Format_ARGB32)
        image.fill(QColor(255, 255, 255))
        status, text = ocr_win.recognise(image)
        if status == "no_engine":
            self.skipTest("no OCR language pack installed on this PC")
        self.assertEqual((status, text), ("ok", ""))

    def test_language_without_pack_is_no_engine(self):
        # zu-ZA (isiZulu) has no Windows OCR recogniser at all, so this holds on any PC.
        self.assertEqual(ocr_win.recognise(synthetic("x"), "zu-ZA")[0], "no_engine")


if __name__ == "__main__":
    unittest.main()
