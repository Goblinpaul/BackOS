"""The PC's glass button (glass_button + glass_tokens) and its use in the capture's HUD and Markup.

SPEC-NATIVO "Botoes de vidro padronizados": 28 px high, padding 14/14, radius 14, 13 px weight 500,
8 px between buttons, keycap 22, footer inside the card with its right edge at card - 12; AA text;
solid with transparency effects off and system colours in high contrast. Rendered offscreen and
measured on the pixels, with positive controls so a zero means something.
"""

import os
import re
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QEvent, QRectF, Qt
    from PySide6.QtGui import QColor, QFocusEvent, QImage, QPainter
    from PySide6.QtWidgets import QApplication
    import glass_button as gb
    import glass_tokens as T
    import screenshot_win as sw
except ImportError as missing:  # pragma: no cover
    raise unittest.SkipTest("PySide6 missing: %s" % missing)

HERE = os.path.dirname(os.path.abspath(gb.__file__))
ACCENT = QColor(0x8E, 0x3A, 0xA7)


def canvas(width=160, height=60, fill=None):
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(fill if fill is not None else QColor(0, 0, 0, 0))
    return image


def render(variant="primary", dark=False, material="glass", rect=QRectF(20, 16, 100, 28), label="", **kw):
    image = canvas(fill=kw.pop("fill", None))
    p = QPainter(image)
    gb.paint_glass_button(p, rect, label, variant, dark, kw.pop("accent", None), material=material, **kw)
    p.end()
    return image


def opaque_box(image, threshold=200):
    """The bounding box (x0, y0, x1, y1 inclusive) of the pixels with alpha above `threshold`."""
    xs, ys = [], []
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > threshold:
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


class TokenTests(unittest.TestCase):
    def test_geometry_is_the_spec(self):
        self.assertEqual((T.HEIGHT, T.PADDING, T.RADIUS, T.FONT_PX, T.FONT_WEIGHT, T.GAP),
                         (28.0, 14.0, 14.0, 13, 500, 8.0))
        self.assertEqual((T.KEY_HEIGHT, T.KEY_MIN_WIDTH, T.KEY_PADDING, T.KEY_RADIUS, T.KEY_FONT_PX, T.KEY_GAP),
                         (22.0, 24.0, 7.0, 6.0, 12, 4.0))
        self.assertEqual((T.FOCUS_RING, T.FOCUS_OFFSET, T.PRESS_BRIGHTNESS, T.PRESS_SCALE, T.DISABLED_OPACITY),
                         (3.0, 1.0, 0.88, 0.985, 0.42))

    def colour_literals(self, source):
        return re.findall(r"QColor\(\s*\d|#[0-9a-fA-F]{6}\b|\b0x[0-9a-fA-F]{2}\s*,\s*0x", source)

    def test_no_colour_outside_the_tokens(self):
        with open(os.path.join(HERE, "glass_button.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertEqual(self.colour_literals(source), [])
        # positive control: the same check finds a planted literal and the tokens' own
        self.assertTrue(self.colour_literals(source + "\nx = QColor(142, 58, 167)\n"))
        with open(os.path.join(HERE, "glass_tokens.py"), encoding="utf-8") as f:
            self.assertTrue(self.colour_literals(f.read()))

    def test_text_passes_aa_with_the_mockup_colours(self):
        white = (255, 255, 255)
        for dark in (False, True):
            top, bottom = gb.primary_colours(None, dark)
            self.assertGreaterEqual(gb.contrast(top, white), 4.5, dark)
            self.assertGreaterEqual(gb.contrast(bottom, white), 4.5, dark)
            ink = gb.text_only_colour(None, dark)
            self.assertGreaterEqual(gb.contrast(ink, T.COLOURS[dark]["card"]), 4.5, dark)
        # the owner's note of 22/11 06:48: white on the blue pairs and the links, to two decimals
        for colour, ratio in (((0x00, 0x71, 0xE3), 4.70), ((0x00, 0x62, 0xC6), 5.89),
                              ((0x0A, 0x6C, 0xE0), 4.96), ((0x09, 0x59, 0xC4), 6.49)):
            self.assertAlmostEqual(gb.contrast(colour, white), ratio, delta=0.01)
        self.assertEqual(T.COLOURS[False]["primary"], ((0x00, 0x71, 0xE3), (0x00, 0x62, 0xC6)))
        self.assertEqual(T.COLOURS[True]["primary"], ((0x0A, 0x6C, 0xE0), (0x09, 0x59, 0xC4)))
        self.assertAlmostEqual(gb.contrast(T.COLOURS[False]["text_only"], (0xF5, 0xF5, 0xF7)), 5.33, delta=0.01)
        self.assertAlmostEqual(gb.contrast(T.COLOURS[True]["text_only"], (0x23, 0x23, 0x23)), 5.99, delta=0.01)
        # control: pure systemBlue under white text does not pass, which is why the pairs are darker
        self.assertAlmostEqual(gb.contrast((0x00, 0x7A, 0xFF), white), 4.02, delta=0.01)
        self.assertAlmostEqual(gb.contrast((0x0A, 0x84, 0xFF), white), 3.65, delta=0.01)
        self.assertLess(gb.contrast(T.COLOURS[False]["focus"], white), 4.5)

    def test_only_a_blue_system_accent_is_followed(self):
        for blue in ((0x00, 0x78, 0xD4), (0x00, 0x7A, 0xFF), (0x0A, 0x84, 0xFF), (0x00, 0x5A, 0x9E)):
            self.assertTrue(gb.is_blue(blue), blue)
        for other in ((0x8E, 0x3A, 0xA7), (0x10, 0x7C, 0x10), (0x80, 0x80, 0x80), (0x6E, 0x80, 0x99),
                      (0x00, 0xB7, 0xC3), (0x4F, 0x2C, 0xD4)):
            self.assertFalse(gb.is_blue(other), other)
        purple = QColor(0x8E, 0x3A, 0xA7)
        for dark in (False, True):
            self.assertEqual(gb.primary_colours(purple, dark), T.COLOURS[dark]["primary"])
            self.assertEqual(gb.text_only_colour(purple, dark), T.COLOURS[dark]["text_only"])
            mark = gb.mark_colour(purple, dark)
            self.assertEqual((mark.red(), mark.green(), mark.blue()), T.COLOURS[dark]["focus"])
        windows_blue = QColor(0x00, 0x78, 0xD4)  # a blue accent is followed (and kept AA)
        self.assertEqual(gb.primary_colours(windows_blue, False)[0], (0x00, 0x78, 0xD4))
        mark = gb.mark_colour(windows_blue, True)
        self.assertEqual((mark.red(), mark.green(), mark.blue()), (0x00, 0x78, 0xD4))
        self.assertEqual(sw.Look(False, purple, material="glass").button_accent, None)

    def test_a_pale_system_accent_is_darkened_until_aa(self):
        pale = QColor(0x66, 0xCC, 0xFF)
        self.assertLess(gb.contrast(pale, (255, 255, 255)), 4.5)  # control: it fails as it comes
        top, bottom = gb.primary_colours(pale, False)
        self.assertGreaterEqual(gb.contrast(top, (255, 255, 255)), 4.5)
        self.assertGreaterEqual(gb.contrast(bottom, (255, 255, 255)), 4.5)
        deep = QColor(0x30, 0x10, 0x60)
        self.assertLess(gb.contrast(deep, T.COLOURS[True]["card"]), 4.5)
        self.assertGreaterEqual(gb.contrast(gb.text_only_colour(deep, True), T.COLOURS[True]["card"]), 4.5)
        self.assertGreaterEqual(gb.contrast(gb.text_only_colour(pale, False), T.COLOURS[False]["card"]), 4.5)


class PaintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        sw.ensure_system_fonts()

    def test_body_is_28_high_and_as_wide_as_its_box(self):
        for variant, dark in (("primary", False), ("primary", True), ("secondary", False)):
            box = opaque_box(render(variant, dark, fill=None) if variant == "primary"
                             else render(variant, dark, material="solid"))
            self.assertEqual(box[3] - box[1] + 1, 28, (variant, dark, box))
            self.assertEqual(box[2] - box[0] + 1, 100, (variant, dark, box))

    def test_radius_is_a_capsule(self):
        image = render("primary")
        self.assertLess(image.pixelColor(20, 16).alpha(), 40)            # the box's corner is outside
        self.assertGreater(image.pixelColor(20, 30).alpha(), 200)        # the middle of the left edge is in
        self.assertGreater(image.pixelColor(34, 16).alpha(), 200)        # 14 px in, the top edge is in
        self.assertLess(image.pixelColor(23, 18).alpha(), 200)           # a 14 px arc leaves (23,18) out

    def test_glass_has_a_gradient_and_a_top_highlight_solid_has_neither(self):
        glass = render("primary")
        top, low = glass.pixelColor(70, 18), glass.pixelColor(70, 41)
        self.assertGreater(top.red() + top.green() + top.blue(), low.red() + low.green() + low.blue())
        self.assertGreater(glass.pixelColor(70, 16).lightness(), glass.pixelColor(70, 20).lightness())  # highlight
        solid = render("primary", material="solid")
        self.assertEqual(solid.pixelColor(70, 18).rgb(), solid.pixelColor(70, 41).rgb())
        self.assertEqual(solid.pixelColor(70, 16).rgb(), solid.pixelColor(70, 30).rgb())

    def test_high_contrast_takes_the_system_colours(self):
        hc = {"face": (0, 0, 0), "text": (255, 255, 255), "highlight": (0, 200, 255),
              "highlight_text": (0, 0, 0), "hot": (255, 255, 0)}
        image = render("secondary", material="contrast", hc=hc)
        self.assertEqual(image.pixelColor(70, 30).rgb() & 0xFFFFFF, 0x000000)   # ButtonFace
        self.assertEqual(image.pixelColor(70, 17).rgb() & 0xFFFFFF, 0xFFFFFF)   # 2 px ButtonText border
        image = render("primary", material="contrast", hc=hc)
        self.assertEqual(image.pixelColor(70, 30).rgb() & 0xFFFFFF, 0x00C8FF)   # Highlight
        image = render("text", material="contrast", hc=hc)
        self.assertLess(image.pixelColor(70, 30).alpha(), 10)                    # no body

    def test_disabled_is_42_percent_and_pressed_shrinks_the_drawing_only(self):
        on = render("primary", fill=QColor(255, 255, 255))
        off = render("primary", enabled=False, fill=QColor(255, 255, 255))
        self.assertGreater(off.pixelColor(70, 30).lightness(), on.pixelColor(70, 30).lightness() + 60)
        pressed = render("primary", pressed=True)
        box, normal = opaque_box(pressed), opaque_box(render("primary"))
        self.assertLess(box[2] - box[0], normal[2] - normal[0])                  # ~1.5 px narrower
        self.assertLess(  # darker (x0.88)
pressed.pixelColor(70, 30).lightness(), render("primary").pixelColor(70, 30).lightness())

    def test_focus_ring_is_three_px_one_px_out(self):
        image = render("secondary", material="solid", focus=True, accent=ACCENT)
        column = [image.pixelColor(70, y) for y in range(0, 16)]
        ring = [y for y, c in enumerate(column) if c.alpha() > 60]
        self.assertTrue(ring, "no ring")
        self.assertEqual(max(ring), 14, ring)    # 1 px gap above the button's top (16) at y 15
        self.assertGreaterEqual(len(ring), 3, ring)
        self.assertLessEqual(len(ring), 4, ring)
        self.assertEqual(opaque_box(render("secondary", material="solid", accent=ACCENT))[1], 16)  # control

    def test_widths_follow_the_text(self):
        short, long = gb.button_width("OK"), gb.button_width("Capturar agora")
        self.assertGreater(long, short)
        self.assertAlmostEqual(gb.button_width("OK") - gb.button_width(""), gb.button_width("OK") - 28, delta=0.01)
        self.assertAlmostEqual(gb.button_width("Opções", trailing=True) - gb.button_width("Opções"), 15.0)
        self.assertEqual(gb.keycap_width(""), 24.0)
        self.assertGreater(gb.keycap_width("Ctrl+Shift"), 24.0)

    def test_footer_row_sits_inside_the_card(self):
        card = QRectF(24, 100, 600, 300)
        rects = gb.footer_buttons(card, [110.0, 130.0])
        self.assertEqual(rects[-1].right(), card.right() - 12)
        self.assertEqual(rects[-1].bottom(), card.bottom() - 12)
        self.assertEqual(rects[1].left() - rects[0].right(), 8.0)
        self.assertTrue(all(r.height() == 28 for r in rects))

    def test_keycap_is_22_high(self):
        image = canvas()
        p = QPainter(image)
        gb.paint_keycap(p, QRectF(20, 16, gb.keycap_width("Alt"), T.KEY_HEIGHT), "Alt", material="solid")
        p.end()
        box = opaque_box(image)
        self.assertEqual(box[3] - box[1] + 1, 22, box)


class MaterialTests(unittest.TestCase):
    def test_system_material_follows_the_settings(self):
        with mock.patch.object(gb, "_high_contrast_on", return_value=True), \
                mock.patch.object(gb, "_transparency_off", return_value=True):
            self.assertEqual(gb.system_material(), "contrast")
        with mock.patch.object(gb, "_high_contrast_on", return_value=False), \
                mock.patch.object(gb, "_transparency_off", return_value=True):
            self.assertEqual(gb.system_material(), "solid")
        with mock.patch.object(gb, "_high_contrast_on", return_value=False), \
                mock.patch.object(gb, "_transparency_off", return_value=False):
            self.assertEqual(gb.system_material(), "glass")
        self.assertIn(gb.system_material(), gb.MATERIALS)  # the real one, read only

    def test_high_contrast_colours_are_five_rgb_triples(self):
        colours = gb.high_contrast_colours()
        self.assertEqual(set(colours), set(T.SYSCOLOR))
        self.assertTrue(all(len(c) == 3 and all(0 <= v <= 255 for v in c) for c in colours.values()))


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_size_name_and_keyboard_only_ring(self):
        button = gb.GlassButton("Digitar Código…", "secondary", material="glass", dark=False, accent=ACCENT)
        self.addCleanup(button.deleteLater)
        hint = button.sizeHint()
        self.assertEqual(hint.height(), 28)
        self.assertEqual(hint.width(), int(-(-gb.button_width("Digitar Código…") // 1)))
        self.assertEqual(button.accessibleName(), "Digitar Código…")
        button.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason))
        self.assertFalse(button._keyboard_focus)
        button.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
        self.assertTrue(button._keyboard_focus)
        with self.assertRaises(ValueError):
            gb.GlassButton("x", "fluent")

    def test_widget_renders_the_same_pixels_as_the_painter(self):
        button = gb.GlassButton("OK", "primary", material="solid", dark=False, accent=ACCENT)
        self.addCleanup(button.deleteLater)
        button.resize(button.sizeHint())
        image = button.grab().toImage()
        self.assertEqual(image.height(), 28)
        middle = image.pixelColor(4, 14)
        self.assertEqual((middle.red(), middle.green(), middle.blue()), gb.primary_colours(ACCENT, False)[0])


class CaptureBarTests(unittest.TestCase):
    """OK (Markup) and Capture (HUD) are primary GlassButtons, Options is text-only."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        sw.ensure_system_fonts()

    def test_layout_uses_the_glass_geometry(self):
        _bar, hud = sw.hud_layout((1440, 900), "area")
        by_id = {b.id: b for b in hud}
        capture, options = by_id["capture"], by_id["options"]
        self.assertEqual((capture.kind, options.kind), ("primary", "text"))
        for b in (capture, options):
            self.assertEqual((b.rect.height(), b.radius), (28.0, 14.0), b.id)
        self.assertAlmostEqual(capture.rect.width(), gb.button_width(sw.tr("Capture")))
        self.assertAlmostEqual(options.rect.width(), gb.button_width(sw.tr("Options"), trailing=True))
        self.assertAlmostEqual(capture.rect.left() - options.rect.right(), 8.0)   # GAP
        _bar, markup = sw.markup_layout((1440, 900), (200, 200, 800, 400), "pen", False, False, 0)
        ok = [b for b in markup if b.id == "ok"][0]
        self.assertEqual((ok.kind, ok.rect.height(), ok.radius), ("primary", 28.0, 14.0))
        self.assertAlmostEqual(ok.rect.width(), gb.button_width(sw.tr("OK")))

    def test_bars_fall_to_solid_without_transparency(self):
        frame_red, frame_blue = canvas(400, 120, QColor(220, 40, 40)), canvas(400, 120, QColor(40, 40, 220))
        rect = QRectF(20, 20, 300, 54)
        pixels = {}
        for material in ("glass", "solid"):
            look = sw.Look(False, ACCENT, material=material)
            for name, frame in (("red", frame_red), ("blue", frame_blue)):
                image = canvas(400, 120)
                p = QPainter(image)
                sw.paint_glass(p, rect, 16.0, frame, 1.0, look)
                p.end()
                pixels[material, name] = image.pixelColor(170, 47).rgb()
        self.assertNotEqual(pixels["glass", "red"], pixels["glass", "blue"])    # control: glass shows the frame
        self.assertEqual(pixels["solid", "red"], pixels["solid", "blue"])       # solid does not
        solid = QColor.fromRgb(pixels["solid", "red"])
        self.assertEqual((solid.red(), solid.green(), solid.blue()), T.COLOURS[False]["bar_solid"][:3])

    def test_markup_ok_paints_primary_in_light_and_dark(self):
        for dark in (False, True):
            look = sw.Look(dark, ACCENT, material="glass")
            _bar, markup = sw.markup_layout((800, 600), (100, 100, 500, 300), "pen", False, False, 0)
            ok = [b for b in markup if b.id == "ok"][0]
            image = canvas(800, 600, QColor(128, 128, 128))
            p = QPainter(image)
            sw.paint_buttons(p, [ok], look)
            p.end()
            centre = image.pixelColor(round(ok.rect.left() + 6), round(ok.rect.center().y()))
            top, bottom = gb.primary_colours(look.button_accent, dark)
            self.assertEqual((top, bottom), T.COLOURS[dark]["primary"], dark)  # purple accent -> native blue
            self.assertLess(abs(centre.red() - (top[0] + bottom[0]) / 2), 12, dark)
            self.assertLess(abs(centre.blue() - (top[2] + bottom[2]) / 2), 12, dark)


if __name__ == "__main__":
    unittest.main()
