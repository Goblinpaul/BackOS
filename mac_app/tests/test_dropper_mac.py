import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import annotate_mac


class PurePixelTests(unittest.TestCase):
    """The eyedropper's arithmetic, off the Mac: where a click lands in the frame, and what colour it reads."""

    VIEW, IMAGE = (100, 50), (200, 100)  # a 2x display

    def test_hex_is_upper_case_and_zero_padded(self):
        self.assertEqual(annotate_mac.hex_colour((255, 59, 48)), "#FF3B30")
        self.assertEqual(annotate_mac.hex_colour((0, 5, 10)), "#00050A")

    def test_retina_scale_and_flipped_y(self):
        pixel = annotate_mac.frame_pixel
        # Bottom left of the view (y up) is the bottom left row of the image.
        self.assertEqual(pixel((0, 0), self.VIEW, self.IMAGE), (0, 99))
        self.assertEqual(pixel((10, 10), self.VIEW, self.IMAGE), (20, 80))
        self.assertEqual(pixel((10.4, 49.9), self.VIEW, self.IMAGE), (20, 0))
        self.assertEqual(pixel((10.5, 10), self.VIEW, self.IMAGE), (21, 80))

    def test_one_to_one_display_does_not_scale(self):
        self.assertEqual(annotate_mac.frame_pixel((10, 10), (100, 50), (100, 50)), (10, 40))

    def test_the_far_edges_stay_inside_the_image(self):
        pixel = annotate_mac.frame_pixel
        self.assertEqual(pixel((100, 50), self.VIEW, self.IMAGE), (199, 0))
        self.assertEqual(pixel((-5, -5), self.VIEW, self.IMAGE), (0, 99))
        self.assertIsNone(pixel((1, 1), (0, 50), self.IMAGE))

    def test_a_pixel_is_read_from_its_row_and_column(self):
        width, height, stride = 3, 2, 16  # a row padded past 3 pixels
        data = bytearray(stride * height)
        offset = 1 * stride + 2 * 4
        data[offset:offset + 4] = bytes((0x30, 0x3B, 0xFF, 255))  # B G R A
        self.assertEqual(annotate_mac.rgb_at(bytes(data), stride, 2, 1), (0xFF, 0x3B, 0x30))
        self.assertEqual(annotate_mac.rgb_at(bytes(data), stride, 0, 0), (0, 0, 0))

    def test_premultiplied_alpha_is_undone(self):
        # B G R A = 50 100 25 at half alpha: the colour under it is R 50, G 199, B 100.
        self.assertEqual(annotate_mac.rgb_at(bytes((50, 100, 25, 128)), 4, 0, 0), (50, 199, 100))

    def test_click_to_hex_through_a_buffer(self):
        """A frame of 200 x 100 pixels, one red pixel where a click at (10, 10) points lands."""
        width, height = self.IMAGE
        data = bytearray(width * height * 4)
        column, row = annotate_mac.frame_pixel((10, 10), self.VIEW, self.IMAGE)
        offset = (row * width + column) * 4
        data[offset:offset + 4] = bytes((0x30, 0x3B, 0xFF, 255))
        colour = annotate_mac.hex_colour(annotate_mac.rgb_at(bytes(data), width * 4, column, row))
        self.assertEqual(colour, "#FF3B30")
        self.assertEqual((column, row), (20, 80))

    def test_the_tool_is_registered(self):
        self.assertIn("dropper", annotate_mac.TOOLS)
        self.assertEqual(annotate_mac.press_action("dropper", "inside", True), "draw")


@unittest.skipUnless(annotate_mac.AppKit is not None, "AppKit")
class PickColourTests(unittest.TestCase):
    """The same through a real CGImage: a 2x frame, a distinct colour at one pixel."""

    VIEW, IMAGE = (100, 50), (200, 100)

    def _frame(self, space_name, marks):
        import AppKit
        import Quartz
        width, height = self.IMAGE
        raw = bytearray((0x10, 0x20, 0x30, 255) * (width * height))  # B G R A: #302010
        for (column, row), (red, green, blue) in marks.items():
            offset = (row * width + column) * 4
            raw[offset:offset + 4] = bytes((blue, green, red, 255))
        raw = bytes(raw)
        provider = Quartz.CGDataProviderCreateWithCFData(AppKit.NSData.dataWithBytes_length_(raw, len(raw)))
        return Quartz.CGImageCreate(
            width, height, 8, 32, width * 4, Quartz.CGColorSpaceCreateWithName(space_name),
            Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little,
            provider, None, False, Quartz.kCGRenderingIntentDefault)

    def test_the_click_reads_the_pixel_under_it_on_a_2x_frame(self):
        import Quartz
        frame = self._frame(Quartz.kCGColorSpaceSRGB, {(20, 80): (0xFF, 0x3B, 0x30), (21, 80): (1, 2, 3)})
        self.assertEqual(annotate_mac.pick_colour(frame, (10, 10), self.VIEW), "#FF3B30")
        self.assertEqual(annotate_mac.pick_colour(frame, (10.5, 10), self.VIEW), "#010203")
        self.assertEqual(annotate_mac.pick_colour(frame, (60, 30), self.VIEW), "#302010")

    def test_the_corners_read(self):
        import Quartz
        frame = self._frame(Quartz.kCGColorSpaceSRGB, {(0, 0): (9, 9, 9), (199, 99): (7, 7, 7)})
        self.assertEqual(annotate_mac.pick_colour(frame, (0, 50), self.VIEW), "#090909")  # top left
        self.assertEqual(annotate_mac.pick_colour(frame, (100, 0), self.VIEW), "#070707")  # bottom right

    def test_a_display_profile_is_given_in_srgb(self):
        import Quartz
        frame = self._frame(Quartz.kCGColorSpaceDisplayP3, {(20, 80): (0xFF, 0x00, 0x00)})
        red = annotate_mac.pick_colour(frame, (10, 10), self.VIEW)
        self.assertTrue(red.startswith("#FF"), red)  # P3 red is past sRGB's: it clips
        frame = self._frame(Quartz.kCGColorSpaceDisplayP3, {(20, 80): (0x80, 0x80, 0x80)})
        colour = annotate_mac.pick_colour(frame, (10, 10), self.VIEW)
        self.assertEqual(colour[1:3], colour[3:5])  # still a grey


if __name__ == "__main__":
    unittest.main()
