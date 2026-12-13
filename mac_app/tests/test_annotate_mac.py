import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import annotate_mac
import capture_mac


class PressTests(unittest.TestCase):
    def test_what_a_press_does(self):
        act = annotate_mac.press_action
        self.assertEqual(act(None, None, False), "new")
        self.assertEqual(act("pen", None, False), "ignore")
        self.assertEqual(act(None, "inside", True), "move")
        self.assertEqual(act("pen", "inside", True), "draw")
        self.assertEqual(act("pen", "n", True), "draw")  # just inside a side still draws
        self.assertEqual(act("pen", "n", False), "resize")  # the outer band resizes
        self.assertEqual(act(None, "se", True), "resize")

    def test_inside_is_strict(self):
        selection = (10, 10, 100, 50)
        self.assertTrue(annotate_mac.inside(selection, (11, 11)))
        self.assertFalse(annotate_mac.inside(selection, (10, 30)))
        self.assertFalse(annotate_mac.inside(selection, (110, 30)))

    def test_clamp_keeps_the_point_on_the_selection(self):
        self.assertEqual(annotate_mac.clamp((-5, 200), (10, 10, 100, 50)), (10, 60))
        self.assertEqual(annotate_mac.clamp((50, 30), (10, 10, 100, 50)), (50, 30))


class ShapeTests(unittest.TestCase):
    def test_shift_makes_a_square_whichever_way_the_drag_goes(self):
        self.assertEqual(annotate_mac.constrain((0, 0), (30, -10), "rect"), (30, -30))
        self.assertEqual(annotate_mac.constrain((0, 0), (-5, 20), "ellipse"), (-20, 20))

    def test_shift_snaps_a_line_to_45_degrees(self):
        x, y = annotate_mac.constrain((0, 0), (100, 10), "line")
        self.assertAlmostEqual(y, 0.0, places=6)
        self.assertAlmostEqual(x, math.hypot(100, 10), places=6)
        x, y = annotate_mac.constrain((0, 0), (50, 45), "arrow")
        self.assertAlmostEqual(x, y, places=6)

    def test_shift_leaves_the_pen_alone(self):
        self.assertEqual(annotate_mac.constrain((0, 0), (7, 3), "pen"), (7, 3))

    def test_pen_keeps_points_a_step_apart(self):
        shape = annotate_mac.new_shape("pen", (0, 0))
        annotate_mac.drag_shape(shape, (0.4, 0))
        annotate_mac.drag_shape(shape, (2, 0))
        self.assertEqual(shape["points"], [(0, 0), (2, 0)])

    def test_dragged_shapes_move_their_end_only(self):
        shape = annotate_mac.new_shape("rect", (5, 5))
        annotate_mac.drag_shape(shape, (20, 1))
        self.assertEqual(shape["points"], [(5, 5), (20, 1)])
        self.assertEqual(annotate_mac.shape_rect(shape), (5, 1, 15, 4))

    def test_a_click_is_not_a_drawing_but_a_dot_is(self):
        self.assertFalse(annotate_mac.shape_valid(annotate_mac.new_shape("rect", (5, 5))))
        self.assertFalse(annotate_mac.shape_valid(annotate_mac.new_shape("arrow", (5, 5))))
        self.assertTrue(annotate_mac.shape_valid(annotate_mac.new_shape("pen", (5, 5))))
        text = annotate_mac.new_shape("text", (5, 5))
        self.assertFalse(annotate_mac.shape_valid(text))
        text["text"] = "ok"
        self.assertTrue(annotate_mac.shape_valid(text))

    def test_arrow_head_sits_on_the_tip_and_the_shaft_stops_short(self):
        shaft_end, (tip, left, right) = annotate_mac.arrow_head((0, 0), (100, 0), 4.0)
        self.assertEqual(tip, (100, 0))
        self.assertLess(shaft_end[0], 100)
        self.assertAlmostEqual(left[0], right[0], places=6)
        self.assertAlmostEqual(left[1], -right[1], places=6)
        self.assertIsNone(annotate_mac.arrow_head((3, 3), (3, 3), 4.0))

    def test_arrow_head_never_passes_half_the_arrow(self):
        shaft_end, (_tip, left, _right) = annotate_mac.arrow_head((0, 0), (10, 0), 8.0)
        self.assertGreaterEqual(left[0], 5.0 - 1e-9)

    def test_pixel_grid_rounds_up_and_has_one_block_at_least(self):
        self.assertEqual(annotate_mac.pixel_grid(40, 41, 8), (5, 6))
        self.assertEqual(annotate_mac.pixel_grid(3, 3, 16), (1, 1))

    def test_the_text_field_sits_on_the_click_and_the_line_on_its_top(self):
        field = annotate_mac.field_frame((40, 60), (10, 10, 380, 100), 19.2)
        self.assertEqual(field, (40, 60 - 12.0, 350, 24.0))  # 20 tall plus 2 above and below
        self.assertEqual(annotate_mac.field_frame((380, 60), (10, 10, 380, 100), 19.2)[2], 60.0)
        # Drawn from its bottom left, the line starts its ceiled height under the field's top.
        self.assertEqual(annotate_mac.text_origin(field, 19.2), (42, 48.0 + 24.0 - 20))

    def test_palette_and_names_line_up(self):
        self.assertEqual(len(annotate_mac.PALETTE), len(annotate_mac.PALETTE_NAMES))
        self.assertEqual(len(annotate_mac.STROKES), len(annotate_mac.WIDTH_NAMES))
        self.assertEqual(annotate_mac.srgb(0), (1.0, 0x3B / 255.0, 0x30 / 255.0))


@unittest.skipUnless(annotate_mac.AppKit is not None, "AppKit")
class ComposeTests(unittest.TestCase):
    """What goes to the clipboard: the frame's own pixels where nothing was drawn, the marks where
    something was. A frame of 200 x 100 pixels shown on a view of 100 x 50 points (a 2x display)."""

    VIEW, IMAGE = (100, 50), (200, 100)

    @staticmethod
    def _frame(space_name, seed=7):
        import AppKit
        import Quartz
        width, height = ComposeTests.IMAGE
        rng = random.Random(seed)
        raw = bytes(byte for _ in range(width * height)
                    for byte in (rng.randrange(256), rng.randrange(256), rng.randrange(256), 255))
        provider = Quartz.CGDataProviderCreateWithCFData(AppKit.NSData.dataWithBytes_length_(raw, len(raw)))
        image = Quartz.CGImageCreate(
            width, height, 8, 32, width * 4, Quartz.CGColorSpaceCreateWithName(space_name),
            Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little,
            provider, None, False, Quartz.kCGRenderingIntentDefault)
        return image, raw

    @staticmethod
    def _pixels(image):
        """(bytes per row, the bytes) of a BGRA image."""
        import Quartz
        data = Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image))
        return Quartz.CGImageGetBytesPerRow(image), bytes(data)

    def _source_pixel(self, raw, x, y):
        offset = (y * self.IMAGE[0] + x) * 4
        return raw[offset:offset + 4]

    def _out_pixel(self, image, x, y):
        row, data = self._pixels(image)
        return data[y * row + x * 4:y * row + x * 4 + 4]

    def _differences(self, image, raw, crop):
        x0, y0, width, height = crop
        return sum(self._out_pixel(image, x, y) != self._source_pixel(raw, x0 + x, y0 + y)
                   for y in range(height) for x in range(width))

    def test_nothing_drawn_leaves_every_pixel_as_it_was(self):
        import Quartz
        frame, raw = self._frame(Quartz.kCGColorSpaceDisplayP3)
        selection = (10, 10, 50, 30)
        crop = capture_mac.pixel_crop(selection, self.VIEW, self.IMAGE)
        out = annotate_mac.compose(frame, crop, selection, [])
        self.assertEqual((Quartz.CGImageGetWidth(out), Quartz.CGImageGetHeight(out)), (crop[2], crop[3]))
        self.assertEqual(self._differences(out, raw, crop), 0)

    def test_control_a_colour_conversion_would_be_caught(self):
        """The zero above means something: composed through sRGB, a P3 frame changes."""
        import Quartz
        frame, raw = self._frame(Quartz.kCGColorSpaceDisplayP3)
        selection = (10, 10, 50, 30)
        crop = capture_mac.pixel_crop(selection, self.VIEW, self.IMAGE)
        keep = annotate_mac._rgb_space
        annotate_mac._rgb_space = lambda _image: Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
        try:
            out = annotate_mac.compose(frame, crop, selection, [])
        finally:
            annotate_mac._rgb_space = keep
        self.assertGreater(self._differences(out, raw, crop), crop[2] * crop[3] // 2)

    def test_a_red_rectangle_lands_where_it_was_drawn_and_nowhere_else(self):
        import Quartz
        frame, raw = self._frame(Quartz.kCGColorSpaceSRGB)
        selection = (10, 10, 50, 30)  # view points; 100 x 60 pixels out
        crop = capture_mac.pixel_crop(selection, self.VIEW, self.IMAGE)
        shape = annotate_mac.new_shape("rect", (20, 20), colour=0, width=0)  # 2 points: 4 pixels
        annotate_mac.drag_shape(shape, (40, 30))
        out = annotate_mac.compose(frame, crop, selection, [shape])
        height = crop[3]
        # The left side at x = 20 points is 20 pixels in; y = 25 points is 30 pixels up from the bottom.
        blue, green, red, alpha = self._out_pixel(out, 20, height - 1 - 30)
        self.assertEqual((red, alpha), (255, 255))
        self.assertLess(abs(green - 0x3B), 3)
        self.assertLess(abs(blue - 0x30), 3)
        # The middle of the rectangle and a corner of the selection are untouched.
        for x, y in ((40, height - 1 - 30), (2, 2), (crop[2] - 3, height - 3)):
            self.assertEqual(self._out_pixel(out, x, y), self._source_pixel(raw, crop[0] + x, crop[1] + y))

    def test_pixelate_fills_whole_blocks(self):
        import Quartz
        frame, raw = self._frame(Quartz.kCGColorSpaceSRGB)
        selection = (0, 0, 100, 50)
        crop = capture_mac.pixel_crop(selection, self.VIEW, self.IMAGE)
        shape = annotate_mac.new_shape("pixelate", (20, 10), width=0)
        annotate_mac.drag_shape(shape, (40, 30))  # 20 x 20 points: 40 x 40 pixels
        area = capture_mac.pixel_crop(annotate_mac.shape_rect(shape), self.VIEW, self.IMAGE)
        shape["small"] = annotate_mac.pixelated(frame, area, 8)  # 5 x 5 blocks of 8 pixels
        self.assertEqual((Quartz.CGImageGetWidth(shape["small"]), Quartz.CGImageGetHeight(shape["small"])), (5, 5))
        out = annotate_mac.compose(frame, crop, selection, [shape])
        x0, y0 = area[0], area[1]
        block = {self._out_pixel(out, x0 + 8 + dx, y0 + 8 + dy) for dx in range(1, 7) for dy in range(1, 7)}
        self.assertEqual(len(block), 1)
        source = {self._source_pixel(raw, x0 + 8 + dx, y0 + 8 + dy) for dx in range(1, 7) for dy in range(1, 7)}
        self.assertGreater(len(source), 1)  # the frame there was noise, so the block is new


if __name__ == "__main__":
    unittest.main()
