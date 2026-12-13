"""Fase 4, peça 6: the tray menu's file progress line and Cancel transfer, through the real window built
offscreen. Hidden with nothing moving; with a transfer: "Files: 45% — name.ext" and a cancel that goes
through the protocol (wos_file_cancel), keeps partials as `.falhou` and deletes nothing."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon

    import kvm_bridge_win
    import theme
    from core import file_transfer as ft
    from core import protocol
    from core.tests import responder_harness as harness
except ImportError:  # PySide6 is only in the Windows venv
    kvm_bridge_win = None

PEER = bytes([7]) * 16


@unittest.skipIf(kvm_bridge_win is None, "needs PySide6")
class FileProgressTrayTest(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        self.app = QApplication.instance() or QApplication([])
        theme.init_fonts()
        self.folder = Path(tempfile.mkdtemp())
        self.config = self.folder / "settings.json"
        raw = {"host": "192.0.2.20", "port": harness.free_port(), "auth_token": "synthetic", "paired_with": "MacBook Pro",
               "mac_host": "192.0.2.10", "mac_return_edge": "left"}
        (self.folder / "config.json").write_text(json.dumps(raw))
        patch = mock.patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.window = kvm_bridge_win.WindowsApplication(self.config)
        self.posted = []
        # A real link for the peer, its messages caught instead of sent.
        self.window.files._post = lambda key, message: self.posted.append(message) or True
        self.window.files._enabled = lambda: True
        self.window.files._caps_of = lambda key: {ft.CAPABILITY}
        self.src = self.folder / "nome.ext"
        self.src.write_bytes(os.urandom(100000))

    def tearDown(self):
        self.window.server.stop()
        self.window.deleteLater()

    def send_half_way(self):
        link = self.window.files.link(PEER)
        link.on_local_files([self.src])
        sender = link._sender
        sender.on_want()
        sender.on_ack(0)  # one chunk of four confirmed
        return sender

    def test_menu_has_no_file_items_visible_when_idle(self):
        self.window._refresh_tray_files()
        self.assertFalse(self.window.files_action.isVisible())
        self.assertFalse(self.window.files_cancel_action.isVisible())
        self.assertIn(self.window.files_cancel_action, self.window.tray_menu.actions())

    def test_menu_shows_progress_and_cancel_during_a_transfer(self):
        self.send_half_way()
        self.window._refresh_tray_files()
        self.assertTrue(self.window.files_action.isVisible())
        self.assertTrue(self.window.files_cancel_action.isVisible())
        self.assertEqual(self.window.files_action.text(), "Files: 32% — nome.ext")
        self.assertEqual(self.window.files_cancel_action.text(), "Cancel transfer")
        self.assertFalse(self.window.files_action.isEnabled())  # a label, not a button
        # Offscreen render of the menu itself, to a temp folder (never win_app/renders).
        out = Path(os.environ.get("BEAMER_PAIRUI_RENDERS") or tempfile.gettempdir())
        out.mkdir(parents=True, exist_ok=True)
        menu = self.window.tray_menu
        menu.adjustSize()
        image = menu.grab().toImage()
        self.assertFalse(image.isNull())
        self.assertGreater(image.width(), 50)
        self.assertTrue(image.save(str(out / "tray-menu-file-progress.png")))

    def test_cancel_click_cancels_keeps_partials_and_hides_the_items(self):
        self.send_half_way()
        self.window._refresh_tray_files()
        self.window.files_cancel_action.trigger()
        self.assertEqual(self.window.files.progress(), [])
        self.assertEqual(self.posted[-1]["type"], ft.MSG_CANCEL)
        self.assertFalse(self.window.files_action.isVisible())
        self.assertFalse(self.window.files_cancel_action.isVisible())
        self.assertTrue(self.src.exists())

    def test_timer_refresh_is_wired(self):
        self.send_half_way()
        self.window.refresh_timer.timeout.emit()
        self.assertTrue(self.window.files_action.isVisible())


if __name__ == "__main__":
    unittest.main()
