"""Offscreen render of every nativo settings page, light and dark, with synthetic data.

Usage: python tools/nativo_shots_win.py <out_dir>
Run with QT_QPA_PLATFORM=offscreen and PYTHONPATH="<wt>/win_app;<wt>". Writes pc-<page>-<theme>.png
and medidas.json (fonts used, sidebar width, row heights, switch size).
"""

import json
import os
import sys

from PySide6.QtWidgets import QApplication


def main(out: str) -> int:
    os.makedirs(out, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    from nativo import style, tokens
    from nativo.settings_window import LinkState, NativeSettingsWindow, Peer
    from nativo.widgets import Row, Switch

    link = LinkState(this_name="Office PC", cursor_on="Mac Studio", peers=[
        Peer("Mac Studio", "macOS", connected=True, side="right"),
        Peer("Travel Laptop", "Windows 11", seen_at="22:10", laptop=True)])
    report = {"fonts": style.init_fonts(), "shots": {}}
    for theme in ("light", "dark"):
        w = NativeSettingsWindow(link, theme=theme)
        w.resize(*tokens.WINDOW_DEFAULT)
        w.show()
        app.processEvents()
        for pid in w.pages:
            w.show_page(pid)
            app.processEvents()
            name = f"pc-{pid}-{theme}"
            w.grab().save(os.path.join(out, name + ".png"))
            page = w.pages[pid]
            rows = [r.height() for r in page.findChildren(Row)]
            sw = [(s.width(), s.height()) for s in page.findChildren(Switch)]
            report["shots"][name] = {"sidebar_w": w.sidebar.width(), "row_min_h": min(rows) if rows else None,
                                     "switch": sw[0] if sw else None, "title": w.title.text()}
        w.close()
    with open(os.path.join(out, "medidas.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(len(report["shots"]), "shots ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
