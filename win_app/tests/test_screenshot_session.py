"""The capture session on synthetic frames, offscreen: no screen is grabbed, nothing is uploaded."""

import datetime
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import screenshot_session as ss  # noqa: E402
from core.annotation import PALETTE  # noqa: E402
from core.capture_history import CaptureHistory  # noqa: E402

_app = QApplication.instance() or QApplication([])


def plain(width, height, rgb):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(*rgb))
    return image


def two_screens():
    """A 100 % screen 800x600 at (0, 0) and a 150 % screen 1200x900 px (800x600 pt) to its right."""
    left = ss.ScreenFrame("\\\\.\\DISPLAY1", (0, 0, 800, 600), (0, 0, 800, 600), 1.0, plain(800, 600, (10, 10, 10)))
    right = ss.ScreenFrame("\\\\.\\DISPLAY2", (800, 0, 1200, 900), (800, 0, 800, 600), 1.5,
                           plain(1200, 900, (200, 200, 200)))
    return [left, right]


class FakeClipboard:
    def __init__(self):
        self.image = self.text = None

    def setImage(self, image):
        self.image = image

    def setText(self, text):
        self.text = text


class PickingTests(unittest.TestCase):
    def test_area_is_normalised_clipped_and_too_small_is_refused(self):
        s = ss.Session(two_screens())
        self.assertTrue(s.select_area(0, (700, 500), (900, 400)))
        self.assertEqual(s.selection, (700, 400, 100, 100))
        self.assertFalse(ss.Session(two_screens()).select_area(0, (10, 10), (12, 12)))

    def test_screen_mode_takes_the_whole_screen_at_full_resolution(self):
        s = ss.Session(two_screens(), mode="screen")
        s.select_screen(1)
        image = s.image()
        self.assertEqual((image.width(), image.height()), (1200, 900))

    def test_window_on_the_150_percent_screen_becomes_its_points(self):
        windows = [{"title": "Editor", "rect": (950, 150, 1250, 450)}]
        s = ss.Session(two_screens(), windows, mode="window")
        self.assertTrue(s.select_window((1000, 200)))
        self.assertEqual(s.screen, 1)
        self.assertEqual(s.selection, (100.0, 100.0, 200.0, 200.0))
        self.assertEqual(s.title, "Editor")
        self.assertEqual(s.image().width(), 300)  # 200 pt at 1.5

    def test_window_straddling_is_cut_at_its_centres_screen(self):
        windows = [{"title": "W", "rect": (700, 100, 1000, 300)}]  # centre x 850: right screen
        placed = ss.physical_to_local(two_screens(), windows[0]["rect"])
        self.assertEqual(placed, (1, (0.0, 100 / 1.5, 200 / 1.5, 200 / 1.5)))

    def test_desktop_under_the_pointer_selects_that_screen(self):
        s = ss.Session(two_screens(), [], mode="window")
        self.assertTrue(s.select_window((100, 100)))
        self.assertEqual((s.screen, s.selection), (0, (0.0, 0.0, 800.0, 600.0)))
        self.assertFalse(s.select_window((-50, -50)))

    def test_moving_keeps_the_selection_inside_its_screen(self):
        s = ss.Session(two_screens())
        s.select_area(0, (10, 10), (110, 110))
        s.move_selection(5000, -5000)
        self.assertEqual(s.selection, (700.0, 0.0, 100, 100))

    def test_a_new_selection_starts_a_clean_drawing(self):
        s = ss.Session(two_screens())
        s.select_area(0, (0, 0), (100, 100))
        s.drawing.tool = "rect"
        s.drawing.begin((10, 10))
        s.drawing.drag((50, 50))
        s.drawing.finish()
        s.select_area(0, (0, 0), (200, 200))
        self.assertFalse(s.drawing.can_undo())

    def test_unknown_mode_and_no_frames_are_refused(self):
        with self.assertRaises(ValueError):
            ss.Session(two_screens(), mode="video")
        with self.assertRaises(ValueError):
            ss.Session([])


class ResultTests(unittest.TestCase):
    def drawn_session(self):
        s = ss.Session(two_screens())
        s.select_area(1, (100, 100), (300, 200))  # 150 %: 300x150 px
        s.drawing.tool, s.drawing.colour, s.drawing.width = "rect", 0, 2
        s.drawing.begin((110, 110))
        s.drawing.drag((200, 180))
        s.drawing.finish()
        return s

    def test_drawing_lands_in_the_cut_image_at_device_pixels(self):
        image = self.drawn_session().image()
        self.assertEqual((image.width(), image.height()), (300, 150))
        found = image.pixelColor(15, 60)  # x 110 pt -> 10 pt in the crop -> 15 px
        self.assertEqual((found.red(), found.green(), found.blue()), PALETTE[0])
        inside = image.pixelColor(90, 60)
        self.assertEqual((inside.red(), inside.green(), inside.blue()), (200, 200, 200))

    def test_undo_and_redo_reach_the_image(self):
        s = self.drawn_session()
        s.drawing.undo()
        found = s.image().pixelColor(15, 60)
        self.assertEqual((found.red(), found.green(), found.blue()), (200, 200, 200))
        s.drawing.redo()
        found = s.image().pixelColor(15, 60)
        self.assertEqual((found.red(), found.green(), found.blue()), PALETTE[0])

    def test_copy_puts_the_image_and_text_mode_puts_the_text(self):
        clipboard = FakeClipboard()
        self.assertTrue(self.drawn_session().copy(clipboard))
        self.assertEqual(clipboard.image.width(), 300)
        s = self.drawn_session()
        s.set_mode("text")
        s.read_text(recognise=lambda image, language: ("ok", "linha"))
        clipboard = FakeClipboard()
        s.copy(clipboard)
        self.assertEqual((clipboard.text, clipboard.image), ("linha", None))
        self.assertFalse(ss.Session(two_screens()).copy(FakeClipboard()))

    def test_save_files_it_in_the_history_with_a_thumbnail(self):
        with tempfile.TemporaryDirectory() as root:
            history = CaptureHistory(root, clock=lambda: datetime.datetime(2026, 11, 22, 9, 30, 0))
            entry = self.drawn_session().save(history)
            self.assertEqual((entry["kind"], entry["width"], entry["height"]), ("area", 300, 150))
            self.assertTrue(os.path.exists(history.path_of(entry["id"])))
            self.assertIsNotNone(history.thumb_of(entry["id"]))
            item = history.timeline_items(today=datetime.date(2026, 11, 22))[0]
            self.assertNotIn(root, repr(item))  # no absolute path in what the Timeline gets

    def test_save_as_writes_a_png(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "c.png")
            self.assertTrue(self.drawn_session().save_as(path))
            self.assertEqual(QImage(path).width(), 300)

    def test_pin_sits_exactly_over_the_selection(self):
        pinned = self.drawn_session().pin()
        self.assertEqual((pinned["position"], pinned["size"], pinned["ratio"]), ((900, 100), (200, 100), 1.5))

    def test_read_text_reads_the_frame_without_the_drawing(self):
        seen = {}

        def recognise(image, language):
            seen["pixel"] = image.pixelColor(15, 60).red()
            seen["language"] = language
            return "no_engine", ""

        s = self.drawn_session()
        self.assertEqual(s.read_text(recognise=recognise, language="pt-BR"), ("no_engine", ""))
        self.assertEqual((seen["pixel"], seen["language"], s.text), (200, "pt-BR", ""))

    def test_read_text_never_outlives_its_selection(self):
        s = self.drawn_session()
        s.read_text(recognise=lambda image, language: ("ok", "antigo"))
        s.select_area(1, (10, 10), (200, 200))
        self.assertEqual(s.text, "")
        s.read_text(recognise=lambda image, language: ("ok", "antigo"))
        s.read_text(recognise=lambda image, language: ("failed", ""))  # a failed read keeps nothing
        self.assertEqual(s.text, "")
        s.read_text(recognise=lambda image, language: ("ok", "antigo"))
        s.select_screen(0)
        self.assertEqual(s.text, "")

    def test_eyedropper_reads_the_frozen_frame(self):
        s = ss.Session(two_screens())
        s.select_screen(0)
        self.assertEqual(s.pick_colour((5, 5)), "#0A0A0A")


class ResizeTests(unittest.TestCase):
    SEL = (100.0, 100.0, 200.0, 100.0)

    def test_hit_test_names_sides_corners_and_inside(self):
        hit = lambda x, y: ss.hit_test(self.SEL, (x, y))  # noqa: E731
        self.assertEqual(hit(100, 100), "nw")  # top left: north is up, origin top left
        self.assertEqual(hit(300, 200), "se")
        self.assertEqual(hit(200, 98), "n")
        self.assertEqual(hit(304, 150), "e")
        self.assertEqual(hit(200, 150), "inside")
        self.assertIsNone(hit(50, 50))

    def test_adjust_follows_the_grabbed_side_flips_and_stays_on_screen(self):
        bounds = (800, 600)
        self.assertEqual(ss.adjust_selection(self.SEL, "se", (300, 200), (350, 260), bounds), (100, 100, 250, 160))
        self.assertEqual(ss.adjust_selection(self.SEL, "w", (100, 150), (400, 150), bounds), (300, 100, 100, 100))
        self.assertEqual(ss.adjust_selection(self.SEL, "n", (200, 100), (200, -50), bounds), (100, 0, 200, 200))
        self.assertEqual(ss.adjust_selection(self.SEL, "inside", (150, 150), (2000, 150), bounds), (600, 100, 200, 100))

    def test_session_adjust_keeps_the_drawing_and_refuses_too_small(self):
        s = ss.Session(two_screens())
        s.select_area(0, (100, 100), (300, 200))
        s.drawing.tool = "rect"
        s.drawing.begin((120, 120))
        s.drawing.drag((150, 150))
        s.drawing.finish()
        before = s.selection
        part = s.part_at((300, 200))
        self.assertEqual(part, "se")
        self.assertTrue(s.adjust(before, part, (300, 200), (400, 300)))
        self.assertEqual(s.selection, (100, 100, 300, 200))
        self.assertTrue(s.drawing.can_undo())
        self.assertFalse(s.adjust(s.selection, "e", (400, 150), (102, 150)))  # 2 pt wide
        self.assertEqual(s.selection, (100, 100, 300, 200))


class PerformTests(unittest.TestCase):
    """The editor's keys (capture_keys_win.editor_action) run through Session.perform."""

    def session(self):
        s = ss.Session(two_screens())
        s.select_area(0, (100, 100), (300, 200))
        s.drawing.tool = "rect"
        s.drawing.begin((110, 110))
        s.drawing.drag((150, 150))
        s.drawing.finish()
        return s

    def test_undo_redo_keys_move_the_drawing(self):
        from capture_keys_win import editor_action

        s = self.session()
        self.assertEqual(s.perform(editor_action("z", ctrl=True)), (True, False))
        self.assertFalse(s.drawing.can_undo())
        self.assertEqual(s.perform(editor_action("y", ctrl=True)), (True, False))
        self.assertEqual(s.perform(editor_action("z", ctrl=True, shift=True)), (False, False))  # nothing to redo
        self.assertTrue(s.drawing.can_undo())

    def test_escape_closes_without_saving_and_enter_copies_and_closes(self):
        with tempfile.TemporaryDirectory() as root:
            history = CaptureHistory(root)
            s = self.session()
            self.assertEqual(s.perform("close", history=history), (True, True))
            self.assertEqual(history.entries(), [])
        clipboard = FakeClipboard()
        self.assertEqual(self.session().perform("copy_close", clipboard=clipboard), (True, True))
        self.assertEqual(clipboard.image.width(), 200)

    def test_unknown_action_and_save_without_history_are_refused(self):
        with self.assertRaises(ValueError):
            self.session().perform("upload")
        with self.assertRaises(ValueError):
            self.session().perform("save")


class EndToEndTests(unittest.TestCase):
    """Freeze -> pick -> draw -> undo/redo -> read text -> save -> the Timeline, on synthetic frames."""

    def test_window_capture_reaches_the_timeline_with_safe_metadata(self):
        from capture_keys_win import editor_action

        windows = [{"title": "Relatorio\nsecreto " + "x" * 200, "rect": (950, 150, 1250, 450)}]
        with tempfile.TemporaryDirectory() as root:
            clock = lambda: datetime.datetime(2026, 11, 22, 3, 50, 7, 123000)  # noqa: E731
            history = CaptureHistory(root, clock=clock)
            s = ss.Session(two_screens(), windows, mode="window")
            self.assertTrue(s.select_window((1000, 200)))
            s.drawing.tool, s.drawing.colour = "arrow", 5
            s.drawing.begin((120, 120))
            s.drawing.drag((250, 250))
            s.drawing.finish()
            s.perform(editor_action("z", ctrl=True))
            s.perform(editor_action("y", ctrl=True))
            s.read_text(recognise=lambda image, language: ("ok", "total 42 " * 40))
            entry, close = s.perform(editor_action("s", ctrl=True), history=history)
            self.assertTrue(close)

            reopened = CaptureHistory(root, clock=clock)  # persisted: a new process sees it
            items = reopened.timeline_items(today=datetime.date(2026, 11, 22))
            self.assertEqual(len(items), 1)
            item = items[0]
            self.assertEqual((item["id"], item["source"], item["kind"], item["machine"]),
                             (entry["id"], "capture", "window", "PC"))
            self.assertEqual((item["width"], item["height"], item["time"]), (300, 300, "03:50"))
            self.assertTrue(item["has_text"])
            self.assertLessEqual(len(item["text_preview"]), 121)
            self.assertLessEqual(len(item["title"]), 121)
            self.assertNotIn("\n", item["title"])
            self.assertNotIn(root, repr(item))
            self.assertNotIn("path", item)
            self.assertEqual(reopened.search("total 42")[0]["id"], entry["id"])
            saved = QImage(reopened.path_of(entry["id"]))
            self.assertEqual((saved.width(), saved.height()), (300, 300))
            arrow = saved.pixelColor(int((130 - 100) * 1.5), int((130 - 100) * 1.5))
            self.assertNotEqual((arrow.red(), arrow.green(), arrow.blue()), (200, 200, 200))  # redo kept it


class FreezeTests(unittest.TestCase):
    def test_freeze_uses_the_grab_and_the_physical_map(self):
        class FakeScreen:
            def __init__(self, name, rect, ratio):
                self._name, self._rect, self._ratio = name, rect, ratio

            def name(self):
                return self._name

            def geometry(self):
                return QRect(*self._rect)

            def devicePixelRatio(self):
                return self._ratio

            def grabWindow(self, _window):
                x, y, w, h = self._rect
                return QPixmap.fromImage(plain(int(w * self._ratio), int(h * self._ratio), (1, 2, 3)))

        screens = [FakeScreen("A", (0, 0, 800, 600), 1.0), FakeScreen("B", (800, 0, 800, 600), 1.5)]
        frames = ss.freeze(screens, physical={"B": (800, 0, 1200, 900)})
        self.assertEqual([f.ratio for f in frames], [1.0, 1.5])
        self.assertEqual(frames[1].physical, (800, 0, 1200, 900))
        self.assertEqual(frames[0].physical, (0, 0, 800, 600))  # no match: logical origin, grabbed size

    @unittest.skipUnless(os.name == "nt", "Win32 monitors only on Windows")
    def test_monitor_map_reads_only_geometry(self):
        found = ss._monitors_physical()
        self.assertTrue(found)  # positive control: at least the primary monitor
        for rect in found.values():
            self.assertEqual(len(rect), 4)
            self.assertGreater(rect[2], 0)


if __name__ == "__main__":
    unittest.main()
