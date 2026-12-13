"""cfg.window_switcher: off by default, this Mac's own, and it is what arms the PC's Alt+Tab proxy."""

import dataclasses
import json
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import bridge
import config
import settings_store
from bridge_fakes import PAIRED_TOKEN
from fake_link import FakeLink
from wake import WakingController
from windows_input import WindowsInput


def paired_raw(**changes):
    raw = settings_store.config_to_raw(settings_store.editable_default_config())
    raw.update(host="192.0.2.20", port=9100, auth_token=PAIRED_TOKEN, **changes)
    return raw


class ConfigTests(unittest.TestCase):
    def test_default_is_off(self):
        self.assertIs(settings_store.editable_default_config().window_switcher, False)
        raw = paired_raw()
        del raw["window_switcher"]  # a config written before the setting existed
        self.assertIs(config.parse_config(raw).window_switcher, False)

    def test_round_trip_and_only_true_turns_it_on(self):
        on = dataclasses.replace(config.parse_config(paired_raw()), window_switcher=True)
        raw = settings_store.config_to_raw(on)
        self.assertIs(raw["window_switcher"], True)
        self.assertIs(config.parse_config(raw).window_switcher, True)
        for junk in ("yes", 1, None, "true"):
            self.assertIs(config.parse_config(paired_raw(window_switcher=junk)).window_switcher, False, junk)


class WiringTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "config.json"
        raw = settings_store.config_to_raw(settings_store.editable_default_config())
        raw.update(host="192.0.2.20", port=9100, auth_token=PAIRED_TOKEN, pc_name="Studio")
        path.write_text(json.dumps(raw))
        store = settings_store.SettingsStore(path)
        self.cfg = store.load()
        book, identity = bridge.links_from_store(store, "1.5.0")
        self.controller = WakingController(self.cfg, logger=logging.getLogger("t"), book=book,
                                           identity=identity, link_factory=FakeLink)

    def test_the_listener_injects_through_the_proxy_and_sync_arms_it(self):
        wire = WindowsInput(self.controller)
        self.addCleanup(wire.server.stop)
        self.assertIs(wire.server._injector, wire.window_switcher)
        wire.server = mock.Mock(input_scale=None, listening=False)
        wire.sync(self.cfg)
        self.assertFalse(wire.window_switcher.tracker._enabled())
        wire.sync(dataclasses.replace(self.cfg, window_switcher=True))
        self.assertTrue(wire.window_switcher.tracker._enabled())
        wire.sync(dataclasses.replace(self.cfg, window_switcher=False))
        self.assertFalse(wire.window_switcher.tracker._enabled())


if __name__ == "__main__":
    unittest.main()
