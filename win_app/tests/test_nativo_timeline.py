"""Timeline (Mission Control + Photos) on the PC: geometry rules of 22/11 05:05 and the shared model.

The model is front 03's timeline_model (pure Python). Until the orchestrator moves it to a shared
place, it is loaded from TIMELINE_MODEL (path to timeline_model.py) or the sibling 03 worktree;
the model tests skip when neither exists (never a second copy of the behavior here)."""

import importlib.util
import os
import unittest
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nativo import timeline_layout as tl  # noqa: E402


def load_model():
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.environ.get("TIMELINE_MODEL", ""),
             os.path.join(here, "..", "..", "mac_app", "timeline_model.py"),  # this repo (front 03 merged)
             os.path.join(here, "..", "..", "..", "beamer-redesign-03-mac-ui", "mac_app", "timeline_model.py")]
    for path in cands:
        if path and os.path.isfile(path):
            spec = importlib.util.spec_from_file_location("timeline_model_shared", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    try:
        from core import timeline_model  # where integration is expected to put it
        return timeline_model
    except ImportError:
        return None


class LayoutTest(unittest.TestCase):
    def test_rules_at_1440(self):
        """Win11 Task View (mockup janelas-*.png): 300x178 thumbnails, rows of 3 then 2 each centered,
        icon + name 8 px ABOVE each thumbnail, captures on a centered strip 28 px over the bottom."""
        g = tl.layout(1440, 900, 5, 6)
        self.assertEqual(g.scale, 1.0)
        self.assertEqual({(w, h) for _x, _y, w, h in g.windows}, {(300, 178)})
        self.assertEqual(tl.grid_width(), 3 * 300 + 2 * 28)
        self.assertEqual(g.grid_x, (1440 - tl.grid_width()) // 2)
        rows = {}
        for x, y, w, _h in g.windows:
            rows.setdefault(y, []).append((x, w))
        self.assertEqual(sorted(len(r) for r in rows.values()), [2, 3])
        for r in rows.values():  # every row centered on the screen
            self.assertLessEqual(abs((r[0][0] + r[-1][0] + r[-1][1]) / 2 - 720), 1)
            xs = [x for x, _ in r]
            self.assertEqual({b - a for a, b in zip(xs, xs[1:])}, {300 + 28})
        ys = sorted(rows)
        self.assertEqual(ys[1] - ys[0], 20 + 8 + 178 + 22)
        px, py, pw, ph = g.panel
        self.assertEqual(px, (1440 - pw) // 2)
        self.assertEqual(900 - (py + ph), 28)
        self.assertEqual({(w, h) for *_xy, w, h in g.captures}, {(180, 108)})
        self.assertEqual(g.captures[0][0], px + 16)
        for (x, y, w, _h), (lx, ly, lw, lh) in zip(g.windows, g.labels):
            self.assertEqual((lx, lw, ly + lh + 8), (x, w, y))
        self.assertLess(ys[-1] + 178, py)  # the grid never runs into the strip

    def test_big_screen_scales_up(self):
        g = tl.layout(2880, 1800, 5, 6)
        self.assertEqual(g.scale, 2.0)
        self.assertEqual({(w, h) for *_xy, w, h in g.windows}, {(600, 356)})

    def test_small_screen_drops_columns(self):
        self.assertEqual(tl.layout(1024, 768, 5, 6).columns, 3)  # 3x300 + gaps still fits
        self.assertLess(tl.layout(900, 700, 5, 6).columns, 3)


try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None

MODEL = load_model()


@unittest.skipIf(QApplication is None or MODEL is None, "PySide6 or shared timeline_model missing")
class ViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make(self, dark=False):
        from nativo.timeline_view import TimelineView

        m = MODEL
        now = datetime(2026, 11, 22, 15, 0)
        wins = [m.WindowItem("w1", "Notícias", "Microsoft Edge", "pc"),
                m.WindowItem("w2", "core/history.py", "Visual Studio Code", "pc"),
                m.WindowItem("w3", "Orçamento 2027.xlsx", "Excel", "pc")]
        caps = [m.CaptureItem(f"c{i}", f"c{i}.png", "print", datetime(2026, 11, 22, 14 - i, 5), "pc",
                              ocr_text="relatório de vendas" if i == 1 else "") for i in range(6)]
        state = m.TimelineState(m.build_lanes(wins, caps, now))
        v = TimelineView(state, dark=dark, accent="#8e3aa7")
        v.resize(1440, 900)
        v.show()
        self.app.processEvents()
        self.addCleanup(v.close)
        return v

    def key(self, v, k, mods=None, text=""):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent

        v.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, mods or Qt.KeyboardModifier.NoModifier, text))

    def test_bars_centered_and_keys_follow_model(self):
        from PySide6.QtCore import Qt

        v = self.make()
        for r in (v.topbar_rect(), v.hints_rect()):
            self.assertLessEqual(abs(r.center().x() - 720), 0.5)
        got = []
        v.action.connect(lambda a, i: got.append((a, getattr(i, "id", None))))
        self.assertEqual(v.state.selected.id, "w1")
        self.key(v, Qt.Key.Key_Left)  # no wrap at the start
        self.assertEqual(v.state.selected.id, "w1")
        self.key(v, Qt.Key.Key_Tab)
        self.assertEqual(v.state.selected.id, "w2")
        self.key(v, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(v.state.selected.id, "w1")
        self.key(v, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)  # Ctrl+C only on captures
        self.key(v, Qt.Key.Key_Return)
        self.key(v, Qt.Key.Key_Space, text=" ")
        self.assertEqual(got, [("focus_window", "w1"), ("preview", "w1")])
        for ch in "VENDAS relatorio":  # all words, any order, no accents/case
            self.key(v, Qt.Key.Key_A, text=ch)
        self.assertEqual([i.id for lane in v.state.lanes for i in lane.items], ["c1"])
        self.key(v, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.key(v, Qt.Key.Key_Delete)
        self.key(v, Qt.Key.Key_Escape)
        self.assertEqual(got[2:], [("copy", "c1"), ("retire", "c1"), ("close", "c1")])

    def test_origin_chips_only_with_remote_provider(self):
        v = self.make()
        self.assertEqual(v.chips(), ["all", "windows", "captures"])
        v.remote_provider = True
        self.assertEqual(v.chips()[-2:], ["pc", "mac"])

    def test_renders_light_and_dark(self):
        out = os.environ.get("NATIVO_SHOTS")
        for dark in (False, True):
            v = self.make(dark)
            img = v.grab().toImage()
            self.assertFalse(img.isNull())
            if out:
                img.save(os.path.join(out, "pc-timeline-grade-%s.png" % ("dark" if dark else "light")))


if __name__ == "__main__":
    unittest.main()
