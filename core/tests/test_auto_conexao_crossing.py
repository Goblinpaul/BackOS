"""Redesign 07 (auto-conexao), items 2 and 3: with the pair linked the zone sits on the outermost
screen of the saved side, follows every change of screens on either machine, and the new picture is
sent to the pair; with no pair there is no zone at all. core/crossing_state + core/ways end to end,
on synthetic geometry (the PC's 1920x1080 main at 0,0 and a second at -1920,257, as measured 22/11)."""

import unittest

from core import crossing_state, protocol, return_edge
from core.tests.responder_harness import ident

R = return_edge.Rect
PC, MAC = protocol.id_text(ident(90)), protocol.id_text(ident(60))
MAIN = R(0, 0, 1920, 1080)
LEFT = R(-1920, 257, 1920, 1080)


def pc_settings(side="left"):
    return {"machine_id": PC, "zones": [],
            "peers": [{"id": MAC, "port": 24820, "side": side, "side_set_at": 5, "side_by": PC}]}


def mac_settings(side="right"):
    return {"machine_id": MAC, "zones": [],
            "peers": [{"id": PC, "port": 24820, "side": side, "side_set_at": 5, "side_by": MAC}]}


def zones(out, peer):
    return [(zone["kind"], zone["display"], zone["side"]) for zone in out["settings"]["zones"]
            if zone.get("peer") == peer]


class PcScreensTests(unittest.TestCase):
    def up(self, displays, side="left"):
        return crossing_state.link_up(pc_settings(side), MAC, platform="pc", own_displays=displays,
                                      now=100, capable={PC, MAC})

    def changed(self, out, displays, now=200):
        return crossing_state.displays_changed(out["settings"], platform="pc", own_displays=displays,
                                               now=now, capable={PC, MAC})

    def test_the_zone_is_on_the_outermost_screen_of_the_saved_side(self):
        out = self.up({"0": MAIN, "1": LEFT})
        self.assertEqual(zones(out, MAC), [("edge", "1", "left")])
        self.assertTrue(out["send_picture"])

    def test_a_mac_on_the_right_crosses_from_the_main_screen(self):
        out = self.up({"0": MAIN, "1": LEFT}, side="right")
        self.assertEqual(zones(out, MAC), [("edge", "0", "right")])

    def test_one_screen_then_two_moves_the_zone_out_to_the_new_one(self):
        out = self.up({"0": MAIN})
        self.assertEqual(zones(out, MAC), [("edge", "0", "left")])
        out = self.changed(out, {"0": MAIN, "1": LEFT})
        self.assertEqual(zones(out, MAC), [("edge", "1", "left")])
        self.assertTrue(out["send_picture"], "the pair must get the new picture")

    def test_the_left_screen_removed_moves_the_zone_to_the_one_left(self):
        out = self.up({"0": MAIN, "1": LEFT})
        out = self.changed(out, {"0": MAIN})
        self.assertEqual(zones(out, MAC), [("edge", "0", "left")])
        self.assertTrue(out["send_picture"])

    def test_a_new_main_screen_keeps_the_zone_on_the_physical_left(self):
        out = self.up({"0": MAIN, "1": LEFT})
        # The left screen made main: Windows moves the origin to it, the other now sits at +1920,-257.
        swapped = {"0": R(1920, -257, 1920, 1080), "1": R(0, 0, 1920, 1080)}
        out = self.changed(out, swapped)
        self.assertEqual(zones(out, MAC), [("edge", "1", "left")])
        self.assertTrue(out["send_picture"])

    def test_the_screen_order_swapped_follows_the_geometry_not_the_number(self):
        out = self.up({"0": MAIN, "1": LEFT})
        out = self.changed(out, {"0": LEFT, "1": MAIN})
        self.assertEqual(zones(out, MAC), [("edge", "0", "left")])

    def test_the_same_screens_again_change_nothing(self):
        out = self.up({"0": MAIN, "1": LEFT})
        again = self.changed(out, {"0": MAIN, "1": LEFT})
        self.assertFalse(again["changed"])
        self.assertFalse(again["send_picture"])


class MacScreensTests(unittest.TestCase):
    def test_a_new_resolution_on_the_mac_moves_the_span_and_is_sent(self):
        before = {"0": R(0, 0, 1920, 1080)}
        out = crossing_state.link_up(mac_settings(), PC, platform="mac", own_displays=before, now=100,
                                     capable={PC, MAC})
        self.assertEqual(zones(out, PC), [("edge", "0", "right")])
        span = out["settings"]["zones"][0]["contact_span"]
        after = {"0": R(0, 0, 1512, 982)}
        out = crossing_state.displays_changed(out["settings"], platform="mac", own_displays=after, now=200,
                                              capable={PC, MAC})
        self.assertEqual(zones(out, PC), [("edge", "0", "right")])
        # The span is a share of the edge: one screen still crosses along all of it.
        self.assertEqual(out["settings"]["zones"][0]["contact_span"], span)
        self.assertEqual(out["settings"]["layout"][MAC]["displays"]["0"]["w"], 1512)
        self.assertTrue(out["send_picture"])

    def test_the_pc_takes_the_macs_new_resolution_and_keeps_its_zone(self):
        pc = crossing_state.link_up(pc_settings("left"), MAC, platform="pc", own_displays={"0": MAIN, "1": LEFT},
                                    now=100, capable={PC, MAC})
        mac = crossing_state.link_up(mac_settings(), PC, platform="mac", own_displays={"0": R(0, 0, 1920, 1080)},
                                     now=100, capable={PC, MAC})
        mac = crossing_state.displays_changed(mac["settings"], platform="mac", own_displays={"0": R(0, 0, 1512, 982)},
                                              now=200, capable={PC, MAC})
        sent = mac["settings"]
        state = {"tiles": sent["layout"], "set_at": sent["layout_set_at"], "by": sent["layout_by"]}
        got = crossing_state.receive_picture(pc["settings"], state, source=MAC, platform="pc", capable={PC, MAC},
                                             live=None, gone=None, own_displays={"0": MAIN, "1": LEFT}, now=300)
        self.assertTrue(got["changed"])
        self.assertEqual(got["settings"]["layout"][MAC]["displays"]["0"]["w"], 1512)
        self.assertEqual(zones(got, MAC), [("edge", "1", "left")])
        self.assertEqual(side_of(got, MAC), ("left", 5, PC))


def side_of(out, peer):
    entry = next(p for p in out["settings"]["peers"] if p["id"] == peer)
    return entry.get("side"), entry.get("side_set_at"), entry.get("side_by")


class ChosenSideTests(unittest.TestCase):
    """Item 4: the side is the user's choice in the Arranjo; screens never invent nor overwrite it."""

    def test_no_change_of_screens_overwrites_the_side_the_user_chose(self):
        out = crossing_state.link_up(pc_settings("left"), MAC, platform="pc", own_displays={"0": MAIN, "1": LEFT},
                                     now=100, capable={PC, MAC})
        self.assertEqual(side_of(out, MAC), ("left", 5, PC))
        for displays in ({"0": MAIN}, {"0": R(1920, -257, 1920, 1080), "1": R(0, 0, 1920, 1080)},
                         {"0": R(0, 0, 2560, 1440), "1": R(2560, 0, 1920, 1080)}):
            out = crossing_state.displays_changed(out["settings"], platform="pc", own_displays=displays,
                                                  now=200, capable={PC, MAC})
            self.assertEqual(side_of(out, MAC), ("left", 5, PC), displays)

    def test_with_no_side_saved_the_arranjo_choice_wins_and_then_holds(self):
        # Existing behaviour kept: the first link places the Mac where the Arranjo places it by default.
        out = crossing_state.link_up(pc_settings(""), MAC, platform="pc", own_displays={"0": MAIN, "1": LEFT},
                                     now=100, capable={PC, MAC})
        self.assertIn(side_of(out, MAC)[0], return_edge.OPPOSITE)
        # The user moves it to the left in the Arranjo: that choice is the side from now on.
        tiles = dict(out["settings"]["layout"])
        own = tiles[PC]
        tiles[MAC] = {**tiles[MAC], "x": own["x"] - tiles[MAC]["w"], "y": own["y"]}
        out = crossing_state.drop(out["settings"], tiles, MAC, platform="pc", capable={PC, MAC}, live=None,
                                  gone=None, now=300, snap_radius=0)
        self.assertEqual(side_of(out, MAC)[0], "left")
        self.assertEqual(zones(out, MAC), [("edge", "1", "left")])
        chosen = side_of(out, MAC)
        out = crossing_state.displays_changed(out["settings"], platform="pc", own_displays={"0": MAIN},
                                              now=400, capable={PC, MAC})
        self.assertEqual(side_of(out, MAC), chosen, "a change of screens never moves the chosen side")
        self.assertEqual(zones(out, MAC), [("edge", "0", "left")])

    def test_the_macs_unstamped_default_loses_to_the_users_choice(self):
        from core import ways
        settings = mac_settings("")
        self.assertTrue(ways.default_side(settings))
        self.assertEqual(settings["peers"][0]["side"], "right")
        self.assertEqual(settings["peers"][0]["side_set_at"], 0)
        chosen = mac_settings("left")
        self.assertFalse(ways.default_side(chosen), "a chosen side is never replaced by the default")
        self.assertEqual(chosen["peers"][0]["side"], "left")


class NoPairTests(unittest.TestCase):
    def test_with_no_pair_the_settings_keep_their_peers_and_zones(self):
        alone = {"machine_id": PC, "peers": [], "zones": []}
        for out in (crossing_state.displays_changed(alone, platform="pc", own_displays={"0": MAIN}, now=100,
                                                    capable={PC}),
                    crossing_state.migrate(alone, "pc", capable={PC})):
            self.assertEqual(out["settings"]["peers"], [])
            self.assertEqual(out["settings"]["zones"], [])
            self.assertEqual(out["tell"], [])
        self.assertEqual(alone, {"machine_id": PC, "peers": [], "zones": []}, "the input is never touched")

    def test_with_no_pair_a_change_of_screens_makes_no_zone(self):
        alone = {"machine_id": PC, "peers": [], "zones": []}
        out = crossing_state.displays_changed(alone, platform="pc", own_displays={"0": MAIN, "1": LEFT},
                                              now=100, capable={PC})
        self.assertEqual(out["settings"]["zones"], [])
        self.assertEqual(out["tell"], [])


if __name__ == "__main__":
    unittest.main()
