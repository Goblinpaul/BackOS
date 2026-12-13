"""CF_HDROP file lists in clipboard_win: the DROPFILES build/parse are pure and tested without a
clipboard; the smoke test uses the real Windows clipboard and skips if it cannot be opened."""

import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import clipboard_win


class DropfilesTests(unittest.TestCase):
    def roundtrip(self, paths):
        return clipboard_win.parse_dropfiles(clipboard_win.build_dropfiles(paths))

    def test_header_is_wide_dropfiles(self):
        data = clipboard_win.build_dropfiles([r"C:\a.txt"])
        offset, x, y, nc, wide = struct.unpack_from("<IiiII", data, 0)
        self.assertEqual((offset, x, y, nc, wide), (20, 0, 0, 0, 1))
        self.assertEqual(data[20:], "C:\\a.txt".encode("utf-16-le") + b"\x00\x00\x00\x00")

    def test_roundtrip_plain_and_multiple(self):
        paths = [r"C:\Users\x\a.txt", r"D:\pasta\b.bin"]
        self.assertEqual(self.roundtrip(paths), paths)

    def test_roundtrip_accents_spaces_unicode(self):
        paths = [r"C:\Users\Zé\Relatório final – v2.docx", r"C:\tmp\日本語 ファイル.txt",
                 "C:\\tmp\\emoji \U0001F600.png", r"\\srv\share\a b\ção.txt"]
        self.assertEqual(self.roundtrip(paths), paths)

    def test_empty_list(self):
        data = clipboard_win.build_dropfiles([])
        self.assertEqual(len(data), 24)
        self.assertEqual(clipboard_win.parse_dropfiles(data), [])

    def test_build_rejects_bad_paths(self):
        for bad in ("", "a\x00b"):
            with self.assertRaises(ValueError):
                clipboard_win.build_dropfiles([bad])

    def test_parse_junk_never_raises(self):
        for junk in (b"", b"\x00" * 5, b"\xff" * 40, struct.pack("<IiiII", 9999, 0, 0, 0, 1),
                     struct.pack("<IiiII", 4, 0, 0, 0, 1)):
            self.assertEqual(clipboard_win.parse_dropfiles(junk), [])

    def test_parse_truncated_wide_tail_keeps_complete_names(self):
        data = clipboard_win.build_dropfiles([r"C:\a.txt"]) + b"\x41"  # odd trailing byte
        self.assertEqual(clipboard_win.parse_dropfiles(data), [r"C:\a.txt"])

    def test_parse_ansi_list(self):
        data = struct.pack("<IiiII", 20, 0, 0, 0, 0) + b"C:\\a.txt\x00C:\\b.txt\x00\x00"
        self.assertEqual(clipboard_win.parse_dropfiles(data), [r"C:\a.txt", r"C:\b.txt"])

    def test_empty_set_is_refused(self):
        self.assertFalse(clipboard_win.set_file_list([]))

    def test_file_list_not_in_text_image_read(self):
        # The file-list API is separate; get_contents keeps its (text, png) shape.
        self.assertEqual(len(clipboard_win.get_contents()), 2)


@unittest.skipUnless(sys.platform == "win32", "Windows clipboard only")
class RealClipboardSmoke(unittest.TestCase):
    def test_publish_then_read(self):
        text, png = clipboard_win.get_contents()
        paths = [os.path.abspath(__file__), r"C:\Windows\System32\drivers\etc\hosts"]
        try:
            if not clipboard_win.set_file_list(paths):
                self.skipTest("the Windows clipboard could not be opened for writing")
            self.assertEqual(clipboard_win.get_file_list(strict=True), paths)
        finally:
            if text is not None or png is not None:
                clipboard_win.set_contents(text, png)


if __name__ == "__main__":
    unittest.main()
