"""cfg.window_switcher_local: off by default, this Mac's own; config only (runs on any machine)."""

import dataclasses
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import config
import settings_store


def raw(**changes):
    r = settings_store.config_to_raw(settings_store.editable_default_config())
    r.update(host="192.0.2.20", port=9100, auth_token="x" * 32, **changes)
    return r


class LocalSettingTests(unittest.TestCase):
    def test_default_is_off_and_old_files_read_as_off(self):
        self.assertIs(settings_store.editable_default_config().window_switcher_local, False)
        r = raw()
        del r["window_switcher_local"]
        self.assertIs(config.parse_config(r).window_switcher_local, False)

    def test_only_true_turns_it_on_and_round_trips(self):
        for value in ("yes", 1, None, "true"):
            self.assertIs(config.parse_config(raw(window_switcher_local=value)).window_switcher_local, False)
        on = dataclasses.replace(config.parse_config(raw()), window_switcher_local=True)
        self.assertIs(settings_store.config_to_raw(on)["window_switcher_local"], True)
        self.assertIs(config.parse_config(settings_store.config_to_raw(on)).window_switcher_local, True)


class TapHookTests(unittest.TestCase):
    """The event-tap hook with fake Quartz; needs `import bridge` (macOS: objc)."""

    def setUp(self):
        import bridge
        from types import SimpleNamespace
        from core import window_switcher as ws
        self.bridge, self.ws = bridge, ws
        self.log = []
        self.q = SimpleNamespace(
            kCGEventKeyDown=10, kCGEventKeyUp=11, kCGEventFlagsChanged=12, kCGKeyboardEventKeycode=9,
            kCGKeyboardEventAutorepeat=8,
            CGEventGetIntegerValueField=lambda e, f: e["repeat"] if f == 8 else e["code"],
            CGEventGetFlags=lambda e: e["flags"])
        self.me = SimpleNamespace(
            quartz=self.q, cfg=SimpleNamespace(window_switcher=True, window_switcher_local=True),
            redirecting=False, receiving=False, _was_injected=lambda e: False, logger=None,
            on_window_switch=lambda a, g: self.log.append((a, g)))
        self.me._local_switch_enabled = lambda: bridge.KVMController._local_switch_enabled(self.me)
        self.me.local_switch_key = ws.LocalSwitchKey(lambda: bridge.KVMController._local_switch_enabled(self.me),
                                                     lambda a, g=None: bridge.KVMController._local_switch_action(self.me, a, g))

    def tap(self, kind, code, flags, repeat=0):
        return self.bridge.KVMController._handle_local_switch_key(self.me, kind, {"code": code, "flags": flags, "repeat": repeat})

    def test_option_tab_swallowed_only_when_both_settings_on(self):
        self.assertTrue(self.tap(10, 48, self.ws.FLAG_ALT))
        self.assertEqual(self.log, [("open", False)])
        self.assertFalse(self.tap(12, 58, 0))
        self.assertEqual(self.log[-1], ("commit", None))
        self.me.cfg.window_switcher = False
        self.assertFalse(self.tap(10, 48, self.ws.FLAG_ALT))
        self.me.cfg.window_switcher, self.me.cfg.window_switcher_local = True, False
        self.assertFalse(self.tap(10, 48, self.ws.FLAG_ALT))


if __name__ == "__main__":
    unittest.main()
