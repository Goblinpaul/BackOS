"""Fase 4, peça 5b (Mac): com.apple.quarantine on a received file, read back with getxattr; FileLinks on the bridge."""
import os
import sys
import tempfile
import unittest

import quarantine_mac


class QuarantineTest(unittest.TestCase):
    def test_value_format(self):
        self.assertEqual(quarantine_mac.value(0x6a00_0000), b"0081;6a000000;WindowsOS;")

    @unittest.skipUnless(sys.platform == "darwin", "xattr is a macOS thing")
    def test_attribute_is_set_and_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.txt")
            with open(path, "wb") as f:
                f.write(b"x")
            self.assertIsNone(quarantine_mac.read_quarantine(path))  # positive control
            quarantine_mac.mark_downloaded(path, now=1790000000)
            self.assertEqual(quarantine_mac.read_quarantine(path), "0081;%x;WindowsOS;" % 1790000000)

    @unittest.skipUnless(sys.platform == "darwin", "xattr is a macOS thing")
    def test_missing_file_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError):
                quarantine_mac.mark_downloaded(os.path.join(tmp, "nope"))


if __name__ == "__main__":
    unittest.main()
