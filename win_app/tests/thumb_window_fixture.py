"""A fictitious window with known content, for the real-thumbnail tests (no personal data).

Run as its own process (real Win32 window, not offscreen): prints one JSON line with its hwnd and
client size, then waits for a line on stdin and exits. Content, client pixels at 1x:
  y 0-39 blue bar (content, like a toolbar), below it left half red, right half green,
  a yellow 40x40 square at (20, 60). The native caption above the client area is empty.
Args: "protect" calls SetWindowDisplayAffinity(WDA_MONITOR) on itself first (what a DRM or
password app does); "live" also opens a second window of ours holding a DWM live thumbnail.
"""

import ctypes
import json
import os
import sys
import threading

os.environ["QT_QPA_PLATFORM"] = "windows"
_WIN_APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [_WIN_APP, os.path.dirname(_WIN_APP)]  # win_app, and the repo root for core

from PySide6.QtCore import QTimer, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

BLUE, RED, GREEN, YELLOW = QColor(0, 90, 200), QColor(220, 30, 30), QColor(30, 170, 60), QColor(250, 220, 0)
SIZE = (480, 300)


class Known(QWidget):
    def paintEvent(self, _event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(0, 40, w // 2, h - 40, RED)
        p.fillRect(w // 2, 40, w - w // 2, h - 40, GREEN)
        p.fillRect(0, 0, w, 40, BLUE)
        p.fillRect(20, 60, 40, 40, YELLOW)
        p.end()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    app = QApplication([])
    win = Known()
    win.setWindowTitle("Janela fictícia")
    win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    win.resize(*SIZE)
    win.move(60, 60)
    win.show()
    hwnd = int(win.winId())
    if mode == "protect":
        ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 1)  # WDA_MONITOR, on our own window
    out = {"hwnd": hwnd, "ratio": win.devicePixelRatioF()}

    def report():
        if mode == "live":
            import window_thumbs_win as wt
            dest = QWidget()
            dest.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            dest.resize(400, 260)
            dest.move(600, 60)
            dest.show()
            live = wt.DwmLiveThumbnail(int(dest.winId()), hwnd)
            out["source_size"] = live.source_size()
            out["place"] = live.place((20, 20, 380, 245))
            live.close()
            out["closed_place"] = live.place((0, 0, 10, 10))
        print(json.dumps(out), flush=True)
        # stdin is read off the GUI thread: PrintWindow sends WM_PRINT to this thread, which must
        # keep pumping messages until the test is done
        threading.Thread(target=lambda: (sys.stdin.readline(), done.set()), daemon=True).start()

    done = threading.Event()
    poll = QTimer()
    poll.timeout.connect(lambda: done.is_set() and app.quit())
    poll.start(50)
    QTimer.singleShot(400, report)
    app.exec()


if __name__ == "__main__":
    main()
