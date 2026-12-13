"""Print of the REAL nativo window on the Windows desktop (not offscreen, not a mockup).

Usage: py tools/nativo_print_real.py <out_dir>
PYTHONPATH="<wt>/win_app;<wt>". Opens NativeSettingsWindow from this worktree with synthetic data
("Meu PC", "Meu Mac", "Notebook"), grabs the screen pixels of its frame (DWM caption included) in
light and dark, and measures the compact-window rules: size 900x640 (+-10 %), sidebar 200, scroll on
Appearance, rail below 720, minimum 560x400, close/reopen restores size and position (D-KEY-2).
Writes PNGs + medidas-iter8.json. Never touches the installed app or its config.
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
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from nativo import geometry, tokens
    from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

    link = LinkState(this_name="Meu PC", cursor_on="Meu Mac", peers=[
        Peer("Meu Mac", "macOS", connected=True, side="right"),
        Peer("Notebook", "Windows 11", seen_at="22:10", laptop=True)])
    from nativo import style

    rep = {"platform": app.platformName(), "shots": {}, "checks": {},
           "system": {"material_mode": style.material_mode(), "accent": style.system_accent(),
                      "material_used": MATERIAL or style.material_mode()}}
    saved = ""
    for theme in ("light", "dark"):
        w = NativeSettingsWindow(link, theme=theme, material=MATERIAL)
        w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)  # nothing else in the grab
        got = []
        w.geometryChanged.connect(got.append)
        w.place("")  # first open for both prints: centered, 900x640
        w.show()
        w.raise_()
        w.activateWindow()
        pump(app, 900)
        scr = w.screen()
        for pid in ("overview", "appearance"):
            w.show_page(pid)
            pump(app, 300)
            fg = w.frameGeometry()
            img = scr.grabWindow(0, fg.x() - scr.geometry().x(), fg.y() - scr.geometry().y(), fg.width(), fg.height())
            name = f"pc-real-{pid}-{theme}"
            img.save(os.path.join(out, name + ".png"))
            sc = w.pages[pid]
            from PySide6.QtCore import QPoint
            from nativo.widgets import Button

            cap_y = w.geometry().y() - fg.y()  # DWM caption height in the PNG
            cap_x = w.geometry().x() - fg.x()
            q = img.toImage()
            btns = []
            for b in sc.findChildren(Button):
                if not b.isVisible():
                    continue
                o = b.mapTo(w, QPoint(0, 0))
                cx, cy = cap_x + o.x() + b.width() // 2, cap_y + o.y() + b.height() // 2
                d = scr.devicePixelRatio()
                btns.append(dict(text=b.text(), variant=getattr(b, "variant", None), x=o.x(), y=o.y(),
                                 w=b.width(), h=b.height(),
                                 px_center=q.pixelColor(int(cx * d), int((cy - 6) * d)).name()))
            rep.setdefault("buttons", {})[name] = btns
            rep["shots"][name] = dict(
                client=[w.width(), w.height()], frame=[fg.width(), fg.height()], png=[img.width(), img.height()],
                dpr=scr.devicePixelRatio(), sidebar_w=w.sidebar.width(), scroll_max=sc.verticalScrollBar().maximum(),
                pri=w.p["pri"], pri2=w.p["pri2"], accent=w.p["accent"], link=w.p["acctxt"])
        if theme == "light":
            # rail, mid width and minimum on the live window
            for ww, hh in ((740, 600), (700, 500), (100, 100)):
                w.resize(ww, hh)
                pump(app, 250)
                rep["checks"][f"resize_{ww}x{hh}"] = dict(client=[w.width(), w.height()],
                                                         sidebar_w=w.sidebar.width(), rail=bool(w.rail))
            w.show_page("appearance")
            pump(app, 200)
            fg = w.frameGeometry()
            img = scr.grabWindow(0, fg.x() - scr.geometry().x(), fg.y() - scr.geometry().y(), fg.width(), fg.height())
            img.save(os.path.join(out, "pc-real-appearance-light-min-rail.png"))
            rep["checks"]["min_scroll_max"] = w.pages["appearance"].verticalScrollBar().maximum()
            # user moves and resizes, then closes: the frame is saved (debounce + close)
            w.setGeometry(w.screen().availableGeometry().x() + 140, w.screen().availableGeometry().y() + 110, 820, 600)
            pump(app, tokens.GEOMETRY_DEBOUNCE_MS + 300)
        before = [w.x(), w.y(), w.width(), w.height()]
        w.close()
        pump(app, 200)
        if theme == "light" and got:
            saved = got[-1]
            rep["checks"]["closed_light"] = dict(frame_before_close=before, saved=saved)
    # close -> reopen: a new window placed from the saved frame
    w = NativeSettingsWindow(link, theme="light")
    w.place(saved)
    w.show()
    pump(app, 500)
    rep["checks"]["reopen_restored"] = dict(saved=saved, reopened=[w.x(), w.y(), w.width(), w.height()])
    w.close()
    # monitor gone: SIMULATED screen list (no unplugging here)
    a = app.primaryScreen().availableGeometry()
    prim = (a.x(), a.y(), a.width(), a.height(), app.primaryScreen().devicePixelRatio())
    far = geometry.encode(a.x() + a.width() + 400, 200, 820, 600, prim[4])
    rep["checks"]["monitor_gone_SIMULADO"] = dict(saved=far, placed=list(geometry.place(far, [prim], prim)),
                                                 area=list(prim))
    with open(os.path.join(out, "medidas-iter8.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False))
    return 0


MATERIAL = None  # None = what Windows says (glass / solid / hc); argv[2] forces one


if __name__ == "__main__":
    if len(sys.argv) > 2:
        MATERIAL = sys.argv[2]
    sys.exit(main(sys.argv[1]))
