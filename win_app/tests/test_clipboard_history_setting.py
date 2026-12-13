"""The tray submenu's "Keep clipboard history" item: it persists, and off empties the history and
shows only that item."""
import json
import os
from pathlib import Path
import tempfile
import unittest

try:
    from PySide6.QtWidgets import QApplication
    import kvm_bridge_win
    import theme
    from core import clipboard_history
    from core.tests import responder_harness as harness
except ImportError:  # PySide6 is only in the Windows venv
    kvm_bridge_win = None


@unittest.skipIf(kvm_bridge_win is None, "needs PySide6")
class ClipboardHistorySettingTests(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        self.app = QApplication.instance() or QApplication([])
        theme.init_fonts()
        folder = Path(tempfile.mkdtemp())
        self.config = folder / "settings.json"
        raw = {"host": "192.0.2.20", "port": harness.free_port(), "auth_token": "synthetic", "paired_with": "MacBook Pro",
               "mac_host": "192.0.2.10", "mac_return_edge": "left"}
        (folder / "config.json").write_text(json.dumps(raw))
        self.window = kvm_bridge_win.WindowsApplication(self.config)
        self.addCleanup(self.window.deleteLater)
        self.addCleanup(self.window.server.stop)
        self.addCleanup(setattr, clipboard_history.shared(), "enabled", True)

    def labels(self):
        self.window._refresh_clip_menu()
        return [a.text() for a in self.window.clip_menu.actions() if a.text()]

    def test_on_by_default_with_the_item_checked(self):
        self.assertTrue(self.window._config.clipboard_history)
        self.assertTrue(clipboard_history.shared().enabled)
        self.window._refresh_clip_menu()
        first = self.window.clip_menu.actions()[0]
        self.assertTrue(first.isCheckable())
        self.assertTrue(first.isChecked())

    def test_off_persists_empties_and_leaves_only_the_item(self):
        clipboard_history.shared().add_text("algo")
        self.window._refresh_clip_menu()
        self.window.clip_menu.actions()[0].setChecked(False)
        self.assertFalse(json.loads(self.config.read_text())["clipboard_history"])
        self.assertEqual(len(clipboard_history.shared()), 0)
        self.assertEqual(len(self.labels()), 1)

    def test_back_on_records_again(self):
        self.window._set_clipboard_history(False)
        self.window._set_clipboard_history(True)
        self.assertTrue(json.loads(self.config.read_text())["clipboard_history"])
        self.assertTrue(clipboard_history.shared().add_text("novo"))
