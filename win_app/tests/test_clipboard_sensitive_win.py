"""Sensitive-copy detection on the Windows clipboard, over the same fake user32/kernel32 the
orchestration tests use (real ctypes buffers). Nothing here touches the live clipboard."""

import os
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import clipboard_win
from clipboard_win import CF_UNICODETEXT
from test_clipboard_win import FakeMem32, FakeWin32

IDS = {
    "ExcludeClipboardContentFromMonitorProcessing": 0xC001,
    "Clipboard Viewer Ignore": 0xC002,
    "CanIncludeInClipboardHistory": 0xC003,
    "CanUploadToCloudClipboard": 0xC004,
}


class RegisteringWin32(FakeWin32):
    def RegisterClipboardFormatW(self, name):
        return IDS[name]


class SensitiveReadTests(unittest.TestCase):
    def setUp(self):
        self.mem32 = FakeMem32()

    def read(self, win32):
        with mock.patch.multiple(clipboard_win, _IS_WINDOWS=True, user32=win32, kernel32=self.mem32):
            result = clipboard_win.get_contents()
        return result, clipboard_win.last_read_sensitive()

    def win32(self, extra=None):
        formats = {CF_UNICODETEXT: self.mem32.handle_for("secret")}
        formats.update(extra or {})
        return RegisteringWin32(self.mem32, formats)

    def test_plain_copy_is_not_sensitive(self):
        self.assertEqual(self.read(self.win32()), (("secret", None), False))

    def test_exclude_marker_is_sensitive(self):
        win32 = self.win32({IDS["ExcludeClipboardContentFromMonitorProcessing"]: self.mem32.handle_for(b"\x01\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), True))

    def test_viewer_ignore_marker_is_sensitive(self):
        win32 = self.win32({IDS["Clipboard Viewer Ignore"]: self.mem32.handle_for(b"\x00\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), True))

    def test_history_dword_zero_is_sensitive(self):
        win32 = self.win32({IDS["CanIncludeInClipboardHistory"]: self.mem32.handle_for(b"\x00\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), True))

    def test_history_dword_nonzero_is_not_sensitive(self):
        win32 = self.win32({IDS["CanIncludeInClipboardHistory"]: self.mem32.handle_for(b"\x01\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), False))

    def test_fake_without_register_function_is_not_sensitive(self):
        win32 = FakeWin32(self.mem32, {CF_UNICODETEXT: self.mem32.handle_for("secret")})
        self.assertEqual(self.read(win32), (("secret", None), False))

    def test_flag_is_cleared_by_the_next_read(self):
        marked = self.win32({IDS["Clipboard Viewer Ignore"]: self.mem32.handle_for(b"\x00\x00\x00\x00")})
        self.assertTrue(self.read(marked)[1])
        self.assertFalse(self.read(self.win32())[1])

    def test_observed_clipboard_skips_a_sensitive_read(self):
        from core import clipboard_history
        history = clipboard_history.ClipboardHistory()
        observed = clipboard_history.ObservedClipboard(clipboard_win, history)
        marked = self.win32({IDS["Clipboard Viewer Ignore"]: self.mem32.handle_for(b"\x00\x00\x00\x00")})
        with mock.patch.multiple(clipboard_win, _IS_WINDOWS=True, user32=marked, kernel32=self.mem32):
            self.assertEqual(observed.get_contents(), ("secret", None))
        self.assertEqual(len(history), 0)
        with mock.patch.multiple(clipboard_win, _IS_WINDOWS=True, user32=self.win32(), kernel32=self.mem32):
            observed.get_contents()
        self.assertEqual(len(history), 1)

    def test_cloud_dword_zero_is_sensitive(self):
        win32 = self.win32({IDS["CanUploadToCloudClipboard"]: self.mem32.handle_for(b"\x00\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), True))

    def test_cloud_dword_nonzero_is_not_sensitive(self):
        win32 = self.win32({IDS["CanUploadToCloudClipboard"]: self.mem32.handle_for(b"\x01\x00\x00\x00")})
        self.assertEqual(self.read(win32), (("secret", None), False))


class SensitiveWriteTests(unittest.TestCase):
    def setUp(self):
        self.mem32 = FakeMem32()

    def dword(self, win32, name):
        handle = win32.formats.get(IDS[name])
        self.assertIsNotNone(handle, name)
        return self.mem32.contents(handle)[:4]

    def test_sensitive_write_reapplies_the_native_marks(self):
        win32 = RegisteringWin32(self.mem32)
        self.assertTrue(clipboard_win._set_contents(win32, self.mem32, "segredo", None, sensivel=True))
        self.assertEqual(self.dword(win32, "ExcludeClipboardContentFromMonitorProcessing"), b"\x01\x00\x00\x00")
        self.assertEqual(self.dword(win32, "CanIncludeInClipboardHistory"), b"\x00\x00\x00\x00")
        self.assertEqual(self.dword(win32, "CanUploadToCloudClipboard"), b"\x00\x00\x00\x00")
        self.assertIn(clipboard_win.CF_UNICODETEXT, win32.formats)

    def test_plain_write_does_not_add_the_marks(self):
        win32 = RegisteringWin32(self.mem32)
        self.assertTrue(clipboard_win._set_contents(win32, self.mem32, "oi", None, sensivel=False))
        for name in ("ExcludeClipboardContentFromMonitorProcessing",
                     "CanIncludeInClipboardHistory",
                     "CanUploadToCloudClipboard"):
            self.assertNotIn(IDS[name], win32.formats)

    def test_observed_clipboard_skips_a_sensitive_peer_write(self):
        from core import clipboard_history
        history = clipboard_history.ClipboardHistory()
        observed = clipboard_history.ObservedClipboard(clipboard_win, history)
        win32 = RegisteringWin32(self.mem32)
        win32.sequence = 1
        win32.GetClipboardSequenceNumber = lambda: win32.sequence
        with mock.patch.multiple(clipboard_win, _IS_WINDOWS=True, user32=win32, kernel32=self.mem32):
            self.assertTrue(observed.set_contents("segredo", None, sensivel=True))
        self.assertEqual(len(history), 0)
        self.assertEqual(self.dword(win32, "ExcludeClipboardContentFromMonitorProcessing"), b"\x01\x00\x00\x00")
        self.assertEqual(self.dword(win32, "CanIncludeInClipboardHistory"), b"\x00\x00\x00\x00")
        self.assertEqual(self.dword(win32, "CanUploadToCloudClipboard"), b"\x00\x00\x00\x00")

    def test_observed_clipboard_records_a_plain_peer_write(self):
        from core import clipboard_history
        history = clipboard_history.ClipboardHistory()
        observed = clipboard_history.ObservedClipboard(clipboard_win, history)
        win32 = RegisteringWin32(self.mem32)
        win32.sequence = 1
        win32.GetClipboardSequenceNumber = lambda: win32.sequence
        with mock.patch.multiple(clipboard_win, _IS_WINDOWS=True, user32=win32, kernel32=self.mem32):
            self.assertTrue(observed.set_contents("oi", None, sensivel=False))
        self.assertEqual([e.text for e in history.entries()], ["oi"])
        for name in ("ExcludeClipboardContentFromMonitorProcessing",
                     "CanIncludeInClipboardHistory",
                     "CanUploadToCloudClipboard"):
            self.assertNotIn(IDS[name], win32.formats)




if __name__ == "__main__":
    unittest.main()
