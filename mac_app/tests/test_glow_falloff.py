"""Inward alpha must fade before live and hosted glow layers meet their bounds."""

import sys
import math
import itertools
import unittest
from pathlib import Path
from unittest import mock

# pytest collects the functions below; `python3 -m unittest` (the Mac venv has no pytest) runs
# the same cases as subTests of GlowFalloffTests, built at the end of this file.
_UNDER_PYTEST = "pytest" in sys.modules
if _UNDER_PYTEST:
    import pytest
    parametrize = pytest.mark.parametrize
else:
    def parametrize(name, values):
        def mark(test):
            test.__dict__.setdefault("cases", []).append((name, list(values)))
            return test
        return mark

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from beam_live_offscreen import live_glow, layer_profile, profile
import tokens
from core import effects


def assert_soft_end(values):
    assert values[0] > 10
    tail = values[int(len(values) * .8):] + [0]
    # A fractional band can leave the last sampled pixel more than half a pixel from zero;
    # Core Animation also dithers its 8-bit gradient by a few alpha levels.
    tolerance = math.ceil(2 * 255 / len(values)) + 2
    assert max(abs(a - b) for a, b in zip(tail, tail[1:])) <= tolerance
    assert values[-1] <= tolerance


@parametrize("style", ["glow", "beam"])
@parametrize("edge", ["left", "right", "top", "bottom"])
@parametrize("scale", [1, 2])
@parametrize("size", ["small", "medium", "large"])
def test_edges_fade_without_a_step_at_the_panel_boundary(style, edge, scale, size):
    assert_soft_end(profile(live_glow(edge, size, style=style), edge, scale))


@parametrize("style", ["glow", "beam"])
@parametrize("corner", ["top_left", "top_right", "bottom_left", "bottom_right"])
@parametrize("scale", [1, 2])
def test_corner_walls_fade_without_a_step_at_the_layer_boundary(style, corner, scale):
    glow = live_glow("left", "medium", style=style, corner=corner)
    for wall, layer in zip(corner.split("_"), (glow.fill, glow.side)):
        assert_soft_end(layer_profile(layer, wall, scale))


@parametrize("style", ["glow", "beam"])
def test_thirds_keep_the_inward_fade(style):
    assert_soft_end(profile(live_glow("left", "medium", style=style, third=True), "left", 2))


def test_style_changes_refresh_the_existing_inward_mask():
    import kvm_bridge_app

    glow = live_glow("left", "medium", style="beam")
    for style in ("glow", "beam", "glow"):
        glow.controller.cfg.crossing["glow_style"] = style
        with mock.patch.object(kvm_bridge_app.time, "monotonic", return_value=100):
            glow._draw()
        assert_soft_end(profile(glow, "left", 2))


@parametrize("style", ["glow", "beam"])
def test_design_preview_uses_the_same_inward_fade(style):
    import AppKit
    import kvm_bridge_app
    import previews

    source = live_glow("right", "medium", style=style)
    screen = AppKit.NSView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, 300, 180))
    glow = previews.hosted_edge(kvm_bridge_app.EdgeGlow)(source.controller, source.logger, screen)
    glow.timer = mock.Mock()
    glow.visible = True
    glow.mac_edge, glow.region, glow.centre = source.mac_edge, source.region, source.centre
    with mock.patch.object(kvm_bridge_app.time, "monotonic", return_value=100):
        glow._draw()
    assert_soft_end(layer_profile(glow.fill, "right", 2))


@parametrize("style", ["glow", "beam"])
@parametrize("colour", list(tokens.PALETTES) + list(effects.PACK_IDS))
def test_every_palette_keeps_the_inward_alpha_profile(style, colour):
    import kvm_bridge_app

    glow = live_glow("left", "medium", style=style)
    # The baseline is a redraw too: on a CI Mac (14-12-2026) even the default "signal" differed by
    # more than 2 between the first draw and the next, so only the palette may change below.
    with mock.patch.object(kvm_bridge_app.time, "monotonic", return_value=100):
        glow._draw()
    expected = profile(glow, "left", 2)
    glow.controller.cfg.crossing["glow_colour"] = colour
    with mock.patch.object(kvm_bridge_app.time, "monotonic", return_value=100):
        glow._draw()
    values = profile(glow, "left", 2)
    assert max(abs(a - b) for a, b in zip(expected, values)) <= 2
    assert_soft_end(values)


@parametrize("style", ["glow", "beam"])
@parametrize("pressure", [.1, .5, 1.0])
def test_pressure_and_menu_bar_depth_do_not_clip_the_fade(style, pressure):
    import kvm_bridge_app

    glow = live_glow("top", "medium", style=style, pressure=pressure)
    with mock.patch.object(kvm_bridge_app, "menu_bar_height", return_value=24), \
            mock.patch.object(kvm_bridge_app.time, "monotonic", return_value=100):
        glow._draw()
    assert_soft_end(profile(glow, "top", 2))


def test_screen_colour_space_does_not_change_the_alpha():
    import Quartz

    glow = live_glow("left", "medium", style="glow")
    screen = profile(glow, "left", 2)
    srgb = profile(glow, "left", 2, Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB))
    assert max(abs(a - b) for a, b in zip(screen, srgb)) <= 2


if not _UNDER_PYTEST:
    class GlowFalloffTests(unittest.TestCase):
        pass

    def _as_method(test):
        def run(self):
            names = [name for name, _values in getattr(test, "cases", [])]
            for combo in itertools.product(*(values for _name, values in getattr(test, "cases", []))):
                with self.subTest(**dict(zip(names, combo))):
                    test(**dict(zip(names, combo)))
        return run

    for _name, _test in list(globals().items()):
        if _name.startswith("test_") and callable(_test):
            setattr(GlowFalloffTests, _name, _as_method(_test))
