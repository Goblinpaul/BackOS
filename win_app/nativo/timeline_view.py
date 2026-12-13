"""Full-screen Janelas (Alt+Tab) in the Windows 11 Task View look (pedido 23/11 14:27): the desktop
blurred and dimmed behind, "Janelas" + subtitle centered, the app icon and name above each thumbnail,
accent outline on the selection, captures on an Acrylic strip. (Until 23/11: the Mac look, Mission
Control grid + Photos strip.)

Behavior comes from the shared timeline model (TimelineState of front 03: chips, all-words search
without accents/case, arrows/Tab/Shift+Tab without wrap, Enter, Ctrl+C on captures, Del = move to
_desligado, Esc). This view only paints and maps Qt keys to the model's key names, so the PC and
the Mac cannot drift apart. Geometry: timeline_layout (alignment rules of 22/11 05:05).

Remote (Mac) windows appear only when a provider actually sends them; this view never invents
remote thumbnails (an item with no image gets a neutral placeholder and its app name).
"""

from __future__ import annotations

from typing import Callable, List, Optional

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core.i18n import N_, tr

from . import style, texts, timeline_layout as tl, tokens

KEYS = {Qt.Key.Key_Left: "left", Qt.Key.Key_Right: "right", Qt.Key.Key_Up: "up", Qt.Key.Key_Down: "down",
        Qt.Key.Key_Tab: "tab", Qt.Key.Key_Backtab: "tab", Qt.Key.Key_Return: "enter", Qt.Key.Key_Enter: "enter",
        Qt.Key.Key_Escape: "escape", Qt.Key.Key_Delete: "delete", Qt.Key.Key_C: "c"}

CHIP_LABELS = (("all", N_("All")), ("windows", "Open"), ("captures", N_("Captures")),
               ("pc", N_("This PC")), ("mac", N_("Mac")))
HINTS = (("Tab", N_("navigate")), ("Enter", N_("open")), (N_("Space"), N_("preview")),
         ("Ctrl+C", N_("copy")), ("Del", N_("move to _desligado")), ("Esc", N_("close")))


def chip_text(cid: str) -> str:
    """Chip label; "windows" (the open windows) reads "Open" so it does not repeat the section name."""
    return texts.open_filter() if cid == "windows" else tr(dict(CHIP_LABELS)[cid])


class TimelineView(QWidget):
    action = Signal(str, object)  # (model action name or "preview", item)

    def __init__(self, state, thumbs: Optional[Callable[[object], Optional[QImage]]] = None, dark: bool = False,
                 accent: Optional[str] = None, remote_provider: bool = False, live: Optional[bool] = None,
                 remote_name: str = "", backdrop: Optional[QImage] = None):
        super().__init__()
        # what Task View shows behind: the desktop, blurred (a still of the screen taken before the
        # view opens, timeline_app); None = a plain Win11 gradient
        self.backdrop = _blurred(backdrop) if backdrop is not None and not backdrop.isNull() else None
        self.state = state
        self.thumbs = thumbs or (lambda _i: None)
        self.remote_provider = remote_provider
        self.remote_name = remote_name  # the paired Mac's name ("Meu Mac"): subtitle and tile badge
        from . import live_thumbs

        # live DWM layer over this PC's tiles; None = on wherever DWM is (real Windows platform)
        self.live_enabled = live_thumbs.available() if live is None else bool(live)
        self._live = None
        self.live_rects = {}
        self.p = tokens.palette(dark, accent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        style.init_fonts()

    # ------------------------------------------------------------------ data
    def chips(self) -> List[str]:
        ids = ["all", "windows", "captures"]
        if self.remote_provider:  # origin chips only make sense with a real second source
            ids += ["pc", "mac"]
        return ids

    def windows(self) -> list:
        return [i for lane in self.state.lanes if lane.key == "now" for i in lane.items]

    def captures(self) -> list:
        return [i for lane in self.state.lanes if lane.key != "now" for i in lane.items]

    def capture_lanes(self) -> list:
        return [lane for lane in self.state.lanes if lane.key != "now"]

    def shown_captures(self) -> list:
        """The panel's row: the newest day only (Photos-like); the next day is a count at the right."""
        lanes = self.capture_lanes()
        return list(lanes[0].items) if lanes else []

    @staticmethod
    def lane_title(lane) -> str:
        """"Today" / "Yesterday" in the UI language; an older day as the locale's short date."""
        if lane.key == "today":
            return tr("Today")
        if lane.key == "yesterday":
            return tr("Yesterday")
        from PySide6.QtCore import QDate, QLocale

        from core import i18n

        d = QDate.fromString(lane.key, "yyyy-MM-dd")
        return QLocale(i18n.language()).toString(d, QLocale.FormatType.ShortFormat) if d.isValid() else lane.key

    def captures_heading(self):
        """(day of the row, "<next day> · <count>" or "") for the panel title line."""
        lanes = self.capture_lanes()
        if not lanes:
            return "", ""
        nxt = "%s · %d" % (self.lane_title(lanes[1]), len(lanes[1].items)) if len(lanes) > 1 else ""
        return self.lane_title(lanes[0]), nxt

    def windows_subtitle(self) -> str:
        """"3 on this PC, 2 on Meu Mac" (pt "3 neste PC, 2 no Meu Mac"); the Mac part only when its
        windows are there."""
        wins = self.windows()
        pcs = sum(1 for i in wins if i.origin == "pc")
        sub = tr("{n} on this PC").format(n=pcs)
        if pcs != len(wins):
            n = len(wins) - pcs
            sub += ", " + (tr("{n} on {name}").format(n=n, name=self.remote_name) if self.remote_name
                           else tr("{n} on the Mac").format(n=n))
        return sub

    def badge_rect(self, r: QRectF, text: str) -> QRectF:
        """Origin badge of a Mac tile: top-right 8 px in, 11 px semibold + laptop glyph, padding 3/7."""
        from PySide6.QtGui import QFontMetrics

        w = QFontMetrics(style.icon_font(11)).horizontalAdvance(tokens.GLYPH["laptop"]) + 4 \
            + QFontMetrics(style.font(11, "semibold")).horizontalAdvance(text) + 14
        return QRectF(r.right() - 8 - w, r.top() + 8, w, 20)

    def geometry_now(self) -> tl.TimelineGeometry:
        g = tl.layout(self.width(), self.height(), len(self.windows()), len(self.shown_captures()))
        self.state.set_columns(g.columns)
        return g

    def topbar_rect(self) -> QRectF:
        """The search pill, centered in the subtitle's place (shown only while typing)."""
        g = tl.layout(self.width(), self.height(), 0, 0)
        w = round(320 * g.scale)
        h = round(tl.BAR_H * g.scale)
        return QRectF(tl.centered(self.width(), w), g.header[1] + (g.header[3] - h) / 2, w, h)

    def title_parts(self, g: Optional[tl.TimelineGeometry] = None):
        """Section title "Windows" (pt Janelas), centered at the top as Task View's heading:
        (title, font, rect, []) — the Alt Tab keycaps of the Mac look are gone."""
        g = g or self.geometry_now()
        title = texts.windows_section()
        tf = style.font(round(tl.TITLE_FONT * g.scale), "semibold", display=True)
        from PySide6.QtGui import QFontMetrics

        tw = QFontMetrics(tf).horizontalAdvance(title)
        x, y, _w, h = g.title
        return title, tf, QRectF(tl.centered(self.width(), tw), y, tw, h), []

    def hints_rect(self) -> QRectF:
        """No hint bar in Task View: an empty rect centered at the bottom (kept for callers)."""
        return QRectF(self.width() / 2, self.height(), 0, 0)

    def _chip_widths(self) -> List[int]:
        fm = self.fontMetrics()
        labels = dict(CHIP_LABELS)
        return [fm.horizontalAdvance(chip_text(c)) + 28 for c in self.chips()]

    def _chips_width(self) -> int:
        ws = self._chip_widths()
        return sum(ws) + 2 * (len(ws) - 1) + 6

    def _hints_width(self) -> int:
        from PySide6.QtGui import QFontMetrics

        fm = QFontMetrics(style.font(11))
        fb = QFontMetrics(style.font(11, "semibold"))
        parts = [fb.horizontalAdvance(tr(k)) + 4 + fm.horizontalAdvance(tr(v)) for k, v in HINTS]
        return sum(parts) + 16 * (len(parts) - 1) + 28

    # ------------------------------------------------------------------ keys
    def keyPressEvent(self, e):
        k = e.key()
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier) or k == Qt.Key.Key_Backtab
        if k == Qt.Key.Key_Space and not self.state.query:
            if self.state.selected is not None:
                self.action.emit("preview", self.state.selected)
            return
        if k == Qt.Key.Key_Backspace and self.state.query:
            self.state.refilter(self.state.chip, self.state.query[:-1])
            self.update()
            return
        name = KEYS.get(k)
        if name == "c" and not ctrl:
            name = None
        if name is None:
            text = e.text()
            if text and text.isprintable() and not ctrl:
                self.state.refilter(self.state.chip, self.state.query + text)
                self.update()
            return
        sel = self.state.selected
        act = self.state.handle_key(name, shift=shift, command=ctrl)
        if act:
            self.action.emit(act, sel)
        self.update()

    def set_chip(self, chip: str) -> None:
        if chip in self.chips():
            self.state.refilter(chip, self.state.query)
            self.update()

    # ------------------------------------------------------------------ paint
    def paintEvent(self, _e):
        g = self.geometry_now()
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = self.p["dark"]
        k = g.scale
        self._paint_backdrop(qp)
        fg = QColor("#ffffff") if dark else QColor("#1a1a1a")
        fg2 = QColor(255, 255, 255, 191) if dark else QColor(0, 0, 0, 158)
        self._paint_title(qp, g, fg)
        wins = self.windows()
        hx, hy, hw, hh = g.header
        if self.state.query:
            self._paint_search(qp, fg, fg2)
        elif wins:
            qp.setPen(fg2)
            qp.setFont(style.font(round(14 * k)))
            qp.drawText(QRectF(hx, hy, hw, hh), Qt.AlignmentFlag.AlignCenter, self.windows_subtitle())
        sel = self.state.selected
        for item, r, lr in zip(wins, g.windows, g.labels):
            self._thumb(qp, item, QRectF(*r), 8, item == sel, 0)
            if item.origin == "mac" and self.remote_name:
                self._paint_badge(qp, QRectF(*r), self.remote_name)
            self._paint_label(qp, item, QRectF(*lr), fg, item == sel)
        self._sync_live(g, wins)
        caps = self.shown_captures()
        px, py, pw, ph = g.panel
        panel = QRectF(px, py, pw, ph).adjusted(.5, .5, -.5, -.5)
        qp.setPen(QPen(style.qcolor(self.p["glassb"]), 1))
        qp.setBrush(style.qcolor("rgba(32,32,32,.70)" if dark else "rgba(243,243,243,.78)"))
        qp.drawRoundedRect(panel, tl.PANEL_RADIUS, tl.PANEL_RADIUS)
        t1 = style.qcolor(self.p["t1"])
        t2 = style.qcolor(self.p["t2"])
        tx, ty, tw, th = g.panel_title
        qp.setPen(t1)
        qp.setFont(style.font(round(14 * k), "semibold"))
        vc = Qt.AlignmentFlag.AlignVCenter
        qp.drawText(QRectF(tx, ty, tw, th), Qt.AlignmentFlag.AlignLeft | vc, tr("Captures"))
        day, older = self.captures_heading()  # "Capturas  Hoje ............ Ontem · 12"
        cw = qp.fontMetrics().horizontalAdvance(tr("Captures"))
        qp.setPen(t2)
        qp.setFont(style.font(round(12 * k)))
        if day:
            qp.drawText(QRectF(tx + cw + 8, ty, tw - cw - 8, th), Qt.AlignmentFlag.AlignLeft | vc, day)
        if older:
            qp.drawText(QRectF(tx, ty, tw, th), Qt.AlignmentFlag.AlignRight | vc, older)
        if not caps:
            qp.setPen(t2)
            qp.setFont(style.font(round(12 * k)))
            qp.drawText(QRectF(tx, ty + th + 10, tw, tl.CAP_H * k), Qt.AlignmentFlag.AlignCenter, tr("No captures yet"))
        for item, r in zip(caps, g.captures):
            rr = QRectF(*r)
            self._thumb(qp, item, rr, 4, item == sel, 0, ring=2)
            if item.time_label:
                qp.setFont(style.font(round(11 * k), "semibold"))
                lw = qp.fontMetrics().horizontalAdvance(item.time_label) + 12
                lab = QRectF(rr.left() + 6, rr.bottom() - 6 - 18 * k, lw, 18 * k)
                qp.setPen(Qt.PenStyle.NoPen)
                qp.setBrush(QColor(0, 0, 0, 140))
                qp.drawRoundedRect(lab, 4, 4)
                qp.setPen(QColor("#ffffff"))
                qp.drawText(lab, Qt.AlignmentFlag.AlignCenter, item.time_label)
            if item == sel:
                d = 20 * k
                c = QRectF(rr.right() - 6 - d, rr.bottom() - 6 - d, d, d)
                qp.setPen(QPen(QColor("#ffffff"), 2))
                qp.setBrush(style.qcolor(self.p["accent"]))
                qp.drawEllipse(c)
                qp.setPen(style.qcolor(self.p["pri_text"]))
                qp.setFont(style.icon_font(round(10 * k)))
                qp.drawText(c, Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["check"])

    def _paint_backdrop(self, qp) -> None:
        dark = self.p["dark"]
        if self.backdrop is not None:
            from .thumbnails import cover_top

            img = self.backdrop
            sx, sy, sw, sh = cover_top(img.width(), img.height(), self.width(), self.height())
            qp.save()
            qp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            qp.drawImage(QRectF(self.rect()), img, QRectF(sx, sy, sw, sh))
            qp.restore()
        else:
            bg = QLinearGradient(0, 0, self.width(), self.height())
            bg.setColorAt(0, QColor("#1a2c4e" if dark else "#c9dcf2"))
            bg.setColorAt(1, QColor("#0a1022" if dark else "#9fbde3"))
            qp.fillRect(self.rect(), bg)
        qp.fillRect(self.rect(), QColor(0, 0, 0, 107) if dark else QColor(255, 255, 255, 72))  # Task View dim

    def _paint_label(self, qp, item, r: QRectF, fg: QColor, selected: bool) -> None:
        """Icon + app name above the thumbnail (Task View caption), left-aligned with it."""
        k = r.height() / tl.LABEL_H
        glyph = tokens.GLYPH["window"]
        qp.setFont(style.icon_font(round(16 * k)))
        shadow = QColor(0, 0, 0, 115) if self.p["dark"] else QColor(255, 255, 255, 0)
        gw = round(16 * k)
        for off, col in ((1, shadow), (0, fg)):
            qp.setPen(col)
            qp.setFont(style.icon_font(round(16 * k)))
            qp.drawText(QRectF(r.left(), r.top() + off, gw, r.height()), Qt.AlignmentFlag.AlignCenter, glyph)
            qp.setFont(style.font(round(13 * k), "semibold"))
            qp.drawText(QRectF(r.left() + gw + 8, r.top() + off, r.width() - gw - 8, r.height()),
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        qp.fontMetrics().elidedText(item.app or item.title, Qt.TextElideMode.ElideRight,
                                                    int(r.width() - gw - 8)))

    def _paint_search(self, qp, fg, fg2) -> None:
        r = self.topbar_rect()
        qp.setPen(QPen(style.qcolor(self.p["field_b"]), 1))
        qp.setBrush(style.qcolor(self.p["glass"]))
        qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 4, 4)
        qp.setPen(fg2)
        qp.setFont(style.icon_font(14))
        qp.drawText(QRectF(r.left() + 12, r.top(), 16, r.height()), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["search"])
        qp.setPen(fg)
        qp.setFont(style.font(14))
        qp.drawText(r.adjusted(36, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.state.query)

    # ------------------------------------------------------------------ live layer
    def live_tiles(self, g: tl.TimelineGeometry, wins: list) -> dict:
        """{hwnd: tile rect in physical px} for the tiles that may go live: this PC's windows whose
        still frame came back (never a PROTECTED one), fully on screen and clear of the captures panel
        (a DWM layer sits above everything we paint)."""
        hwnd_of = getattr(self.thumbs, "hwnd_of", None)
        reason = getattr(self.thumbs, "reason", None)
        if hwnd_of is None:
            return {}
        d = self.devicePixelRatioF() or 1.0
        panel_top = g.panel[1]
        out = {}
        for item, (x, y, w, h) in zip(wins, g.windows):
            hwnd = hwnd_of(item)
            if hwnd is None or (reason is not None and reason(item)) or self.thumbs(item) is None:
                continue
            if x < 0 or y < 0 or x + w > self.width() or y + h > panel_top:
                continue
            out[hwnd] = (round(x * d), round(y * d), round(w * d), round(h * d))
        return out

    def _sync_live(self, g, wins) -> None:
        if not self.live_enabled:
            return
        tiles = self.live_tiles(g, wins)
        if self._live is None:
            if not tiles:
                return
            from .live_thumbs import LiveThumbs

            try:
                self._live = LiveThumbs(int(self.winId()))
            except OSError:  # no dwmapi: the still frames stay
                self.live_enabled = False
                return
        self.live_rects = self._live.sync(tiles)

    def stop_live(self) -> None:
        if self._live is not None:
            self._live.close()
        self.live_rects = {}

    def hideEvent(self, e):
        self.stop_live()
        self._live = None
        super().hideEvent(e)

    def _paint_badge(self, qp, r: QRectF, text: str) -> None:
        b = self.badge_rect(r, text)
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QColor(0, 0, 0, 140))  # rgba(0,0,0,.55), as the mockup's badge
        qp.drawRoundedRect(b, 4, 4)
        qp.setPen(QColor("#ffffff"))
        qp.setFont(style.icon_font(11))
        from PySide6.QtGui import QFontMetrics

        gw = QFontMetrics(style.icon_font(11)).horizontalAdvance(tokens.GLYPH["laptop"])
        vc = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        qp.drawText(QRectF(b.left() + 7, b.top(), gw, b.height()), vc, tokens.GLYPH["laptop"])
        qp.setFont(style.font(11, "semibold"))
        qp.drawText(QRectF(b.left() + 7 + gw + 4, b.top(), b.width(), b.height()), vc, text)

    def _placeholder(self, qp, item, r: QRectF):
        """No frame: plain glyph; a window that refused capture gets icon + name + notice (no workaround)."""
        qp.fillRect(r, QColor("#2c2c2e" if self.p["dark"] else "#e5e5ea"))
        qp.setPen(style.qcolor(self.p["t2"]))
        reason = getattr(self.thumbs, "reason", None)
        if reason is None or reason(item) != "protected":
            qp.setFont(style.icon_font(28))
            qp.drawText(r, Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["window"])
            return
        c = r.center()
        qp.setFont(style.icon_font(28))
        qp.drawText(QRectF(r.left(), c.y() - 44, r.width(), 36), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["window"])
        qp.setPen(style.qcolor(self.p["t1"]))
        qp.setFont(style.font(13, "semibold"))
        qp.drawText(QRectF(r.left() + 12, c.y() - 4, r.width() - 24, 20), Qt.AlignmentFlag.AlignCenter,
                    getattr(item, "app", "") or getattr(item, "title", ""))
        qp.setPen(style.qcolor(self.p["t2"]))
        qp.setFont(style.font(11))
        qp.drawText(QRectF(r.left() + 12, c.y() + 18, r.width() - 24, 18), Qt.AlignmentFlag.AlignCenter,
                    tr("Protected by Windows"))

    def _thumb(self, qp, item, r: QRectF, rad: float, selected: bool, ring_off: float, ring: float = 3):
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        img = self.thumbs(item)
        qp.save()
        qp.setClipPath(path)
        if img is not None and not img.isNull():
            from .thumbnails import cover_top

            d = img.devicePixelRatio() or 1.0  # proportion kept: cover, anchored at the top
            sx, sy, sw, sh = cover_top(img.width() / d, img.height() / d, r.width(), r.height())
            qp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            qp.drawImage(r, img, QRectF(sx * d, sy * d, sw * d, sh * d))
        else:
            self._placeholder(qp, item, r)
        qp.restore()
        if selected:
            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.setPen(QPen(style.qcolor(self.p["accent"]), ring))
            o = ring_off + ring / 2
            qp.drawRoundedRect(r.adjusted(-o, -o, o, o), rad + o, rad + o)
        else:
            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.setPen(QPen(style.qcolor(self.p["glassb"]), 1))
            qp.drawRoundedRect(r.adjusted(-.5, -.5, .5, .5), rad, rad)

    def _paint_title(self, qp, g, fg) -> None:
        title, tf, trect, _caps = self.title_parts(g)
        qp.setFont(tf)
        if self.p["dark"]:
            qp.setPen(QColor(0, 0, 0, 90))  # text-shadow 0 1px 2px over the desktop
            qp.drawText(trect.translated(0, 1), Qt.AlignmentFlag.AlignCenter, title)
        qp.setPen(fg)
        qp.drawText(trect, Qt.AlignmentFlag.AlignCenter, title)


def _blurred(img: QImage) -> QImage:
    """Task View's soft desktop: shrink to 1/24 and back with smooth scaling (a cheap wide blur)."""
    w, h = max(1, img.width() // 24), max(1, img.height() // 24)
    small = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    small = small.scaled(max(1, w * 4), max(1, h * 4), Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    return small
