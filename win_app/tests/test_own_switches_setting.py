"""Settings page switches for this PC's own choices (copied files, clipboard history): defaults stay
as before, each switch saves its key, and neither is shared by Same on all machines."""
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
class OwnSwitchesSettingTests(unittest.TestCase):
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

    def saved(self):
        return json.loads(self.config.read_text())

    def test_defaults_are_unchanged(self):
        self.assertFalse(self.window._config.files)
        self.assertTrue(self.window._config.clipboard_history)
        self.assertFalse(self.window.files_switch.isChecked())
        self.assertTrue(self.window.history_switch.isChecked())

    def test_files_switch_saves(self):
        self.window.files_switch.setChecked(True)
        self.assertTrue(self.window._config.files)
        self.assertTrue(self.saved()["files"])
        self.window.files_switch.setChecked(False)
        self.assertFalse(self.saved()["files"])

    def test_history_switch_saves_and_stops_recording(self):
        self.window.history_switch.setChecked(False)
        self.assertFalse(self.saved()["clipboard_history"])
        self.assertFalse(clipboard_history.shared().enabled)
        self.window.history_switch.setChecked(True)
        self.assertTrue(self.saved()["clipboard_history"])
        self.assertTrue(clipboard_history.shared().enabled)

    def test_reload_reflects_the_saved_values(self):
        self.window.files_switch.setChecked(True)
        self.window.history_switch.setChecked(False)
        self.window._reflect_config(self.window._config)
        self.assertTrue(self.window.files_switch.isChecked())
        self.assertFalse(self.window.history_switch.isChecked())

    def test_not_shared_by_same_on_all_machines(self):
        fields = json.dumps(self.window._same_fields(), default=str)
        self.assertNotIn("clipboard_history", fields)
        self.assertNotIn('"files"', fields)

    def test_lock_all_and_keep_awake_default_on_and_save(self):
        self.assertTrue(self.window._config.lock_all)
        self.assertTrue(self.window._config.keep_awake)
        self.assertTrue(self.window.lock_all_switch.isChecked())
        self.assertTrue(self.window.keep_awake_switch.isChecked())
        self.window.lock_all_switch.setChecked(False)
        self.window.keep_awake_switch.setChecked(False)
        self.assertFalse(self.saved()["lock_all"])
        self.assertFalse(self.saved()["keep_awake"])
        self.window._reflect_config(self.window._config)
        self.assertFalse(self.window.lock_all_switch.isChecked())
        self.assertFalse(self.window.keep_awake_switch.isChecked())
        fields = json.dumps(self.window._same_fields(), default=str)
        self.assertNotIn("lock_all", fields)
        self.assertNotIn("keep_awake", fields)

    def test_lock_all_off_gates_the_lock_object(self):
        self.window._config.lock_all = False
        self.window._lock_all._locked = False
        sent = []
        self.window._lock_all._broadcast = lambda: sent.append(1)
        self.window._lock_all._is_locked = lambda: True
        self.window._lock_all.poll_once()
        self.assertEqual(sent, [])
        self.window._config.lock_all = True
        self.window._lock_all._locked = False
        self.window._lock_all.poll_once()
        self.assertEqual(sent, [1])

    def test_keep_awake_off_never_takes_the_hold(self):
        calls = []
        original = kvm_bridge_win.windowsos_win.keep_awake
        kvm_bridge_win.windowsos_win.keep_awake = calls.append
        self.addCleanup(setattr, kvm_bridge_win.windowsos_win, "keep_awake", original)
        self.window._config.keep_awake = False
        self.window._on_owner("MacBook Pro")
        self.assertEqual(calls, [False])
        self.window._config.keep_awake = True
        self.window._on_owner("MacBook Pro")
        self.assertEqual(calls, [False, True])


if __name__ == "__main__":
    unittest.main()
