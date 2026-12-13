"""Fase 4, peça 6: the menu-bar items for file progress and Cancel transfer. They are driven here against
a stand-in `self` and a stand-in FileLinks, so no menu, status item or window is made. It imports the
real kvm_bridge_app (AppKit, rumps): it runs on the Mac only, NOT on the PC, and was written while the
Mac was offline, so it has not been run yet."""

import logging
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from kvm_bridge_app import TrayApp, _tray_item
from core.file_link import Progress


class FakeFiles:
    def __init__(self, items=()):
        self.items = list(items)
        self.cancelled = 0

    def progress(self):
        return list(self.items)

    def cancel(self, peer=None):
        self.cancelled += 1
        self.items = []
        return True


def fake_tray(files, hide=False):
    tray = SimpleNamespace(
        controller=SimpleNamespace(files=files, cfg=SimpleNamespace(hide_addresses=hide)),
        logger=logging.getLogger("Beamer"),
        files_item=_tray_item("x", callback=None),
        files_cancel_item=_tray_item("y", callback=None))
    tray.files_item.hidden = tray.files_cancel_item.hidden = True
    tray._files_items = lambda: TrayApp._files_items(tray)
    return tray


class FileProgressMacTest(unittest.TestCase):
    def test_items_hidden_with_nothing_moving(self):
        tray = fake_tray(FakeFiles())
        TrayApp._files_items(tray)
        self.assertTrue(tray.files_item.hidden)
        self.assertTrue(tray.files_cancel_item.hidden)

    def test_items_show_progress_and_cancel(self):
        tray = fake_tray(FakeFiles([Progress("p", "recebimento", "nome.ext", 1, 1, 45, 100)]))
        TrayApp._files_items(tray)
        self.assertFalse(tray.files_item.hidden)
        self.assertFalse(tray.files_cancel_item.hidden)
        self.assertEqual(tray.files_item.title, "Files: 45% — nome.ext")
        self.assertEqual(tray.files_cancel_item.title, "Cancel transfer")

    def test_cancel_goes_to_the_links_and_hides_the_items(self):
        files = FakeFiles([Progress("p", "envio", "a.bin", 1, 1, 10, 100)])
        tray = fake_tray(files)
        TrayApp._files_items(tray)
        TrayApp.cancel_file_transfers(tray)
        self.assertEqual(files.cancelled, 1)
        self.assertTrue(tray.files_item.hidden)

    def test_a_broken_progress_hides_the_items_and_does_not_raise(self):
        files = FakeFiles()
        files.progress = lambda: 1 / 0
        tray = fake_tray(files)
        with self.assertLogs("Beamer", level="ERROR"):
            TrayApp._files_items(tray)
        self.assertTrue(tray.files_item.hidden)


if __name__ == "__main__":
    unittest.main()
