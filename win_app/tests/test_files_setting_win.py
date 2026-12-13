import os
import sys
import unittest
from dataclasses import replace
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # win_app first: the root has a Mac theme.py

from app_config import ConfigError, config_from_dict, config_to_dict, default_config

BASE = {"host": "192.168.1.3", "port": 51820, "auth_token": "shared-token"}


class FilesSettingConfigTests(unittest.TestCase):
    def test_off_by_default_and_round_trips_on(self):
        self.assertFalse(config_from_dict(dict(BASE)).files)
        self.assertFalse(default_config().files)
        config = config_from_dict({**BASE, "files": True})
        self.assertTrue(config.files)
        self.assertIs(config_to_dict(config)["files"], True)

    def test_rejects_a_non_boolean(self):
        with self.assertRaises(ConfigError):
            config_from_dict({**BASE, "files": "yes"})

    def test_is_never_a_shared_setting(self):
        from core import settings_sync
        self.assertNotIn("files", getattr(settings_sync, "ALL_GROUPS", ()))


class FilesCapabilityTests(unittest.TestCase):
    def caps(self, files):
        try:
            import kvm_bridge_win
        except ImportError as exc:  # no PySide6 / pynacl here
            self.skipTest(str(exc))
        fake = SimpleNamespace(_config=replace(default_config(), files=files), _settings_port=24830)
        return kvm_bridge_win.WindowsApplication._identity(fake)["caps"]

    def test_cap_announced_only_when_the_setting_is_on(self):
        self.assertNotIn("wos_files", self.caps(False))
        on = self.caps(True)
        self.assertIn("wos_files", on)
        from core import protocol
        self.assertLessEqual(len(on), protocol.MAX_CAPS)
        self.assertIn(protocol.CLIPBOARD_SENSITIVE_CAP, on)
        self.assertIn(protocol.CLIPBOARD_SENSITIVE_CAP, self.caps(False))
        print("win caps with files on:", len(on))


if __name__ == "__main__":
    unittest.main()
