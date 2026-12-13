"""LinkResponder(screen_locked=...): the ack tells the owner, and only the owner, that the screen is
locked without an unlock running (the Mac). Left out, the ack is exactly what it was."""

import unittest
from unittest import mock

from core import protocol, return_edge
from core.tests.responder_harness import B, C, Initiator, Machine, entry, wait_for

ACK, ACCEPT = protocol.MSG_ACK, protocol.MSG_ACCEPT


class ScreenLockedAckTest(unittest.TestCase):
    def setUp(self):
        grace = mock.patch.object(return_edge, "ARRIVAL_GRACE_SECONDS", 0.0)
        grace.start()
        self.addCleanup(grace.stop)

    def machine(self, **kwargs):
        peers = [entry(B, "Bee", side=""), entry(C, "Sea", side="")]
        machine = Machine(peers, (), **kwargs).start()
        self.addCleanup(machine.stop)
        return machine

    def link(self, machine, peer=B, take=True):
        link = Initiator(machine, peer)
        self.addCleanup(link.close)
        link.handshake(link.hello(name={B: "Bee", C: "Sea"}[peer]))
        if take:
            self.assertEqual(link.answer(link.take())[0], ACCEPT)
        return link

    def test_default_ack_never_says_locked(self):
        link = self.link(self.machine())
        self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: "locked" not in data))

    def test_a_screen_locked_probe_makes_the_owners_ack_say_locked(self):
        link = self.link(self.machine(screen_locked=lambda: True))
        self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: data.get("locked") is True))

    def test_a_probe_that_says_unlocked_leaves_the_ack_plain(self):
        link = self.link(self.machine(screen_locked=lambda: False))
        self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: "locked" not in data))

    def test_a_probe_that_fails_or_answers_none_leaves_the_ack_plain(self):
        def boom():
            raise RuntimeError("no session")

        for probe in (boom, lambda: None):
            link = self.link(self.machine(screen_locked=probe))
            self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: "locked" not in data))

    def test_only_the_owner_hears_it(self):
        machine = self.machine(screen_locked=lambda: True)
        owner = self.link(machine, B)
        other = self.link(machine, C, take=False)
        self.assertIsNotNone(owner.expect(ACK, timeout=3.0, where=lambda data: data.get("locked") is True))
        self.assertIsNotNone(other.expect(ACK, timeout=3.0, where=lambda data: "locked" not in data))

    def test_it_follows_the_probe_back_to_unlocked(self):
        state = {"locked": True}
        link = self.link(self.machine(screen_locked=lambda: state["locked"]))
        self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: data.get("locked") is True))
        state["locked"] = False
        self.assertIsNotNone(link.expect(ACK, timeout=3.0, where=lambda data: "locked" not in data))


if __name__ == "__main__":
    unittest.main()
