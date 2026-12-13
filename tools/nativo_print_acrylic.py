"""Print of the REAL floating surfaces (rename dialog, tray menu) on the Windows desktop, light and
dark, solid (default) and Acrylic (BEAMER_MICA=1). Not offscreen, not a mockup.

Usage: <venv python> tools/nativo_print_acrylic.py <out_dir>   with PYTHONPATH="<wt>/win_app;<wt>"
and QT_QPA_PLATFORM=windows. A fictitious backdrop window (synthetic stripes, always on top) sits
behind each surface, so the Acrylic blur only ever samples known content, never the user's desktop.
Writes pc-acrylic-<surface>-<theme>-<solid|acrylic>.png + medidas-acrylic.json in <out_dir>.
Never touches the installed app or its config.
"""

import json
import os
import sys
import time


def pump(app, ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def main(out: str) -> int:
    os.makedirs(out, exist_ok=True)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QColor, QPainter
    from PySide6.QtWidgets import QApplication, QWidget

    app = QApplication.instance() or QApplication([])
    from nativo import backdrop, style, tokens
    from nativo.dialogs import NativeAlert
    from nativo.tray_menu import build_tray_menu

    class Backdrop(QWidget):  # synthetic stripes: what Acrylic is allowed to blur
        def paintEvent(self, _e):
            qp = QPainter(self)
            cols = ("#1e88e5", "#43a047", "#fdd835", "#e53935", "#8e24aa", "#00acc1")
            bw = max(1, self.width() // len(cols))
            for i, c in enumerate(cols):
                qp.fillRect(i * bw, 0, bw + 1, self.height(), QColor(c))

    bg = Backdrop()
    bg.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
    bg.setGeometry(120, 120, 720, 480)
    bg.show()
    pump(app, 400)

    rep = {"platform": app.platformName(), "material_mode": style.material_mode(),
           "windows_build": backdrop.windows_build(), "shots": {}}

    def grab(w, name, margin=16):
        pump(app, 700)
        g = w.mapToGlobal(w.rect().topLeft())
        scr = w.screen()
        sx, sy = g.x() - scr.geometry().x() - margin, g.y() - scr.geometry().y() - margin
        img = scr.grabWindow(0, sx, sy, w.width() + 2 * margin, w.height() + 2 * margin)
        img.save(os.path.join(out, name + ".png"))
        q = img.toImage()
        d = scr.devicePixelRatio()
        px = q.pixelColor(int((margin + w.width() - 6) * d), int((margin + w.height() // 2) * d)).name()
        return dict(size=[w.width(), w.height()], png=[img.width(), img.height()], dpr=d, px_edge=px,
                    acrylic_applied=bool(getattr(w, "acrylic_applied", False)),
                    dwm_backdrop=backdrop.read(int(w.winId())))

    for theme, dark in (("light", False), ("dark", True)):
        p = tokens.palette(dark, None, "glass")
        for mode, on in (("solid", False), ("acrylic", True)):
            os.environ["BEAMER_MICA"] = "1" if on else "0"
            d = NativeAlert("Rename", "", p=p, field="Meu PC")
            d.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            d.move(bg.x() + 60, bg.y() + 60)
            d.show()
            d.raise_()
            name = f"pc-acrylic-dialog-{theme}-{mode}"
            rep["shots"][name] = dict(grab(d, name), token=p["win"])
            d.close()
            d.deleteLater()
            m = build_tray_menu(p, status="Meu PC")
            m.popup(QPoint(bg.x() + 380, bg.y() + 40))
            name = f"pc-acrylic-tray-{theme}-{mode}"
            rep["shots"][name] = grab(m, name)
            m.close()
            m.deleteLater()
            pump(app, 200)
    os.environ.pop("BEAMER_MICA", None)
    bg.close()
    with open(os.path.join(out, "medidas-acrylic.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps({k: (v["dwm_backdrop"], v["acrylic_applied"], v["px_edge"]) for k, v in rep["shots"].items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
