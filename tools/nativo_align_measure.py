"""Measure the alignment rules of SPEC-NATIVO (22/11 05:05) on the real nativo settings window.

Usage: python tools/nativo_align_measure.py <out_dir>
Run with QT_QPA_PLATFORM=offscreen and PYTHONPATH="<wt>/win_app;<wt>". For each page and theme it
saves the window PNG (pc-<page>-<theme>.png) and writes alinhamento.json with the px measured from
widget geometry, plus a list of rules out of the +-1 px tolerance.
"""

import json
import os
import sys

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel


def _x(w, ref):
    return w.mapTo(ref, QPoint(0, 0)).x()


def _y(w, ref):
    return w.mapTo(ref, QPoint(0, 0)).y()


def measure_page(w, pid):
    from nativo.widgets import Group, Row

    main = w.stack.parentWidget()
    page = w.pages[pid].widget()
    groups = [g for g in page.findChildren(Group) if g.isVisible()]
    rows = [r for r in page.findChildren(Row) if r.isVisible()]
    secs = [s for s in page.findChildren(QLabel) if s.property("section")]
    out = {"capsule_x": _x(w.nav, main), "card_x": [_x(g, main) for g in groups],
           "card_right_margin": [main.width() - (_x(g, main) + g.width()) for g in groups],
           "title_x_after_capsule": _x(w.title, main) - (_x(w.nav, main) + w.nav.width()),
           "toolbar_h": w.nav.parentWidget().height(),
           "card_gaps": [], "section": [], "rows": []}
    for a, b in zip(groups, groups[1:]):
        if a.parentWidget() is b.parentWidget():
            out["card_gaps"].append(_y(b, page) - (_y(a, page) + a.height()))
    for s in secs:
        m = s.contentsMargins()
        g = groups[0]
        blocks = [page.layout().itemAt(i).geometry() for i in range(page.layout().count())]
        blocks = [g for g in blocks if g.height() > 0 and g.width() > 0]
        prev_bottom = max((g.bottom() + 1 for g in blocks if g.bottom() < _y(s, page)), default=None)
        nxt = min((_y(x, page) for x in groups if _y(x, page) > _y(s, page)), default=None)
        top_text = _y(s, page) + m.top()
        out["section"].append({"text": s.text(), "text_x_minus_card": _x(s, main) + m.left() - _x(g, main),
                               "above": None if prev_bottom is None else top_text - prev_bottom,
                               "below": None if nxt is None else nxt - (top_text + 16)})
    for r in rows:
        rc = r.height() / 2
        tl = r.title
        title_c = _y(tl, r) + tl.height() / 2
        if r.sub is not None:
            title_c = (_y(tl, r) + _y(r.sub, r) + r.sub.height()) / 2
        trail = [_y(t, r) + t.height() / 2 for t in r.trailing]
        out["rows"].append({"label": tl.text()[:28], "h": r.height(), "top": r.top,
                            "leading": r.layout().itemAt(0).widget() is not None and r.layout().itemAt(0).widget() is not tl,
                            "text_x_minus_card": _x(tl, r.parentWidget()),
                            "label_center_off": round(title_c - rc, 1) if not r.top else None,
                            "trail_center_off": [round(c - rc, 1) for c in trail] if not r.top else None})
    return out


def sidebar(w):
    sb = w.sidebar
    s = w.search
    return {"search_glyph_cx": _x(s, sb) + s.lead_rect().center().x(),
            "app_icon_cx": _x(w.app_icon, sb) + w.app_icon.width() / 2,
            "item_tile_cx": sorted({_x(i.tile, sb) + i.tile.width() / 2 for i in w.items.values()}),
            "item_h": sorted({i.height() for i in w.items.values()}),
            "item_x": sorted({_x(i, sb) for i in w.items.values()})}


def violations(sb, pages):
    bad = []
    def chk(name, got, want, tol=1):
        if got is None or abs(got - want) > tol:
            bad.append(f"{name}: {got} (quer {want})")
    for k in ("search_glyph_cx", "app_icon_cx"):
        chk(k, sb[k], 26)
    for c in sb["item_tile_cx"]:
        chk("item_tile_cx", c, 26)
    chk("item_h", sb["item_h"][0], 32, 0)
    for pid, m in pages.items():
        chk(pid + " capsule_x", m["capsule_x"], 24, 0)
        for x in m["card_x"]:
            chk(pid + " card_x", x, 24, 0)
        for x in m["card_right_margin"]:
            chk(pid + " card_right", x, 24, 0)
        chk(pid + " title_gap", m["title_x_after_capsule"], 16, 0)
        chk(pid + " toolbar_h", m["toolbar_h"], 52, 0)
        for g in m["card_gaps"]:
            if g < 16:  # cards in a row (no section between) are 8 apart
                chk(pid + " card_gap", g, 8, 0)
        for s in m["section"]:
            chk(pid + " section_x", s["text_x_minus_card"], 12, 0)
            chk(pid + " section_above", s["above"], 16, 0)
            chk(pid + " section_below", s["below"], 8, 0)
        for r in m["rows"]:
            chk(pid + " row_text_x " + r["label"], r["text_x_minus_card"], 12, 0) if not r["leading"] else None
            if not r["top"]:
                if r["h"] not in (40, 52):
                    bad.append(f"{pid} row_h {r['label']}: {r['h']}")
                chk(pid + " label_vc " + r["label"], r["label_center_off"], 0)
                for c in r["trail_center_off"]:
                    chk(pid + " trail_vc " + r["label"], c, 0)
            elif r["h"] % 4:
                bad.append(f"{pid} tall_row_h {r['label']}: {r['h']} (multiplo de 4)")
    return bad


def main(out: str) -> int:
    os.makedirs(out, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    from nativo import style
    from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

    link = LinkState(this_name="Office PC", cursor_on="Mac Studio", peers=[
        Peer("Mac Studio", "macOS", connected=True, side="right"),
        Peer("Travel Laptop", "Windows 11", seen_at="22:10", laptop=True)])
    report = {"fonts": style.init_fonts(), "themes": {}}
    for theme in ("light", "dark"):
        w = NativeSettingsWindow(link, theme=theme, accent="#8e3aa7")
        w.resize(940, 680)
        w.show()
        app.processEvents()
        pages = {}
        for pid in w.pages:
            w.show_page(pid)
            app.processEvents()
            w.grab().save(os.path.join(out, f"pc-{pid}-{theme}.png"))
            pages[pid] = measure_page(w, pid)
        sb = sidebar(w)
        report["themes"][theme] = {"sidebar": sb, "pages": pages, "fora_da_tolerancia": violations(sb, pages)}
        w.close()
    with open(os.path.join(out, "alinhamento.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    for t, r in report["themes"].items():
        print(t, "fora:", len(r["fora_da_tolerancia"]))
        for v in r["fora_da_tolerancia"][:40]:
            print("  ", v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
