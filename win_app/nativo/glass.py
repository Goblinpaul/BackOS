"""Button and keycaps of every nativo screen: Windows 11 Fluent controls since 23/11 14:27 (the class
names GlassButton / GlassKeycaps stay: callers and tests use them). Flat fill, 1 px stroke and the
1 px bottom line of ControlElevationBorder, radius 4, only a hairline shadow on the secondary and
none on the primary ("o botao ta com muito shade", 23/11). The notes below are the 22/11 glass look.

Painted, not styled: vertical gradient, 1 px specular highlight on top, 0.5 px light inner border,
0.5 px outline and a soft shadow (drawn outside the 28 px box by `_Chrome`, so the layout box stays
28 px and the mockup geometry holds). Variants: "primary" (tinted with the accent), "secondary"
(neutral glass) and "text". States: hover (brightness x1.05 / x1.18), pressed (x0.88, scale
0.985, layout untouched), keyboard focus (3 px ring, 1 px away) and disabled (42 %, saturation 20 %,
no shadow). Material "solid" (transparency effects off) and "hc" (high contrast, system colors)
drop the glass. Every color comes from tokens.GLASS / the palette; none is written here.
"""

from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QGraphicsEffect, QSizePolicy, QWidget

from . import style, tokens

_KBD_REASONS = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                Qt.FocusReason.ShortcutFocusReason)


def _c(v) -> QColor:
    return QColor(v) if isinstance(v, QColor) else style.qcolor(v)


def bright(c, f: float) -> QColor:
    """CSS brightness(f): multiply r, g, b; alpha kept."""
    q = _c(c)
    return QColor(min(255, round(q.red() * f)), min(255, round(q.green() * f)), min(255, round(q.blue() * f)),
                  q.alpha())


def saturate(c, s: float) -> QColor:
    q = _c(c)
    y = 0.2126 * q.red() + 0.7152 * q.green() + 0.0722 * q.blue()
    return QColor(*(max(0, min(255, round(y + (v - y) * s))) for v in (q.red(), q.green(), q.blue())), q.alpha())


def with_alpha(c, a: float) -> QColor:
    q = _c(c)
    q.setAlphaF(a)
    return q


def capsule(r: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    return path


def shadows(p: dict, variant: str) -> list:
    """[(dy, blur, QColor)] of the variant, [] when the material or the state has none."""
    if p.get("material", "glass") != "glass" or variant == "text":
        return []
    g = tokens.GLASS[p["dark"]]
    if variant == "primary":
        out = [(dy, b, _c(col)) for dy, b, col in g["pri_shadow"]]
        if g["pri_shadow_a"] > 0:
            out.append((4, 12, with_alpha(p["pri"], g["pri_shadow_a"])))
        return out
    return [(dy, b, _c(col)) for dy, b, col in g["shadow"]]


def paint_surface(qp: QPainter, r: QRectF, radius: float, p: dict, variant: str = "secondary", *,
                  hover: bool = False, down: bool = False, enabled: bool = True, key: bool = False) -> None:
    """Fill + specular + inner border + outline of one capsule (button, keycap, popup, nav bar)."""
    g = tokens.GLASS[p["dark"]]
    mat = p.get("material", "glass")
    f = tokens.PRESSED if down else (g["hover"] if hover and variant != "text" else 1.0)

    def col(v):
        q = bright(v, f)
        return q if enabled else saturate(q, tokens.DISABLED_SATURATION)

    path = capsule(r, radius)
    qp.save()
    qp.setPen(Qt.PenStyle.NoPen)
    if mat == "hc":
        hc = p["hc"]
        if variant == "text":
            pass
        else:
            face, border = (hc["hi"], hc["hi"]) if variant == "primary" else (hc["face"], hc["border"])
            qp.setBrush(_c(face))
            qp.setPen(QPen(_c(border), tokens.HC_BORDER))
            w = tokens.HC_BORDER / 2
            qp.drawRoundedRect(r.adjusted(w, w, -w, -w), radius - w, radius - w)
        qp.restore()
        return
    if variant == "text":
        if hover and enabled:
            qp.setBrush(_c(g["txt_hover"]))
            qp.drawPath(path)
        qp.restore()
        return
    if mat == "solid":
        if variant == "primary":
            qp.setBrush(col(p["pri"]))
            qp.drawPath(path)
        else:
            qp.setBrush(col(g["solid"]))
            qp.setPen(QPen(_c(g["solid_border"]), 1))
            qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), radius - .5, radius - .5)
        qp.restore()
        return
    # Fluent: flat fill, 1 px stroke, darker 1 px bottom line (the secondary only)
    if variant == "primary":
        fill = col(p["pri"])
        if hover and not down and enabled:
            fill.setAlphaF(0.9)
        outline = g["pri_outline"]
    else:
        fill = _c(p["btn_hover"]) if hover and enabled and not down and "btn_hover" in p else col(g["top"])
        outline = g["outline"]
    qp.setBrush(fill)
    qp.drawPath(path)
    qp.setBrush(Qt.BrushStyle.NoBrush)
    qp.setPen(QPen(_c(outline if enabled else g["dis_border"]), 1))
    qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), radius - .5, radius - .5)
    if variant != "primary" and enabled and not down:
        qp.setClipPath(path)
        qp.setPen(QPen(_c(g["bottom_line"] if not key else g["key_under"]), 1))
        qp.drawLine(r.left() + radius / 2, r.bottom() - .5, r.right() - radius / 2, r.bottom() - .5)
        qp.setClipping(False)
    qp.restore()


class _Chrome(QGraphicsEffect):
    """Shadow and focus ring outside the widget box (CSS box-shadow / outline-offset)."""

    MARGIN = 16

    def __init__(self, owner: "GlassBase"):
        super().__init__()
        self.owner = owner

    def boundingRectFor(self, rect: QRectF) -> QRectF:
        m = self.MARGIN
        return rect.adjusted(-m, -m, m, m)

    def draw(self, qp: QPainter) -> None:
        o = self.owner
        r = QRectF(self.sourceBoundingRect(Qt.CoordinateSystem.LogicalCoordinates))
        rad = o.radius()
        if o.p and o.isEnabled():
            qp.save()
            qp.setRenderHint(QPainter.RenderHint.Antialiasing)
            outside = QPainterPath()
            outside.addRect(r.adjusted(-self.MARGIN, -self.MARGIN, self.MARGIN, self.MARGIN))
            qp.setClipPath(outside.subtracted(capsule(r, rad)))
            qp.setPen(Qt.PenStyle.NoPen)
            for dy, blur, col in shadows(o.p, o.variant):
                steps = max(2, int(blur))
                for i in range(steps):
                    grow = blur / 2 * (i + 1) / steps
                    c = QColor(col)
                    c.setAlphaF(col.alphaF() / steps * 1.6)
                    qp.setBrush(c)
                    qp.drawRoundedRect(r.translated(0, dy).adjusted(-grow, -grow, grow, grow), rad + grow, rad + grow)
            qp.restore()
        if o.p and o.kbd_focus and o.isEnabled():
            qp.save()
            qp.setRenderHint(QPainter.RenderHint.Antialiasing)
            g = tokens.GLASS[o.p["dark"]]
            ring = _c(o.p["hc"]["hot"]) if o.p.get("material") == "hc" else with_alpha(o.p["t1"], g["ring_a"])
            w, off = tokens.RING_W, tokens.RING_OFFSET
            qp.setPen(QPen(ring, w))
            qp.setBrush(Qt.BrushStyle.NoBrush)
            d = off + w / 2
            qp.drawRoundedRect(r.adjusted(-d, -d, d, d), rad + d, rad + d)
            qp.restore()
        qp.save()
        if o.down_scaled():
            c = r.center()
            qp.translate(c)
            qp.scale(tokens.PRESSED_SCALE, tokens.PRESSED_SCALE)
            qp.translate(-c)
        self.drawSource(qp)
        qp.restore()

class GlassBase(QAbstractButton):
    p: dict = {}
    variant = "secondary"

    def __init__(self):
        super().__init__()
        self.kbd_focus = False
        self._hover = False
        self._chrome = _Chrome(self)
        self.setGraphicsEffect(self._chrome)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update()

    def radius(self) -> float:
        return tokens.BTN_RADIUS

    def down_scaled(self) -> bool:
        return self.isDown() and self.isEnabled()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def focusInEvent(self, e):
        self.kbd_focus = e.reason() in _KBD_REASONS
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.kbd_focus = False
        self.update()
        super().focusOutEvent(e)

    def text_color(self) -> QColor:
        p = self.p
        if p.get("material") == "hc":
            hc = p["hc"]
            return _c(hc["hi_text"] if self.variant == "primary" else hc["hot"] if self.variant == "text" else hc["text"])
        if self.variant == "primary":
            return _c(p.get("pri_text") or tokens.GLASS[p["dark"]]["pri_text"])
        if self.variant == "text":
            return _c(p["acctxt"])
        return _c(p["t1"])


class GlassButton(GlassBase):
    """32 px, radius 4, padding 0 12, 14 px regular, width = content (never fixed)."""

    def __init__(self, text: str, variant: str = "secondary", glyph: Optional[str] = None,
                 trailing_glyph: Optional[str] = None, primary: bool = False):
        super().__init__()
        self.variant = "primary" if primary else variant
        self.glyph, self.trailing_glyph = glyph, trailing_glyph
        self.setText(text)
        self.setFont(style.font(tokens.BTN_FONT))
        self.setFixedHeight(tokens.BTN_H)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(text)

    @property
    def primary(self) -> bool:
        return self.variant == "primary"

    def content_width(self) -> int:
        w = self.fontMetrics().horizontalAdvance(self.text())
        for gl in (self.glyph, self.trailing_glyph):
            if gl:
                w += tokens.BTN_ICON + tokens.BTN_ICON_GAP
        return w

    def sizeHint(self):
        return QSize(self.content_width() + 2 * tokens.BTN_PAD, tokens.BTN_H)

    def minimumSizeHint(self):
        return self.sizeHint()

    def setText(self, text: str) -> None:
        super().setText(text)
        self.updateGeometry()

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            qp.setOpacity(tokens.DISABLED_OPACITY)
        r = QRectF(self.rect())
        paint_surface(qp, r, self.radius(), self.p, self.variant, hover=self._hover and self.isEnabled(),
                      down=self.down_scaled(), enabled=self.isEnabled())
        color = self.text_color()
        if not self.isEnabled():
            color = saturate(color, tokens.DISABLED_SATURATION)
        x = (r.width() - self.content_width()) / 2
        qp.setPen(color)
        if self.glyph:
            qp.setFont(style.icon_font(13))
            qp.drawText(QRectF(x, (r.height() - tokens.BTN_ICON) / 2, tokens.BTN_ICON, tokens.BTN_ICON),
                        Qt.AlignmentFlag.AlignCenter, tokens.GLYPH[self.glyph])
            x += tokens.BTN_ICON + tokens.BTN_ICON_GAP
        f = self.font()
        if self.p.get("material") == "hc" and self.variant == "text":
            f.setUnderline(True)
        qp.setFont(f)
        tw = self.fontMetrics().horizontalAdvance(self.text())
        qp.drawText(QRectF(x, 0, tw + 1, r.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    self.text())
        if self.trailing_glyph:
            x += tw + tokens.BTN_ICON_GAP
            qp.setFont(style.icon_font(9))
            qp.drawText(QRectF(x, (r.height() - tokens.BTN_ICON) / 2, tokens.BTN_ICON, tokens.BTN_ICON),
                        Qt.AlignmentFlag.AlignCenter, tokens.GLYPH[self.trailing_glyph])


class GlassKeycaps(QWidget):
    """Shortcut as keycaps: 22 px, min width 22, padding 0 6, radius 4, 12 px, gap 4."""

    def __init__(self, keys: Sequence[str]):
        super().__init__()
        self.p: dict = {}
        self.keys = list(keys)
        self.setFont(style.font(tokens.KEY_FONT))
        fm = self.fontMetrics()
        self.widths = [max(tokens.KEY_MIN_W, fm.horizontalAdvance(k) + 2 * tokens.KEY_PAD) for k in self.keys]
        self.setFixedSize(sum(self.widths) + tokens.KEY_GAP * (len(self.keys) - 1), tokens.KEY_H)

    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update()

    def key_rects(self):
        x = 0
        for w in self.widths:
            yield QRectF(x, 0, w, tokens.KEY_H)
            x += w + tokens.KEY_GAP

    def paintEvent(self, _e):
        if not self.p:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_keycaps(qp, list(zip(self.keys, self.key_rects())), self.p, self.font())


def keycap_rects(keys: Sequence[str], x: float, y: float, font=None) -> list:
    """[(key, rect)] for keycaps laid out from (x, y): same geometry as GlassKeycaps."""
    from PySide6.QtGui import QFontMetrics

    fm = QFontMetrics(font or style.font(tokens.KEY_FONT))
    out = []
    for k in keys:
        w = max(tokens.KEY_MIN_W, fm.horizontalAdvance(k) + 2 * tokens.KEY_PAD)
        out.append((k, QRectF(x, y, w, tokens.KEY_H)))
        x += w + tokens.KEY_GAP
    return out


def paint_keycaps(qp: QPainter, caps: list, p: dict, font=None) -> None:
    """Paint [(key, rect)] keycaps in the glass material (solid colors in high contrast)."""
    qp.save()
    qp.setFont(font or style.font(tokens.KEY_FONT))
    hc = p.get("material") == "hc"
    for k, r in caps:
        if hc:
            h = p["hc"]
            qp.setPen(QPen(_c(h["border"]), 1))
            qp.setBrush(_c(h["face"]))
            qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), tokens.KEY_RADIUS, tokens.KEY_RADIUS)
            qp.setPen(_c(h["text"]))
        else:
            qp.setPen(QPen(_c(p["kbd_b"]), 1))
            qp.setBrush(_c(p["kbd"]))
            qp.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), tokens.KEY_RADIUS - .5, tokens.KEY_RADIUS - .5)
            qp.setPen(_c(p["t1"]))
        qp.drawText(r, Qt.AlignmentFlag.AlignCenter, k)
    qp.restore()


def paint_nav(qp: QPainter, r: QRectF, p: dict) -> None:
    """Back/forward bar: same material, 34 px."""
    paint_surface(qp, r, r.height() / 2, p, "secondary")

