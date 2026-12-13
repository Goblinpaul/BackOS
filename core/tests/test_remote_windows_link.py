"""Janelas across a real sealed loopback link (front 09).

The Mac is the responder (core/receiver.LinkResponder through responder_harness) and answers
`windows_ask` with core.remote_windows.answer; the PC is the scripted initiator, whose frames go
into a RemoteWindowsHub exactly as the app's link callback hands them. Synthetic data only."""

import logging
import time
import unittest

from core import protocol, remote_windows
from core.tests.responder_harness import B, CAPS, Initiator, Machine, entry
from core.tests.test_remote_windows import png_of
from core.window_switcher import Window

MAC_WINDOWS = [Window(wid=21, pid=300, app="Notas", title="Notas"),
               Window(wid=22, pid=301, app="Planilha", title="Planilha")]


class FakeMac:
    """The Mac app's part: list its windows, a thumbnail each, and answer on the link it came on."""

    def __init__(self, state="ok", broken=None):
        self.state = state
        self.broken = broken
        self.machine = Machine([entry(B, "Meu PC")], name="Meu Mac", windows_callback=self.on_windows).start()

    def on_windows(self, peer, message):
        reply = remote_windows.answer(message, lambda: MAC_WINDOWS, lambda w: png_of(160, 90), lambda: self.state)
        if reply is not None:
            if self.broken is not None:
                reply = self.broken(reply)
            self.machine.responder.send(peer, reply)

    def stop(self):
        self.machine.stop()


class PcSide:
    """The PC: a hub whose post goes out on the initiator; answers are read off it."""

    def __init__(self, mac):
        self.link = Initiator(mac.machine, peer=B)
        self.link.handshake()
        self.mac_id = mac.machine.own
        self.hub = remote_windows.RemoteWindowsHub(lambda peer, msg: (self.link.send(msg), True)[1],
                                                   decode=lambda data: ("image", data[:8]))

    def pump(self, timeout=2.0):
        """Feeds the first `windows` frame that arrives to the hub; None when none comes."""
        found = self.link._claim(lambda m: m.get("type") == protocol.MSG_WINDOWS, timeout)
        if found is None:
            return None
        return self.hub.on_message(self.mac_id, found)

    def close(self):
        self.link.close()


class Loopback(unittest.TestCase):
    def setUp(self):
        self.mac = None
        self.pc = None

    def tearDown(self):
        if self.pc is not None:
            self.pc.close()
        if self.mac is not None:
            self.mac.stop()

    def start(self, **mac):
        self.mac = FakeMac(**mac)
        self.pc = PcSide(self.mac)
        self.pc.hub.link(self.pc.mac_id, True, "Meu Mac", "macos")  # the probe goes out

    def test_pc_builds_mac_items(self):
        self.start()
        self.assertTrue(self.pc.pump())  # the probe's answer: no thumbnails yet
        provider = self.pc.hub.provider()
        self.assertEqual([(i.id, i.title, i.app, i.origin) for i in provider.windows()],
                         [("win:mac:21", "Notas", "Notas", "mac"), ("win:mac:22", "Planilha", "Planilha", "mac")])
        self.assertIsNone(provider.thumb(provider.windows()[0]))
        self.assertEqual(self.pc.hub.ask(thumbs=True), 1)  # Janelas opened
        self.assertTrue(self.pc.pump())
        thumb = provider.thumb(provider.windows()[0])
        self.assertEqual(thumb, ("image", protocol.PNG_SIGNATURE))
        self.assertEqual(provider.name, "Meu Mac")
        self.assertEqual(provider.thumbs_state, "ok")

    def test_without_screen_recording_the_list_still_comes(self):
        self.start(state="denied")
        self.pc.hub.ask(thumbs=True)
        self.assertTrue(self.pc.pump())
        self.assertTrue(self.pc.pump())
        provider = self.pc.hub.provider()
        self.assertEqual(len(provider.windows()), 2)
        self.assertTrue(all(provider.thumb(i) is None for i in provider.windows()))
        self.assertEqual(provider.thumbs_state, "denied")

    def test_positive_control_malformed_answer_gives_no_provider(self):
        def malformed(reply):
            reply["data"]["windows"][0]["id"] = "21"
            return reply
        self.start(broken=malformed)
        self.assertFalse(self.pc.pump())
        self.assertIsNone(self.pc.hub.provider())

    def test_positive_control_mac_that_does_not_answer(self):
        """A responder that never answers: the hub offers no provider, and the test can tell."""
        self.start(broken=lambda reply: protocol.lock_msg())
        self.assertIsNone(self.pc.pump(timeout=0.5))
        self.assertIsNone(self.pc.hub.provider())


class OlderMac(unittest.TestCase):
    """A Mac without the Janelas answer: its responder has no `windows` callback, which is how the
    receiver of 1.5.x deals with a type it does not know (no branch: nothing happens). The ask is
    dropped without a word, the link stays up, and the PC shows only its own windows at once."""

    def test_ask_is_dropped_quietly_and_the_link_stays(self):
        machine = Machine([entry(B, "Meu PC")], name="Meu Mac", caps=CAPS + ["ping_rtt"]).start()
        link = Initiator(machine, peer=B)
        try:
            link.handshake(link.hello(caps=CAPS + ["ping_rtt"]))
            hub = remote_windows.RemoteWindowsHub(lambda peer, msg: (link.send(msg), True)[1])
            began = time.monotonic()
            with self.assertNoLogs("Beamer", logging.WARNING):
                hub.link(machine.own, True, "Meu Mac", "macos")
                hub.ask(thumbs=True)
                self.assertIsNone(hub.provider())  # no wait: "this PC" only, right away
                self.assertLess(time.monotonic() - began, 0.5)
                self.assertIsNone(link.expect(protocol.MSG_WINDOWS, timeout=0.5))
                # Still linked: a ping probe sent after the asks is echoed.
                link.send(protocol.ping_msg(probe=7))
                self.assertIsNotNone(link.expect(protocol.MSG_PING, timeout=2.0, where=lambda d: d.get("echo") == 7))
            self.assertFalse(link.closed.is_set())
            self.assertNotIn((B, False), machine.links)
        finally:
            link.close()
            machine.stop()


if __name__ == "__main__":
    unittest.main()
