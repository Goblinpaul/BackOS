import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import window_switcher_mac as wsm
from core.window_switcher import Window


class GeometryTests(unittest.TestCase):
    def test_grid_fits_the_screen(self):
        self.assertEqual(wsm.grid(0, (1440, 900)), (0, 0, 0))
        self.assertEqual(wsm.grid(3, (1440, 900)), (3, 1, 3))
        columns, rows, capacity = wsm.grid(40, (1440, 900))
        width, height = wsm.panel_size(columns, rows)
        self.assertLessEqual(width, 1440 * wsm.SCREEN_SHARE)
        self.assertLessEqual(height, 900 * wsm.SCREEN_SHARE)
        self.assertEqual(capacity, columns * rows)
        self.assertLess(capacity, 40)
        self.assertEqual(wsm.grid(5, (100, 100))[:2], (1, 1))  # a tiny screen still shows one

    def test_page_holds_the_selection(self):
        self.assertEqual(wsm.page(5, 10, 4), (0, 5))
        self.assertEqual(wsm.page(25, 10, 0), (0, 10))
        self.assertEqual(wsm.page(25, 10, 13), (10, 20))
        self.assertEqual(wsm.page(25, 10, 24), (20, 25))

    def test_hit_and_tiles(self):
        first = wsm.tile_rect(0, 3)
        self.assertEqual(first[:2], (wsm.PADDING, wsm.PADDING))
        fourth = wsm.tile_rect(3, 3)
        self.assertEqual(fourth[0], wsm.PADDING)
        self.assertEqual(fourth[1], wsm.PADDING + wsm.TILE[1] + wsm.GAP)
        self.assertEqual(wsm.hit((first[0] + 1, first[1] + 1), 4, 3), 0)
        self.assertEqual(wsm.hit((fourth[0] + 5, fourth[1] + 5), 4, 3), 3)
        self.assertIsNone(wsm.hit((fourth[0] + 5, fourth[1] + 5), 3, 3))  # slot not shown
        self.assertIsNone(wsm.hit((first[0] + first[2] + wsm.GAP / 2, first[1] + 1), 4, 3))  # the gap
        self.assertIsNone(wsm.hit((1, 1), 4, 3))  # the padding

    def test_centred(self):
        self.assertEqual(wsm.centred((200, 100), (0, 0, 1000, 500)), (400, 200))
        self.assertEqual(wsm.centred((200, 100), (-1000, 50, 1000, 500)), (-600, 250))


class ScheduleTests(unittest.TestCase):
    def test_calls_only_schedule(self):
        scheduled = []
        ui = wsm.WindowSwitcherUI(logger=None, schedule=lambda f, *a: scheduled.append((f.__name__, a)))
        ui.show([Window(1, 1, "A")], 0)
        ui.select(1)
        ui.hide()
        self.assertEqual([name for name, _ in scheduled], ["_show", "_select", "_hide"])

    def test_click_maps_the_page(self):
        chosen = []
        ui = wsm.WindowSwitcherUI(logger=None, on_choose=chosen.append, schedule=lambda f, *a: None)
        ui._start = 10
        ui._clicked(2)
        self.assertEqual(chosen, [12])


@unittest.skipUnless(sys.platform == "darwin" and wsm.AppKit is not None, "AppKit")
class RenderTests(unittest.TestCase):
    def test_selected_tile_is_lit_offscreen(self):
        AppKit = wsm.AppKit
        columns = 3
        width, height = wsm.panel_size(columns, 1)
        view = wsm.SwitcherView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, width, height))
        icon = AppKit.NSImage.imageNamed_(AppKit.NSImageNameApplicationIcon)
        view.items = [(icon, "Safari — Docs"), (icon, "Mail"), (None, "Notes — a very long title " * 4)]
        view.columns = columns
        view.selected = 1
        rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
        view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
        scale = rep.pixelsWide() / width

        def lit(slot):
            left, top, w, h = wsm.tile_rect(slot, columns)
            # The 2pt selection border is stroked on the tile's top edge: rows top-1 .. top+1
            # (measured 17/11: y 17-18 lit, 19 is the fill, at scale 1).
            rows = range(int((top - 1) * scale), int((top + 1) * scale))
            return sum(1 for y in rows for x in range(int((left + 12) * scale), int((left + w - 12) * scale))
                       if (lambda c: c.blueComponent() > .55 and c.blueComponent() - c.redComponent() > .18)(
                           rep.colorAtX_y_(x, y)))

        self.assertGreater(lit(1), 20)
        self.assertEqual(lit(0), 0)
        self.assertEqual(lit(2), 0)


if __name__ == "__main__":
    unittest.main()
