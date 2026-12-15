import importlib.util
from pathlib import Path
import unittest

WIN_APP = Path(__file__).resolve().parent.parent
ROOT_TOKENS = WIN_APP.parent / "tokens.py"


def _rgb(value):
    return [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]


def _contrast(first, second):
    def luminance(colour):
        linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in colour]
        return sum(weight * c for weight, c in zip((.2126, .7152, .0722), linear))
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + .05) / (dark + .05)


class TokensCopyTest(unittest.TestCase):
    @unittest.skipUnless(ROOT_TOKENS.exists(), "no repo root beside win_app, as in an installed layout")
    def test_win_app_copy_is_byte_identical_to_the_root(self):
        self.assertEqual(
            (WIN_APP / "tokens.py").read_bytes(),
            ROOT_TOKENS.read_bytes(),
            "win_app/tokens.py has drifted from tokens.py; copy the root file across",
        )


class TileHoverEdgeTest(unittest.TestCase):
    """A hovered tile's border stands out from the resting one about as much on paper as on dark."""

    def test_the_hover_border_shows_in_both_palettes(self):
        # By path: win_app/nativo has a tokens module of its own.
        spec = importlib.util.spec_from_file_location("win_app_tokens", WIN_APP / "tokens.py")
        tokens = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tokens)
        for dark, palette, fill in ((True, tokens.PALETTE, "well"), (False, tokens.PALETTE_LIGHT, "panel")):
            alpha = tokens.TILE_HOVER_EDGE[dark]
            edge = [alpha * ink + (1 - alpha) * base for ink, base in zip(_rgb(palette["ink"]), _rgb(palette[fill]))]
            with self.subTest(dark=dark):
                self.assertGreater(_contrast(edge, _rgb(palette["rule"])), 1.4)
                self.assertGreater(_contrast(edge, _rgb(palette["ground"])), 1.9)


if __name__ == "__main__":
    unittest.main()
