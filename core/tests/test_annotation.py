"""The shared drawing model: geometry and undo/redo, no toolkit."""

import math
import unittest

from core import annotation as an


class GeometryTests(unittest.TestCase):
    def test_palette_is_the_macs_system_colours_with_no_brand_accent(self):
        import ast
        import pathlib

        source = (pathlib.Path(__file__).resolve().parents[2] / "mac_app" / "annotate_mac.py").read_text("utf-8")
        mac = {node.targets[0].id: ast.literal_eval(node.value) for node in ast.parse(source).body
               if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "PALETTE"}
        self.assertEqual(an.PALETTE, mac["PALETTE"])
        self.assertEqual(an.hex_colour(an.PALETTE[0]), "#FF3B30")
        self.assertEqual(len(an.PALETTE_NAMES), len(an.PALETTE))
        self.assertEqual(len(an.PALETTE_KEYS), len(an.PALETTE))
        self.assertNotIn("#FF5A1F", {an.hex_colour(rgb) for rgb in an.PALETTE})  # SINAL, reprovado
        self.assertNotIn("#C2380A", {an.hex_colour(rgb) for rgb in an.PALETTE})
        self.assertEqual(set(an.TOOL_NAMES), set(an.TOOLS))

    def test_shift_square_and_45_degrees(self):
        self.assertEqual(an.constrain((0, 0), (10, -4), "rect"), (10, -10))
        x, y = an.constrain((0, 0), (10, 9), "line")
        self.assertAlmostEqual(x, y)
        self.assertAlmostEqual(math.hypot(x, y), math.hypot(10, 9))
        self.assertEqual(an.constrain((0, 0), (3, 4), "pen"), (3, 4))

    def test_clicks_are_not_shapes(self):
        self.assertFalse(an.shape_valid(an.new_shape("rect", (5, 5))))
        self.assertFalse(an.shape_valid(an.new_shape("text", (5, 5))))
        self.assertTrue(an.shape_valid(an.new_shape("pen", (5, 5))))
        with self.assertRaises(ValueError):
            an.new_shape("dropper", (0, 0))

    def test_arrow_head_stays_inside_half_the_arrow(self):
        shaft, (tip, w1, w2) = an.arrow_head((0, 0), (20, 0), 8.0)
        self.assertEqual(tip, (20, 0))
        self.assertGreaterEqual(min(w1[0], w2[0]), 10 - 1e-9)
        self.assertLess(shaft[0], 20)
        self.assertIsNone(an.arrow_head((1, 1), (1, 1), 2))

    def test_pixel_grid_and_view_to_pixel(self):
        self.assertEqual(an.pixel_grid(25, 1, 10), (3, 1))
        self.assertEqual(an.view_to_pixel((10, 10), (100, 100), (150, 150)), (15, 15))
        self.assertEqual(an.view_to_pixel((500, -3), (100, 100), (150, 150)), (149, 0))
        self.assertIsNone(an.view_to_pixel((1, 1), (0, 10), (10, 10)))


class DrawingTests(unittest.TestCase):
    def draw_rect(self, drawing, a, b):
        drawing.tool = "rect"
        drawing.begin(a)
        drawing.drag(b)
        return drawing.finish()

    def test_undo_then_redo_then_new_shape_drops_redo(self):
        d = an.Drawing()
        self.draw_rect(d, (0, 0), (10, 10))
        self.draw_rect(d, (20, 20), (40, 40))
        self.assertTrue(d.undo())
        self.assertEqual(len(d.shapes), 1)
        self.assertTrue(d.can_redo())
        self.assertTrue(d.redo())
        self.assertEqual(len(d.shapes), 2)
        d.undo()
        self.draw_rect(d, (50, 50), (60, 60))
        self.assertFalse(d.can_redo())
        self.assertFalse(d.redo())

    def test_undo_while_drawing_cancels_only_the_current(self):
        d = an.Drawing()
        self.draw_rect(d, (0, 0), (10, 10))
        d.begin((1, 1))
        self.assertTrue(d.undo())
        self.assertIsNone(d.current)
        self.assertEqual(len(d.shapes), 1)

    def test_no_tool_or_dropper_draws_nothing(self):
        d = an.Drawing()
        self.assertIsNone(d.begin((0, 0)))
        d.tool = "dropper"
        self.assertIsNone(d.begin((0, 0)))
        self.assertIsNone(d.finish())

    def test_text_needs_text_and_pen_grows(self):
        d = an.Drawing()
        d.tool = "text"
        d.begin((3, 3))
        self.assertIsNone(d.finish(text="  "))
        d.begin((3, 3))
        self.assertEqual(d.finish(text="olá")["text"], "olá")
        d.tool = "pen"
        d.begin((0, 0))
        d.drag((0.2, 0))
        d.drag((5, 0))
        self.assertEqual(len(d.current["points"]), 2)

    def test_translated_does_not_touch_the_original(self):
        d = an.Drawing()
        self.draw_rect(d, (10, 10), (20, 20))
        moved = d.translated(-10, -10)
        self.assertEqual(moved[0]["points"], [(0, 0), (10, 10)])
        self.assertEqual(d.shapes[0]["points"], [(10, 10), (20, 20)])


if __name__ == "__main__":
    unittest.main()
