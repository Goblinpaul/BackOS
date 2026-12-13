"""Real print of the Windows section (Janelas, Alt+Tab) with real thumbnails of fictitious windows.

Opens 2 test windows with generic content (no personal data), takes their still frames through the
Timeline's own provider (PcThumbs -> front 04's window_thumbs_win: WGC, PrintWindow last), feeds
ONLY those 2 windows to the shared model (never the user's real window list) and renders the app's
TimelineView with QWidget.grab() (no desktop in the picture). Language pt = this branch's pt.po +
locales/frente02-nativo/pt.po merged in a temp copy (integration does the same merge).

  set QT_QPA_PLATFORM=windows & py -3 tools/nativo_print_janelas.py <out_dir> [pt,en,es,...]
Writes pc-janelas-<lang>-light/dark.png, pc-visao-geral-<lang>-light/dark.png and
pc-janelas-medidas.json in <out_dir>. Mac side: front 09's real provider (see mac_provider).
"""
from __future__ import annotations

import gettext
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WIN_04 = ROOT.parent / "beamer-redesign-04-captura-win" / "win_app"
if (ROOT / "win_app" / "window_thumbs_win.py").is_file():  # integrated since f778ad2: this branch's own
    WIN_04 = ROOT / "win_app"
W, H = 1440, 900


def set_language(code: str) -> None:
    """The integrated catalogue itself (locales/<code>.po), the one the app loads. (pt_catalogue,
    the fragment merge, stays for branches where frente02-nativo was not merged yet.)"""
    from core import i18n

    i18n._translations = i18n.load(code)
    i18n._language = code


def mac_provider(model, wins):
    """The Mac side through front 09's real path: protocol.windows_msg (what the Mac sends) ->
    protocol.read_windows (what the PC accepts) -> core.remote_windows.RemoteWindows with the PC's
    decode_thumb. Only the window list and the JPEG frames are synthetic (grabs of the test windows)."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt

    from core import protocol, remote_windows
    from win_app.remote_windows_pc import decode_thumb

    def jpeg(w):
        img = w.grab().toImage().scaledToWidth(480, Qt.TransformationMode.SmoothTransformation)
        buf = QByteArray()
        dev = QBuffer(buf)
        dev.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(dev, "JPEG", 60)
        return bytes(buf.data())

    sent = [{"id": k, "title": t, "app": a, "thumb": jpeg(w)}
            for k, ((t, a), w) in enumerate(zip((("Roteiro", "Notas"), ("Orçamento", "Planilha")), wins), 1)]
    read = protocol.read_windows(protocol.windows_msg(sent, thumbs="ok"))
    remote = remote_windows.RemoteWindows("Meu Mac", decode=decode_thumb)
    remote.update(read)
    return remote, {"sent": len(sent), "accepted": len(read["windows"]),
                    "thumb_bytes": [len(w["thumb"] or b"") for w in read["windows"]], "thumbs": read["thumbs"]}


def pt_catalogue():
    from core import i18n
    from tools.nativo_po_fragment import merge

    tmp = Path(tempfile.mkdtemp()) / "pt.po"
    shutil.copyfile(ROOT / "locales" / "pt.po", tmp)
    merge(str(ROOT / "locales" / "frente02-nativo" / "pt.po"), str(tmp))
    i18n._translations = gettext.GNUTranslations(io.BytesIO(i18n._mo_bytes(i18n.parse_po(tmp.read_text("utf-8")))))
    i18n._language = "pt"


def fictitious():
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPainter
    from PySide6.QtWidgets import QWidget

    class Notes(QWidget):  # generic document: heading + text lines
        def paintEvent(self, _e):
            qp = QPainter(self)
            qp.fillRect(self.rect(), QColor("#ffffff"))
            qp.fillRect(0, 0, self.width(), 44, QColor("#f3f3f3"))
            qp.setPen(QColor("#1f1f1f"))
            qp.setFont(QFont("Segoe UI", 20, QFont.Weight.DemiBold))
            qp.drawText(QRectF(40, 70, 700, 40), Qt.AlignmentFlag.AlignLeft, "Lista de tarefas")
            qp.setFont(QFont("Segoe UI", 12))
            items = ["Revisar o rascunho", "Comprar café", "Ligar para a oficina", "Organizar a pasta de fotos",
                     "Enviar o relatório da semana", "Regar as plantas"]
            for i, t in enumerate(items):
                y = 130 + i * 40
                qp.setPen(QColor("#0062c6"))
                qp.drawRect(40, y + 4, 16, 16)
                qp.setPen(QColor("#1f1f1f"))
                qp.drawText(QRectF(68, y, 600, 26), Qt.AlignmentFlag.AlignVCenter, t)

    class Chart(QWidget):  # generic chart: bars over a grid
        def paintEvent(self, _e):
            qp = QPainter(self)
            qp.fillRect(self.rect(), QColor("#fafafa"))
            qp.setPen(QColor("#1f1f1f"))
            qp.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
            qp.drawText(QRectF(40, 24, 700, 36), Qt.AlignmentFlag.AlignLeft, "Vendas por mês (exemplo)")
            qp.setPen(QColor("#dddddd"))
            for k in range(5):
                qp.drawLine(40, 120 + k * 70, self.width() - 40, 120 + k * 70)
            colors = ["#007aff", "#34c759", "#ff9500", "#af52de", "#ff3b30", "#5ac8fa"]
            for i, (hgt, c) in enumerate(zip([180, 240, 150, 260, 210, 120], colors)):
                qp.fillRect(80 + i * 110, 400 - hgt, 70, hgt, QColor(c))

    out = []
    for cls, title, pos in ((Notes, "Notas", (60, 60)), (Chart, "Planilha", (120, 140))):
        w = cls()
        w.setWindowTitle(title)
        w.resize(800, 500)
        w.move(*pos)
        w.show()
        out.append(w)
    return out


def main(out_dir: str, langs=("pt",)) -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
    from PySide6.QtCore import QRectF
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    set_language(langs[0])
    sys.path.insert(0, str(WIN_04))
    import window_thumbs_win as wt  # front 04's real provider, not a copy

    from win_app.nativo import thumbnails as th, timeline_app
    from win_app.nativo.timeline_view import TimelineView

    # integrated: core.timeline_model; older branches: front 03's file next door
    model = timeline_app.load_model([str(ROOT / "mac_app" / "timeline_model.py"),
                                     str(ROOT.parent / "beamer-redesign-03-mac-ui" / "mac_app" / "timeline_model.py")])
    if model is None:
        print("shared timeline model missing")
        return 2
    wins = fictitious()
    QTest.qWait(800)
    items = [model.WindowItem("win:pc:%d" % int(w.winId()), w.windowTitle(), app_name, "pc")
             for w, app_name in zip(wins, ("Notas", "Planilha"))]
    from datetime import datetime, timedelta

    thumbs = th.PcThumbs(shared=wt)
    frames = {i.id: thumbs(i) for i in items}  # taken now, while the windows are on screen
    sources = dict(thumbs.sources)
    remote, wire = mac_provider(model, wins)
    for w in wins:
        w.close()
    mixed = timeline_app.MixedThumbs(lambda i: frames.get(i.id), remote)
    mac_items = timeline_app.remote_items(remote)
    # captures: synthetic images (6 today, 12 yesterday) for the "Capturas · Hoje ... Ontem · 12" line
    from PySide6.QtGui import QColor, QImage

    now = datetime.now().replace(hour=14, minute=32, second=0)
    shots = []
    palette = ["#5ac8fa", "#34c759", "#ff9500", "#af52de", "#ff3b30", "#007aff"]
    for k, mins in enumerate((0, 87, 164, 252, 320, 352)):
        shots.append(model.CaptureItem("cap:t%d" % k, "", "print", now - timedelta(minutes=mins), "pc"))
        img = QImage(1600, 1000, QImage.Format.Format_RGB32)
        img.fill(QColor(palette[k]))
        frames["cap:t%d" % k] = img
    for k in range(12):
        shots.append(model.CaptureItem("cap:y%d" % k, "", "print", now - timedelta(days=1, minutes=k * 30), "pc"))
    report = {"sources": sources, "size": [W, H], "langs": list(langs),
              "mac_windows": "provedor REAL da 09 (core.remote_windows via protocol.windows_msg/read_windows); "
                             "lista e miniaturas sinteticas", "mac_wire": wire,
              "mac_thumbs_decoded": [remote.thumb(i) is not None for i in mac_items],
              "captures": "sinteticas: 6 hoje, 12 ontem"}
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    from PySide6.QtWidgets import QLabel

    from win_app.nativo.settings_window import LinkState, NativeSettingsWindow, Peer

    for lang in langs:
        set_language(lang)
        for dark in (False, True):
            state = model.TimelineState(model.build_lanes(items + mac_items, shots, datetime.now()))
            view = TimelineView(state, thumbs=mixed, dark=dark, live=False,
                                remote_provider=True, remote_name=remote.name)
            view.resize(W, H)
            g = view.geometry_now()
            title, _tf, trect, caps = view.title_parts(g)
            img = view.grab()
            name = "pc-janelas-%s-%s.png" % (lang, "dark" if dark else "light")
            img.save(str(Path(out_dir) / name))
            report[name] = {"title": title, "grid_x": g.grid_x,
                            "title_rect": [trect.x(), trect.y(), trect.width(), trect.height()],
                            "keycaps": [[k, r.x(), r.y(), r.width(), r.height()] for k, r in caps],
                            "first_tile": list(g.windows[0]), "selected": getattr(state.selected, "id", None),
                            "subtitle": view.windows_subtitle(), "captures_heading": list(view.captures_heading()),
                            "mac_badge": [round(v, 1) for v in (lambda b: (b.x(), b.y(), b.width(), b.height()))(
                                view.badge_rect(QRectF(*g.windows[2]), remote.name))],
                            "third_tile": list(g.windows[2]), "panel_title": list(g.panel_title)}
            view.deleteLater()
        link = LinkState(this_name="Meu PC", cursor_on="Meu Mac", peers=[
            Peer("Meu Mac", "macOS", connected=True, side="right"),
            Peer("Notebook", "Windows 11", seen_at="22:10", laptop=True)])
        for theme in ("light", "dark"):
            sw = NativeSettingsWindow(link, theme=theme)
            sw.resize(900, 640)
            sw.show_page("overview")
            app.processEvents()
            name = "pc-visao-geral-%s-%s.png" % (lang, theme)
            sw.grab().save(str(Path(out_dir) / name))
            seen = sorted({lab.text() for lab in sw.findChildren(QLabel) if lab.text()})
            report[name] = {"english_left": [t for t in ("Connected", "Offline", "Disconnected", "This PC",
                                                         "On Meu Mac") if t in seen],  # en = positive control
                            "labels": len(seen)}
            sw.close()
            app.processEvents()
    (Path(out_dir) / "pc-janelas-medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({k: report[k] for k in ("sources", "mac_wire", "mac_thumbs_decoded")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("pt",)))
