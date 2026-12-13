"""Clipboard history submenu on the Mac menu bar. Runs only where AppKit and rumps exist (the Mac);
the wiring test in test_clipboard_history_menu_wiring.py covers the PC."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    import AppKit  # noqa: F401
    import rumps
    import kvm_bridge_app
except Exception:  # not a Mac
    kvm_bridge_app = None

from core import clipboard_history


class FakeItem:
    def __init__(self, title, callback=None):
        self.title, self.callback, self.hidden, self.children = title, callback, False, []

    def clear(self):
        self.children = []

    def add(self, child):
        self.children.append(child)


@unittest.skipIf(kvm_bridge_app is None, "needs AppKit and rumps (Mac only)")
class ClipMenuTests(unittest.TestCase):
    def setUp(self):
        self.history = clipboard_history.ClipboardHistory()
        patches = [
            mock.patch.object(clipboard_history, "shared", lambda: self.history),
            mock.patch.object(kvm_bridge_app, "_tray_item", lambda t, **k: FakeItem(t, k.get("callback"))),
            mock.patch.object(kvm_bridge_app.rumps, "separator", "---"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.tray = SimpleNamespace(
            clip_item=FakeItem("Clipboard history"), _clip_key=None, logger=mock.Mock(),
            controller=SimpleNamespace(cfg=SimpleNamespace(clipboard_history=True)))
        for name in ("_clip_items", "_pick_clip", "_clear_clip"):
            setattr(self.tray, name, getattr(kvm_bridge_app.TrayApp, name).__get__(self.tray))

    def titles(self):
        return [c if isinstance(c, str) else c.title for c in self.tray.clip_item.children]

    def test_rows_in_order_then_clear(self):
        self.history.add_text("a")
        self.history.add_text("b")
        self.tray._clip_items()
        self.assertEqual(self.titles(), ["b", "a", "---", "Clear history"])
        self.assertFalse(self.tray.clip_item.hidden)

    def test_empty_and_disabled(self):
        self.tray._clip_items()
        self.assertEqual(self.titles(), ["Nothing copied yet"])
        self.history.enabled = False
        self.tray._clip_items()
        self.assertTrue(self.tray.clip_item.hidden)
        self.assertEqual(self.titles(), [])

    def test_unchanged_rows_do_not_rebuild(self):
        self.history.add_text("a")
        self.tray._clip_items()
        first = list(self.tray.clip_item.children)
        self.tray._clip_items()
        self.assertEqual(self.tray.clip_item.children, first)

    def test_click_puts_entry_back_on_raw_clipboard(self):
        self.history.add_text("a")
        self.history.add_text("b")
        self.tray._clip_items()
        with mock.patch.object(kvm_bridge_app.clipboard_mac, "set_contents") as put:
            self.tray.clip_item.children[1].callback(None)
        put.assert_called_once_with("a", None)

    def test_clear_empties_history_and_menu(self):
        self.history.add_text("a")
        self.tray._clip_items()
        self.tray.clip_item.children[-1].callback(None)
        self.assertEqual(len(self.history), 0)
        self.assertEqual(self.titles(), ["Nothing copied yet"])


if __name__ == "__main__":
    unittest.main()
