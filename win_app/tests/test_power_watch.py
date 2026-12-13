"""Redesign 07 (auto-conexao), item 1 on the PC: a resume from sleep wakes every link at once."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import power_watch
import sender
from core import protocol

TOKEN = protocol.id_text(bytes(range(32)))


class Waking:
    def __init__(self, token, book, identity, **callbacks):
        self.token = token
        self.woken = 0

    def start(self):
        pass

    def stop(self, wait=True):
        pass

    def wake_now(self):
        self.woken += 1


class ResumeTests(unittest.TestCase):
    def test_only_a_resume_counts(self):
        self.assertTrue(power_watch.is_resume(0x0218, 0x0012))
        self.assertTrue(power_watch.is_resume(0x0218, 0x0007))
        self.assertFalse(power_watch.is_resume(0x0218, 0x0004), "going to sleep is not a resume")
        self.assertFalse(power_watch.is_resume(0x0219, 0x0012))

    def test_a_real_msg_is_read_from_its_address(self):
        import ctypes
        msg = power_watch._MSG(None, 0x0218, 0x0012, 0, 0, 0, 0)
        self.assertEqual(power_watch.read_message(ctypes.addressof(msg)), (0x0218, 0x0012))

    def test_the_filter_wakes_on_resume_and_never_eats_the_message(self):
        woken = []
        messages = {1: (0x0218, 0x0012), 2: (0x0218, 0x0004), 3: (0x0010, 0)}
        flt = power_watch.make_filter(lambda: woken.append(1), reader=messages.get)
        if flt is None:
            self.skipTest("no PySide6")
        for key in (1, 2, 3):
            self.assertEqual(flt.nativeEventFilter(b"windows_generic_MSG", key), (False, 0))
        self.assertEqual(woken, [1])
        flt.nativeEventFilter(b"xcb_generic_event_t", 1)
        self.assertEqual(woken, [1], "only Windows messages are read")

    def test_link_set_wake_reaches_every_link(self):
        owner = SimpleNamespace(_book=None, _identity=None, _hardware=None, _peers={}, on_link=lambda *a, **k: None)
        links = sender.LinkSet(owner, is_local=lambda host: False, link_class=Waking)
        other = protocol.id_text(bytes(range(1, 33)))
        links.sync([{"token": TOKEN, "host": "192.0.2.10", "port": 24820},
                    {"token": other, "host": "192.0.2.11", "port": 24820}])
        links.start()
        links.wake()
        self.assertEqual(sorted(link.woken for link in links._links.values()), [1, 1])


if __name__ == "__main__":
    unittest.main()
