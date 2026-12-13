import os
import tempfile
import unittest
from collections import deque
from pathlib import Path

from core import file_transfer as ft
from core import protocol
from core.file_bridge import FileLinks

A_ID = bytes([1]) * 16
B_ID = bytes([2]) * 16


class Machine:
    """One machine's FileLinks with a fake clipboard, a fake link to the other one and a mark log."""

    def __init__(self, root, name, own_id, peer_id, enabled=True, mark_fails=False):
        self.name, self.peer_id = name, peer_id
        self.enabled = enabled
        self.peer_caps = {ft.CAPABILITY}
        self.clipboard = []          # file paths "copied" here
        self.published = []
        self.marked = []
        self.reads = 0
        self.out = deque()

        def mark(path):
            if mark_fails:
                raise OSError("no streams here")
            self.marked.append(path.name)

        def read_list():
            self.reads += 1
            return list(self.clipboard)

        self.files = FileLinks(
            enabled=lambda: self.enabled, caps_of=lambda key: self.peer_caps,
            post=lambda key, message: self.out.append((key, message)) or True,
            read_list=read_list, publish=self.published.append, mark=mark,
            root=Path(root) / name, free_space=lambda p: 10 ** 12)


def pump(a, b, spy=None):
    for _ in range(10000):
        moved = False
        for src, dst in ((a, b), (b, a)):
            if src.out:
                key, message = src.out.popleft()
                assert key == protocol.id_text(dst.own_key if hasattr(dst, "own_key") else src.peer_id)
                if spy:
                    spy(src, message)
                # delivered with the sender as bytes, like a LinkResponder callback
                dst.files.on_message(dst.peer_id, message)
                moved = True
        if not moved:
            return
    raise AssertionError("did not settle")


class FileBridgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.big = self.src / "grande.bin"
        self.big.write_bytes(os.urandom(100000))

    def pair(self, **kw):
        a = Machine(self.tmp, "a", A_ID, B_ID)
        b = Machine(self.tmp, "b", B_ID, A_ID, **kw)
        a.own_key = A_ID
        b.own_key = B_ID
        return a, b

    def test_offer_on_sync_arrives_marked_and_published(self):
        a, b = self.pair()
        a.clipboard = [self.big]
        self.assertIsNotNone(a.files.offer(B_ID))
        kinds = []
        pump(a, b, spy=lambda src, m: kinds.append(m["type"]))
        self.assertEqual(kinds[0], ft.MSG_OFFER)
        self.assertEqual(kinds[-1], ft.MSG_DONE)
        self.assertEqual(b.marked, ["grande.bin"])
        self.assertEqual(len(b.published), 1)
        self.assertEqual(Path(b.published[0][0]).read_bytes(), self.big.read_bytes())

    def test_window_never_exceeds_two_chunks(self):
        a, b = self.pair()
        a.clipboard = [self.big]
        a.files.offer(B_ID)
        flight = {"now": 0, "peak": 0}

        def spy(src, m):
            if m["type"] == ft.MSG_CHUNK:
                flight["now"] += 1
                flight["peak"] = max(flight["peak"], flight["now"])
            elif m["type"] == ft.MSG_ACK:
                flight["now"] -= 1
        pump(a, b, spy=spy)
        self.assertLessEqual(flight["peak"], ft.WINDOW)
        self.assertEqual(len(b.published), 1)

    def test_mark_failure_keeps_file_in_inbox_unpublished(self):
        a, b = self.pair(mark_fails=True)
        a.clipboard = [self.big]
        a.files.offer(B_ID)
        with self.assertLogs("Beamer", level="ERROR"):
            pump(a, b)
        self.assertEqual(b.published, [])
        kept = [p for p in (self.tmp / "b").rglob("grande.bin")]
        self.assertEqual(len(kept), 1)

    def test_setting_off_reads_nothing_and_sends_nothing(self):
        a, b = self.pair()
        a.enabled = False
        a.clipboard = [self.big]
        self.assertIsNone(a.files.offer(B_ID))
        self.assertEqual(a.reads, 0)
        self.assertEqual(len(a.out), 0)

    def test_peer_without_the_cap_gets_nothing_and_clipboard_is_not_read(self):
        a, b = self.pair()
        a.peer_caps = set()
        a.clipboard = [self.big]
        self.assertIsNone(a.files.offer(B_ID))
        self.assertEqual(a.reads, 0)
        self.assertEqual(len(a.out), 0)

    def test_incoming_message_ignored_when_off(self):
        a, b = self.pair()
        a.clipboard = [self.big]
        a.files.offer(B_ID)
        b.enabled = False
        pump(a, b)
        self.assertEqual(b.published, [])
        self.assertFalse((self.tmp / "b").exists())

    def test_peer_key_may_be_bytes_or_text(self):
        a, b = self.pair()
        a.clipboard = [self.big]
        a.files.offer(protocol.id_text(B_ID))
        self.assertIs(a.files.link(B_ID), a.files.link(protocol.id_text(B_ID)))

    def test_empty_clipboard_sends_nothing(self):
        a, b = self.pair()
        self.assertIsNone(a.files.offer(B_ID))
        self.assertEqual(a.reads, 1)
        self.assertEqual(len(a.out), 0)

    def test_forget_cancels_in_flight_transfer(self):
        a, b = self.pair()
        a.clipboard = [self.big]
        a.files.offer(B_ID)
        a.files.forget(B_ID)
        kinds = [m["type"] for _, m in a.out]
        self.assertIn(ft.MSG_CANCEL, kinds)


    def step_until(self, a, b, cond):
        """Deliver one message at a time (a's first) until `cond()`; fail if it never holds."""
        for _ in range(10000):
            if cond():
                return
            for src, dst in ((a, b), (b, a)):
                if src.out:
                    _, message = src.out.popleft()
                    dst.files.on_message(dst.peer_id, message)
                    break
            else:
                break
        self.assertTrue(cond(), "condition never held")

    def received_of(self, m, peer):
        receiver = m.files.link(peer)._receiver
        return receiver.received_bytes if receiver is not None else 0

    def test_link_drop_mid_two_files_keeps_falhou_publishes_nothing_and_next_copy_works(self):
        small = self.src / "nota.txt"
        small.write_bytes(os.urandom(50000))
        a, b = self.pair()
        a.clipboard = [self.big, small]
        a.files.offer(B_ID)
        self.step_until(a, b, lambda: self.received_of(b, A_ID) >= 32768)
        # the link falls: both sides are told, whatever was in flight is lost
        a.files.forget(B_ID)
        b.files.forget(A_ID)
        names = sorted(p.name for p in (self.tmp / "b").rglob("*") if p.is_file())
        self.assertTrue(names and all(n.endswith(".falhou") for n in names), names)
        self.assertEqual(b.published, [])
        self.assertEqual(b.marked, [])
        pump(a, b)  # stale chunks and cancels reach fresh links: ignored
        self.assertEqual(b.published, [])
        # reconnected: a new copy goes through
        self.assertIsNotNone(a.files.offer(B_ID))
        pump(a, b)
        self.assertEqual(sorted(p.name for p in b.published[0]), ["grande.bin", "nota.txt"])
        self.assertEqual(b.published[0][0].read_bytes() + b.published[0][1].read_bytes(),
                         self.big.read_bytes() + small.read_bytes()
                         if b.published[0][0].name == "grande.bin"
                         else small.read_bytes() + self.big.read_bytes())

    def test_new_copy_while_another_is_in_flight_cancels_the_old_one(self):
        small = self.src / "nota.txt"
        small.write_bytes(b"ola")
        a, b = self.pair()
        a.clipboard = [self.big]
        a.files.offer(B_ID)
        self.step_until(a, b, lambda: self.received_of(b, A_ID) >= 32768)
        old = a.files.link(B_ID)._sender
        a.clipboard = [small]
        self.assertIsNotNone(a.files.offer(B_ID))
        self.assertEqual(old.state, "cancelled")
        pump(a, b)
        self.assertEqual([p.name for p in b.published[0]], ["nota.txt"])
        self.assertEqual(len(b.published), 1)
        self.assertTrue(list((self.tmp / "b").rglob("grande.bin.falhou")))
        self.assertFalse(list((self.tmp / "b").rglob("*.parte")))

    def test_pc_clipboard_with_a_folder_offers_nothing_and_logs(self):
        folder = self.src / "pasta"
        folder.mkdir()
        for clipboard in ([folder], [self.big, folder], [folder, self.big]):
            a, b = self.pair()
            a.clipboard = clipboard
            with self.assertLogs("Beamer", "WARNING") as logs:
                self.assertIsNone(a.files.offer(B_ID))
            self.assertIn("folder", logs.output[0])
            self.assertEqual(len(a.out), 0)


if __name__ == "__main__":
    unittest.main()
