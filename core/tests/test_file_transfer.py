"""Tests for core.file_transfer: messages, safe names, inbox, Sender <-> Receiver loopback."""

import base64
import hashlib
import os
import tempfile
import time
import unittest
from collections import deque
from pathlib import Path

from core import file_transfer as ft

ID = "0123456789abcdef"
BIG = lambda p: 10 ** 12  # plenty of free disk


class MessageTests(unittest.TestCase):
    def test_new_id(self):
        a, b = ft.new_id(), ft.new_id()
        self.assertRegex(a, r"^[0-9a-f]{16}$")
        self.assertNotEqual(a, b)

    def test_constants(self):
        self.assertEqual(ft.CAPABILITY, "wos_files")
        self.assertEqual(ft.CHUNK_BYTES, 32768)
        self.assertEqual(ft.WINDOW, 2)
        self.assertEqual(ft.MAX_FILES, 256)
        self.assertEqual(ft.DEFAULT_LIMIT, 512 * 1024 * 1024)

    def test_offer_roundtrip(self):
        r = ft.read(ft.offer_msg(ID, [("a.txt", 3), ("b.bin", 0)]))
        self.assertEqual(r["type"], ft.MSG_OFFER)
        self.assertEqual(r["files"], [{"name": "a.txt", "size": 3}, {"name": "b.bin", "size": 0}])
        self.assertEqual(r["total"], 3)

    def test_want_cancel_ack_roundtrip(self):
        self.assertEqual(ft.read(ft.want_msg(ID)), {"type": ft.MSG_WANT, "id": ID})
        for why in ft.CANCEL_REASONS:
            self.assertEqual(ft.read(ft.cancel_msg(ID, why))["why"], why)
        self.assertEqual(ft.read(ft.ack_msg(ID, 7))["seq"], 7)

    def test_chunk_roundtrip(self):
        data = bytes(range(256)) * 128  # exactly 32 KiB
        r = ft.read(ft.chunk_msg(ID, 2, 9, data))
        self.assertEqual((r["index"], r["seq"], r["data"]), (2, 9, data))

    def test_done_roundtrip(self):
        h = [hashlib.sha256(b"x").hexdigest(), hashlib.sha256(b"").hexdigest()]
        self.assertEqual(ft.read(ft.done_msg(ID, h))["sha256"], h)

    def test_read_rejects_bad_shapes(self):
        good_chunk = ft.chunk_msg(ID, 0, 0, b"abc")
        good_offer = ft.offer_msg(ID, [("a", 1)])
        good_done = ft.done_msg(ID, ["0" * 64])
        bad = [None, 5, "x", [], {}, {"type": ft.MSG_WANT},
               {"type": ft.MSG_WANT, "id": "ABCDEF0123456789"},
               {"type": ft.MSG_WANT, "id": "0123"},
               {"type": ft.MSG_WANT, "id": 5},
               {"type": "other", "id": ID},
               {"type": 3, "id": ID},
               ft.cancel_msg(ID, "nope"),
               {"type": ft.MSG_CANCEL, "id": ID},
               {"type": ft.MSG_CANCEL, "id": ID, "why": 1},
               dict(good_chunk, b64="***not base64***"),
               dict(good_chunk, b64="abc"),  # bad padding
               dict(good_chunk, b64=""),
               dict(good_chunk, b64=5),
               dict(good_chunk, b64=base64.b64encode(b"x" * (ft.CHUNK_BYTES + 1)).decode()),
               dict(good_chunk, index=-1), dict(good_chunk, index=256),
               dict(good_chunk, index=True), dict(good_chunk, index="0"),
               dict(good_chunk, seq=-1), dict(good_chunk, seq=1.0),
               dict(good_chunk, seq=None),
               dict(good_offer, total=2),
               dict(good_offer, total="1"),
               dict(good_offer, files=[]),
               dict(good_offer, files="a"),
               dict(good_offer, files=["a"]),
               dict(good_offer, files=[{"name": "a", "size": -1}], total=-1),
               dict(good_offer, files=[{"name": "a", "size": True}], total=1),
               dict(good_offer, files=[{"name": "a", "size": 1.5}], total=1),
               dict(good_offer, files=[{"name": "../x", "size": 1}]),
               dict(good_offer, files=[{"name": "CON", "size": 1}]),
               dict(good_offer, files=[{"size": 1}]),
               ft.offer_msg(ID, [("f%d" % i, 1) for i in range(257)]),
               {"type": ft.MSG_ACK, "id": ID},
               {"type": ft.MSG_ACK, "id": ID, "seq": -3},
               dict(good_done, sha256=["0" * 63]),
               dict(good_done, sha256=["G" * 64]),
               dict(good_done, sha256=["A" * 64]),
               dict(good_done, sha256=[]),
               dict(good_done, sha256="0" * 64),
               dict(good_done, sha256=["0" * 64] * 257)]
        for m in bad:
            self.assertIsNone(ft.read(m), m if not isinstance(m, dict) else str(m)[:120])

    def test_read_accepts_256_files_and_not_257(self):
        self.assertIsNotNone(ft.read(ft.offer_msg(ID, [("f%d" % i, 1) for i in range(256)])))
        self.assertIsNone(ft.read(ft.offer_msg(ID, [("f%d" % i, 1) for i in range(257)])))

    def test_read_never_raises(self):
        weird = [{"type": ft.MSG_CHUNK, "id": ID, "index": 0, "seq": 0, "b64": "éééé"},
                 {"type": ft.MSG_OFFER, "id": ID, "files": [None], "total": 0},
                 {"type": ft.MSG_OFFER, "id": ID, "files": [{"name": "\ud800", "size": 1}], "total": 1},
                 {"type": ft.MSG_DONE, "id": ID, "sha256": [None]},
                 {"type": [], "id": {}}, {1: 2}]
        for m in weird:
            self.assertIsNone(ft.read(m))


class SafeNameTests(unittest.TestCase):
    def test_good(self):
        for n in ["a.txt", "foto 1.jpg", "relatório.pdf", "a.tar.gz", ".bashrc", "CONSOLE.txt",
                  "COM10", "x" * 255, "é" * 127, "a b", "ok-name_1 (2).doc"]:
            self.assertEqual(ft.safe_name(n), n, n)

    def test_bad(self):
        bad = ["", ".", "..", "a/b", "a\\b", "c:x", "a\x00b", "a\x01", "a\x1f", "a\x7f", "\n",
               "CON", "con", "Nul.txt", "aux.tar.gz", "PRN", "COM1", "com9.txt", "LPT1", "lpt9.log",
               "CON .txt", "COM¹",
               "a.", "a ", "a..", "x" * 256, "é" * 128,
               "a<b", "a>b", 'a"b', "a|b", "a?b", "a*b", "\ud800",
               None, 5, b"abc", ["a"]]
        for n in bad:
            self.assertIsNone(ft.safe_name(n), repr(n))


class InboxTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "WindowsOS"

    def test_begin_dated_and_collision(self):
        now = lambda: time.mktime((2026, 11, 17, 9, 5, 7, 0, 0, -1))
        a = ft.Inbox(self.root, now=now).begin(ID)
        b = ft.Inbox(self.root, now=now).begin(ID)
        c = ft.Inbox(self.root, now=now).begin(ID)
        self.assertEqual(a.name, "2026-11-17 09.05.07")
        self.assertEqual(b.name, "2026-11-17 09.05.07 (2)")
        self.assertEqual(c.name, "2026-11-17 09.05.07 (3)")
        self.assertTrue(a.is_dir() and b.is_dir() and c.is_dir())

    def test_part_to_final(self):
        ib = ft.Inbox(self.root)
        d = ib.begin(ID)
        f = ib.open_part("a.txt")
        f.write(b"hello")
        self.assertTrue((d / "a.txt.parte").exists())
        p = ib.finish("a.txt")
        self.assertEqual(p, d / "a.txt")
        self.assertEqual(p.read_bytes(), b"hello")
        self.assertFalse((d / "a.txt.parte").exists())

    def test_final_collision_numbers(self):
        ib = ft.Inbox(self.root)
        d = ib.begin(ID)
        (d / "a.txt").write_bytes(b"old")
        (d / "a (2).txt").write_bytes(b"old2")
        ib.open_part("a.txt").write(b"new")
        p = ib.finish("a.txt")
        self.assertEqual(p.name, "a (3).txt")
        self.assertEqual((d / "a.txt").read_bytes(), b"old")  # not overwritten
        self.assertEqual(p.read_bytes(), b"new")

    def test_fail_renames(self):
        ib = ft.Inbox(self.root)
        d = ib.begin(ID)
        ib.open_part("a.bin").write(b"abc")
        p = ib.fail("a.bin")
        self.assertEqual(p, d / "a.bin.falhou")
        self.assertEqual(p.read_bytes(), b"abc")
        self.assertFalse((d / "a.bin.parte").exists())
        self.assertIsNone(ib.fail("a.bin"))  # nothing left to rename

    def test_nothing_deleted(self):
        ib = ft.Inbox(self.root)
        d = ib.begin(ID)
        ib.open_part("a").write(b"1")
        ib.open_part("b").write(b"2")
        ib.open_part("c").write(b"3")
        ib.close("c")
        ib.finish("a")
        ib.fail("b")
        names = sorted(p.name for p in d.iterdir())
        self.assertEqual(names, ["a", "b.falhou", "c.parte"])
        self.assertEqual(sum(p.stat().st_size for p in d.iterdir()), 3)


class Link:
    """In-memory link between a Sender and a Receiver; counts chunks in flight."""

    def __init__(self):
        self.to_rx = deque()
        self.to_tx = deque()
        self.inflight = 0
        self.max_inflight = 0
        self.chunks = 0
        self.log = []

    def tx_post(self, m):
        self.log.append(("tx", m["type"]))
        if m["type"] == ft.MSG_CHUNK:
            self.inflight += 1
            self.chunks += 1
            self.max_inflight = max(self.max_inflight, self.inflight)
        self.to_rx.append(m)

    def rx_post(self, m):
        self.log.append(("rx", m["type"]))
        self.to_tx.append(m)

    def run(self, sender, receiver, tamper=None):
        """Deliver messages until both queues are empty; return Paths from `done`, if any."""
        paths = None
        while self.to_rx or self.to_tx:
            while self.to_rx:
                m = self.to_rx.popleft()
                if tamper:
                    m = tamper(m)
                    if m is None:
                        continue
                r = ft.read(m)
                if r is None:
                    continue
                if r["type"] == ft.MSG_OFFER:
                    receiver.accept()
                elif r["type"] == ft.MSG_CHUNK:
                    receiver.on_chunk(r)
                elif r["type"] == ft.MSG_DONE:
                    paths = receiver.on_done(r)
                elif r["type"] == ft.MSG_CANCEL:
                    receiver.on_cancel(r["why"])
            while self.to_tx:
                r = ft.read(self.to_tx.popleft())
                if r is None:
                    continue
                if r["type"] == ft.MSG_WANT:
                    sender.on_want()
                elif r["type"] == ft.MSG_ACK:
                    self.inflight -= 1
                    sender.on_ack(r["seq"])
                elif r["type"] == ft.MSG_CANCEL:
                    sender.on_cancel(r["why"])
        return paths


class TransferBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.src = Path(self._tmp.name) / "src"
        self.src.mkdir()
        self.root = Path(self._tmp.name) / "in"

    def make_files(self, sizes, names=None):
        out = []
        for i, size in enumerate(sizes):
            name = names[i] if names else "f%d.bin" % i
            p = self.src / ("%d_%s" % (i, name))
            p.write_bytes(os.urandom(size))
            out.append((p, name, size))
        return out

    def setup_transfer(self, files, limit=ft.DEFAULT_LIMIT, free=BIG, **kw):
        link = Link()
        sender = ft.Sender(ID, files, link.tx_post, **kw)
        sender.start()
        offer = ft.read(link.to_rx.popleft())
        self.assertIsNotNone(offer)
        inbox = ft.Inbox(self.root)
        rx = ft.Receiver(offer, inbox, link.rx_post, limit=limit, free_space=free)
        link.to_rx.appendleft(offer_for_run(offer))
        return link, sender, rx, inbox


def offer_for_run(offer):
    return ft.offer_msg(offer["id"], [(f["name"], f["size"]) for f in offer["files"]])


class LoopbackTests(TransferBase):
    def roundtrip(self, sizes, names=None):
        files = self.make_files(sizes, names)
        link, sender, rx, inbox = self.setup_transfer(files)
        paths = link.run(sender, rx)
        self.assertEqual(sender.state, "done")
        self.assertEqual(rx.state, "done")
        self.assertEqual(len(paths), len(files))
        for (src, name, size), p in zip(files, paths):
            self.assertEqual(p.read_bytes(), src.read_bytes())
            self.assertEqual(p.stat().st_size, size)
            if names is None:
                self.assertEqual(p.name, name)
        self.assertEqual(sender.sent_bytes, sum(f[2] for f in files))
        self.assertLessEqual(link.max_inflight, ft.WINDOW)
        left = [q.name for q in inbox.dir.iterdir() if q.suffix in (".parte", ".falhou")]
        self.assertEqual(left, [])
        return link, paths

    def test_zero_bytes(self):
        link, _ = self.roundtrip([0])
        self.assertEqual(link.chunks, 0)

    def test_one_byte(self):
        link, _ = self.roundtrip([1])
        self.assertEqual(link.chunks, 1)

    def test_exact_chunk(self):
        link, _ = self.roundtrip([ft.CHUNK_BYTES])
        self.assertEqual(link.chunks, 1)

    def test_chunk_plus_one(self):
        link, _ = self.roundtrip([ft.CHUNK_BYTES + 1])
        self.assertEqual(link.chunks, 2)

    def test_three_files(self):
        link, _ = self.roundtrip([100 * 1024, 0, 200 * 1024 + 5])
        self.assertEqual(link.chunks, 4 + 7)

    def test_duplicate_names(self):
        _, paths = self.roundtrip([10, 20], names=["same.txt", "same.txt"])
        self.assertEqual(len({p.name for p in paths}), 2)

    def test_hashes_in_done(self):
        files = self.make_files([5, 70000])
        link, sender, rx, _ = self.setup_transfer(files)
        link.run(sender, rx)
        done = [m for m in link.log if m == ("tx", ft.MSG_DONE)]
        self.assertEqual(len(done), 1)
        want = [hashlib.sha256(p.read_bytes()).hexdigest() for p, _, _ in files]
        self.assertEqual([h.hexdigest() for h in rx._hashes], want)

    def test_window_one_and_three(self):
        for w in (1, 3):
            files = self.make_files([200 * 1024])
            link, sender, rx, _ = self.setup_transfer(files, window=w)
            link.run(sender, rx)
            self.assertEqual(sender.state, "done")
            self.assertEqual(link.max_inflight, w)

    def test_window_never_above_two(self):
        files = self.make_files([ft.CHUNK_BYTES * 10])
        link, sender, rx, _ = self.setup_transfer(files)
        link.run(sender, rx)
        self.assertEqual(link.max_inflight, 2)
        self.assertEqual(link.chunks, 10)

    def test_reads_piecewise(self):
        files = self.make_files([ft.CHUNK_BYTES * 5 + 7])
        sizes = []
        real = {}

        def reader(path, off, n):
            sizes.append(n)
            with open(path, "rb") as f:
                f.seek(off)
                return f.read(n)
        link, sender, rx, _ = self.setup_transfer(files, read_chunk=reader)
        link.run(sender, rx)
        self.assertEqual(sender.state, "done")
        self.assertTrue(all(n <= ft.CHUNK_BYTES for n in sizes))
        self.assertEqual(sum(sizes), files[0][2])

    def test_short_read_cancels_io(self):
        files = self.make_files([100])
        link, sender, rx, _ = self.setup_transfer(files, read_chunk=lambda p, o, n: b"x")
        link.run(sender, rx)
        self.assertEqual(sender.state, "cancelled")
        self.assertEqual(sender.why, "io")
        self.assertEqual(rx.state, "cancelled")

    def test_throughput_report(self):
        size = 16 * 1024 * 1024
        files = self.make_files([size])
        link, sender, rx, _ = self.setup_transfer(files)
        t0 = time.perf_counter()
        link.run(sender, rx)
        dt = time.perf_counter() - t0
        self.assertEqual(sender.state, "done")
        print("\nTHROUGHPUT loopback: %.1f MB/s (%d MiB in %.2f s, %d chunks)"
              % (size / dt / 1e6, size >> 20, dt, link.chunks))


class CancelTests(TransferBase):
    def test_too_big(self):
        files = self.make_files([1000])
        link, sender, rx, _ = self.setup_transfer(files, limit=999)
        link.run(sender, rx)
        self.assertEqual((rx.state, rx.why), ("cancelled", "too_big"))
        self.assertEqual((sender.state, sender.why), ("cancelled", "too_big"))
        self.assertEqual(link.chunks, 0)

    def test_at_limit_is_ok(self):
        files = self.make_files([1000])
        link, sender, rx, _ = self.setup_transfer(files, limit=1000)
        link.run(sender, rx)
        self.assertEqual(rx.state, "done")

    def test_no_space(self):
        files = self.make_files([1000])
        need = 1000 + ft.FREE_MARGIN
        link, sender, rx, _ = self.setup_transfer(files, free=lambda p: need - 1)
        link.run(sender, rx)
        self.assertEqual((rx.state, rx.why), ("cancelled", "no_space"))
        self.assertEqual(sender.why, "no_space")
        self.assertEqual(link.chunks, 0)

    def test_space_exact_is_ok(self):
        files = self.make_files([1000])
        link, sender, rx, _ = self.setup_transfer(files, free=lambda p: 1000 + ft.FREE_MARGIN)
        link.run(sender, rx)
        self.assertEqual(rx.state, "done")

    def test_tampered_hash(self):
        files = self.make_files([70000, 10])
        link, sender, rx, inbox = self.setup_transfer(files)

        def tamper(m):
            if m["type"] == ft.MSG_DONE:
                m = dict(m, sha256=["0" * 64, m["sha256"][1]])
            return m
        paths = link.run(sender, rx, tamper=tamper)
        self.assertIsNone(paths)
        self.assertEqual((rx.state, rx.why), ("cancelled", "bad_hash"))
        names = sorted(p.name for p in inbox.dir.iterdir())
        self.assertEqual(names, ["f0.bin.falhou", "f1.bin.falhou"])

    def test_tampered_data_fails_hash(self):
        files = self.make_files([100])

        link, sender, rx, inbox = self.setup_transfer(files)

        def tamper(m):
            if m["type"] == ft.MSG_CHUNK:
                m = dict(m, b64=base64.b64encode(b"z" * 100).decode())
            return m
        link.run(sender, rx, tamper=tamper)
        self.assertEqual(rx.why, "bad_hash")
        self.assertEqual([p.name for p in inbox.dir.iterdir()], ["f0.bin.falhou"])

    def test_out_of_order_chunk(self):
        files = self.make_files([ft.CHUNK_BYTES * 3])
        link, sender, rx, inbox = self.setup_transfer(files)
        dropped = []

        def tamper(m):
            if m["type"] == ft.MSG_CHUNK and m["seq"] == 0 and not dropped:
                dropped.append(m)
                return None  # chunk 1 then arrives first
            return m
        link.run(sender, rx, tamper=tamper)
        self.assertEqual((rx.state, rx.why), ("cancelled", "bad_chunk"))
        self.assertEqual(sender.why, "bad_chunk")
        self.assertEqual([p.name for p in inbox.dir.iterdir()], [])  # nothing was stored

    def test_repeated_chunk(self):
        files = self.make_files([ft.CHUNK_BYTES * 3])
        link, sender, rx, inbox = self.setup_transfer(files)

        def tamper(m):
            if m["type"] == ft.MSG_CHUNK and m["seq"] == 1:
                m = dict(m, seq=0)
            return m
        link.run(sender, rx, tamper=tamper)
        self.assertEqual(rx.why, "bad_chunk")
        self.assertEqual([p.name for p in inbox.dir.iterdir()], ["f0.bin.falhou"])

    def test_chunk_beyond_declared_size(self):
        files = self.make_files([50])
        link, sender, rx, inbox = self.setup_transfer(files)
        rx.accept()
        link.to_tx.clear()
        rx.on_chunk(ft.read(ft.chunk_msg(ID, 0, 0, b"a" * 30)))
        rx.on_chunk(ft.read(ft.chunk_msg(ID, 0, 1, b"a" * 21)))  # 51 > 50
        self.assertEqual((rx.state, rx.why), ("cancelled", "bad_chunk"))
        self.assertEqual([p.name for p in inbox.dir.iterdir()], ["f0.bin.falhou"])
        self.assertEqual((inbox.dir / "f0.bin.falhou").read_bytes(), b"a" * 30)

    def test_chunk_for_zero_size_file(self):
        files = self.make_files([0])
        link, sender, rx, inbox = self.setup_transfer(files)
        rx.accept()
        rx.on_chunk(ft.read(ft.chunk_msg(ID, 0, 0, b"a")))
        self.assertEqual(rx.why, "bad_chunk")

    def test_wrong_file_index(self):
        files = self.make_files([10, 10])
        link, sender, rx, inbox = self.setup_transfer(files)
        rx.accept()
        rx.on_chunk(ft.read(ft.chunk_msg(ID, 1, 0, b"a" * 10)))
        self.assertEqual(rx.why, "bad_chunk")

    def test_done_before_complete(self):
        files = self.make_files([10])
        link, sender, rx, inbox = self.setup_transfer(files)
        rx.accept()
        self.assertIsNone(rx.on_done(ft.read(ft.done_msg(ID, ["0" * 64]))))
        self.assertEqual(rx.why, "bad_chunk")

    def test_sender_ack_out_of_order(self):
        files = self.make_files([ft.CHUNK_BYTES * 4])
        posted = []
        s = ft.Sender(ID, files, posted.append)
        s.start()
        s.on_want()
        self.assertEqual([m["seq"] for m in posted if m["type"] == ft.MSG_CHUNK], [0, 1])
        s.on_ack(1)  # oldest in flight is 0
        self.assertEqual(s.state, "cancelled")
        self.assertEqual(posted[-1], ft.cancel_msg(ID, "bad_chunk"))

    def test_sender_cancel_and_remote_cancel(self):
        files = self.make_files([ft.CHUNK_BYTES * 4])
        posted = []
        s = ft.Sender(ID, files, posted.append)
        s.start()
        s.on_want()
        s.cancel("declined")
        self.assertEqual(s.state, "cancelled")
        n = len(posted)
        s.on_ack(0)
        s.on_want()
        self.assertEqual(len(posted), n)  # silent after cancel
        s2 = ft.Sender(ID, files, posted.append)
        s2.start()
        s2.on_cancel("off")
        self.assertEqual((s2.state, s2.why), ("cancelled", "off"))

    def test_receiver_remote_cancel_keeps_partials(self):
        files = self.make_files([100])
        link, sender, rx, inbox = self.setup_transfer(files)
        rx.accept()
        rx.on_chunk(ft.read(ft.chunk_msg(ID, 0, 0, b"q" * 40)))
        rx.on_cancel("gone")
        self.assertEqual(rx.state, "cancelled")
        self.assertEqual([p.name for p in inbox.dir.iterdir()], ["f0.bin.falhou"])

    def test_sender_rejects_bad_names(self):
        with self.assertRaises(ValueError):
            ft.Sender(ID, [(Path("x"), "../x", 1)], lambda m: None)
        with self.assertRaises(ValueError):
            ft.Sender(ID, [], lambda m: None)


if __name__ == "__main__":
    unittest.main()
