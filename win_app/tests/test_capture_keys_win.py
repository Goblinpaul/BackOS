"""The capture's keys on the PC: the global shortcut contract and the editor's keys. Pure logic."""

import unittest

import capture_keys_win as keys

VK_2, VK_3, VK_Z = 0x32, 0x33, 0x5A
CTRL_SHIFT = {"ctrl", "shift"}


class ParseTests(unittest.TestCase):
    def test_default_round_trips_and_aliases_fold(self):
        spec = keys.parse(keys.DEFAULT)
        self.assertEqual(spec, (frozenset(CTRL_SHIFT), VK_2))
        self.assertEqual(keys.format_hotkey(spec), "ctrl+shift+2")
        self.assertEqual(keys.parse("Shift + Control + 2"), spec)
        self.assertEqual(keys.format_hotkey(keys.parse("super+alt+z")), "alt+win+z")

    def test_unusable_shortcuts_are_off(self):
        for text in ("", "2", "ctrl+", "ctrl+shift+f13", "hyper+2", "ctrl+ctrl+2", None, 42):
            self.assertIsNone(keys.parse(text), text)
        self.assertEqual(keys.format_hotkey(None), "")


class HotkeyTests(unittest.TestCase):
    def test_fires_once_and_swallows_repeat_and_release(self):
        hk = keys.CaptureHotkey()
        self.assertEqual(hk.handle(True, VK_2, CTRL_SHIFT), "fire")
        self.assertEqual(hk.handle(True, VK_2, CTRL_SHIFT, autorepeat=True), "swallow")
        self.assertEqual(hk.handle(False, VK_2, set()), "swallow")
        self.assertIsNone(hk.handle(False, VK_2, set()))  # release paid: nothing owed now

    def test_exact_modifiers_only(self):
        hk = keys.CaptureHotkey()
        self.assertIsNone(hk.handle(True, VK_2, {"ctrl"}))
        self.assertIsNone(hk.handle(True, VK_2, {"ctrl", "shift", "alt"}))
        self.assertIsNone(hk.handle(True, VK_3, CTRL_SHIFT))

    def test_never_while_driving_the_peer_and_injected_only_while_receiving(self):
        hk = keys.CaptureHotkey()
        self.assertIsNone(hk.handle(True, VK_2, CTRL_SHIFT, redirecting=True))
        self.assertIsNone(hk.handle(True, VK_2, CTRL_SHIFT, injected=True))
        self.assertEqual(hk.handle(True, VK_2, CTRL_SHIFT, injected=True, receiving=True), "fire")

    def test_off_lets_everything_pass(self):
        hk = keys.CaptureHotkey("")
        self.assertFalse(hk.enabled)
        self.assertIsNone(hk.handle(True, VK_2, CTRL_SHIFT))

    def test_reconfigure_forgets_owed_releases(self):
        hk = keys.CaptureHotkey()
        hk.handle(True, VK_2, CTRL_SHIFT)
        hk.configure("ctrl+alt+z")
        self.assertIsNone(hk.handle(False, VK_2, set()))
        self.assertEqual(hk.handle(True, VK_Z, {"ctrl", "alt"}), "fire")

    def test_clash_with_a_peers_jump_key_is_reported(self):
        self.assertEqual(keys.clashes("ctrl+shift+2", ["ctrl+shift+3", "Shift+Ctrl+2"]), ["Shift+Ctrl+2"])
        self.assertEqual(keys.clashes("", ["ctrl+shift+2"]), [])


class EditorKeyTests(unittest.TestCase):
    def test_the_macs_keys_on_the_pc(self):
        act = keys.editor_action
        self.assertEqual(act("Escape"), "close")
        self.assertEqual(act("Return"), "copy_close")
        self.assertEqual(act("enter"), "copy_close")
        self.assertEqual(act("c", ctrl=True), "copy_close")
        self.assertEqual(act("s", ctrl=True), "save")
        self.assertEqual(act("z", ctrl=True), "undo")

    def test_redo_is_ctrl_y_or_ctrl_shift_z(self):
        self.assertEqual(keys.editor_action("y", ctrl=True), "redo")
        self.assertEqual(keys.editor_action("Z", ctrl=True, shift=True), "redo")
        self.assertIsNone(keys.editor_action("y", ctrl=True, shift=True))

    def test_typing_keeps_everything_but_escape(self):
        for key, ctrl in (("z", True), ("c", True), ("return", False), ("s", True)):
            self.assertIsNone(keys.editor_action(key, ctrl=ctrl, typing=True), key)
        self.assertEqual(keys.editor_action("escape", typing=True), "close")

    def test_nothing_but_escape_without_a_selection_and_plain_letters_pass(self):
        self.assertIsNone(keys.editor_action("return", has_selection=False))
        self.assertEqual(keys.editor_action("escape", has_selection=False), "close")
        self.assertIsNone(keys.editor_action("z"))
        self.assertIsNone(keys.editor_action("z", ctrl=True, alt=True))  # AltGr on many layouts
        for key in ("escape", "return", "c", "s", "z", "y"):
            found = keys.editor_action(key, ctrl=key not in ("escape", "return"))
            self.assertIn(found, keys.ACTIONS, key)


if __name__ == "__main__":
    unittest.main()
