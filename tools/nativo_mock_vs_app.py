"""Compara caixa a caixa o mockup win-* (DOM medido por gen/measure.js) com o app real.

O app e renderizado offscreen no MESMO tamanho do mockup (janela 1020x720; Linha do Tempo no
viewport que o Chrome headless mediu) e cada caixa e comparada em px relativos a janela.
Nenhuma imagem entra no contexto: saem so numeros.

Uso (QT_QPA_PLATFORM=offscreen, PYTHONPATH="<wt>/win_app;<wt>"):
  python tools/nativo_mock_vs_app.py <dir com win-*.json do mockup> <saida.json> [dir das capturas]
Os win-*.json saem de gen/winmac.py + gen/measure.js no Chrome headless (ver outcome.md da 02).
Sai 0 se tudo dentro de +-1 px, 1 se houver desvio.
"""

from __future__ import annotations

import json
import os
import sys

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel

TOL = 1.0


def box(w, ref):
    p = w.mapTo(ref, QPoint(0, 0))
    return {"x": p.x(), "y": p.y(), "w": w.width(), "h": w.height()}


def rel(b, ox, oy):
    return {"x": round(b["x"] - ox, 1), "y": round(b["y"] - oy, 1), "w": b["w"], "h": b["h"]}


class Cmp:
    def __init__(self):
        self.rows, self.bad = [], 0

    def eq(self, name, mock, app, tol=TOL):
        ok = mock is not None and app is not None and abs(mock - app) <= tol
        self.bad += 0 if ok else 1
        self.rows.append({"regra": name, "mockup": mock, "app": app, "ok": ok})

    def boxes(self, name, mb, ab, keys="xywh"):
        for k in keys:
            self.eq(f"{name}.{k}", mb[k], ab[k])


def settings_page(c, mock, w, pid, theme):
    from nativo.widgets import Foot, Group, Row

    app = QApplication.instance()
    w.show_page(pid)
    app.processEvents()
    ox, oy = mock["win"]["x"], mock["win"]["y"]
    tag = f"{theme}/{pid}"
    c.eq(f"{tag} janela.w", mock["win"]["w"], w.width(), 0)
    c.eq(f"{tag} lateral.w", mock["side"]["w"], w.sidebar.width(), 0)
    # lateral
    s = mock["search"][0]
    c.boxes(f"{tag} busca", rel(s["box"], ox, oy), box(w.search, w))
    lr = w.search.lead_rect()
    c.eq(f"{tag} busca.icone.cx", s["icon"]["cx"] - ox, box(w.search, w)["x"] + lr.x() + lr.width() / 2)
    c.boxes(f"{tag} icone_app", rel(mock["acct"][0], ox, oy), box(w.app_icon, w))
    items = list(w.items.values())
    for i, (mi, ai) in enumerate(zip(mock["items"], items)):
        c.boxes(f"{tag} item{i}", rel(mi["box"], ox, oy), box(ai, w), "xyh")
        t = box(ai.tile, w)
        c.eq(f"{tag} item{i}.tile.cx", mi["tile"]["cx"] - ox, t["x"] + t["w"] / 2)
    # barra de ferramentas
    c.boxes(f"{tag} capsula", rel(mock["navcap"][0], ox, oy), box(w.nav, w))
    c.eq(f"{tag} titulo.x", mock["h1"][0]["x"] - ox, box(w.title, w)["x"])
    c.eq(f"{tag} titulo.cy", mock["h1"][0]["cy"] - oy, box(w.title, w)["y"] + w.title.height() / 2)
    # conteudo
    page = w.pages[pid].widget()
    groups = [g for g in page.findChildren(Group) if g.isVisible()]
    groups.sort(key=lambda g: box(g, w)["y"])
    c.eq(f"{tag} n_cartoes", len(mock["grp"]), len(groups), 0)
    for i, (mg, ag) in enumerate(zip(mock["grp"], groups)):
        c.boxes(f"{tag} cartao{i}", rel(mg, ox, oy), box(ag, w))
    rows = sorted((r for r in page.findChildren(Row) if r.isVisible()), key=lambda r: box(r, w)["y"])
    # o mockup marca o rodape de acoes como div.row.foot (data-m="foot"); no app ele e Foot, nao Row
    feet = {(f["y"], f["h"]) for f in mock.get("dm", {}).get("foot", [])}
    mrows = [mr for mr in mock["rows"] if (mr["box"]["y"], mr["box"]["h"]) not in feet]
    c.eq(f"{tag} n_linhas", len(mrows), len(rows), 0)
    for i, (mr, ar) in enumerate(zip(mrows, rows)):
        c.boxes(f"{tag} linha{i}", rel(mr["box"], ox, oy), box(ar, w), "yh")
    afeet = sorted((f for f in page.findChildren(Foot) if f.isVisible()), key=lambda f: box(f, w)["y"])
    c.eq(f"{tag} n_rodapes", len(feet), len(afeet), 0)
    for i, (mf, af) in enumerate(zip(sorted(mock.get("dm", {}).get("foot", []), key=lambda f: f["y"]), afeet)):
        c.boxes(f"{tag} rodape{i}", rel(mf, ox, oy), box(af, w), "xywh")
    secs = sorted((s for s in page.findChildren(QLabel) if s.property("section") and s.isVisible()),
                  key=lambda s: box(s, w)["y"])
    for i, (ms, asec) in enumerate(zip(mock["sec"], secs)):
        m = asec.contentsMargins()
        b = box(asec, w)
        c.eq(f"{tag} secao{i}.x_texto", ms["box"]["x"] - ox, b["x"] + m.left())
        c.eq(f"{tag} secao{i}.base", ms["box"]["b"] - oy, b["y"] + b["h"] - m.bottom())


def timeline(c, mock, theme):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "win_app"))
    from nativo.timeline_layout import layout

    d = mock["dm"]
    W, H = mock["W"], mock["H"]
    g = layout(W, H, len(d["wthumb"]), len(d["cap"]))
    tag = f"{theme}/timeline {W}x{H}"
    r = lambda t: {"x": t[0], "y": t[1], "w": t[2], "h": t[3]}  # noqa: E731
    c.boxes(f"{tag} cabecalho", d["hdr"][0], r(g.header), "xyw")
    for i, (m, a) in enumerate(zip(d["wthumb"], g.windows)):
        c.boxes(f"{tag} miniatura{i}", m, r(a))
    c.boxes(f"{tag} painel", d["cappanel"][0], r(g.panel))
    for i, (m, a) in enumerate(zip(d["cap"], g.captures)):
        c.boxes(f"{tag} captura{i}", m, r(a))
    if "title" in d:
        title_box(c, d["title"][0], W, H, len(d["wthumb"]), tag)


SIBLING_03 = os.path.join(os.path.dirname(__file__), "..", "..", "beamer-redesign-03-mac-ui", "mac_app",
                          "timeline_model.py")


def title_box(c, m, W, H, n, tag):
    """Titulo "Janelas" + keycaps Alt Tab (data-m="title" do mockup, em pt): do x do titulo a
    borda direita do ultimo keycap, faixa top 22 / 32 de altura. Sem o modelo da 03, a regra
    fica registrada como ausente (app None = desvio), nunca pulada em silencio."""
    from datetime import datetime

    from core import i18n
    from nativo.timeline_app import load_model

    model = load_model([SIBLING_03])
    if model is None:
        c.eq(f"{tag} titulo (sem modelo da 03)", m["x"], None)
        return
    from nativo.timeline_view import TimelineView

    i18n.install("pt")
    try:
        items = [model.WindowItem(f"win:pc:{i}", f"Janela {i}", f"App {i}", "pc") for i in range(n)]
        v = TimelineView(model.TimelineState(model.build_lanes(items, [], datetime.now())), live=False)
        v.resize(W, H)
        parts = v.title_parts()
    finally:
        i18n.install("en")
    if parts is None:
        c.eq(f"{tag} titulo (nao desenhado)", m["x"], None)
        return
    _t, _f, tr, caps = parts
    right = caps[-1][1].right()
    c.boxes(f"{tag} titulo", m, {"x": tr.x(), "y": tr.y(), "w": right - tr.x(), "h": tr.height()})
    for k, kr in caps:
        c.eq(f"{tag} titulo.keycap {k}.cy", m["cy"], kr.center().y())


def main(mock_dir, out, shots=None):
    app = QApplication.instance() or QApplication([])
    from nativo import style
    from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

    style.init_fonts()
    c = Cmp()
    link = LinkState(this_name="Office PC", cursor_on="Mac Studio", peers=[
        Peer("Mac Studio", "macOS", connected=True, side="right"),
        Peer("Travel Laptop", "Windows 11", seen_at="22:10", laptop=True)])
    for theme in ("light", "dark"):
        w = NativeSettingsWindow(link, theme=theme, accent="#8e3aa7")
        for mock_name, pid in (("overview", "overview"), ("aparencia", "appearance")):
            with open(os.path.join(mock_dir, f"win-{mock_name}-{theme}.json"), encoding="utf-8") as fh:
                mock = json.load(fh)
            w.resize(mock["win"]["w"], mock["win"]["h"])
            w.show()
            app.processEvents()
            settings_page(c, mock, w, pid, theme)
            if shots:
                w.grab().save(os.path.join(shots, f"pc-{pid}-{theme}-{w.width()}x{w.height()}.png"))
        w.close()
        with open(os.path.join(mock_dir, f"win-timeline-{theme}.json"), encoding="utf-8") as fh:
            timeline(c, json.load(fh), theme)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"tolerancia_px": TOL, "desvios": c.bad, "comparacoes": c.rows}, fh, ensure_ascii=False, indent=1)
    print(f"comparacoes {len(c.rows)}, desvios {c.bad}")
    for r in c.rows:
        if not r["ok"]:
            print(f"  {r['regra']}: mockup {r['mockup']} app {r['app']}")
    return 1 if c.bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
