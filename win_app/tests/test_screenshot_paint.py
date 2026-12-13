"""The capture's drawing painted with Qt on synthetic images, offscreen: no screen is grabbed."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import screenshot_paint as paint  # noqa: E402
from core.annotation import PALETTE, PALETTE_KEYS, Drawing  # noqa: E402

_app = QApplication.instance() or QApplication([])


def plain(width, height, rgb=(255, 255, 255)):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(*rgb))
    return image


def rgb(image, x, y):
    found = image.pixelColor(x, y)
    return found.red(), found.green(), found.blue()


def drawn(tool, start, end, colour=0, width=1, text=None):
    drawing = Drawing()
    drawing.tool, drawing.colour, drawing.width = tool, colour, width
    drawing.begin(start)
    drawing.drag(end)
    assert drawing.finish(text) is not None
    return drawing.shapes


class PaintTests(unittest.TestCase):
    def test_rectangle_strokes_its_edge_and_leaves_the_inside(self):
        image = plain(100, 100)
        painter = QPainter(image)
        paint.paint_shapes(painter, drawn("rect", (20, 20), (80, 80), colour=0, width=2))
        painter.end()
        self.assertEqual(rgb(image, 20, 50), PALETTE[0])
        self.assertEqual(rgb(image, 50, 50), (255, 255, 255))

    def test_ellipse_misses_the_corners(self):
        image = plain(100, 100)
        painter = QPainter(image)
        paint.paint_shapes(painter, drawn("ellipse", (10, 10), (90, 90), colour=6, width=2))
        painter.end()
        self.assertEqual(rgb(image, 10, 50), PALETTE[6])
        self.assertEqual(rgb(image, 12, 12), (255, 255, 255))

    def test_arrow_head_is_filled_at_the_tip(self):
        image = plain(120, 40)
        painter = QPainter(image)
        paint.paint_shapes(painter, drawn("arrow", (10, 20), (110, 20), colour=5, width=1))
        painter.end()
        self.assertEqual(rgb(image, 100, 20), PALETTE[5])
        self.assertEqual(rgb(image, 100, 23), PALETTE[5])  # the head is wider than the 4 pt shaft
        self.assertEqual(rgb(image, 50, 26), (255, 255, 255))

    def test_pen_click_is_a_dot(self):
        image = plain(40, 40)
        painter = QPainter(image)
        paint.paint_shapes(painter, [{"kind": "pen", "points": [(20, 20)], "colour": 3, "width": 2, "text": ""}])
        painter.end()
        self.assertEqual(rgb(image, 20, 20), PALETTE[3])

    def test_text_is_drawn_under_its_point(self):
        image = plain(200, 60)
        painter = QPainter(image)
        black = PALETTE_KEYS.index("black")
        paint.paint_shapes(painter, drawn("text", (10, 10), (10, 10), colour=black, width=2, text="MMMM"))
        painter.end()
        dark = [(x, y) for x in range(0, 200, 2) for y in range(0, 60) if rgb(image, x, y)[0] < 128]
        self.assertTrue(dark)
        self.assertGreaterEqual(min(y for _x, y in dark), 10)

    def test_pixelate_averages_each_block(self):
        frame = plain(40, 40)
        for x in range(40):  # one column black, one white: a 2-pixel stripe averages to grey
            for y in range(40):
                if x % 2:
                    frame.setPixelColor(x, y, QColor(0, 0, 0))
        out = paint.render(frame, (0, 0, 40, 40), drawn("pixelate", (0, 0), (40, 40), width=0))
        red = rgb(out, 15, 15)[0]
        self.assertTrue(90 < red < 165, red)
        self.assertEqual(rgb(out, 15, 15), rgb(out, 16, 16))  # inside one 6-pixel block

    def test_live_pixelate_is_only_an_outline(self):
        frame = plain(40, 40, (10, 10, 10))
        shape = drawn("pixelate", (5, 5), (35, 35))[0]
        shape["live"] = True
        image = frame.copy()
        painter = QPainter(image)
        paint.paint_shapes(painter, [shape], frame)
        painter.end()
        self.assertEqual(rgb(image, 20, 20), (10, 10, 10))


class RenderTests(unittest.TestCase):
    def test_render_cuts_full_resolution_on_a_150_percent_display(self):
        frame = plain(300, 300, (0, 0, 0))
        frame.setPixelColor(150, 150, QColor(255, 0, 0))
        out = paint.render(frame, (50, 50, 100, 100), [], ratio=1.5)
        self.assertEqual((out.width(), out.height()), (150, 150))
        self.assertEqual(rgb(out, 75, 75), (255, 0, 0))

    def test_fractional_selection_paints_on_the_same_pixels_as_the_whole_screen(self):
        frame = plain(300, 300)
        shapes = drawn("line", (110, 100), (110, 180), colour=0, width=0)
        selection = (101, 99, 60, 90)  # 151.5 / 148.5 px at 150 %: the crop starts on a half pixel
        whole = paint.render(frame, (0, 0, 200, 200), shapes, ratio=1.5)
        x, y, w, h = paint.pixel_rect(selection, 1.5, (300, 300))
        out = paint.render(frame, selection, shapes, ratio=1.5)
        expected = whole.copy(x, y, w, h)
        differing = [(i, j) for i in range(w) for j in range(h) if out.pixel(i, j) != expected.pixel(i, j)]
        self.assertEqual(differing, [])

    def test_shapes_land_where_they_were_drawn_in_the_crop(self):
        frame = plain(200, 200)
        shapes = drawn("rect", (60, 60), (100, 100), colour=0, width=2)
        out = paint.render(frame, (50, 50, 100, 100), shapes, ratio=2.0)
        self.assertEqual(rgb(out, 20, 50), PALETTE[0])  # x 60 pt -> 10 pt in the crop -> 20 px
        self.assertEqual(rgb(out, 60, 60), (255, 255, 255))

    def test_empty_or_outside_selection_is_none(self):
        frame = plain(10, 10)
        self.assertIsNone(paint.render(frame, (0, 0, 0, 5), []))
        self.assertIsNone(paint.render(frame, (20, 20, 5, 5), []))

    def test_render_does_not_touch_the_frozen_frame(self):
        frame = plain(50, 50)
        paint.render(frame, (0, 0, 50, 50), drawn("rect", (5, 5), (45, 45), width=2))
        self.assertEqual(rgb(frame, 5, 25), (255, 255, 255))

    def test_pick_colour_and_thumbnail(self):
        frame = plain(200, 100, (0x2B, 0xD9, 0x8A))
        self.assertEqual(paint.pick_colour(frame, (50, 25), (100, 50)), "#2BD98A")
        thumb = paint.thumbnail(frame, 50)
        self.assertEqual((thumb.width(), thumb.height()), (50, 25))
        self.assertEqual(paint.thumbnail(plain(10, 10), 50).width(), 10)
        self.assertTrue(paint.png_bytes(thumb).startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
