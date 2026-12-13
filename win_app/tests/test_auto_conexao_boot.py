"""Redesign 07 (auto-conexao), item 2: at boot the PC dials a paired machine on its own, and with
no pair nothing dials and no zone is made. LinkSet is what the window syncs from settings["peers"]
when it opens; synthetic entries (TEST-NET address, made-up token)."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import autostart_win
import sender
from core import crossing_state, protocol, return_edge

TOKEN = protocol.id_text(bytes(range(32)))
PC, MAC = protocol.id_text(bytes(range(90, 106))), protocol.id_text(bytes(range(60, 76)))


class Recording:
    made = []

    def __init__(self, token, book, identity, **callbacks):
        self.token = token
        self.started = 0
        Recording.made.append(self)

    def start(self):
        self.started += 1

    def stop(self, wait=True):
        pass


def boot(entries):
    Recording.made = []
    owner = SimpleNamespace(_book=None, _identity=None, _hardware=None, _peers={}, on_link=lambda *a, **k: None)
    links = sender.LinkSet(owner, is_local=lambda host: False, link_class=Recording)
    links.sync(entries)
    links.start()
    return Recording.made


class BootTests(unittest.TestCase):
    def test_with_a_pair_the_link_starts_by_itself(self):
        made = boot([{"id": MAC, "token": TOKEN, "host": "192.0.2.10", "port": 24820}])
        self.assertEqual([(link.token, link.started) for link in made], [(TOKEN, 1)])

    def test_with_no_pair_nothing_dials(self):
        self.assertEqual(boot([]), [])

    def test_a_typed_or_migrated_entry_is_not_a_pair_and_does_not_dial(self):
        self.assertEqual(boot([{"id": MAC, "token": "typed-by-hand", "host": "192.0.2.10", "port": 24820},
                               {"id": MAC, "token": TOKEN, "host": "192.0.2.10", "port": 24820,
                                "from_1_4": True}]), [])

    def test_with_no_pair_the_screens_make_no_zone(self):
        alone = {"machine_id": PC, "peers": [], "zones": []}
        out = crossing_state.displays_changed(alone, platform="pc",
                                              own_displays={"0": return_edge.Rect(0, 0, 1920, 1080)},
                                              now=100, capable={PC})
        self.assertEqual((out["settings"]["peers"], out["settings"]["zones"], out["tell"]), ([], [], []))

    def test_the_open_at_start_option_exists_and_has_a_default(self):
        # The existing option (a per-user Scheduled Task, no UAC) is kept, not doubled by a Run value.
        self.assertIn(autostart_win.DEFAULT_MODE, (autostart_win.MODE_WINDOWS, autostart_win.MODE_MAC))


if __name__ == "__main__":
    unittest.main()
