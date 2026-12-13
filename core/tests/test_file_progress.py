"""Fase 4, peça 6: FileLinks.progress() / cancel() / on_change, with two machines joined by a fake link.
Cancel is the protocol's wos_file_cancel; partials become `.falhou`; nothing is ever deleted."""

import os
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from core import file_transfer as ft
from core import protocol
from core.file_bridge import FileLinks, menu_text
from core.tests.test_file_bridge import A_ID, B_ID, Machine, pump


def step(src, dst):
    """Deliver the oldest message of `src` to `dst`; return its type."""
    _, message = src.out.popleft()
    dst.files.on_message(dst.peer_id, message)
    return message["type"]


class FileProgressTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        src = self.tmp / "src"
        src.mkdir()
        self.one = src / "um.bin"
        self.one.write_bytes(os.urandom(200000))
        self.two = src / "dois.bin"
        self.two.write_bytes(os.urandom(40000))
        self.a = Machine(self.tmp, "a", A_ID, B_ID)
        self.b = Machine(self.tmp, "b", B_ID, A_ID)
        # Windows will not delete a file still open: end any transfer before the temp dir goes.
        self.addCleanup(self.b.files.cancel)
        self.addCleanup(self.a.files.cancel)
        self.a.clipboard = [self.one, self.two]
        self.events = []
        self.a.files._on_change = lambda: self.events.append(1)

    def start(self):
        """Offer, want, then the first chunk and its ack: part-way through the first file."""
        self.assertIsNotNone(self.a.files.offer(B_ID))
        self.assertEqual(step(self.a, self.b), ft.MSG_OFFER)
        self.assertEqual(step(self.b, self.a), ft.MSG_WANT)
        self.assertEqual(step(self.a, self.b), ft.MSG_CHUNK)
        self.assertEqual(step(self.b, self.a), ft.MSG_ACK)

    def test_idle_has_no_progress_and_cancel_is_false(self):
        self.assertEqual(self.a.files.progress(), [])
        self.assertFalse(self.a.files.cancel())
        self.assertIsNone(menu_text([]))

    def test_sender_and_receiver_snapshots(self):
        self.start()
        (send,) = self.a.files.progress()
        self.assertEqual((send.peer, send.direction, send.name, send.index, send.count),
                         (protocol.id_text(B_ID), "envio", "um.bin", 1, 2))
        self.assertEqual((send.done, send.total), (ft.CHUNK_BYTES, 240000))
        self.assertEqual(send.percent, 13)
        (recv,) = self.b.files.progress()
        self.assertEqual((recv.direction, recv.name, recv.index, recv.count), ("recebimento", "um.bin", 1, 2))
        self.assertEqual((recv.done, recv.total), (ft.CHUNK_BYTES, 240000))

    def test_snapshot_is_immutable_and_a_copy(self):
        self.start()
        (before,) = self.a.files.progress()
        with self.assertRaises(FrozenInstanceError):
            before.done = 1
        while self.a.out or self.b.out:
            pump(self.a, self.b)
        self.assertEqual(before.done, ft.CHUNK_BYTES)  # the old snapshot did not move
        self.assertEqual(self.a.files.progress(), [])  # finished: nothing in flight

    def test_second_file_becomes_the_current_one(self):
        self.start()
        while True:
            (p,) = self.a.files.progress()
            if p.index == 2:
                break
            step(self.a, self.b)
            step(self.b, self.a)
        self.assertEqual(p.name, "dois.bin")

    def test_menu_text(self):
        self.start()
        line, cancel = menu_text(self.a.files.progress())
        self.assertEqual(line, "Files: 13% — um.bin")
        self.assertEqual(cancel, "Cancel transfer")
        both = menu_text(self.a.files.progress() + self.b.files.progress())
        self.assertIn("2 transfers", both[0])

    def test_receiver_cancel_keeps_partial_as_falhou_and_deletes_nothing(self):
        self.start()
        self.assertTrue(self.b.files.cancel())
        self.assertEqual(self.b.files.progress(), [])
        self.assertEqual(self.b.out[-1][1]["type"], ft.MSG_CANCEL)
        inbox = Path(self.tmp / "b")
        names = sorted(p.name for p in inbox.rglob("*") if p.is_file())
        self.assertEqual(len(names), 1)
        self.assertTrue(names[0].endswith(".falhou"), names)
        self.assertEqual(self.b.published, [])
        self.assertEqual(step(self.b, self.a), ft.MSG_CANCEL)  # the sender learns of it
        self.assertEqual(self.a.files.progress(), [])
        self.assertTrue(self.one.exists() and self.two.exists())  # the source is untouched

    def test_sender_cancel_tells_the_receiver(self):
        self.start()
        self.assertTrue(self.a.files.cancel(B_ID))
        self.assertEqual(self.a.files.progress(), [])
        while self.a.out:
            step(self.a, self.b)
        self.assertEqual(self.b.files.progress(), [])
        names = [p.name for p in (self.tmp / "b").rglob("*") if p.is_file()]
        self.assertTrue(names and all(n.endswith(".falhou") for n in names), names)
        self.assertTrue(self.one.exists() and self.two.exists())

    def test_cancel_names_a_peer(self):
        self.start()
        self.assertFalse(self.a.files.cancel(bytes([9]) * 16))
        self.assertEqual(len(self.a.files.progress()), 1)
        self.assertTrue(self.a.files.cancel(protocol.id_text(B_ID)))  # the b64 text names the same peer

    def test_on_change_fires_on_start_and_on_end_and_is_throttled(self):
        clock = {"t": 100.0}
        self.a.files._clock = lambda: clock["t"]
        self.start()
        started = len(self.events)
        self.assertGreaterEqual(started, 1)
        for _ in range(3):  # more acks inside 0.25 s: no more notices
            step(self.a, self.b)
            step(self.b, self.a)
        self.assertEqual(len(self.events), started)
        clock["t"] += 0.3
        step(self.a, self.b)
        step(self.b, self.a)
        self.assertEqual(len(self.events), started + 1)
        before = len(self.events)
        self.a.files.cancel()
        self.assertGreater(len(self.events), before)  # the end is always told

    def test_a_failing_listener_does_not_break_the_transfer(self):
        def boom():
            raise RuntimeError("ui gone")
        self.a.files._on_change = boom
        with self.assertLogs("Beamer", level="ERROR"):
            self.start()
        self.assertEqual(len(self.a.files.progress()), 1)

    def test_forget_still_cancels(self):
        self.start()
        self.a.files.forget(B_ID)
        self.assertEqual(self.a.files.progress(), [])


if __name__ == "__main__":
    unittest.main()
