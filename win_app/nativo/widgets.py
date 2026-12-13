"""Building blocks of the Windows 11 Settings look (pedido 23/11 14:27): NavigationView items with
colored Fluent glyphs and the accent pill, one Fluent card per row, ToggleSwitch with its state text,
combo box, keycaps, caption buttons.

Every widget paints from a palette dict (tokens.palette) set by `set_palette`, so a theme change
repaints in place without rebuilding.
"""

from __future__ import annotations

from typing import Callable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QPainter, QPainterPath
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QLineEdit, QMenu, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import backdrop, glass, style, tokens


class Themed:
    p: dict = {}

    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update()


class ElidedLabel(QLabel):
    """One line that ends in "…" when it does not fit, as the Mac's sidebar does; text() stays whole
    and becomes the tooltip while cut. The font never shrinks (compact window, 22/11 06:53)."""

    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.contentsRect().width())

    def is_elided(self) -> bool:
        return self.shown_text() != self.text()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setToolTip(self.text() if self.is_elided() else "")

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setToolTip(text if self.is_elided() else "")

    def paintEvent(self, _e):
        qp = QPainter(self)
        self.style().drawItemText(qp, self.contentsRect(), int(self.alignment()), self.palette(),
                                  self.isEnabled(), self.shown_text(), self.foregroundRole())


def _label(text: str, size=tokens.FONT_SIZE, weight="normal", role="t1", elide=False) -> QLabel:
    lab = ElidedLabel(text) if elide else QLabel(text)
    lab.setFont(style.font(size, weight))
    lab.setProperty("role", role)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    return lab


class Glyph(Themed, QWidget):
    """One Segoe Fluent Icons glyph, centered, in a color role or an explicit color."""

    def __init__(self, name: str, size: int = 13, box: int = 16, color: Optional[str] = None, role: str = "t1"):
        super().__init__()
        self.name, self.size_px, self.color, self.role = name, size, color, role
        self.setFixedSize(box, box)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setFont(style.icon_font(self.size_px))
        qp.setPen(style.qcolor(self.color or self.p[self.role]))
        qp.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH[self.name])


class Tile(Themed, QWidget):
    """A glyph in a rounded square of `color` (alert icons, `fg` glyph). `color=None` = no square:
    the Win11 NavigationView glyph, painted in `fg` (a theme pair {False: light, True: dark} or a role)."""

    def __init__(self, glyph: str, color, size: int = tokens.TILE, radius: int = tokens.TILE_RADIUS,
                 glyph_size: int = 13, fg="#ffffff"):
        super().__init__()
        self.glyph, self.color, self.radius, self.glyph_size, self.fg = glyph, color, radius, glyph_size, fg
        self.setFixedSize(size, size)

    def glyph_color(self) -> str:
        fg = tokens.tile_color(self.fg, bool(self.p.get("dark")))
        return self.p.get(fg, fg)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        if self.color is not None:
            fill = tokens.tile_color(self.color, bool(self.p.get("dark")))
            qp.setPen(Qt.PenStyle.NoPen)
            qp.setBrush(style.qcolor(self.p.get(fill, fill)))
            qp.drawRoundedRect(r, self.radius, self.radius)
        qp.setFont(style.icon_font(self.glyph_size))
        qp.setPen(style.qcolor(self.glyph_color()))
        qp.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH[self.glyph])


def brand_icon_path():
    """assets/backos/icon-1024.png (tools/backos_icone.py), next to the code or in PyInstaller's
    extraction dir. None when missing: callers fall back to a Tile."""
    import sys
    from pathlib import Path

    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent.parent
    path = base / "assets" / "backos" / "icon-1024.png"
    return path if path.is_file() else None


_BRAND_PIXMAPS: dict = {}


def brand_pixmap(size: int, dpr: float = 1.0):
    """The BackOS symbol at `size` logical px (cached per size and scale), or None."""
    from PySide6.QtGui import QPixmap

    key = (size, round(dpr, 2))
    if key not in _BRAND_PIXMAPS:
        path = brand_icon_path()
        pm = QPixmap(str(path)) if path else QPixmap()
        if pm.isNull():
            _BRAND_PIXMAPS[key] = None
        else:
            px = max(1, int(round(size * dpr)))
            pm = pm.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            _BRAND_PIXMAPS[key] = pm
    return _BRAND_PIXMAPS[key]


class BrandMark(Themed, QWidget):
    """The BackOS symbol (sidebar head, About). Without the asset it paints the old blue Tile look
    in the brand teal, so a missing file never leaves a hole."""

    def __init__(self, size: int = tokens.APP_ICON, radius: int = 8):
        super().__init__()
        self.radius = radius
        self.setFixedSize(size, size)
        self.setAccessibleName("BackOS")

    def paintEvent(self, _e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pm = brand_pixmap(self.width(), self.devicePixelRatioF())
        if pm is not None:
            qp.drawPixmap(0, 0, pm)
            return
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(style.qcolor("#0891b2"))
        qp.drawRoundedRect(QRectF(self.rect()), self.radius, self.radius)


class Dot(Themed, QWidget):
    def __init__(self, role: str = "green", size: int = 7):
        super().__init__()
        self.role = role
        self.setFixedSize(size, size)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(style.qcolor(self.p[self.role]))
        qp.drawEllipse(QRectF(self.rect()))


class SidebarItem(Themed, QAbstractButton):
    """Win11 NavigationViewItem: 36 px, colored Fluent glyph + label; selected = soft fill plus the
    3x16 accent pill at the left edge; hover = the same soft fill, lighter."""

    def __init__(self, page_id: str, text: str, glyph: str, color):
        super().__init__()
        self.page_id = page_id
        self.setCheckable(True)
        self.setFixedHeight(tokens.ITEM_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(tokens.ITEM_PAD - (tokens.TILE - tokens.NAV_GLYPH) // 2, 0, tokens.ITEM_PAD, 0)
        lay.setSpacing(tokens.ITEM_PAD - (tokens.TILE - tokens.NAV_GLYPH) // 2)
        self.tile = Tile(glyph, None, glyph_size=tokens.NAV_GLYPH, fg=color)
        self.label = _label(text, elide=True)
        lay.addWidget(self.tile)
        lay.addWidget(self.label, 1)
        self.setAccessibleName(text)

    def set_text(self, text: str) -> None:
        self.label.setText(text)
        self.setAccessibleName(text)

    def set_rail(self, rail: bool) -> None:
        """Icon rail (window < 720): glyph only, centered on the 56 px rail; name in the tooltip."""
        self.label.setVisible(not rail)
        pad = (tokens.SIDEBAR_RAIL - 2 * tokens.SIDEBAR_PAD - tokens.TILE) // 2 if rail else \
            tokens.ITEM_PAD - (tokens.TILE - tokens.NAV_GLYPH) // 2
        self.layout().setContentsMargins(pad, 0, pad if rail else tokens.ITEM_PAD, 0)
        self.setToolTip(self.label.text() if rail else "")

    def set_palette(self, p: dict) -> None:
        super().set_palette(p)
        self.tile.set_palette(p)

    def paintEvent(self, _e):
        hover = self.underMouse()
        if not self.p or not (self.isChecked() or self.hasFocus() or hover):
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setPen(Qt.PenStyle.NoPen)
        fill = style.qcolor(self.p["sel"])
        if hover and not self.isChecked():
            fill.setAlphaF(fill.alphaF() * 0.7)
        qp.setBrush(fill)
        qp.drawRoundedRect(QRectF(self.rect()), tokens.ITEM_RADIUS, tokens.ITEM_RADIUS)
        if self.isChecked():
            qp.setBrush(style.qcolor(self.p["accent"]))
            y = (self.height() - tokens.PILL_H) / 2
            qp.drawRoundedRect(QRectF(tokens.PILL_X, y, tokens.PILL_W, tokens.PILL_H), 1.5, 1.5)
        if self.hasFocus():
            qp.setPen(style.qcolor(self.p["t1"]))
            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), tokens.ITEM_RADIUS, tokens.ITEM_RADIUS)


class SearchField(Themed, QLineEdit):
    """Win11 AutoSuggestBox at the top of the NavigationView: 32 px, radius 4, magnifier left (x 12)."""

    def __init__(self, placeholder: str):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setFixedHeight(tokens.SEARCH_H)
        self.setFont(style.font())
        self.setObjectName("search")
        self.setClearButtonEnabled(True)
        self.setAccessibleName(placeholder)
        # stylesheet padding-left is 12; text starts after the 16 px glyph box + 8 gap
        self.setTextMargins(tokens.SEARCH_LEAD + 8, 0, 0, 0)

    def lead_rect(self) -> QRectF:
        s = tokens.SEARCH_LEAD
        return QRectF(12, (self.height() - s) / 2, s, s)

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setFont(style.icon_font(14))
        qp.setPen(style.qcolor(self.p["t3"]))
        qp.drawText(self.lead_rect(), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["search"])


def switch_text(on: bool) -> str:
    """Win11 ToggleSwitch state text (pt "Ativado" / "Desativado"), next to the switch."""
    from core.i18n import trc

    # Translators: state text next to an on/off switch, as Windows 11 Settings shows it.
    return trc("switch state", "On") if on else trc("switch state", "Off")


class Switch(Themed, QAbstractButton):
    """Win11 ToggleSwitch: "Ativado" + 40x20 track. On = accent track, white knob right; off = 1 px
    outline, knob in the text color, left. The track sits at the right edge of the widget."""

    def __init__(self, on: bool = False, name: str = ""):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFont(style.font())
        fm = self.fontMetrics()
        self.text_w = max(fm.horizontalAdvance(switch_text(True)), fm.horizontalAdvance(switch_text(False)))
        self.setFixedSize(self.text_w + tokens.SWITCH_TEXT_GAP + tokens.SWITCH_W, tokens.SWITCH_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(name)

    def sizeHint(self):
        return QSize(self.text_w + tokens.SWITCH_TEXT_GAP + tokens.SWITCH_W, tokens.SWITCH_H)

    def track_rect(self) -> QRectF:
        return QRectF(self.width() - tokens.SWITCH_W, (self.height() - tokens.SWITCH_H) / 2,
                      tokens.SWITCH_W, tokens.SWITCH_H)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            qp.setOpacity(0.45)  # greyed: the app cannot change it here
        on = self.isChecked()
        qp.setFont(self.font())
        qp.setPen(style.qcolor(self.p["t2"]))
        qp.drawText(QRectF(0, 0, self.text_w, self.height()),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, switch_text(on))
        r = self.track_rect()
        rad = r.height() / 2
        if on:
            qp.setPen(Qt.PenStyle.NoPen)
            qp.setBrush(style.qcolor(self.p["accent"]))
            qp.drawRoundedRect(r, rad, rad)
        else:
            from PySide6.QtGui import QPen

            qp.setPen(QPen(style.qcolor(self.p["sw_off_b"]), 1))
            qp.setBrush(style.qcolor(self.p["sw_off"]))
            qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), rad - .5, rad - .5)
        k = (tokens.SWITCH_KNOB + 2 if on else tokens.SWITCH_KNOB) + (2 if self.underMouse() and self.isEnabled() else 0)
        cy = r.center().y()
        cx = r.right() - rad if on else r.left() + rad
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(style.qcolor(self.p["knob"] if on else self.p["sw_knob_off"]))
        qp.drawEllipse(QRectF(cx - k / 2, cy - k / 2, k, k))
        if self.hasFocus():
            from PySide6.QtGui import QPen

            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.setPen(QPen(style.qcolor(self.p["t1"]), 2))
            qp.drawRoundedRect(r.adjusted(-3, -3, 3, 3), rad + 3, rad + 3)


class Chevron(Themed, QWidget):
    """The › of a row that opens something (Win11 SettingsCard with IsClickEnabled)."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(tokens.CHEVRON + 4, tokens.CHEVRON + 4)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setFont(style.icon_font(tokens.CHEVRON))
        qp.setPen(style.qcolor(self.p["t2"]))
        qp.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["chevron"])


class CaptionButton(Themed, QAbstractButton):
    """Minimize / maximize (restore) / close of the integrated title bar: 46 wide, Fluent glyph 10 px;
    hover = soft fill, close hover = #C42B1C with a white glyph (as Windows 11)."""

    def __init__(self, kind: str, name: str):
        super().__init__()
        self.kind = kind
        self.setFixedSize(tokens.CAPTION_W, tokens.TITLEBAR_H)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(name)
        self.maximized = False

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        hover = self.underMouse() or self.isDown()
        fg = style.qcolor(self.p["cap"])
        if hover:
            if self.kind == "close":
                qp.fillRect(self.rect(), style.qcolor("#c42b1c" if not self.isDown() else "#c83c31"))
                fg = style.qcolor("#ffffff")
            else:
                qp.fillRect(self.rect(), style.qcolor(self.p["sel"]))
        if not self.window().isActiveWindow() and not hover:
            fg.setAlphaF(fg.alphaF() * 0.55)
        glyph = "restore" if self.kind == "maximize" and self.maximized else self.kind
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setFont(style.icon_font(10))
        qp.setPen(fg)
        qp.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tokens.GLYPH[glyph])


class Button(Themed, glass.GlassButton):
    """Win11 Button / AccentButton (32 px, radius 4). `primary=True` or variant="primary"/"text"."""


class PopupButton(Themed, QAbstractButton):
    """Win11 ComboBox: current value + chevron down; click opens a checked menu."""

    changed = Signal(str)

    def __init__(self, options: Sequence[Tuple[Optional[str], str]], current: str, name: str = ""):
        super().__init__()
        self.options = list(options)  # (value or None for separator, label)
        self.current = current
        self.setFont(style.font(tokens.BTN_FONT))
        self.setFixedHeight(tokens.BTN_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(name)
        self.clicked.connect(self.open_menu)
        self.menu: Optional[QMenu] = None

    def label(self) -> str:
        return next((lab for v, lab in self.options if v == self.current), self.current)

    def sizeHint(self):
        return QSize(tokens.POP_PAD_L + self.fontMetrics().horizontalAdvance(self.label()) + tokens.POP_GAP
                     + tokens.POP_CHEV + tokens.POP_PAD_R, tokens.BTN_H)

    def set_options(self, options, current: Optional[str] = None) -> None:
        self.options = list(options)
        if current is not None:
            self.current = current
        self.updateGeometry()
        self.update()

    def build_menu(self) -> QMenu:
        m = QMenu(self)
        m.setObjectName("popupMenu")
        if self.p and backdrop.acrylic(m, self.p.get("material", "glass")):  # opt-in; else window QSS
            from .tray_menu import menu_qss

            m.setStyleSheet(menu_qss(self.p, True))
        for value, lab in self.options:
            if value is None:
                m.addSeparator()
                continue
            a = QAction(lab, m)
            a.setCheckable(True)
            a.setChecked(value == self.current)
            a.triggered.connect(lambda _c=False, v=value: self.choose(v))
            m.addAction(a)
        self.menu = m
        return m

    def open_menu(self) -> None:
        self.build_menu().popup(self.mapToGlobal(self.rect().bottomLeft()))

    def choose(self, value: str) -> None:
        if value != self.current:
            self.current = value
            self.updateGeometry()
            self.update()
            self.changed.emit(value)

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        glass.paint_surface(qp, r, tokens.BTN_RADIUS, self.p, "secondary", hover=self.underMouse(),
                            down=self.isDown())
        if self.hasFocus():
            from PySide6.QtGui import QPen

            qp.setPen(QPen(style.qcolor(self.p["t1"]), 2))
            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.drawRoundedRect(r.adjusted(-2, -2, 2, 2), tokens.BTN_RADIUS + 2, tokens.BTN_RADIUS + 2)
        qp.setPen(style.qcolor(self.p["t1"]))
        qp.setFont(self.font())
        qp.drawText(r.adjusted(tokens.POP_PAD_L, 0, -(tokens.POP_PAD_R + tokens.POP_CHEV + tokens.POP_GAP), 0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.label())
        c = tokens.POP_CHEV
        chip = QRectF(r.right() - tokens.POP_PAD_R - c, (r.height() - c) / 2, c, c)
        qp.setFont(style.icon_font(10))
        qp.setPen(style.qcolor(self.p["t2"]))
        qp.drawText(chip, Qt.AlignmentFlag.AlignCenter, tokens.GLYPH["updown"])


class Keycaps(Themed, glass.GlassKeycaps):
    """Shortcut shown as keycaps ("Alt" "Tab"), 22 px, Win11 kbd look."""


class Row(QWidget):
    """One Win11 SettingsCard: title (+ caption line) on the left, controls on the right.

    Height 56 (one line) or 60 (title + caption), padding 16, gap 12, everything centered
    vertically. `top=True` aligns to the top with 16 px padding (tall controls); `height` then fixes
    the total (multiple of 4). `on_click` makes the whole card clickable (it then ends in a ›)."""

    clicked = Signal()

    def __init__(self, label: str, sub: str = "", trailing: Sequence[QWidget] = (), leading: Optional[QWidget] = None,
                 top: bool = False, height: Optional[int] = None, on_click: Optional[Callable[[], None]] = None):
        super().__init__()
        self.top = top
        base = tokens.ROW_SUB_H if sub else tokens.ROW_MIN_H
        self.setMinimumHeight(height or base)
        if height:
            self.setFixedHeight(height)
        lay = QHBoxLayout(self)
        pad_v = tokens.ROW_PAD_TOP if top else 0
        lay.setContentsMargins(tokens.ROW_PAD_H, pad_v, tokens.ROW_PAD_H, pad_v)
        lay.setSpacing(tokens.ROW_GAP)
        align = Qt.AlignmentFlag.AlignTop if top else Qt.AlignmentFlag.AlignVCenter
        if leading is not None:
            lay.addWidget(leading, 0, align)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.setContentsMargins(0, 0, 0, 0)
        if not top:
            col.addStretch(1)
        self.title = _label(label, weight="semibold")
        self.title.setWordWrap(True)
        col.addWidget(self.title)
        self.sub = None
        if sub:
            self.sub = _label(sub, tokens.FONT_SMALL, role="t2")
            self.sub.setWordWrap(True)
            col.addWidget(self.sub)
        col.addStretch(1)
        lay.addLayout(col, 1)
        trailing = list(trailing)
        self.chevron = None
        if on_click is not None:
            self.chevron = Chevron()
            trailing.append(self.chevron)
            self.clicked.connect(on_click)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAccessibleName(label)
        for w in trailing:
            lay.addWidget(w, 0, align)
        self.trailing = trailing
        self._hover = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, on_click is not None)

    @property
    def clickable(self) -> bool:
        return self.chevron is not None

    def enterEvent(self, e):
        self._hover = self.clickable
        if self._hover and self.parentWidget() is not None:
            self.parentWidget().update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self._hover and self.parentWidget() is not None:
            self._hover = False
            self.parentWidget().update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.clickable and e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
            return
        super().mouseReleaseEvent(e)


class Foot(QWidget):
    """Actions under a list of cards (Win11: outside the cards): 40 px, buttons on the right edge of
    the cards, 8 apart, 4 px below the last card."""

    def __init__(self, buttons: Sequence[QWidget]):
        super().__init__()
        self.setFixedHeight(tokens.FOOT_H)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, tokens.FOOT_H - tokens.BTN_H - 4, 0, 4)
        lay.setSpacing(tokens.BTN_GAP)
        lay.addStretch(1)
        for b in buttons:
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)
        self.buttons = list(buttons)


class Group(Themed, QWidget):
    """A run of Win11 cards: every row is its own card (radius 8, 1 px border, no shadow), 4 px
    apart; a Foot is not a card (its buttons stand on the page)."""

    def __init__(self, rows: Sequence[QWidget] = ()):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(tokens.CARD_GAP)
        self.rows: List[QWidget] = []
        for r in rows:
            self.add(r)

    def add(self, row: QWidget) -> QWidget:
        self.rows.append(row)
        self.lay.addWidget(row)
        return row

    def card_rects(self) -> List[QRectF]:
        return [QRectF(r.geometry()) for r in self.rows if not isinstance(r, Foot) and r.isVisible()]

    def paintEvent(self, _e):
        if not self.p:
            return
        from PySide6.QtGui import QPen

        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setPen(QPen(style.qcolor(self.p["card_b"]), 1))
        for row in self.rows:
            if isinstance(row, Foot) or not row.isVisible():
                continue
            fill = self.p["card_hover"] if getattr(row, "_hover", False) else self.p["card"]
            qp.setBrush(style.qcolor(fill))
            r = QRectF(row.geometry()).adjusted(.5, .5, -.5, -.5)
            qp.drawRoundedRect(r, tokens.GROUP_RADIUS, tokens.GROUP_RADIUS)


def section(text: str) -> QLabel:
    """Section title (Win11 BodyStrong): 14 px Semibold, 16 above, 6 below, line 20, at the card
    edge. The page layout adds GROUP_GAP (4) on each side, so the label's own margins are 12 / 2."""
    lab = _label(text, tokens.FONT_SIZE, "semibold")
    top = tokens.SECTION_TOP - tokens.GROUP_GAP
    bottom = tokens.SECTION_BOTTOM - tokens.GROUP_GAP
    lab.setContentsMargins(0, top, 0, bottom)
    lab.setFixedHeight(top + tokens.SECTION_LINE + bottom)
    lab.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    lab.setProperty("section", True)
    return lab


def muted(text: str, elide=False) -> QLabel:
    return _label(text, role="t2", elide=elide)


def label(text: str, size=tokens.FONT_SIZE, weight="normal", role="t1", elide=False) -> QLabel:
    return _label(text, size, weight, role, elide)


def status(text: str, dot_role: str, elide=False, size: int = tokens.FONT_SIZE) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    small = size < tokens.FONT_SIZE
    lay.setSpacing(6 if small else 8)
    lay.addWidget(Dot(dot_role, 7 if small else 8))
    lay.addWidget(_label(text, size, role="t2", elide=elide), 1 if elide else 0)
    return w


def themed_children(root: QWidget):
    for w in [root] + root.findChildren(QWidget):
        if isinstance(w, Themed):
            yield w
