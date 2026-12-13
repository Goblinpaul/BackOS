"""WindowsOS 1.1: the capture's visible shell on the PC, the Mac's look (direction 22/11 04:49).

One frameless overlay per screen shows the frozen frame; on the screen holding the selection float
the two bars of the approved Mac design: the capture HUD (as macOS's Shift-Cmd-5: close, Screen,
Window, Area, Text, Options, Capture) at the bottom centre, and the Markup bar (pen, rectangle,
ellipse, line, arrow, text, pixelate, eyedropper, colour, undo/redo, copy, pin, save, OK) above
the selection. Everything is painted here with QPainter over the frozen frame, so the "glass" is a
real blur of what lies under the bar, tinted as the mockups (win-captura-{light,dark}.png).

Platform adaptations only: Segoe UI Variable instead of SF, Segoe Fluent Icons (installed with
Windows 11, loaded from the system, never shipped) instead of SF Symbols, Ctrl/Alt/Enter/Del keys,
and the system's own accent colour. No brand colour, face or border (SINAL is off).

The model is screenshot_session.Session; the drawing is core.annotation.Drawing; the pixels are
screenshot_paint. Nothing here reads the desktop on its own: `open_capture` freezes the screens
only when the caller (the global shortcut, a button) asks, on the Qt thread.

API for the app (front 02): see docs/redesign/captura-win-plano.md, "Casca visual".
    controller = open_capture(history=CaptureHistory(default_root()), mode="area")
    controller.finished.connect(lambda result: ...)   # "copied", "saved", "pinned", "closed"
"""

from __future__ import annotations

import os
import threading

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (QAccessible, QAccessibleEvent, QColor, QCursor, QFont, QFontDatabase, QFontMetricsF,
                           QGuiApplication, QImage, QPainter, QPainterPath, QPalette, QPen)
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QToolTip, QWidget

from core.annotation import DEFAULT_COLOUR, PALETTE, PALETTE_NAMES, TOOL_NAMES, hex_colour
from core.i18n import N_, tr

import glass_button
import glass_tokens
import screenshot_paint
from screenshot_session import MODES, Session

# -- look -----------------------------------------------------------------------------------------

UI_FAMILIES = ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Arial")
ICON_FAMILIES = ("Segoe Fluent Icons", "Segoe MDL2 Assets")
# Fonts the system already has: loaded from C:\Windows\Fonts when Qt has not (offscreen), never copied.
SYSTEM_FONT_FILES = ("SegUIVar.ttf", "SegoeIcons.ttf", "segmdl2.ttf", "arial.ttf")

# Segoe Fluent Icons code points, the same glyphs as the approved mockups (gen/winmac.py).
GLYPHS = {"screen": "\ue7f4", "window": "\ue737", "area": "\ue7a8", "text": "\ue8e9", "pen": "\ue76d",
          "rect": "\ue739", "ellipse": "\uea3a", "line": "\ue738", "arrow": "\ue8ad", "text_tool": "\ue8d2",
          "pixelate": "\ue8b3", "dropper": "\uef3c", "undo": "\ue7a7", "redo": "\ue7a6", "copy": "\ue8c8",
          "pin": "\ue718", "save": "\ue74e", "close": "\ue711", "chevron": "\ue70d"}

# The Markup bar's order (the mockup's), not core.annotation.TOOLS's.
MARKUP_TOOLS = ("pen", "rect", "ellipse", "line", "arrow", "text", "pixelate", "dropper")
HUD_MODES = ("screen", "window", "area", "text")
MODE_NAMES = {"screen": N_("Entire screen"), "window": N_("Window"), "area": N_("Selection"),
              "text": N_("Text")}
ACTION_NAMES = {"close": N_("Close"), "options": N_("Options"), "capture": N_("Capture"), "undo": N_("Undo"),
                "redo": N_("Redo"), "copy": N_("Copy"), "pin": N_("Pin"), "save": N_("Save"), "ok": N_("OK"),
                "colour": N_("Colour")}

DIM = QColor(0, 0, 0, round(0.34 * 255))
HANDLE = 8.0
HUD_HEIGHT, HUD_BOTTOM, HUD_RADIUS = 54.0, 34.0, 16.0
MARKUP_HEIGHT, MARKUP_GAP, MARKUP_RADIUS = 40.0, 16.0, 20.0
LABEL_HEIGHT, LABEL_GAP = 20.0, 8.0  # size label: 8 px under the selection, right edges flush (SPEC alinhamento)


def _rgba(r, g, b, a):
    return QColor(r, g, b, round(a * 255))


class Look:
    """The colours of the bars for one appearance, from the mockups' tokens (winmac.css)."""

    def __init__(self, dark, accent=None, material=None, hc=None):
        self.dark = bool(dark)
        # native blue on both systems: a blue Windows accent as it is, any other gives way to
        # systemBlue (marks) and the tokens' primary pair (buttons)
        self.button_accent = glass_button.native_accent(QColor(accent) if accent is not None
                                                        else system_accent())
        self.accent = glass_button.mark_colour(self.button_accent, self.dark)
        # "glass"; "solid" with Windows' transparency effects off; "contrast" in high contrast
        self.material = material if material is not None else glass_button.system_material()
        self.hc = hc if hc is not None else (glass_button.high_contrast_colours() if self.material == "contrast"
                                             else None)
        if self.dark:
            self.glass = _rgba(34, 34, 36, 0.62)
            self.rim = _rgba(255, 255, 255, 0.12)
            self.t1, self.t2, self.t3 = _rgba(255, 255, 255, 0.88), _rgba(255, 255, 255, 0.55), _rgba(255, 255, 255, 0.32)
            self.sep = _rgba(255, 255, 255, 0.07)
            self.chosen = _rgba(255, 255, 255, 0.16)
            self.menu = _rgba(36, 36, 38, 0.86)
        else:
            self.glass = _rgba(248, 248, 250, 0.70)
            self.rim = _rgba(0, 0, 0, 0.08)
            self.t1, self.t2, self.t3 = _rgba(0, 0, 0, 0.86), _rgba(0, 0, 0, 0.50), _rgba(0, 0, 0, 0.28)
            self.sep = _rgba(0, 0, 0, 0.07)
            self.chosen = _rgba(0, 0, 0, 0.08)
            self.menu = _rgba(244, 244, 246, 0.86)
        if self.material == "contrast":  # the bars' ink and marks in the system's colours too
            text, mark = glass_button.qcolour(self.hc["text"]), glass_button.qcolour(self.hc["highlight"])
            self.t1 = self.t2 = text
            self.t3 = glass_button.qcolour(self.hc["text"], 0.6)
            self.sep = self.rim = text
            self.chosen = self.accent = mark


def system_dark():
    hints = QGuiApplication.styleHints()
    try:
        return hints.colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:  # Qt < 6.5
        return QGuiApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


def system_accent():
    """The Windows accent colour (Settings > Personalisation > Colours) when it is a blue, else None."""
    return glass_button.system_accent()


def ensure_system_fonts(folder=None):
    """Makes Segoe UI Variable and Segoe Fluent Icons known to Qt when it has not found them (the
    offscreen platform sees no font). Only files already in the system's font folder; nothing copied."""
    families = set(QFontDatabase.families())
    if any(f in families for f in ICON_FAMILIES) and any(f in families for f in UI_FAMILIES):
        return
    folder = folder or os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for name in SYSTEM_FONT_FILES:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


def ui_font(pixels, weight=QFont.Weight.Normal):
    font = QFont()
    font.setFamilies(list(UI_FAMILIES))
    font.setPixelSize(round(pixels))
    font.setWeight(weight)
    return font


def icon_font(pixels):
    font = QFont()
    font.setFamilies(list(ICON_FAMILIES))
    font.setPixelSize(round(pixels))
    return font


def blurred(image, rect, ratio):
    """What lies under `rect` (view points) of a frozen frame, softly blurred: the bars' glass."""
    x, y, w, h = rect.x() * ratio, rect.y() * ratio, rect.width() * ratio, rect.height() * ratio
    piece = image.copy(round(x), round(y), max(1, round(w)), max(1, round(h)))
    if piece.isNull():
        return None
    small = piece.scaled(max(1, piece.width() // 14), max(1, piece.height() // 14),
                         Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return small.scaled(piece.width(), piece.height(), Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)


# -- bars as data (laid out, hit-tested and painted here; tested without a screen) -----------------

class Button:
    __slots__ = ("id", "rect", "kind", "label", "glyph", "glyph_size", "radius", "on", "enabled", "tip")

    def __init__(self, id, rect, kind, label="", glyph="", glyph_size=16.0, radius=8.0, on=False, enabled=True,
                 tip=""):
        self.id, self.rect, self.kind, self.label, self.glyph = id, rect, kind, label, glyph
        self.glyph_size, self.radius, self.on, self.enabled, self.tip = glyph_size, radius, on, enabled, tip


def _row(items, left, top, height):
    """Places (id, kind, width, extra) left to right from `left`; returns (buttons, right edge)."""
    buttons, x = [], left
    for id, kind, width, margin, extra in items:
        x += margin[0]
        h = extra.pop("h", height)
        buttons.append(Button(id, QRectF(x, top + (height - h) / 2, width, h), kind, **extra))
        x += width + margin[1]
    return buttons, x


def _gap(items, gap):
    """Adds the bar's `gap` between items (CSS flex gap)."""
    spaced = []
    for i, (id, kind, width, margin, extra) in enumerate(items):
        spaced.append((id, kind, width, (margin[0] + (gap if i else 0), margin[1]), extra))
    return spaced


def text_width(text, font):
    return QFontMetricsF(font).horizontalAdvance(text)


def hud_layout(view_size, mode):
    """The capture HUD at the bottom centre of a screen of `view_size` points: (bar rect, buttons)."""
    options = tr(ACTION_NAMES["options"])
    capture = tr(ACTION_NAMES["capture"])
    items = [("close", "icon", 34.0, (0, 0), dict(h=34.0, glyph=GLYPHS["close"], glyph_size=13.0,
                                                   tip=ACTION_NAMES["close"])),
             ("sep", "sep", 0.5, (4, 4), dict(h=28.0))]
    for m in HUD_MODES:
        items.append(("mode:" + m, "mode", 42.0, (0, 0), dict(h=38.0, glyph=GLYPHS[m], glyph_size=22.0,
                                                               radius=9.0, on=(m == mode), tip=MODE_NAMES[m])))
    items += [("sep", "sep", 0.5, (4, 4), dict(h=28.0)),
              # GlassButton: Options text-only with its chevron, Capture primary (SPEC botoes de vidro)
              ("options", "text", glass_button.button_width(options, trailing=True), (0, 0),
               dict(h=glass_tokens.HEIGHT, label=options, glyph=GLYPHS["chevron"],
                    glyph_size=glass_tokens.TRAILING_GLYPH, radius=glass_tokens.RADIUS)),
              ("capture", "primary", glass_button.button_width(capture), (4, 0),
               dict(h=glass_tokens.HEIGHT, label=capture, radius=glass_tokens.RADIUS))]
    items = _gap(items, 4.0)
    _probe, width = _row([(i, k, w, m, dict(e)) for i, k, w, m, e in items], 0.0, 0.0, HUD_HEIGHT)
    width += 20.0  # padding 0 10px
    left = (view_size[0] - width) / 2
    top = view_size[1] - HUD_BOTTOM - HUD_HEIGHT
    buttons, _right = _row(items, left + 10.0, top, HUD_HEIGHT)
    return QRectF(left, top, width, HUD_HEIGHT), buttons


def markup_layout(view_size, selection, tool, can_undo, can_redo, colour_index):
    """The Markup bar centred above the selection (below it, or inside, when there is no room)."""
    ok = tr(ACTION_NAMES["ok"])
    items = []
    for t in MARKUP_TOOLS:
        glyph = GLYPHS["text_tool" if t == "text" else t]
        items.append(("tool:" + t, "tool", 30.0, (0, 0), dict(h=28.0, glyph=glyph, glyph_size=16.0, on=(t == tool),
                                                               tip=TOOL_NAMES[t])))
    items += [("sep", "sep", 0.5, (4, 4), dict(h=20.0)),
              ("colour", "swatch", 20.0, (6, 6), dict(h=20.0, radius=10.0, tip=PALETTE_NAMES[colour_index])),
              ("sep", "sep", 0.5, (4, 4), dict(h=20.0)),
              ("undo", "icon", 30.0, (0, 0), dict(glyph=GLYPHS["undo"], glyph_size=15.0, enabled=can_undo,
                                                 tip=ACTION_NAMES["undo"])),
              ("redo", "icon", 30.0, (0, 0), dict(glyph=GLYPHS["redo"], glyph_size=15.0, enabled=can_redo,
                                                 tip=ACTION_NAMES["redo"])),
              ("sep", "sep", 0.5, (4, 4), dict(h=20.0))]
    for a in ("copy", "pin", "save"):
        items.append((a, "icon", 30.0, (0, 0), dict(glyph=GLYPHS[a], glyph_size=15.0, tip=ACTION_NAMES[a])))
    items.append(("ok", "primary", glass_button.button_width(ok), (4, 0),
                  dict(h=glass_tokens.HEIGHT, label=ok, radius=glass_tokens.RADIUS)))
    items = _gap(items, 2.0)
    _probe, width = _row([(i, k, w, m, dict(e)) for i, k, w, m, e in items], 0.0, 0.0, MARKUP_HEIGHT)
    width += 12.0  # padding 0 6px
    sx, sy, sw, sh = selection
    left = min(max(sx + sw / 2 - width / 2, 8.0), max(8.0, view_size[0] - width - 8.0))
    top = sy - MARKUP_GAP - MARKUP_HEIGHT
    if top < 8.0:
        below = sy + sh + LABEL_GAP + LABEL_HEIGHT + 8.0  # under the size label
        top = below if below + MARKUP_HEIGHT < view_size[1] - HUD_BOTTOM - HUD_HEIGHT - 8.0 else sy + 8.0
    buttons, _right = _row(items, left + 6.0, top, MARKUP_HEIGHT)
    return QRectF(left, top, width, MARKUP_HEIGHT), buttons


def palette_layout(anchor, look):
    """The ten system colours in a glass strip under the swatch."""
    size, gap = 22.0, 6.0
    width = len(PALETTE) * size + (len(PALETTE) - 1) * gap + 16.0
    rect = QRectF(anchor.center().x() - width / 2, anchor.bottom() + 12.0, width, size + 16.0)
    buttons = [Button("swatch:%d" % i, QRectF(rect.x() + 8.0 + i * (size + gap), rect.y() + 8.0, size, size),
                      "swatch", radius=size / 2, tip=PALETTE_NAMES[i]) for i in range(len(PALETTE))]
    return rect, buttons


def size_label(selection, ratio):
    """What the label under the selection says: its size in device pixels."""
    return "{w} × {h} px".format(w=round(selection[2] * ratio), h=round(selection[3] * ratio))


# -- painting ---------------------------------------------------------------------------------------

def paint_glass(painter, rect, radius, frame, ratio, look):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if look.material != "glass":  # no blur, no tint: a solid bar (system colours in high contrast)
        if look.material == "contrast":
            painter.fillPath(path, glass_button.qcolour(look.hc["face"]))
            painter.setPen(QPen(glass_button.qcolour(look.hc["text"]), glass_tokens.HIGH_CONTRAST_BORDER))
        else:
            painter.fillPath(path, glass_button.qcolour(glass_tokens.COLOURS[look.dark]["bar_solid"]))
            painter.setPen(QPen(look.rim, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.restore()
        return
    for spread, alpha in ((10.0, 0.05), (5.0, 0.07), (2.0, 0.08)):  # 0 8px 30px rgba(0,0,0,.25)
        shadow = QPainterPath()
        shadow.addRoundedRect(rect.adjusted(-spread, -spread + 6, spread, spread + 6), radius + spread,
                              radius + spread)
        painter.fillPath(shadow, _rgba(0, 0, 0, alpha))
    painter.setClipPath(path)
    if frame is not None:
        soft = blurred(frame, rect, ratio)
        if soft is not None:
            painter.drawImage(rect, soft)
    painter.fillPath(path, look.glass)
    painter.setClipping(False)
    painter.setPen(QPen(look.rim, 1.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.restore()


def paint_buttons(painter, buttons, look, colour_index=DEFAULT_COLOUR, hover=None, pressed=None):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for b in buttons:
        r = b.rect
        if b.kind in glass_button.VARIANTS:  # OK, Capture, Options: the one GlassButton
            glass_button.paint_glass_button(
                painter, r, b.label, b.kind, look.dark, look.button_accent, hover=(hover == b.id and b.enabled),
                pressed=(pressed == b.id), enabled=b.enabled, material=look.material,
                trailing=b.glyph, trailing_font=icon_font(b.glyph_size), hc=look.hc,
                background=(look.glass.red(), look.glass.green(), look.glass.blue()))
            continue
        if b.kind == "sep":
            painter.fillRect(r, look.sep)
            continue
        if b.kind == "swatch":
            index = int(b.id.split(":")[1]) if ":" in b.id else colour_index
            ring = QRectF(r).adjusted(-3, -3, 3, 3)
            painter.setPen(QPen(look.t3, 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if ":" not in b.id or index == colour_index:
                painter.drawEllipse(ring)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(screenshot_paint.colour(index))
            painter.drawEllipse(r)
            continue
        fill = None
        if b.kind == "tool" and b.on:
            fill = look.accent
        elif b.kind == "mode" and b.on:
            fill = look.chosen
        elif hover == b.id and b.enabled:
            fill = look.sep
        if fill is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(r, b.radius, b.radius)
        on_accent = b.kind == "tool" and b.on
        ink = QColor(255, 255, 255) if on_accent else (look.t1 if b.enabled else look.t3)
        if on_accent and look.material == "contrast":
            ink = glass_button.qcolour(look.hc["highlight_text"])
        if b.kind == "icon" and b.id == "close":
            ink = look.t2
        painter.setPen(ink)
        if b.label:
            painter.setFont(ui_font(13, QFont.Weight.Medium))
            painter.drawText(r, Qt.AlignmentFlag.AlignCenter, b.label)
        elif b.glyph:
            painter.setFont(icon_font(b.glyph_size * 0.92))
            if b.id == "tool:line":  # the mockup's diagonal line
                painter.save()
                painter.translate(r.center())
                painter.rotate(-45)
                painter.drawText(QRectF(-r.width() / 2, -r.height() / 2, r.width(), r.height()),
                                 Qt.AlignmentFlag.AlignCenter, b.glyph)
                painter.restore()
            else:
                painter.drawText(r, Qt.AlignmentFlag.AlignCenter, b.glyph)
    painter.restore()


def button_name(button):
    """What a painted button is called for a screen reader: its tool tip, else its (translated) label."""
    return tr(button.tip) if button.tip else button.label


def paint_focus(painter, button, look):
    """The keyboard focus ring: 2 px of the accent, 2 px outside the button. Only after Tab."""
    if button.kind in glass_button.VARIANTS:  # the GlassButton's own ring: 3 px, 1 px outside
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        glass_button.paint_focus_ring(painter, button.rect, button.radius, look.dark, look.accent)
        painter.restore()
        return
    r = button.rect.adjusted(-3, -3, 3, 3)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(look.accent, 2.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(r, button.radius + 3, button.radius + 3)
    painter.restore()


def paint_selection(painter, selection, view_size):
    x, y, w, h = selection
    rect = QRectF(x, y, w, h)
    outside = QPainterPath()
    outside.addRect(QRectF(0, 0, view_size[0], view_size[1]))
    hole = QPainterPath()
    hole.addRect(rect)
    painter.fillPath(outside.subtracted(hole), DIM)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(_rgba(0, 0, 0, 0.25), 1.0))
    painter.drawRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5))
    painter.setPen(QPen(_rgba(255, 255, 255, 0.9), 1.0))
    painter.drawRect(rect.adjusted(-0.5, -0.5, 0.5, 0.5))
    painter.setPen(QPen(_rgba(0, 0, 0, 0.4), 0.5))
    painter.setBrush(QColor(255, 255, 255))
    for hx in (x, x + w / 2, x + w):
        for hy in (y, y + h / 2, y + h):
            if hx == x + w / 2 and hy == y + h / 2:
                continue
            painter.drawEllipse(QPointF(hx, hy), HANDLE / 2, HANDLE / 2)
    painter.restore()


def label_rect(selection, text, view_size):
    """The size label: right edge flush with the selection's, LABEL_GAP below it (inside when off screen)."""
    width = text_width(text, ui_font(11, QFont.Weight.DemiBold)) + 16
    x, y, w, h = selection
    below = y + h + LABEL_GAP
    top = below if below + LABEL_HEIGHT <= view_size[1] else y + h - LABEL_GAP - LABEL_HEIGHT
    return QRectF(min(max(x + w - width, 0.0), view_size[0] - width), top, width, LABEL_HEIGHT)


def paint_label(painter, selection, text, view_size):
    font = ui_font(11, QFont.Weight.DemiBold)
    rect = label_rect(selection, text, view_size)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_rgba(0, 0, 0, 0.6))
    painter.drawRoundedRect(rect, 6, 6)
    painter.setFont(font)
    painter.setPen(QColor(255, 255, 255))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()


# -- the overlay ------------------------------------------------------------------------------------

class _Bridge(QObject):
    text_read = Signal(int, str, str)


class CaptureOverlay(QWidget):
    """One screen of an open capture. Paints its frozen frame and, when it holds the HUD, the bars."""

    def __init__(self, controller, index):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.controller, self.index = controller, index
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setWindowTitle(tr("Capture"))
        self.setAccessibleName(tr("Capture"))
        frame = controller.session.frames[index]
        self.setGeometry(*[round(v) for v in frame.logical])
        self._press = None  # ("new", start) | ("adjust", before, part, origin) | ("draw",) | ("bar", id)
        self._hover_window = None
        self._hover = None
        self._field = None
        self._focus = None  # id of the bar button Tab moved to

    # geometry helpers
    @property
    def session(self):
        return self.controller.session

    def frame(self):
        return self.session.frames[self.index]

    def view_size(self):
        return self.session.view_size(self.index)

    def holds_bars(self):
        return self.controller.bar_screen() == self.index

    def bars(self):
        """(rect, buttons) of every bar shown on this screen, top-most last."""
        if not self.holds_bars():
            return []
        c, s = self.controller, self.session
        shown = [hud_layout(self.view_size(), s.mode)]
        if s.selection is not None and s.screen == self.index and s.mode != "text":
            shown.append(markup_layout(self.view_size(), s.selection, s.drawing.tool, s.drawing.can_undo(),
                                       s.drawing.can_redo(), s.drawing.colour))
            if c.palette_open:
                swatch = [b for b in shown[-1][1] if b.id == "colour"][0]
                shown.append(palette_layout(swatch.rect, c.look))
        return shown

    def button_at(self, point):
        for rect, buttons in reversed(self.bars()):
            if rect.contains(point):
                for b in buttons:
                    if b.kind != "sep" and b.rect.adjusted(-1, -1, 1, 1).contains(point):
                        return b
                return Button("bar", rect, "bar")
        return None

    # keyboard focus over the painted buttons: Tab / Shift+Tab move, Space or Enter presses
    def focusable(self):
        return [b for _rect, buttons in self.bars() for b in buttons if b.kind != "sep" and b.enabled]

    def focused_button(self):
        for b in self.focusable():
            if b.id == self._focus:
                return b
        return None

    def focusNextPrevChild(self, forward):
        if self._field is not None:
            return super().focusNextPrevChild(forward)
        buttons = self.focusable()
        if not buttons:
            return False
        ids = [b.id for b in buttons]
        if self._focus in ids:
            i = (ids.index(self._focus) + (1 if forward else -1)) % len(ids)
        else:
            i = 0 if forward else len(ids) - 1
        self.set_focus(buttons[i])
        return True

    def set_focus(self, button):
        """Moves the keyboard focus to `button` (None: back to the screen) and tells the screen reader."""
        self._focus = button.id if button is not None else None
        name = tr("Capture") if button is None else "%s: %s" % (tr("Capture"), button_name(button))
        if name != self.accessibleName():
            self.setAccessibleName(name)
            if QAccessible.isActive():
                QAccessible.updateAccessibility(QAccessibleEvent(self, QAccessible.Event.NameChanged))
                QAccessible.updateAccessibility(QAccessibleEvent(self, QAccessible.Event.Focus))
        self.update()

    def physical(self, point):
        f = self.frame()
        return f.physical[0] + point.x() * f.ratio, f.physical[1] + point.y() * f.ratio

    # painting
    def paint_into(self, painter):
        frame, look, s = self.frame(), self.controller.look, self.session
        size = self.view_size()
        painter.drawImage(QRectF(0, 0, size[0], size[1]), frame.image)
        selection = s.selection if s.screen == self.index else None
        if s.mode == "window" and self._hover_window is not None and selection is None:
            selection = self._hover_window
        if selection is not None:
            painter.save()
            painter.setClipRect(QRectF(*selection))
            shapes = s.drawing.visible() if s.selection is not None and s.screen == self.index else []
            screenshot_paint.paint_shapes(painter, shapes, frame.image, frame.ratio)
            painter.restore()
            paint_selection(painter, selection, size)
            label = self.controller.notice or size_label(selection, frame.ratio)
            paint_label(painter, selection, label, size)
        else:
            painter.fillRect(QRectF(0, 0, size[0], size[1]), DIM)
        for rect, buttons in self.bars():
            paint_glass(painter, rect, MARKUP_RADIUS if rect.height() == MARKUP_HEIGHT else HUD_RADIUS,
                        frame.image, frame.ratio, look)
            pressed = self._press[1] if self._press and self._press[0] == "bar" else None
            paint_buttons(painter, buttons, look, s.drawing.colour, self._hover, pressed)
        focus = self.focused_button()
        if focus is not None:
            paint_focus(painter, focus, look)

    def paintEvent(self, _event):
        painter = QPainter(self)
        self.paint_into(painter)
        painter.end()

    def render_image(self):
        """This overlay as an image at the frame's resolution, painted without a screen (tests, shots)."""
        frame = self.frame()
        image = QImage(frame.image.width(), frame.image.height(), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor(0, 0, 0))
        painter = QPainter(image)
        painter.scale(frame.ratio, frame.ratio)
        self.paint_into(painter)
        painter.end()
        return image

    # mouse
    def mousePressEvent(self, event):
        point = event.position()
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._focus is not None:
            self.set_focus(None)
        self._finish_field()
        button = self.button_at(point)
        if button is not None:
            self._press = ("bar", button.id)
            return
        self.controller.palette_open = False
        s, p = self.session, (point.x(), point.y())
        if s.mode == "screen":
            s.select_screen(self.index)
            self.controller.changed()
            return
        if s.mode == "window":
            s.select_window(self.physical(point))
            self._hover_window = None
            self.controller.changed()
            return
        tool = s.drawing.tool
        if s.selection is not None and s.screen == self.index and tool is not None:
            from core.annotation import inside
            if inside(s.selection, p):
                if tool == "dropper":
                    self.controller.dropper(p)
                elif tool == "text":
                    self._open_field(point)
                else:
                    s.drawing.begin(p)
                    self._press = ("draw",)
                self.update()
                return
        part = s.part_at(p) if s.screen == self.index else None
        if part is not None:
            self._press = ("adjust", s.selection, part, p)
        else:
            self._press = ("new", p)

    def mouseMoveEvent(self, event):
        point, s = event.position(), self.session
        p = (point.x(), point.y())
        if self._press is None:
            hovered = self.button_at(point)
            hover = hovered.id if hovered is not None else None
            if s.mode == "window" and s.selection is None:
                window = s.window_under(self.physical(point))
                from screenshot_session import physical_to_local
                placed = physical_to_local(s.frames, window["rect"]) if window else None
                self._hover_window = placed[1] if placed and placed[0] == self.index else None
            if hover != self._hover or s.mode == "window":
                self._hover = hover
                self.update()
            return
        kind = self._press[0]
        if kind == "new":
            if s.select_area(self.index, self._press[1], p):
                self.controller.changed()
        elif kind == "adjust":
            if s.adjust(self._press[1], self._press[2], self._press[3], p):
                self.controller.changed()
        elif kind == "draw":
            s.drawing.drag(p, bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            self.update()

    def mouseReleaseEvent(self, event):
        press, self._press = self._press, None
        if press is None:
            return
        if press[0] == "bar":
            button = self.button_at(event.position())
            if button is not None and button.id == press[1]:
                self.controller.press(button.id, self.mapToGlobal(button.rect.bottomLeft().toPoint()))
            return
        if press[0] == "draw":
            self.session.drawing.finish()
            self.controller.changed()
            return
        if self.session.mode == "text" and self.session.selection is not None:
            self.controller.read_text()
        self.controller.changed()

    def event(self, event):
        if event.type() == event.Type.ToolTip:
            button = self.button_at(event.position() if hasattr(event, "position") else QPointF(event.pos()))
            if button is not None and button.tip:
                QToolTip.showText(event.globalPos(), tr(button.tip), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)

    # text tool
    def _open_field(self, point):
        s = self.session
        s.drawing.begin((point.x(), point.y()))
        field = QLineEdit(self)
        font = screenshot_paint.text_font(s.drawing.width)
        field.setFont(font)
        field.setFrame(False)
        colour = screenshot_paint.colour(s.drawing.colour)
        field.setStyleSheet("background: transparent; color: %s;" % colour.name())
        field.move(round(point.x()), round(point.y()))
        field.resize(max(120, round(s.selection[0] + s.selection[2] - point.x())), round(font.pixelSize() * 1.4))
        field.returnPressed.connect(self._finish_field)
        field.installEventFilter(self)
        field.show()
        field.setFocus()
        self._field = field

    def _finish_field(self, keep=True):
        field, self._field = self._field, None
        if field is None:
            return
        if keep:
            self.session.drawing.finish(field.text())
        else:
            self.session.drawing.cancel()
        field.deleteLater()
        self.setFocus()
        self.controller.changed()

    def eventFilter(self, watched, event):
        if watched is self._field and event.type() == event.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self._finish_field(keep=False)  # Esc drops the line first; a second Esc closes
            return True
        return super().eventFilter(watched, event)

    # keys
    def keyPressEvent(self, event):
        mods = event.modifiers()
        focus = self.focused_button() if self._field is None else None
        plain = not mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        if focus is not None and plain and event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.controller.press(focus.id, self.mapToGlobal(focus.rect.bottomLeft().toPoint()))
            return
        names = {Qt.Key.Key_Escape: "escape", Qt.Key.Key_Return: "return", Qt.Key.Key_Enter: "enter"}
        key = names.get(event.key())
        if key is None and Qt.Key.Key_A <= event.key() <= Qt.Key.Key_Z:
            key = chr(event.key()).lower()
        if key is None:
            return super().keyPressEvent(event)
        from capture_keys_win import editor_action
        action = editor_action(key, ctrl=bool(mods & Qt.KeyboardModifier.ControlModifier),
                               shift=bool(mods & Qt.KeyboardModifier.ShiftModifier),
                               alt=bool(mods & Qt.KeyboardModifier.AltModifier), typing=self._field is not None,
                               has_selection=self.session.selection is not None)
        if action is None:
            return super().keyPressEvent(event)
        self.controller.act(action)


# -- the controller ---------------------------------------------------------------------------------

class PinnedCapture(QWidget):
    """A capture pinned over the screen: frameless, on top, dragged by its body, Esc or double-click closes."""

    def __init__(self, pin):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowTitle(tr("Pinned capture"))
        self.image = pin["image"]
        self.image.setDevicePixelRatio(pin["ratio"])
        self.setGeometry(round(pin["position"][0]), round(pin["position"][1]), round(pin["size"][0]),
                         round(pin["size"][1]))
        self._grab = None

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.drawImage(QRectF(0, 0, self.width(), self.height()), self.image)
        painter.end()

    def mousePressEvent(self, event):
        self._grab = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            self.move(event.globalPosition().toPoint() - self._grab)

    def mouseReleaseEvent(self, _event):
        self._grab = None

    def mouseDoubleClickEvent(self, _event):
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def closeEvent(self, event):
        if self in _open:  # let the image go with the window
            _open.remove(self)
        super().closeEvent(event)


_open = []  # the open captures and pins, kept alive until closed


class CaptureController(QObject):
    """One open capture: the session, its overlays and what the bars do. `finished(result)` fires
    once with "copied", "saved", "pinned" or "closed"."""

    finished = Signal(str)

    def __init__(self, session, history=None, clipboard=None, dark=None, accent=None, recognise=None):
        super().__init__()
        ensure_system_fonts()
        self.session, self.history, self.clipboard, self.recognise = session, history, clipboard, recognise
        self.look = Look(system_dark() if dark is None else dark, accent)
        self.palette_open = False
        self.notice = ""
        self.result = None
        self.pinned = []
        self._reading = 0
        self._bridge = _Bridge()
        self._bridge.text_read.connect(self._text_read)
        self.overlays = [CaptureOverlay(self, i) for i in range(len(session.frames))]

    def show(self):
        for overlay in self.overlays:
            overlay.show()
            overlay.raise_()
        screen = self.bar_screen()
        self.overlays[screen].activateWindow()
        self.overlays[screen].setFocus()
        if self not in _open:
            _open.append(self)
        return self

    def bar_screen(self):
        """The screen holding the bars: the selection's, else the one under the pointer, else the first."""
        if self.session.selection is not None:
            return self.session.screen
        pos = QCursor.pos()
        for i, f in enumerate(self.session.frames):
            x, y, w, h = f.logical
            if x <= pos.x() < x + w and y <= pos.y() < y + h:
                return i
        return 0

    def changed(self):
        self.notice = ""
        for overlay in self.overlays:
            overlay.update()

    # what a button does
    def press(self, id, anchor=None):
        s = self.session
        if id.startswith("mode:"):
            s.set_mode(id[5:])
            if s.mode == "screen":
                s.select_screen(self.bar_screen())
            self.changed()
        elif id.startswith("tool:"):
            tool = id[5:]
            if tool not in MARKUP_TOOLS:
                raise ValueError("unknown markup tool %r" % (tool,))  # else the next click would fail
            s.drawing.tool = None if s.drawing.tool == tool else tool
            self.palette_open = False
            self.changed()
        elif id.startswith("swatch:"):
            s.drawing.colour = int(id[7:])
            self.palette_open = False
            self.changed()
        elif id == "colour":
            self.palette_open = not self.palette_open
            self.changed()
        elif id == "options":
            self.options_menu(anchor)
        elif id in ("capture", "ok"):
            self.act("save" if self.history is not None else "copy_close")
        elif id == "copy":
            self.act("copy_close")
        elif id == "save":
            self.act("save" if self.history is not None else "save_as")
        elif id == "pin":
            self.act("pin")
        elif id in ("undo", "redo", "close"):
            self.act(id)

    def act(self, action):
        """An editor action (capture_keys_win.editor_action's, or pin / save_as / read_text)."""
        s = self.session
        if action == "pin":
            pin = s.pin()
            if pin is None:
                return False
            window = PinnedCapture(pin)
            window.show()
            _open.append(window)
            self.pinned.append(window)
            return self._finish("pinned")
        if action == "save_as":
            return self.save_as()
        if action == "read_text":
            return self.read_text()
        done, close = s.perform(action, history=self.history, clipboard=self.clipboard)
        if close:
            return self._finish({"close": "closed", "copy_close": "copied", "save": "saved"}[action])
        self.changed()
        return done

    def save_as(self, path=None):
        if path is None:
            from PySide6.QtWidgets import QFileDialog
            path, _filter = QFileDialog.getSaveFileName(self.overlays[self.bar_screen()], tr("Save capture as"),
                                                        "", tr("PNG image (*.png)"))
        if not path:
            return False
        if self.session.save_as(path):
            return self._finish("saved")
        return False

    def dropper(self, point):
        value = self.session.pick_colour(point)
        if value:
            (self.clipboard or QGuiApplication.clipboard()).setText(value)
            self.notice = tr("{colour} copied").format(colour=value)
            for overlay in self.overlays:
                overlay.update()
        return value

    def read_text(self):
        """Text mode: the selection read by Windows OCR off the Qt thread; the text is then copied."""
        s = self.session
        if s.selection is None:
            return False
        self.notice = tr("Reading text…")
        for overlay in self.overlays:
            overlay.update()
        recognise = self.recognise
        if recognise is None:
            from ocr_win import recognise
        self._reading += 1
        ticket = self._reading
        # the crop is made here, on the Qt thread; the worker only reads that copy, never the session
        crop = screenshot_paint.render(s.frame.image, s.selection, [], s.frame.ratio)

        def work():
            try:
                status, text = recognise(crop, None)
            except Exception:  # noqa: BLE001 - a broken reader must not leave "Reading text…" forever
                status, text = "failed", ""
            self._bridge.text_read.emit(ticket, status, text)

        threading.Thread(target=work, daemon=True).start()
        return True

    def _text_read(self, ticket, status, text):
        if self.result is not None or ticket != self._reading:
            return  # closed meanwhile, or a newer read is on its way
        self.session.text = text if status == "ok" else ""  # as Session.read_text: never an older selection's
        if status == "ok" and text:
            (self.clipboard or QGuiApplication.clipboard()).setText(text)
            self._finish("copied")
            return
        self.notice = tr("No text found") if status == "ok" else tr("Text could not be read")
        for overlay in self.overlays:
            overlay.update()

    def options_menu(self, anchor=None):
        menu = QMenu(self.overlays[self.bar_screen()])
        menu.addAction(tr("Save as…"), lambda: self.act("save_as"))
        read = menu.addAction(tr("Read text"), lambda: self.act("read_text"))
        read.setEnabled(self.session.selection is not None)
        menu.popup(anchor if anchor is not None else QCursor.pos())
        return menu

    def _finish(self, result):
        if self.result is not None:
            return True
        self.result = result
        for overlay in self.overlays:
            overlay.close()
        if self in _open:
            _open.remove(self)
        self.finished.emit(result)
        return True

    def close(self):
        return self.act("close")


def open_capture(history=None, mode="area", frames=None, windows=None, clipboard=None, dark=None, accent=None,
                 recognise=None, show=True):
    """Opens a capture on the Qt thread: freezes every screen NOW (call it only on the user's action:
    the global shortcut or a button), lists the windows at the same instant and shows the overlays.
    Tests pass synthetic `frames`/`windows` and `show=False`. Returns the CaptureController."""
    app = QApplication.instance()
    if app is None or QThread.currentThread() is not app.thread():
        raise RuntimeError("open_capture must run on the Qt thread (queue it from the hotkey hook)")
    if mode not in MODES:
        raise ValueError("mode must be one of %r" % (MODES,))
    if show:
        for open_one in _open:
            if isinstance(open_one, CaptureController) and open_one.result is None:
                return open_one.show()  # a second shortcut never freezes the screens with the overlays up
    if frames is None:
        from screenshot_session import freeze
        frames = freeze()
    if windows is None:
        try:
            from window_list_win import windows as list_windows
            windows = list_windows(own_pid=os.getpid())
        except (ImportError, OSError):
            windows = []
    session = Session(frames, windows, mode)
    controller = CaptureController(session, history=history, clipboard=clipboard, dark=dark, accent=accent,
                                   recognise=recognise)
    if mode == "screen":
        session.select_screen(controller.bar_screen())
    return controller.show() if show else controller


__all__ = ["open_capture", "CaptureController", "CaptureOverlay", "PinnedCapture", "Look", "hud_layout",
           "markup_layout", "palette_layout", "size_label", "ensure_system_fonts", "GLYPHS", "MARKUP_TOOLS",
           "HUD_MODES"]
