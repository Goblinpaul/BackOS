import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import config as config_module
import settings_store
from core import protocol

RAW = {"host": "", "port": 51820, "auth_token": ""}


class FilesSettingTests(unittest.TestCase):
    def test_off_by_default_and_round_trips_on(self):
        self.assertFalse(config_module.parse_config(dict(RAW)).files)
        self.assertFalse(settings_store.editable_default_config().files)
        cfg = config_module.parse_config({**RAW, "files": True})
        self.assertTrue(cfg.files)
        self.assertIs(settings_store.config_to_raw(cfg)["files"], True)
        self.assertFalse(config_module.parse_config({**RAW, "files": "yes"}).files)

    def test_cap_announced_only_when_the_setting_is_on(self):
        try:
            import bridge
        except ImportError as exc:  # AppKit is not here
            self.skipTest(str(exc))
        self.assertNotIn("wos_files", bridge.capabilities(False))
        self.assertNotIn("wos_files", bridge.capabilities(None))
        on = bridge.capabilities(True)
        self.assertIn("wos_files", on)
        self.assertLessEqual(len(on), protocol.MAX_CAPS)
        self.assertIn(protocol.CLIPBOARD_SENSITIVE_CAP, on)
        self.assertIn(protocol.CLIPBOARD_SENSITIVE_CAP, bridge.capabilities(False))
        print("mac caps with files on:", len(on))

        class Store:
            def __init__(self, files):
                self.files = files

            def current(self):
                return {"name": "Mac", "machine_id": protocol.id_text(b"\x01" * 16), "port": 51820, "files": self.files}

            def book(self):
                return object()

        for files, expect in ((False, False), (True, True)):
            _, identity = bridge.links_from_store(Store(files), "1.5.21")
            self.assertEqual("wos_files" in identity()["caps"], expect)


if __name__ == "__main__":
    unittest.main()
