"""Fase 4, peça 5b: how long a key waits behind a file transfer on the same link.

Real encrypted loopback links (as test_link_latency): the controller's OutboundLink and the
LinkResponder, a FileLink on each end, a 16 MiB file. A key is sent every 20 ms; the delay is the time
from `send_input` to the responder's injector being called, without and with the transfer running.
The numbers are printed; the only assertions are that the transfer completes intact and that the
window never goes past 2 chunks. Set BEAMER_LATENCY_OUT to a file to also write the numbers there.
"""

import hashlib
import os
import statistics
import tempfile
import threading
import time
import unittest
from pathlib import Path

from core import file_transfer as ft
from core import protocol
from core.file_link import FileLink
from core.tests.responder_harness import B, HERE, TOKENS, CAPS, Machine, entry, wait_for
from core.tests.test_link import Side

ALL_CAPS = list(CAPS) + [ft.CAPABILITY]
SIZE = int(os.environ.get("BEAMER_LAT_MIB", "16")) * 1024 * 1024


class Hooked(list):
    def __init__(self, hook):
        super().__init__()
        self.hook = hook

    def append(self, message):
        self.hook(message)


def p95(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(0.95 * (len(values) - 1))))]


class KeyBehindTransferTest(unittest.TestCase):
    def test_key_delay_with_and_without_a_16_mib_transfer(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        source = root / "grande.bin"
        data = os.urandom(1024 * 1024) * (SIZE // (1024 * 1024))
        source.write_bytes(data)
        want = hashlib.sha256(data).hexdigest()

        machine = Machine([entry(B, "A")], caps=ALL_CAPS).start()
        self.addCleanup(machine.stop)
        side = Side(machine)
        side.identity = lambda **fields: Side.identity(side, caps=ALL_CAPS)
        controller = {}
        side.messages = Hooked(lambda m: controller["files"].on_message(m)
                               if str(m.get("type", "")).startswith("wos_file_") else None)
        link = side.link()
        self.addCleanup(link.stop)

        done = threading.Event()
        published = []
        in_flight = {"now": 0, "peak": 0}

        def post_from_controller(message):
            if message.get("type") == ft.MSG_CHUNK:
                in_flight["now"] += 1
                in_flight["peak"] = max(in_flight["peak"], in_flight["now"])
            return link.post(message)

        def post_from_responder(message):
            if message.get("type") == ft.MSG_ACK:
                in_flight["now"] -= 1
            return machine.responder.send(B, message)

        def publish(paths):
            published.extend(paths)
            done.set()

        controller["files"] = FileLink(post_from_controller, root / "ctl-in", enabled=lambda: True,
                                       peer_caps=lambda: {ft.CAPABILITY}, publish=lambda p: None)
        responder_files = FileLink(post_from_responder, root / "res-in", enabled=lambda: True,
                                   peer_caps=lambda: {ft.CAPABILITY}, publish=publish)
        machine.responder._callbacks["files"] = lambda peer, message: responder_files.on_message(message)

        link.start()
        self.assertTrue(wait_for(link.live))
        link.post(protocol.focus_v6(1, HERE, resistance_px=120, reach=[]))
        self.assertTrue(wait_for(lambda: machine.responder.driven))

        arrivals = []
        original = machine.injector.inject_key

        def stamped(key, down, us=None):
            if down:
                arrivals.append(time.monotonic())
            original(key, down, us=us)

        machine.injector.inject_key = stamped

        def keys(count, stop=None):
            sent, got = [], []
            for _ in range(count):
                if stop is not None and stop.is_set():
                    break
                before = len(arrivals)
                sent.append(time.monotonic())
                self.assertTrue(link.send_input(protocol.key_msg("keydown", "a")))
                self.assertTrue(link.send_input(protocol.key_msg("keyup", "a")))
                self.assertTrue(wait_for(lambda: len(arrivals) > before, 5.0))
                got.append(arrivals[before])
                time.sleep(0.02)
            return [(b - a) * 1000 for a, b in zip(sent, got)]

        keys(5)  # warm-up
        arrivals.clear()
        quiet = keys(60)

        arrivals.clear()
        busy_stop = threading.Event()
        started = time.monotonic()
        offered = controller["files"].on_local_files([source])
        self.assertIsNotNone(offered)
        busy = []

        def run_keys():
            busy.extend(keys(100000, busy_stop))
        runner = threading.Thread(target=run_keys, daemon=True)
        runner.start()
        finished = done.wait(float(os.environ.get("BEAMER_LAT_WAIT", "120")))
        took = time.monotonic() - started
        busy_stop.set()
        runner.join(10)
        self.assertTrue(finished, "the transfer did not finish")
        self.assertEqual(hashlib.sha256(Path(published[0]).read_bytes()).hexdigest(), want)
        self.assertLessEqual(in_flight["peak"], ft.WINDOW)
        self.assertGreater(len(busy), 10)

        text = ("key delay ms (send_input -> injector), loopback, 20 ms spacing\n"
                "  without transfer: n=%d median=%.2f p95=%.2f max=%.2f\n"
                "  with 16 MiB transfer: n=%d median=%.2f p95=%.2f max=%.2f\n"
                "  transfer: %.2f s (%.2f MiB/s), peak chunks in flight %d" % (
                    len(quiet), statistics.median(quiet), p95(quiet), max(quiet),
                    len(busy), statistics.median(busy), p95(busy), max(busy),
                    took, SIZE / 1048576 / took, in_flight["peak"]))
        print("\n" + text)
        out = os.environ.get("BEAMER_LATENCY_OUT")
        if out:
            Path(out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
