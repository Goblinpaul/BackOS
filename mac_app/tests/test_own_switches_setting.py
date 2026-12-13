"""Settings page switches for this Mac's own choices (window switcher, copied files, clipboard
history): defaults stay as before and each switch saves its key to the config file."""

import json
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import AppKit  # noqa: E402

AppKit.NSApplication.sharedApplication()

import bridge  # noqa: E402
import kvm_bridge_app  # noqa: E402
import settings_store  # noqa: E402
import theme  # noqa: E402
from bridge_fakes import PAIRED_TOKEN  # noqa: E402
from fake_link import FakeLink  # noqa: E402
from wake import WakingController  # noqa: E402


class OwnSwitchesTests(unittest.TestCase):
    def setUp(self):
        theme.init_fonts()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.json"
        raw = settings_store.config_to_raw(settings_store.editable_default_config())
        raw.update(host="192.0.2.20", auth_token=PAIRED_TOKEN)
        self.path.write_text(json.dumps(raw))
        store = settings_store.SettingsStore(self.path)
        logger = logging.getLogger("test-own-switches")
        book, identity = bridge.links_from_store(store, "1.5.0")
        controller = WakingController(store.load(), logger=logger, book=book, identity=identity, link_factory=FakeLink)
        later = mock.patch.object(kvm_bridge_app.AppHelper, "callLater", lambda _delay, _call: None)
        later.start()
        self.addCleanup(later.stop)
        with mock.patch.object(kvm_bridge_app, "accessibility_granted", return_value=True), \
                mock.patch.object(kvm_bridge_app, "input_monitoring_granted", return_value=True):
            self.control = kvm_bridge_app.ControlWindow.alloc().initWithController_settingsStore_logger_(
                controller, store, logger)
        self.control.windows_input = mock.Mock()
        self.control.windows_input.server.links.return_value = []
        self.addCleanup(self.control.appearance_watch.stop)
        self.addCleanup(theme.set_dark, True)

    def saved(self):
        # The store writes settings.json beside the config.json it was handed; a fresh store reads it back.
        return settings_store.config_to_raw(settings_store.SettingsStore(self.path).load())

    def test_defaults_are_unchanged(self):
        self.assertIs(self.control.window_switcher_box.value, False)
        self.assertIs(self.control.files_box.value, False)
        self.assertIs(self.control.clipboard_history_box.value, True)
        raw = self.saved()
        self.assertIs(raw.get("window_switcher", False), False)
        self.assertIs(raw.get("files", False), False)
        self.assertIs(raw.get("clipboard_history", True), True)

    def test_each_switch_saves_its_key(self):
        c = self.control
        c.window_switcher_box._toggle()
        c.files_box._toggle()
        c.clipboard_history_box._toggle()
        raw = self.saved()
        self.assertIs(raw["window_switcher"], True)
        self.assertIs(raw["files"], True)
        self.assertIs(raw["clipboard_history"], False)
        cfg = c.controller.cfg
        self.assertEqual((cfg.window_switcher, cfg.files, cfg.clipboard_history), (True, True, False))

    def test_local_switcher_switch_defaults_off_saves_and_reloads(self):
        c = self.control
        self.assertIs(c.window_switcher_local_box.value, False)
        self.assertIs(self.saved().get("window_switcher_local", False), False)
        c.window_switcher_local_box._toggle()
        self.assertIs(self.saved()["window_switcher_local"], True)
        self.assertIs(c.controller.cfg.window_switcher_local, True)
        self.assertIs(c.controller.cfg.window_switcher, False)   # its own key; the PC one stays off
        c.window_switcher_local_box.value = False
        c._load(self.saved())                                    # a reload shows the saved value
        self.assertIs(c.window_switcher_local_box.value, True)

    def test_lock_all_and_keep_awake_default_on_and_save(self):
        c = self.control
        self.assertIs(c.lock_all_box.value, True)
        self.assertIs(c.keep_awake_box.value, True)
        raw = self.saved()
        self.assertIs(raw["lock_all"], True)
        self.assertIs(raw["keep_awake"], True)
        c.lock_all_box._toggle()
        c.keep_awake_box._toggle()
        raw = self.saved()
        self.assertIs(raw["lock_all"], False)
        self.assertIs(raw["keep_awake"], False)
        self.assertEqual((c.controller.cfg.lock_all, c.controller.cfg.keep_awake), (False, False))

    def test_lock_all_off_stops_the_lock_and_keep_awake_off_skips_the_assertion(self):
        c = self.control
        c.lock_all_box._toggle()
        c.keep_awake_box._toggle()
        lock = c.controller.lock_all
        sent = []
        lock._broadcast = lambda: sent.append(1)
        lock._is_locked = lambda: True
        lock._locked = False
        lock.poll_once()
        self.assertEqual(sent, [])
        c.controller.keep_awake.set = mock.Mock()
        c.controller.set_receiving(True)
        c.controller.keep_awake.set.assert_called_with(False)


if __name__ == "__main__":
    unittest.main()
