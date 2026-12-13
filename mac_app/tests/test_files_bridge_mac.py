"""Fase 4, peça 5b (Mac): the file wire on the controller, with a FakeLink and no screen.

The setting is read from the identity's caps (as the real one is); the clipboard's file list and the
inbox are injected. Without `files` on the controller behaves as it did."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from test_bridge import make_controller
    from bridge_fakes import FakeClock
    from fake_link import CAPS, PEER_ID, bring_up
except ImportError as exc:  # AppKit is not here
    raise unittest.SkipTest(str(exc))

from core import file_transfer as ft
from core import protocol

TID = "0123456789abcdef"


class FilesWireTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.controller = make_controller(FakeClock())
        self.addCleanup(self.controller.stop_event.set)
        self.controller.files._root = self.tmp / "in"
        self.controller.files._free_space = lambda p: 10 ** 12
        self.peer = protocol.id_text(PEER_ID)
        self.source = self.tmp / "a.bin"
        self.source.write_bytes(os.urandom(70000))

    def turn_on(self):
        base = self.controller.identity()
        self.controller._identity_fn = lambda: dict(base, caps=list(base["caps"]) + [ft.CAPABILITY])

    def link(self, with_cap=True):
        return bring_up(self.controller, caps=tuple(CAPS) + ((ft.CAPABILITY,) if with_cap else ()))

    def test_off_ignores_an_offer_and_posts_nothing(self):
        link = self.link()
        link.arrives(self.controller, ft.offer_msg(TID, [("a.txt", 3)]))
        self.assertFalse([m for m in link.posted if m["type"].startswith("wos_file_")])
        self.assertFalse((self.tmp / "in").exists())

    def test_on_answers_an_offer_with_want(self):
        self.turn_on()
        link = self.link()
        link.arrives(self.controller, ft.offer_msg(TID, [("a.txt", 3)]))
        self.assertIn(ft.MSG_WANT, [m["type"] for m in link.posted])

    def test_on_but_peer_without_the_cap_is_ignored(self):
        self.turn_on()
        link = self.link(with_cap=False)
        link.arrives(self.controller, ft.offer_msg(TID, [("a.txt", 3)]))
        self.assertFalse([m for m in link.posted if m["type"].startswith("wos_file_")])

    def test_clipboard_sync_offers_the_copied_files(self):
        self.turn_on()
        link = self.link()
        self.controller.files._read_list = lambda: [self.source]
        waiting = self.controller._clip_wait[self.peer] = __import__("collections").deque()
        self.controller._send_clipboard(self.peer, waiting)
        self.controller._clip_wait.pop(self.peer, None)
        self.assertIn(ft.MSG_OFFER, [m["type"] for m in link.posted])

    def test_clipboard_sync_with_files_off_never_reads_the_file_list(self):
        link = self.link()
        called = []
        self.controller.files._read_list = lambda: called.append(1) or [self.source]
        waiting = self.controller._clip_wait[self.peer] = __import__("collections").deque()
        self.controller._send_clipboard(self.peer, waiting)
        self.controller._clip_wait.pop(self.peer, None)
        self.assertEqual(called, [])
        self.assertNotIn(ft.MSG_OFFER, [m["type"] for m in link.posted])


    def test_copied_folder_is_not_offered_and_logs(self):
        self.turn_on()
        link = self.link()
        folder = self.tmp / "pasta"
        folder.mkdir()
        for listed in ([folder], [self.source, folder]):
            self.controller.files._read_list = lambda listed=listed: listed
            waiting = self.controller._clip_wait[self.peer] = __import__("collections").deque()
            with self.assertLogs("Beamer", "WARNING") as logs:
                self.controller._send_clipboard(self.peer, waiting)
            self.controller._clip_wait.pop(self.peer, None)
            self.assertIn("folder", logs.output[0])
        self.assertNotIn(ft.MSG_OFFER, [m["type"] for m in link.posted])

    def test_link_down_mid_transfer_keeps_falhou_and_the_next_transfer_works(self):
        self.turn_on()
        published = []
        self.controller.files._publish = published.append
        self.controller.files._mark = None
        link = self.link()
        data = os.urandom(70000)
        offer = ft.offer_msg(TID, [("a.bin", len(data)), ("b.bin", 3)])
        link.arrives(self.controller, offer)
        link.arrives(self.controller, ft.chunk_msg(TID, 0, 0, data[:32768]))
        self.assertIn(ft.MSG_ACK, link.types())
        link.down(self.controller)
        self.assertEqual(published, [])
        found = sorted(p.name for p in (self.tmp / "in").rglob("*") if p.is_file())
        self.assertEqual(found, ["a.bin.falhou"])
        self.assertEqual(self.controller.files._links, {})
        # reconnected: a whole transfer goes through
        link = self.link()
        tid2 = "fedcba9876543210"
        link.arrives(self.controller, ft.offer_msg(tid2, [("c.txt", 3)]))
        link.arrives(self.controller, ft.chunk_msg(tid2, 0, 0, b"abc"))
        import hashlib
        link.arrives(self.controller, ft.done_msg(tid2, [hashlib.sha256(b"abc").hexdigest()]))
        self.assertEqual([p.name for p in published[0]], ["c.txt"])


if __name__ == "__main__":
    unittest.main()
