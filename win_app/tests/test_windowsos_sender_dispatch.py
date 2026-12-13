"""WindowsOS: the PC's own links still route `paired` and `lock` to their own callbacks.

Fase 1 (3b934cc) put the `lock` branch in place of the `paired` one, so a `paired` on a link the PC opened
fell through unhandled; these pin both branches apart."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                      # win_app
sys.path.append(os.path.dirname(os.path.dirname(HERE)))         # repo root, for core

from core import protocol
from sender import LinkSender

PEER = b"peer"
IDS = [bytes(range(16))]


def fake(caps):
    return SimpleNamespace(links=SimpleNamespace(caps=lambda peer: set(caps)),
                           paired_callback=Mock(), lock_callback=Mock(), _call=lambda fn, *args: fn(*args))


class PairedAndLockDispatch(unittest.TestCase):
    def test_paired_reaches_its_callback(self):
        sender = fake(())
        LinkSender.on_message(sender, PEER, protocol.paired_msg(IDS))
        sender.paired_callback.assert_called_once_with(PEER, IDS)
        sender.lock_callback.assert_not_called()

    def test_lock_reaches_its_callback_and_not_paired(self):
        sender = fake({"lock"})
        LinkSender.on_message(sender, PEER, protocol.lock_msg())
        sender.lock_callback.assert_called_once_with(PEER)
        sender.paired_callback.assert_not_called()

    def test_lock_from_a_peer_without_the_capability_is_ignored(self):
        sender = fake(())
        LinkSender.on_message(sender, PEER, protocol.lock_msg())
        sender.lock_callback.assert_not_called()
        sender.paired_callback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
