"""Prints of the REAL BackOS PC window (Win11 Settings look, 23/11 14:27) for the mockup comparison.

Usage: py tools/backos_prints_win.py <out_dir> [--lang en|pt] [--real] [--wall-dark F] [--wall-light F] [--thumbs DIR]
PYTHONPATH="<wt>/win_app;<wt>". Offscreen by default (QT_QPA_PLATFORM=offscreen, solid Win11
fallback instead of Mica); --real shows the window on the desktop and grabs its screen pixels (Mica,
DWM corners). Pages: Visão Geral and Janelas (settings) + the Janelas overlay (Alt+Tab), light and
dark, in pt-BR, with the mockup's synthetic data ("Meu PC", "Meu Mac", "Notebook"). Never touches the
installed app or its config.
"""

import os
import sys
import time


def pump(app, ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def main(argv) -> int:
    out = argv[0]
    real = "--real" in argv
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None  # noqa: E731
    if not real:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.makedirs(out, exist_ok=True)
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QGuiApplication, QImage
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from core import i18n

    lang = opt("--lang") or "pt"
    i18n.install(lang)
    pc, mac, nb = (("My PC", "My Mac", "Laptop") if lang == "en" else ("Meu PC", "Meu Mac", "Notebook"))
    from nativo import style, tokens
    from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

    style.init_fonts()
    link = LinkState(this_name=pc, cursor_on=mac, peers=[
        Peer(mac, "macOS", connected=True, side="right"),
        Peer(nb, "Windows 11", seen_at="22:10", laptop=True)])
    for theme in ("dark", "light"):
        w = NativeSettingsWindow(link, theme=theme, language=lang)
        w.resize(*tokens.WINDOW_DEFAULT)
        if real:
            scr = QGuiApplication.primaryScreen().availableGeometry()
            w.move(scr.x() + 60, scr.y() + 40)
        w.show()
        pump(app, 900 if real else 50)
        for pid in ("overview", "timeline", "appearance"):
            w.show_page(pid)
            pump(app, 500 if real else 30)
            name = os.path.join(out, f"pc-{pid}-{theme}.png")
            if real:
                g = w.frameGeometry()
                shot = QGuiApplication.primaryScreen().grabWindow(0, g.x() - 24, g.y() - 24, g.width() + 48,
                                                                   g.height() + 48)
                shot.save(name)
            else:
                w.grab().save(name)
            print("saved", name)
        w.close()
        pump(app, 200 if real else 10)

    # Janelas overlay (Alt+Tab) with the mockup thumbnails
    thumbs_dir = opt("--thumbs")
    if thumbs_dir:
        from types import SimpleNamespace

        from nativo.timeline_view import TimelineView

        imgs = {n: QImage(os.path.join(thumbs_dir, n)) for n in os.listdir(thumbs_dir)}

        class Lane:
            def __init__(self, key, items):
                self.key, self.items = key, items

        def it(app_name, img, origin="pc", kind="window", t=""):
            return SimpleNamespace(app=app_name, title=app_name, origin=origin, kind=kind, image=img,
                                   time_label=t, hwnd=None)

        wins = [it("Microsoft Edge", "th-browser.jpg"), it("Visual Studio Code", "th-code.jpg"),
                it("Excel", "th-sheet.jpg"), it("Notas", "th-notes.jpg", "mac"), it("Figma", "th-design.jpg", "mac")]
        caps = [it("", n, kind="capture", t=t) for n, t in (("wall-b.jpg", "14:02"), ("th-ajustes-win.jpg", "13:40"),
                                                              ("th-code.jpg", "12:15"), ("th-browser.jpg", "11:30"),
                                                              ("th-ajustes-mac.jpg", "10:05"), ("th-design.jpg", "09:12"))]

        class State:
            def __init__(self):
                self.lanes = [Lane("now", wins), Lane("today", caps), Lane("yesterday", [it("", "th-notes.jpg")] * 12)]
                self.selected = wins[1]
                self.query = ""
                self.chip = "all"

            def set_columns(self, n):
                pass

        for theme in ("dark", "light"):
            wall = opt("--wall-" + theme)
            v = TimelineView(State(), thumbs=lambda i: imgs.get(i.image), dark=theme == "dark",
                             remote_name=mac, live=False,
                             backdrop=QImage(wall) if wall else None)
            v.resize(1440, 900)
            v.show()
            pump(app, 30)
            name = os.path.join(out, f"pc-janelas-alttab-{theme}.png")
            v.grab().save(name)
            print("saved", name)
            v.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
