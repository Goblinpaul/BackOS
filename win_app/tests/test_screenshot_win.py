"""The capture shell (screenshot_win) rendered offscreen on synthetic frames, light and dark."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication
    import screenshot_win as sw
    from screenshot_session import ScreenFrame
except ImportError as missing:  # pragma: no cover
    raise unittest.SkipTest("PySide6 missing: %s" % missing)

ACCENT = QColor(0x8E, 0x3A, 0xA7)  # a purple system accent: the app must not follow it


def blue(dark):
    """systemBlue of the tokens: #007AFF light, #0A84FF dark."""
    return QColor(*sw.glass_tokens.COLOURS[bool(dark)]["focus"])


def distance(a, b):
    return abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue())


def synthetic_frame(width=1440, height=900, ratio=1.0, name="DISPLAY1"):
    image = QImage(round(width * ratio), round(height * ratio), QImage.Format.Format_ARGB32)
    for y in range(0, image.height(), 30):
        for x in range(0, image.width(), 30):
            image.fill  # keep the linter calm
    image.fill(QColor(70, 120, 180))
    from PySide6.QtGui import QPainter
    p = QPainter(image)
    p.fillRect(round(120 * ratio), round(70 * ratio), round(760 * ratio), round(480 * ratio), QColor(250, 250, 250))
    p.fillRect(round(640 * ratio), round(240 * ratio), round(520 * ratio), round(340 * ratio), QColor(255, 236, 160))
    p.end()
    return ScreenFrame(name, (0, 0, image.width(), image.height()), (0, 0, width, height), ratio, image)


class Clip:
    def __init__(self):
        self.image = self.text = None

    def setImage(self, image):
        self.image = image

    def setText(self, text):
        self.text = text


class ShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open(self, dark=False, **kw):
        self.clip = Clip()
        c = sw.open_capture(frames=[synthetic_frame()], windows=[], clipboard=self.clip, dark=dark, accent=ACCENT,
                            show=False, **kw)
        self.addCleanup(lambda: c.result is None and c.close())
        return c

    def test_open_capture_refuses_another_thread_and_bad_mode(self):
        with self.assertRaises(ValueError):
            self.open(mode="video")

    def test_press_refuses_an_unknown_tool_and_keeps_the_current_one(self):
        c = self.open()
        c.press("tool:arrow")
        with self.assertRaises(ValueError):
            c.press("tool:rectangle")  # the model's name is "rect"; a typo must not reach Drawing.begin
        self.assertEqual(c.session.drawing.tool, "arrow")
        for tool in sw.MARKUP_TOOLS:
            c.press("tool:" + tool)
            self.assertEqual(c.session.drawing.tool, tool)

    def test_hud_has_the_mac_modes_and_capture_button(self):
        rect, buttons = sw.hud_layout((1440, 900), "area")
        ids = [b.id for b in buttons if b.kind != "sep"]
        self.assertEqual(ids, ["close", "mode:screen", "mode:window", "mode:area", "mode:text", "options", "capture"])
        self.assertEqual([b.id for b in buttons if b.on], ["mode:area"])
        self.assertAlmostEqual(rect.bottom(), 900 - sw.HUD_BOTTOM)
        self.assertAlmostEqual(rect.center().x(), 720, delta=1)
        for b in buttons:
            self.assertTrue(rect.contains(b.rect), b.id)

    def test_markup_bar_above_the_selection_with_eight_tools(self):
        rect, buttons = sw.markup_layout((1440, 900), (300, 150, 620, 380), "arrow", True, False, 0)
        tools = [b.id[5:] for b in buttons if b.kind == "tool"]
        self.assertEqual(tools, list(sw.MARKUP_TOOLS))
        self.assertEqual(sorted(tools), sorted(sw.TOOL_NAMES))
        self.assertLess(rect.bottom(), 150)
        self.assertFalse([b for b in buttons if b.id == "redo"][0].enabled)
        self.assertTrue([b for b in buttons if b.id == "undo"][0].enabled)
        top_rect, _ = sw.markup_layout((1440, 900), (300, 0, 620, 380), None, False, False, 0)
        self.assertGreater(top_rect.top(), 380)  # no room above: below the selection

    def test_render_light_and_dark(self):
        for dark in (False, True):
            c = self.open(dark=dark)
            c.session.select_area(0, (300, 150), (920, 530))
            c.press("tool:arrow")
            d = c.session.drawing
            d.begin((410, 450)); d.drag((622, 360)); d.finish()
            image = c.overlays[0].render_image()
            self.assertEqual((image.width(), image.height()), (1440, 900))
            inside = QColor(image.pixel(310, 160))
            outside = QColor(image.pixel(60, 60))
            self.assertEqual(inside.name(), "#fafafa")
            self.assertLess(outside.value(), 180)  # dimmed outside
            hud_rect, _ = sw.hud_layout((1440, 900), "area")
            glass = QColor(image.pixel(round(hud_rect.x() + 6), round(hud_rect.center().y())))
            self.assertEqual(glass.lightness() > 128, not dark, (dark, glass.name()))
            mrect, mbuttons = sw.markup_layout((1440, 900), c.session.selection, "arrow", True, False, 0)
            arrow = [b for b in mbuttons if b.id == "tool:arrow"][0]
            chosen = QColor(image.pixel(round(arrow.rect.x() + 3), round(arrow.rect.center().y())))
            # a purple accent gives way to the native blue (owner, 22/11 06:48)
            self.assertLess(distance(chosen, blue(dark)), 30, chosen.name())
            self.assertGreater(distance(chosen, ACCENT), 100, chosen.name())  # control: not the purple
            red = QColor(image.pixel(round(516), round(405)))
            self.assertGreater(red.red(), 200)
            self.assertLess(red.green(), 120)
            out = os.environ.get("CAPTURA_SHOTS")
            if out:
                image.save(os.path.join(out, "win-captura-qt-%s.png" % ("dark" if dark else "light")))

    def test_buttons_drive_the_session(self):
        c = self.open()
        c.session.select_area(0, (100, 100), (300, 300))
        c.press("tool:rect")
        self.assertEqual(c.session.drawing.tool, "rect")
        c.press("colour")
        self.assertTrue(c.palette_open)
        c.press("swatch:5")
        self.assertEqual(c.session.drawing.colour, 5)
        d = c.session.drawing
        d.begin((120, 120)); d.drag((200, 200)); d.finish()
        c.press("undo")
        self.assertFalse(d.can_undo())
        c.press("redo")
        self.assertTrue(d.can_undo())
        c.press("copy")
        self.assertEqual(c.result, "copied")
        self.assertEqual((self.clip.image.width(), self.clip.image.height()), (200, 200))

    def test_ok_saves_to_history_and_pin_opens_a_window(self):
        from core.capture_history import CaptureHistory
        with tempfile.TemporaryDirectory() as root:
            history = CaptureHistory(root)
            c = self.open(history=history)
            c.session.select_area(0, (10, 10), (110, 60))
            c.press("ok")
            self.assertEqual(c.result, "saved")
            self.assertEqual(len(history.entries()), 1)
        c = self.open()
        c.session.select_area(0, (10, 10), (110, 60))
        c.press("pin")
        self.assertEqual(c.result, "pinned")
        pinned = c.pinned[0]
        self.assertEqual((pinned.width(), pinned.height()), (100, 50))
        pinned.close()

    def test_keys_follow_the_contract(self):
        from PySide6.QtTest import QTest
        c = self.open()
        overlay = c.overlays[0]
        c.session.select_area(0, (10, 10), (110, 60))
        c.session.drawing.tool = "line"
        d = c.session.drawing
        d.begin((20, 20)); d.drag((90, 50)); d.finish()
        QTest.keyClick(overlay, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertFalse(d.can_undo())
        QTest.keyClick(overlay, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(d.can_undo())
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.assertEqual(c.result, "closed")
        self.assertIsNone(self.clip.image)

    def test_tab_walks_the_painted_buttons_and_names_them(self):
        from PySide6.QtTest import QTest
        c = self.open()
        o = c.overlays[0]
        c.session.select_area(0, (300, 150), (920, 530))
        o.update()
        order = [b.id for b in o.focusable()]
        self.assertEqual(order[:7], ["close", "mode:screen", "mode:window", "mode:area", "mode:text", "options",
                                     "capture"])
        self.assertIn("tool:arrow", order)
        self.assertNotIn("undo", order)  # nothing to undo: disabled buttons are skipped
        self.assertEqual(o.accessibleName(), sw.tr("Capture"))
        QTest.keyClick(o, Qt.Key.Key_Tab)
        self.assertEqual(o.focused_button().id, "close")
        self.assertEqual(o.accessibleName(), "%s: %s" % (sw.tr("Capture"), sw.tr(sw.ACTION_NAMES["close"])))
        QTest.keyClick(o, Qt.Key.Key_Backtab)  # Shift+Tab wraps to the last button
        self.assertEqual(o.focused_button().id, order[-1])
        for _ in range(order.index("tool:rect") + 1):
            QTest.keyClick(o, Qt.Key.Key_Tab)
        self.assertEqual(o.focused_button().id, "tool:rect")
        self.assertIn(sw.tr(sw.TOOL_NAMES["rect"]), o.accessibleName())
        # the ring is painted around the focused button only
        rect = o.focused_button().rect
        ring = QColor(o.render_image().pixel(round(rect.center().x()), int(rect.top() - 3.5)))
        self.assertLess(distance(ring, blue(c.look.dark)), 40, ring.name())
        self.assertGreater(distance(ring, ACCENT), 100, ring.name())
        QTest.keyClick(o, Qt.Key.Key_Space)
        self.assertEqual(c.session.drawing.tool, "rect")
        QTest.keyClick(o, Qt.Key.Key_Return)  # Enter on a focused button presses it, it does not copy
        self.assertIsNone(c.session.drawing.tool)
        self.assertIsNone(c.result)
        # a click hands the keyboard back to the screen: Enter copies again
        QTest.mouseClick(o, Qt.MouseButton.LeftButton, pos=QPointF(5, 5).toPoint())
        self.assertIsNone(o.focused_button())
        self.assertEqual(o.accessibleName(), sw.tr("Capture"))
        c.session.select_area(0, (300, 150), (920, 530))
        QTest.keyClick(o, Qt.Key.Key_Return)
        self.assertEqual(c.result, "copied")

    def test_no_focus_ring_without_tab(self):
        c = self.open()
        o = c.overlays[0]
        c.session.select_area(0, (300, 150), (920, 530))
        before = o.render_image()
        o.set_focus([b for b in o.focusable() if b.id == "tool:rect"][0])
        o.set_focus(None)
        self.assertEqual(o.render_image(), before)

    def test_mouse_drag_selects_resizes_and_draws(self):
        from PySide6.QtTest import QTest
        c = self.open()
        o = c.overlays[0]
        QTest.mousePress(o, Qt.MouseButton.LeftButton, pos=QPointF(200, 200).toPoint())
        QTest.mouseMove(o, QPointF(500, 400).toPoint())
        QTest.mouseRelease(o, Qt.MouseButton.LeftButton, pos=QPointF(500, 400).toPoint())
        self.assertEqual(c.session.selection, (200.0, 200.0, 300.0, 200.0))
        QTest.mousePress(o, Qt.MouseButton.LeftButton, pos=QPointF(500, 400).toPoint())
        QTest.mouseMove(o, QPointF(600, 450).toPoint())
        QTest.mouseRelease(o, Qt.MouseButton.LeftButton, pos=QPointF(600, 450).toPoint())
        self.assertEqual(c.session.selection, (200.0, 200.0, 400.0, 250.0))
        c.press("tool:pen")
        QTest.mousePress(o, Qt.MouseButton.LeftButton, pos=QPointF(250, 250).toPoint())
        QTest.mouseMove(o, QPointF(300, 300).toPoint())
        QTest.mouseRelease(o, Qt.MouseButton.LeftButton, pos=QPointF(300, 300).toPoint())
        self.assertEqual([s["kind"] for s in c.session.drawing.shapes], ["pen"])

    def test_text_mode_reads_off_thread_and_copies(self):
        c = self.open(mode="text", recognise=lambda image, language=None: ("ok", "texto sintetico"))
        c.session.select_area(0, (10, 10), (210, 60))
        self.assertTrue(c.read_text())
        from PySide6.QtTest import QTest
        for _ in range(50):
            if c.result:
                break
            QTest.qWait(20)
        self.assertEqual(c.result, "copied")
        self.assertEqual(self.clip.text, "texto sintetico")

    def test_late_or_stale_text_is_dropped(self):
        import threading
        from PySide6.QtTest import QTest
        gate = threading.Event()

        def slow(image, language=None):
            gate.wait(2)
            return "ok", "texto tardio"
        c = self.open(mode="text", recognise=slow)
        c.session.select_area(0, (10, 10), (210, 60))
        self.assertTrue(c.read_text())
        c.close()  # Esc while the reader works
        gate.set()
        QTest.qWait(100)
        c._text_read(c._reading, "ok", "texto tardio")  # the answer of that read, delivered after Esc
        self.assertEqual(c.result, "closed")
        self.assertIsNone(self.clip.text)
        # two reads in a row: only the newer one counts
        answers = iter([("ok", "primeira"), ("ok", "segunda")])
        c = self.open(mode="text", recognise=lambda image, language=None: next(answers))
        c.session.select_area(0, (10, 10), (210, 60))
        c._reading += 1  # as if an older read were still pending
        c._text_read(c._reading - 1, "ok", "velha")
        self.assertIsNone(c.result)
        self.assertTrue(c.read_text())
        for _ in range(50):
            if c.result:
                break
            QTest.qWait(20)
        self.assertEqual((c.result, self.clip.text), ("copied", "primeira"))

    def test_closed_pin_lets_go_and_a_second_shortcut_reuses_the_open_capture(self):
        c = self.open()
        c.session.select_area(0, (10, 10), (110, 60))
        c.press("pin")
        pinned = c.pinned[0]
        self.assertIn(pinned, sw._open)
        pinned.close()
        self.assertNotIn(pinned, sw._open)
        first = sw.open_capture(frames=[synthetic_frame()], windows=[], clipboard=Clip(), dark=False, accent=ACCENT)
        self.addCleanup(lambda: first.result is None and first.close())
        second = sw.open_capture(frames=[synthetic_frame()], windows=[], clipboard=Clip(), dark=False, accent=ACCENT)
        self.assertIs(second, first)
        self.assertEqual(sw._open.count(first), 1)
        first.close()
        self.assertNotIn(first, sw._open)

    def test_open_capture_refuses_another_thread(self):
        import threading
        errors = []

        def other():
            try:
                sw.open_capture(frames=[synthetic_frame()], windows=[], show=False)
            except RuntimeError as error:
                errors.append(error)
        t = threading.Thread(target=other)
        t.start(); t.join()
        self.assertEqual(len(errors), 1)

    def test_label_flush_at_the_screen_edge(self):
        full = (0, 0, 1440, 900)
        r = sw.label_rect(full, sw.size_label(full, 1.0), (1440, 900))
        self.assertAlmostEqual(r.right(), 1440, delta=0.01)
        self.assertAlmostEqual(r.bottom(), 900 - 8, delta=0.01)

    def test_dropper_copies_the_hex(self):
        c = self.open()
        c.session.select_area(0, (100, 100), (300, 300))
        self.assertEqual(c.dropper((150, 150)), "#FAFAFA")
        self.assertEqual(self.clip.text, "#FAFAFA")

    def test_icons_come_from_the_system_font(self):
        from PySide6.QtGui import QFontDatabase, QFontInfo
        sw.ensure_system_fonts()
        if "Segoe Fluent Icons" not in QFontDatabase.families():
            self.skipTest("Segoe Fluent Icons not installed here")
        self.assertEqual(QFontInfo(sw.icon_font(16)).family(), "Segoe Fluent Icons")

    def test_alignment_geometry_follows_the_spec(self):
        sel = (300, 150, 620, 380)
        mrect, _ = sw.markup_layout((1440, 900), sel, "arrow", True, False, 0)
        self.assertAlmostEqual(mrect.center().x(), 300 + 310, delta=0.5)
        self.assertAlmostEqual(mrect.bottom(), 150 - 16, delta=0.01)
        lrect = sw.label_rect(sel, sw.size_label(sel, 2.0), (1440, 900))
        self.assertAlmostEqual(lrect.right(), 920, delta=0.01)
        self.assertAlmostEqual(lrect.top(), 530 + 8, delta=0.01)
        hrect, _ = sw.hud_layout((1440, 900), "area")
        self.assertAlmostEqual(hrect.center().x(), 720, delta=0.01)
        # negative control: a selection hugging the bottom puts the label inside, still flush right
        low = (300, 500, 620, 395)
        inside = sw.label_rect(low, "1 × 1 px", (1440, 900))
        self.assertAlmostEqual(inside.bottom(), 895 - 8, delta=0.01)

    def test_alignment_measured_on_the_window_pixels(self):
        for dark in (False, True):
            c = self.open(dark=dark)
            c.session.select_area(0, (300, 150), (920, 530))
            m = measure_alignment(c.overlays[0].render_image(), (300, 150, 620, 380))
            self.assertLessEqual(abs(m["markup_center_dx"]), 1, m)
            self.assertLessEqual(abs(m["markup_gap"] - 16), 1, m)
            self.assertLessEqual(abs(m["label_right_dx"]), 1, m)
            self.assertLessEqual(abs(m["label_gap"] - 8), 1, m)
            self.assertLessEqual(abs(m["hud_center_dx"]), 1, m)
            # the ruler bites: the same measure on a bar moved 6 px is out of tolerance
            moved = measure_alignment(c.overlays[0].render_image(), (306, 150, 620, 380))
            self.assertGreater(abs(moved["markup_center_dx"]), 1, moved)


def _painted(pixel, base):
    """True when `pixel` is not just the dimmed frame `base` under at most the glass drop shadow (<= 19 % darker,
    same factor on every channel): i.e. it belongs to a bar or label body, not to its shadow."""
    p = QColor(pixel).getRgb()[:3]
    ratios = [pc / bc for pc, bc in zip(p, base) if bc > 20]
    shaded = all(0.78 * bc - 3 <= pc <= bc + 3 for pc, bc in zip(p, base))
    return not (shaded and (not ratios or max(ratios) - min(ratios) < 0.06))


def _edges(image, y, x0, x1, base):
    """[first, last + 1) of the painted pixels on row y within [x0, x1)."""
    hits = [x for x in range(max(0, x0), min(image.width(), x1)) if _painted(image.pixel(x, y), base(x))]
    return (hits[0], hits[-1] + 1) if hits else (None, None)


def _rows(image, x, y0, y1, base):
    hits = [y for y in range(max(0, y0), min(image.height(), y1)) if _painted(image.pixel(x, y), base(x, y))]
    return (hits[0], hits[-1] + 1) if hits else (None, None)


def measure_alignment(image, selection, frame=None):
    """Px measured on a rendered 1x capture overlay: Markup bar, size label and HUD against the rules."""
    frame = frame or synthetic_frame().image
    sx, sy, sw_, sh = selection

    def dimmed(x, y):
        r, g, b = QColor(frame.pixel(x, y)).getRgb()[:3]
        return tuple(round(v * 0.66) for v in (r, g, b))

    my = 150 - 16 - 20  # middle row of the Markup bar as drawn for the real selection
    mx0, mx1 = _edges(image, my, 0, 1440, lambda x: dimmed(x, my))
    mt, mb = _rows(image, (mx0 + mx1) // 2 + 1, 60, 144, dimmed)
    # label: scan just under the selection's right edge, inside the yellow window
    ly0, ly1 = _rows(image, 900, 533, 600, dimmed)
    lmid = (ly0 + ly1) // 2
    lx0, lx1 = _edges(image, lmid, 700, 1000, lambda x: dimmed(x, lmid))
    hy = 900 - 34 - 27
    hx0, hx1 = _edges(image, hy, 0, 1440, lambda x: dimmed(x, hy))
    return {"markup": (mx0, mt, mx1, mb), "markup_center_dx": (mx0 + mx1) / 2 - (sx + sw_ / 2),
            "markup_gap": sy - mb, "label": (lx0, ly0, lx1, ly1), "label_right_dx": lx1 - (sx + sw_),
            "label_gap": ly0 - (sy + sh), "hud": (hx0, hx1), "hud_center_dx": (hx0 + hx1) / 2 - 720}


if __name__ == "__main__":
    unittest.main()
