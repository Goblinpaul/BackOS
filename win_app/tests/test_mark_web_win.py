"""Fase 4, peça 5b (PC): Mark-of-the-Web on a received file, read back from the ADS; the sender's wire."""
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                      # win_app
sys.path.append(os.path.dirname(os.path.dirname(HERE)))         # repo root, for core

import mark_web_win
from core import file_transfer as ft
from core import protocol
from sender import LinkSender


@unittest.skipUnless(sys.platform == "win32", "NTFS streams")
class MarkTest(unittest.TestCase):
    def test_zone_identifier_is_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.txt")
            with open(path, "wb") as f:
                f.write(b"x")
            self.assertIsNone(mark_web_win.read_zone(path))  # positive control: unmarked reads None
            mark_web_win.mark_downloaded(path)
            with open(path + ":Zone.Identifier", "rb") as f:
                self.assertEqual(f.read(), b"[ZoneTransfer]\r\nZoneId=3\r\n")
            self.assertEqual(mark_web_win.read_zone(path), 3)
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b"x")

    def test_missing_file_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError):
                mark_web_win.mark_downloaded(os.path.join(tmp, "no", "such.txt"))


def fake(caps, offer=True):
    return SimpleNamespace(links=SimpleNamespace(caps=lambda peer: set(caps)),
                           file_callback=Mock(), files_offer=Mock(), _call=lambda fn, *a: fn(*a))


class SenderFileWire(unittest.TestCase):
    PEER = b"peer"

    def test_file_message_reaches_the_callback_with_the_cap(self):
        sender = fake({ft.CAPABILITY})
        message = ft.want_msg("0123456789abcdef")
        LinkSender.on_message(sender, self.PEER, message)
        sender.file_callback.assert_called_once_with(self.PEER, message)

    def test_file_message_without_the_cap_is_ignored(self):
        sender = fake(())
        LinkSender.on_message(sender, self.PEER, ft.want_msg("0123456789abcdef"))
        sender.file_callback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
