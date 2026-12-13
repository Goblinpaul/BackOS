"""Timeline opened from the app: fictitious windows, fake capture and focus (no real window is
touched). The shared model comes from TIMELINE_MODEL or the sibling 03 worktree (as in
test_nativo_timeline); without it the model-dependent tests skip."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nativo import thumbnails as th  # noqa: E402
from nativo import timeline_app as ta  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OWN = os.path.join(HERE, "..", "..", "mac_app", "timeline_model.py")  # this repo (front 03 merged)
SIBLING = os.path.join(HERE, "..", "..", "..", "beamer-redesign-03-mac-ui", "mac_app", "timeline_model.py")
MODEL = ta.load_model([OWN, SIBLING])

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None


class FakeApp:
    _config = None


def gone(v) -> bool:
    """Closed: hidden, or already freed by WA_DeleteOnClose."""
    try:
        return not v.isVisible()
    except RuntimeError:
        return True


class ActionTest(unittest.TestCase):
    def test_actions_without_qt(self):
        class V:
            closed = 0

            def close(self):
                V.closed += 1

        class It:
            id = "win:pc:42"

        focused = []
        v = V()
        self.assertEqual(ta.on_action(v, "focus_window", It(), focus=focused.append), "focused")
        self.assertEqual(focused, [42])
        self.assertEqual(ta.on_action(v, "close", None), "closed")
        self.assertEqual(V.closed, 2)

        class Remote:
            id = "win:mac:9"

        self.assertEqual(ta.on_action(v, "focus_window", Remote(), focus=focused.append), "closed")
        self.assertEqual(focused, [42])  # a remote window is never focused from here
        seen = []
        self.assertEqual(ta.on_action(v, "copy", It()), "ignored")  # no capture API: nothing happens
        self.assertEqual(ta.on_action(v, "copy", It(), capture_hook=lambda a, i: seen.append(a)), "capture")
        self.assertEqual(seen, ["copy"])


@unittest.skipIf(QApplication is None or MODEL is None, "PySide6 or shared timeline_model missing")
class OpenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication([])

    def open(self, **kw):
        from PySide6.QtGui import QColor, QImage

        img = QImage(1600, 900, QImage.Format.Format_RGB32)
        img.fill(QColor("#336699"))
        calls = []

        def cap(hwnd):
            calls.append(hwnd)
            return th.Shot(img, "")

        wins = [MODEL.WindowItem("win:pc:11", "Documento", "Bloco de Notas", "pc"),
                MODEL.WindowItem("win:pc:12", "Planilha", "Calculadora", "pc")]
        app = FakeApp()
        focused = []
        v = ta.open_timeline(app, model=MODEL, windows=lambda: wins, thumbs=th.PcThumbs(capture_fn=cap),
                             focus=focused.append, full_screen=False, **kw)
        v.resize(1440, 900)
        self.qapp.processEvents()
        v.repaint()
        v.repaint()
        return app, v, calls, focused

    def key(self, v, k):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent

        v.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier, ""))
        self.qapp.processEvents()

    def test_enter_focuses_selected_window_and_closes(self):
        from PySide6.QtCore import Qt

        app, v, calls, focused = self.open()
        self.assertTrue(v.isVisible())
        self.assertEqual(sorted(set(calls)), [11, 12])
        self.assertEqual(len(calls), 2)  # cached: two paints, one capture per window
        self.assertEqual(v.chips(), ["all", "windows", "captures"])  # no remote provider
        self.key(v, Qt.Key.Key_Right)
        self.key(v, Qt.Key.Key_Return)
        self.assertEqual(focused, [12])
        self.assertTrue(gone(v))
        _app, v2, _c, _f = self.open()
        self.assertIsNot(v2, v)  # reopening after close builds a fresh one (the old one was freed)
        v2.close()

    def test_escape_closes_and_reopen_raises_same(self):
        from PySide6.QtCore import Qt

        app, v, _calls, focused = self.open()
        same = ta.open_timeline(app, model=MODEL, windows=lambda: [], full_screen=False)
        self.assertIs(same, v)  # already open: raised, not duplicated
        self.key(v, Qt.Key.Key_Escape)
        self.assertTrue(gone(v))
        self.assertEqual(focused, [])

    def test_own_windows_skipped(self):
        from PySide6.QtWidgets import QWidget

        w = QWidget()
        w.show()
        self.qapp.processEvents()
        self.addCleanup(w.close)
        self.assertIn(int(w.winId()), ta.own_hwnds())


class FakeHistory:
    """Front 04's CaptureHistory interface (entries(), path_of()) with synthetic entries."""

    def __init__(self, root, entries):
        self.root, self._e = root, entries

    def entries(self):
        return list(self._e)

    def path_of(self, cid):
        return os.path.join(self.root, cid[:10], cid + ".png")


@unittest.skipIf(QApplication is None or MODEL is None, "PySide6 or shared timeline_model missing")
class HistoryTest(unittest.TestCase):
    def test_entries_mapped_and_png_drawn(self):
        import tempfile

        from PySide6.QtGui import QColor, QImage

        QApplication.instance() or QApplication([])
        root = tempfile.mkdtemp(prefix="tl-hist-")
        good = {"id": "2026-11-22_14-05-09_120", "kind": "area", "machine": "PC", "text": "relatorio de vendas",
                "pinned": True, "title": "", "width": 640, "height": 400}
        mac = dict(good, id="2026-11-22_13-00-00_000", kind="text", machine="MAC", text="", pinned=False)
        bad_kind = dict(good, id="2026-11-22_12-00-00_000", kind="video")
        bad_id = dict(good, id="sem-data")
        h = FakeHistory(root, [good, mac, bad_kind, bad_id])
        items = ta.captures_from_history(h, MODEL)
        self.assertEqual([i.id for i in items], [good["id"], mac["id"]])  # malformed left out, not guessed
        a, b = items
        self.assertEqual((a.kind, a.origin, a.ocr_text, a.pinned), ("recorte", "pc", "relatorio de vendas", True))
        self.assertEqual((b.kind, b.origin), ("ocr", "mac"))
        self.assertEqual(a.taken_at.isoformat(), "2026-11-22T14:05:09.120000")
        os.makedirs(os.path.dirname(a.path))
        img = QImage(640, 400, QImage.Format.Format_RGB32)
        img.fill(QColor("#22aa55"))
        self.assertTrue(img.save(a.path))
        p = th.PcThumbs(capture_fn=lambda _h: self.fail("a capture is never re-captured"))
        t = p(a)
        self.assertEqual(t.pixelColor(10, 10).name(), "#22aa55")  # the real file
        self.assertIsNone(p(b))  # PNG missing: placeholder, nothing invented
        # search goes through the shared model: words in any order, no accents/case
        state = MODEL.TimelineState(MODEL.build_lanes([], items, a.taken_at))
        state.refilter("all", "VENDAS relatório")
        self.assertEqual([i.id for lane in state.lanes for i in lane.items], [good["id"]])


HISTORY_04 = next((p for p in (os.path.join(HERE, "..", "..", "core", "capture_history.py"),  # this repo
                               os.path.join(HERE, "..", "..", "..", "beamer-redesign-04-captura-win", "core",
                                            "capture_history.py"))
                   if os.path.isfile(p)), "")


@unittest.skipIf(QApplication is None or MODEL is None or not os.path.isfile(HISTORY_04),
                 "PySide6, shared timeline_model or front 04's capture_history missing")
class ContractWith04Test(unittest.TestCase):
    def test_real_capture_history_feeds_the_model(self):
        """Contract guard: front 04's real module (not a copy), synthetic PNG bytes, temp folder."""
        import importlib.util
        import tempfile
        from datetime import datetime as dt

        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QColor, QImage

        QApplication.instance() or QApplication([])
        spec = importlib.util.spec_from_file_location("capture_history_04", HISTORY_04)
        ch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ch)
        img = QImage(320, 200, QImage.Format.Format_RGB32)
        img.fill(QColor("#aa3377"))
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        h = ch.CaptureHistory(tempfile.mkdtemp(prefix="tl-04-"), clock=lambda: dt(2026, 11, 22, 9, 30, 0, 250000))
        e = h.add(bytes(ba), "window", 320, 200, title="Janela ficticia", text="Orçamento anual")
        items = ta.captures_from_history(h, MODEL)
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual((it.id, it.kind, it.origin, it.ocr_text), (e["id"], "print", "pc", "Orçamento anual"))
        self.assertEqual(it.taken_at, dt(2026, 11, 22, 9, 30, 0, 250000))
        self.assertEqual(th.PcThumbs()(it).pixelColor(5, 5).name(), "#aa3377")
        self.assertEqual(set(ta.KIND_04_TO_03), set(ch.KINDS))  # every 04 kind has a 03 kind
        self.assertTrue(set(ta.KIND_04_TO_03.values()) <= set(MODEL.CAPTURE_KINDS))


@unittest.skipUnless(MODEL is not None and os.name == "nt" and os.environ.get("QT_QPA_PLATFORM") == "windows",
                     "needs the real Windows platform and the shared model")
class RealCaptureTest(unittest.TestCase):
    def test_fictitious_window_shows_in_timeline(self):
        """Only a fictitious window is listed (never the user's desktop); its real PrintWindow frame
        must be what the Timeline paints in the first thumbnail."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPainter
        from PySide6.QtWidgets import QWidget

        qapp = QApplication.instance() or QApplication([])

        class Known(QWidget):
            def paintEvent(self, _e):
                qp = QPainter(self)
                qp.fillRect(self.rect(), QColor("#ff0000"))
                qp.fillRect(0, 0, self.width(), 40, QColor("#00ff00"))

        k = Known()
        k.setWindowTitle("Janela ficticia")
        k.resize(800, 500)
        k.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        k.show()
        from PySide6.QtTest import QTest
        QTest.qWait(600)  # painted and composed before PrintWindow (else a flat frame = "protected")
        for _ in range(1):
            qapp.processEvents()
        self.addCleanup(k.close)
        item = MODEL.WindowItem("win:pc:%d" % int(k.winId()), "Janela ficticia", "Bloco de Notas", "pc")
        thumbs = th.PcThumbs()
        v = ta.open_timeline(FakeApp(), model=MODEL, windows=lambda: [item], thumbs=thumbs, focus=lambda _h: True,
                             full_screen=False)
        self.addCleanup(lambda: gone(v) or v.close())
        v.resize(1440, 900)
        for _ in range(10):
            qapp.processEvents()
        shot = v.grab().toImage()
        d = shot.devicePixelRatio() or 1.0
        x, y, w, h = v.geometry_now().windows[0]
        self.assertEqual(thumbs.reason(item), "")
        self.assertEqual(shot.pixelColor(int((x + w / 2) * d), int((y + h * .7) * d)).name(), "#ff0000")
        self.assertEqual(shot.pixelColor(int((x + w / 2) * d), int((y + 4) * d)).name(), "#00ff00")  # no caption


@unittest.skipIf(QApplication is None, "PySide6 missing")
class TrayTest(unittest.TestCase):
    def test_entry_above_settings_and_absent_without_model(self):
        from PySide6.QtWidgets import QMenu

        QApplication.instance() or QApplication([])
        menu = QMenu()
        settings = menu.addAction("Settings…")
        opened = []
        act = ta.add_tray_entry(FakeApp(), menu, before=settings, opener=lambda: opened.append(1))
        self.assertEqual(menu.actions().index(act), menu.actions().index(settings) - 1)
        act.trigger()
        self.assertEqual(opened, [1])
        old = os.environ.pop("TIMELINE_MODEL", None)
        try:
            if ta.load_model() is None:  # this branch has no core.timeline_model yet
                self.assertIsNone(ta.add_tray_entry(FakeApp(), QMenu()))
        finally:
            if old is not None:
                os.environ["TIMELINE_MODEL"] = old


if __name__ == "__main__":
    unittest.main()
