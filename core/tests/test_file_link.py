import os
import tempfile
import unittest
from collections import deque
from pathlib import Path

from core import file_transfer as ft
from core.file_link import FileLink


class Side:
    """One machine: a FileLink, an inbox folder and a log of what reached its clipboard."""

    def __init__(self, root, name, enabled=True):
        self.name = name
        self.enabled = enabled
        self.caps = {ft.CAPABILITY}
        self.out = deque()
        self.published = []
        self.root = Path(root) / name
        self.link = FileLink(
            lambda m: self.out.append(m) or True, self.root / "in",
            enabled=lambda: self.enabled, peer_caps=lambda: self.caps,
            publish=self.published.append, free_space=lambda p: 10 ** 12)


def pump(a, b, tamper=None, spy=None):
    """Deliver queued messages one at a time (no recursion) until both outboxes are empty."""
    for _ in range(10000):
        moved = False
        for src, dst in ((a, b), (b, a)):
            if src.out:
                message = src.out.popleft()
                if spy:
                    spy(src, message)
                if tamper:
                    message = tamper(message)
                dst.link.on_message(message)
                moved = True
        if not moved:
            return
    raise AssertionError("did not settle")


class FileLinkTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.pc, self.mac = Side(self.tmp, "pc"), Side(self.tmp, "mac")
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.big = self.src / "grande.bin"
        self.big.write_bytes(os.urandom(70000))  # three chunks
        self.small = self.src / "nota.txt"
        self.small.write_bytes(b"ola")

    def received(self):
        return sorted(self.mac.root.rglob("*")) if self.mac.root.exists() else []

    def test_two_files_arrive_and_are_published(self):
        inflight, peak = [0], [0]

        def spy(src, message):
            if message["type"] == ft.MSG_CHUNK:
                inflight[0] += 1
                peak[0] = max(peak[0], inflight[0])
            elif message["type"] == ft.MSG_ACK:
                inflight[0] -= 1

        self.assertIsNotNone(self.pc.link.on_local_files([self.big, self.small]))
        pump(self.pc, self.mac, spy=spy)
        self.assertEqual(len(self.mac.published), 1)
        got = self.mac.published[0]
        self.assertEqual([p.name for p in got], ["grande.bin", "nota.txt"])
        self.assertEqual(got[0].read_bytes(), self.big.read_bytes())
        self.assertEqual(got[1].read_bytes(), b"ola")
        self.assertEqual(got[0].parent.parent, self.mac.root / "in")
        self.assertFalse([p for p in self.received() if p.suffix in (".parte", ".falhou")])
        self.assertLessEqual(peak[0], ft.WINDOW)

    def test_received_files_are_not_offered_back(self):
        self.pc.link.on_local_files([self.small])
        pump(self.pc, self.mac)
        self.assertIsNone(self.mac.link.on_local_files(self.mac.published[0]))
        self.assertFalse(self.mac.out)

    def test_without_the_peer_cap_nothing_is_sent(self):
        self.pc.caps = set()
        self.assertIsNone(self.pc.link.on_local_files([self.small]))
        self.assertFalse(self.pc.out)

    def test_setting_off_sends_nothing_and_ignores_offers(self):
        self.pc.enabled = False
        self.assertIsNone(self.pc.link.on_local_files([self.small]))
        self.assertFalse(self.pc.out)
        self.mac.link.on_local_files([self.small])  # the Mac offers; the PC has it off
        pump(self.mac, self.pc)
        self.assertFalse(self.pc.out)
        self.assertFalse(self.pc.published)
        self.assertFalse(self.pc.root.exists())

    def test_receiver_without_the_cap_ignores_the_offer(self):
        self.mac.link.on_local_files([self.small])
        self.pc.caps = set()  # the PC does not see the cap in the peer
        pump(self.mac, self.pc)
        self.assertFalse(self.pc.out)
        self.assertFalse(self.pc.published)

    def test_wrong_sha256_marks_falhou_and_publishes_nothing(self):
        def tamper(message):
            if message["type"] == ft.MSG_DONE:
                message = dict(message, sha256=["0" * 64] * len(message["sha256"]))
            return message

        self.pc.link.on_local_files([self.big, self.small])
        pump(self.pc, self.mac, tamper=tamper)
        self.assertEqual(self.mac.published, [])
        names = [p.name for p in self.received()]
        self.assertIn("grande.bin.falhou", names)
        self.assertNotIn("grande.bin", names)
        self.assertFalse([n for n in names if n.endswith(".parte")])

    def test_malicious_name_is_refused(self):
        for bad in ("..\\evil.txt", "../evil.txt", "CON", "a\x00b", "x."):
            tid = ft.new_id()
            self.mac.link.on_message({"type": ft.MSG_OFFER, "id": tid,
                                      "files": [{"name": bad, "size": 3}], "total": 3})
            self.assertEqual([m["type"] for m in self.mac.out], [ft.MSG_CANCEL], bad)
            self.assertEqual(self.mac.out.popleft()["why"], "declined")
        self.assertFalse(self.mac.root.exists())

    def test_folder_in_selection_is_not_offered(self):
        self.assertIsNone(self.pc.link.on_local_files([self.small, self.src]))
        self.assertFalse(self.pc.out)

    def test_too_big_offer_is_declined_by_receiver(self):
        self.mac.link._limit = 10
        self.pc.link.on_local_files([self.big])
        pump(self.pc, self.mac)
        self.assertEqual(self.mac.published, [])
        self.assertEqual(self.pc.link._sender.state, "cancelled")
        self.assertEqual(self.pc.link._sender.why, "too_big")


    def test_selection_with_a_folder_is_refused_whole_and_logged(self):
        for paths in ([self.src], [self.small, self.src], [self.src, self.small]):
            with self.assertLogs("Beamer", "WARNING") as logs:
                self.assertIsNone(self.pc.link.on_local_files(paths))
            self.assertIn("folder", logs.output[0])
            self.assertFalse(self.pc.out)

    def many(self, n):
        folder = self.tmp / ("many%d" % n)
        folder.mkdir()
        files = []
        for i in range(n):
            f = folder / ("f%03d.txt" % i)
            f.write_bytes(b"x")
            files.append(f)
        return files

    def test_more_files_than_the_cap_are_not_offered_and_logged(self):
        self.assertEqual(ft.MAX_FILES, 256)
        with self.assertLogs("Beamer", "WARNING") as logs:
            self.assertIsNone(self.pc.link.on_local_files(self.many(ft.MAX_FILES + 1)))
        self.assertIn("too_many", logs.output[0])
        self.assertFalse(self.pc.out)

    def test_exactly_the_cap_still_goes_through(self):
        files = self.many(ft.MAX_FILES)
        self.assertIsNotNone(self.pc.link.on_local_files(files))
        pump(self.pc, self.mac)
        self.assertEqual(len(self.mac.published[0]), ft.MAX_FILES)

    def test_receiver_refuses_an_offer_past_the_cap_with_why(self):
        offer = {"type": ft.MSG_OFFER, "id": ft.new_id(),
                 "files": [{"name": "f%d" % i, "size": 1} for i in range(ft.MAX_FILES + 1)],
                 "total": ft.MAX_FILES + 1}
        with self.assertLogs("Beamer", "WARNING"):
            self.mac.link.on_message(offer)
        sent = [m for m in self.mac.out]
        self.assertEqual([(m["type"], m["why"]) for m in sent], [(ft.MSG_CANCEL, "too_many")])
        self.assertIsNotNone(ft.read(sent[0]))
        self.assertFalse(self.mac.root.exists())

    def test_total_over_the_limit_is_refused_with_why_and_logged(self):
        self.mac.link._limit = 10
        self.pc.link.on_local_files([self.big])
        with self.assertLogs("Beamer", "WARNING") as logs:
            pump(self.pc, self.mac)
        self.assertTrue(any("too_big" in line for line in logs.output))
        self.assertEqual(self.pc.link._sender.why, "too_big")

    def step_until(self, cond):
        for _ in range(10000):
            if cond():
                return
            for src, dst in ((self.pc, self.mac), (self.mac, self.pc)):
                if src.out:
                    dst.link.on_message(src.out.popleft())
                    break
            else:
                break
        self.assertTrue(cond())

    def got(self):
        r = self.mac.link._receiver
        return r.received_bytes if r is not None else 0

    def falhou(self):
        return sorted(p.name for p in self.mac.root.rglob("*.falhou"))

    def test_drop_mid_transfer_keeps_falhou_and_the_next_copy_works(self):
        self.pc.link.on_local_files([self.big, self.small])
        self.step_until(lambda: self.mac.link._receiver is not None
                        and self.mac.link._receiver.received_bytes >= 32768)
        self.pc.link.drop()
        self.mac.link.drop()
        self.assertEqual(self.pc.link._sender.state, "cancelled")
        self.assertEqual(self.mac.link._receiver.state, "cancelled")
        self.assertEqual(self.falhou(), ["grande.bin.falhou"])
        self.assertFalse(list(self.mac.root.rglob("*.parte")))
        self.assertEqual(self.mac.published, [])
        pump(self.pc, self.mac)  # the cancels and stale chunks: nothing is published
        self.assertEqual(self.mac.published, [])
        self.assertIsNotNone(self.pc.link.on_local_files([self.big, self.small]))
        pump(self.pc, self.mac)
        self.assertEqual(len(self.mac.published), 1)
        self.assertEqual(self.falhou(), ["grande.bin.falhou"])  # the old partial is still there

    def test_new_copy_cancels_the_old_transfer_with_a_cancel_message(self):
        self.pc.link.on_local_files([self.big])
        self.step_until(lambda: self.got() >= 32768)
        old = self.pc.link._sender
        self.pc.link.on_local_files([self.small])
        self.assertEqual(old.state, "cancelled")
        self.assertEqual(old.why, "gone")
        kinds = [m["type"] for m in self.pc.out]
        self.assertIn(ft.MSG_CANCEL, kinds)
        self.assertEqual(kinds[-1], ft.MSG_OFFER)
        pump(self.pc, self.mac)
        self.assertEqual([p.name for p in self.mac.published[0]], ["nota.txt"])
        self.assertEqual(self.falhou(), ["grande.bin.falhou"])
        self.assertFalse(list(self.mac.root.rglob("*.parte")))

    def test_new_offer_while_receiving_cancels_the_old_receiver(self):
        self.pc.link.on_local_files([self.big])
        self.step_until(lambda: self.got() >= 32768)
        old = self.mac.link._receiver
        self.mac.out.clear()
        self.mac.link.on_message(ft.offer_msg(ft.new_id(), [("outro.txt", 3)]))
        self.assertEqual(old.state, "cancelled")
        self.assertEqual(old.why, "declined")
        posted = [m["type"] for m in self.mac.out]
        self.assertEqual(posted, [ft.MSG_CANCEL, ft.MSG_WANT])
        self.assertEqual(self.mac.out[0]["id"], old.id)
        pump(self.pc, self.mac)  # the old sender learns of it and lets go of its file
        self.assertEqual(self.pc.link._sender.state, "cancelled")
        self.assertEqual(self.falhou(), ["grande.bin.falhou"])


if __name__ == "__main__":
    unittest.main()
