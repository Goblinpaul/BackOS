"""WindowsOS 1.1: the one glass button of the PC (SPEC-NATIVO, "Botoes de vidro padronizados").

Three variants (primary: glass tinted with the accent; secondary: neutral glass; text: no fill,
accent text) and the keycap of the shortcuts, painted with QPainter from glass_tokens only:
gradient, 1 px specular highlight on top, 0.5 px inner light border, 0.5 px outline, soft shadow.
Over content (the capture's HUD and Markup) the caller passes the blurred backdrop to lay under it.

Three materials, chosen from the system and never forced: "glass"; "solid" when Windows'
transparency effects are off (EnableTransparency = 0); "contrast" in high contrast, which takes the
system colours (ButtonFace/ButtonText with a 2 px border, Highlight for the primary, HotTrack
underlined for text).

`paint_glass_button` and `paint_keycap` serve painted surfaces (the capture); `GlassButton` is the
same thing as a QAbstractButton for the app's windows (front 02). Reading the registry and
SystemParametersInfo is read only.
"""

from __future__ import annotations

import colorsys
import sys

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QLinearGradient, QPainter, QPainterPath, \
    QPalette, QPen
from PySide6.QtWidgets import QAbstractButton

import glass_tokens as T

VARIANTS = ("primary", "secondary", "text")
MATERIALS = ("glass", "solid", "contrast")


# -- colour arithmetic --------------------------------------------------------------------------------

def _rgb(value):
    if value is None:
        return None
    if isinstance(value, QColor):
        return value.red(), value.green(), value.blue()
    return tuple(value[:3])


def qcolour(value, alpha=None):
    r, g, b = _rgb(value)
    a = alpha if alpha is not None else (value[3] if not isinstance(value, QColor) and len(value) > 3 else 1.0)
    return QColor(r, g, b, round(max(0.0, min(1.0, a)) * 255))


def luminance(rgb):
    def channel(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(rgb)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    """The WCAG contrast ratio of two opaque colours."""
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _scale(rgb, factor):
    return tuple(max(0, min(255, round(c * factor))) for c in _rgb(rgb))


def _mix(rgb, other, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(_rgb(rgb), _rgb(other)))


def _desaturate(rgb, saturation):
    r, g, b = _rgb(rgb)
    grey = 0.299 * r + 0.587 * g + 0.114 * b
    return tuple(round(grey + (c - grey) * saturation) for c in (r, g, b))


def is_blue(colour):
    """True for a blue the app may follow: HSL hue 200..230 degrees and saturation >= 50 %."""
    rgb = _rgb(colour)
    if rgb is None:
        return False
    hue, _light, saturation = colorsys.rgb_to_hls(*(c / 255.0 for c in rgb))
    low, high = T.BLUE_HUE
    return low <= hue * 360.0 <= high and saturation >= T.BLUE_MIN_SATURATION


def native_accent(accent):
    """The accent if it is a blue, else None (the tokens' native blue takes its place)."""
    return accent if accent is not None and is_blue(accent) else None


def mark_colour(accent, dark):
    """The colour of marks (selection outline, active tool, focus): a blue system accent as it is,
    else systemBlue (the tokens' "focus", light and dark)."""
    blue = native_accent(accent)
    return qcolour(blue if blue is not None else T.COLOURS[dark]["focus"], 1.0)


def primary_colours(accent, dark):
    """The primary's gradient (top, bottom). The tokens' blue pair when no blue accent is given;
    else the system's blue, darkened until white text passes AA (SPEC: "escureca o tom ate passar")."""
    pair = T.COLOURS[dark]["primary"]
    accent = native_accent(accent)
    if accent is None:
        return pair
    top = _rgb(accent)
    for _ in range(40):
        if contrast(top, (255, 255, 255)) >= T.AA:
            break
        top = _scale(top, 0.95)
    ratio = sum(pair[1]) / float(sum(pair[0]))  # the mockup's step from the top to the bottom
    return top, _scale(top, ratio)


def text_only_colour(accent, dark, background=None):
    """The text-only button's ink: the accent, darkened (light) or lightened (dark) to AA."""
    tokens = T.COLOURS[dark]
    accent = native_accent(accent)
    if accent is None:
        return tokens["text_only"]
    ground = _rgb(background) if background is not None else tokens["card"]
    ink = _rgb(accent)
    for _ in range(40):
        if contrast(ink, ground) >= T.AA:
            break
        ink = _mix(ink, (255, 255, 255), 0.12) if dark else _scale(ink, 0.92)
    return ink


# -- the system ----------------------------------------------------------------------------------------

def _transparency_off():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        try:
            value, _kind = winreg.QueryValueEx(key, "EnableTransparency")
        finally:
            winreg.CloseKey(key)
        return int(value) == 0
    except (OSError, ValueError):
        return False


def _high_contrast_on():
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class HIGHCONTRASTW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwFlags", wintypes.DWORD), ("lpszDefaultScheme", wintypes.LPWSTR)]

    info = HIGHCONTRASTW()
    info.cbSize = ctypes.sizeof(HIGHCONTRASTW)
    SPI_GETHIGHCONTRAST, HCF_HIGHCONTRASTON = 0x0042, 0x1
    try:
        ok = ctypes.windll.user32.SystemParametersInfoW(SPI_GETHIGHCONTRAST, info.cbSize, ctypes.byref(info), 0)
    except (AttributeError, OSError):
        return False
    return bool(ok) and bool(info.dwFlags & HCF_HIGHCONTRASTON)


def system_material():
    """ "contrast" in high contrast, "solid" with transparency effects off, else "glass"."""
    if _high_contrast_on():
        return "contrast"
    if _transparency_off():
        return "solid"
    return "glass"


def high_contrast_colours():
    """The high contrast theme's colours from GetSysColor; the default theme's off Windows."""
    colours = dict(T.HIGH_CONTRAST_FALLBACK)
    if sys.platform == "win32":
        import ctypes
        try:
            for name, index in T.SYSCOLOR.items():
                ref = ctypes.windll.user32.GetSysColor(index)
                colours[name] = (ref & 0xFF, (ref >> 8) & 0xFF, (ref >> 16) & 0xFF)
        except (AttributeError, OSError):
            return dict(T.HIGH_CONTRAST_FALLBACK)
    return colours


def system_accent():
    """The Windows accent when it is a blue; None otherwise (the native blue of the tokens)."""
    palette = QGuiApplication.palette()
    role = getattr(QPalette.ColorRole, "Accent", QPalette.ColorRole.Highlight)
    return native_accent(QColor(palette.color(role)))


def system_dark():
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:
        return QGuiApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


# -- geometry ------------------------------------------------------------------------------------------

def button_font():
    font = QFont()
    font.setFamilies(list(T.FONT_FAMILIES))
    font.setPixelSize(T.FONT_PX)
    font.setWeight(QFont.Weight(T.FONT_WEIGHT))
    # Segoe UI Variable has no named Medium: without the axis, 500 falls to Regular (MEDIDO 22/11).
    if hasattr(font, "setVariableAxis"):
        font.setVariableAxis(QFont.Tag("wght"), float(T.FONT_WEIGHT))
    return font


def keycap_font():
    font = button_font()
    font.setPixelSize(T.KEY_FONT_PX)
    return font


def button_width(label, trailing=False, icon=False):
    """The width the content asks for: never fixed, so a longer translation grows the button."""
    width = T.PADDING * 2 + QFontMetricsF(button_font()).horizontalAdvance(label)
    if icon:
        width += T.ICON + T.ICON_GAP
    if trailing:
        width += T.ICON_GAP + T.TRAILING_GLYPH
    return width


def keycap_width(text):
    return max(T.KEY_MIN_WIDTH, T.KEY_PADDING * 2 + QFontMetricsF(keycap_font()).horizontalAdvance(text))


def footer_buttons(card, widths):
    """Actions under a list as the card's last row: right aligned, the last button's right edge at
    card - 12, its bottom at card - 12, 8 px between buttons. Returns their rects, left to right."""
    right = card.right() - T.FOOTER_INSET
    top = card.bottom() - T.FOOTER_INSET - T.HEIGHT
    rects = []
    for w in reversed(widths):
        rects.append(QRectF(right - w, top, w, T.HEIGHT))
        right -= w + T.GAP
    return list(reversed(rects))


# -- painting ------------------------------------------------------------------------------------------

def _capsule(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def _shadow(painter, rect, radius, shadows, tint=None):
    for dx, dy, blur, alpha in shadows:
        steps = 3
        for i in range(1, steps + 1):
            spread = blur / 2.0 * i / steps
            r = rect.adjusted(-spread + dx, -spread + dy, spread + dx, spread + dy)
            painter.fillPath(_capsule(r, radius + spread), qcolour(tint or (0, 0, 0), alpha / steps))


def paint_surface(painter, rect, radius, variant, dark, accent=None, hover=False, pressed=False, enabled=True,
                  material="glass", backdrop=None, hc=None, keycap=False):
    """The button's body (no text): what the variant, state and material ask for."""
    tokens = T.COLOURS[dark]
    path = _capsule(rect, radius)
    bright = T.PRESS_BRIGHTNESS if pressed else (T.HOVER_BRIGHTNESS[dark] if hover else 1.0)
    sat = T.DISABLED_SATURATION if not enabled else 1.0

    def tone(rgba, alpha=None):
        rgb = _desaturate(_scale(rgba, bright), sat)
        return qcolour(rgb, alpha if alpha is not None else (rgba[3] if len(rgba) > 3 else 1.0))

    if material == "contrast":
        hc = hc or high_contrast_colours()
        if variant == "text":
            return
        face = hc["highlight"] if variant == "primary" else hc["face"]
        edge = hc["highlight"] if variant == "primary" else hc["text"]
        painter.fillPath(path, qcolour(face))
        painter.setPen(QPen(qcolour(edge), T.HIGH_CONTRAST_BORDER))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(_capsule(rect.adjusted(1, 1, -1, -1), max(0.0, radius - 1)))
        return

    if variant == "text":
        if hover and enabled:
            painter.fillPath(path, qcolour(tokens["field"]))
        return

    if material == "solid":
        if variant == "primary":
            painter.fillPath(path, tone(primary_colours(accent, dark)[0]))
        else:
            painter.fillPath(path, tone(tokens["solid"]))
            painter.setPen(QPen(qcolour(tokens["solid_border"]), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(_capsule(rect.adjusted(-0.5, -0.5, 0.5, 0.5), radius + 0.5))
        return

    # glass
    if variant == "primary":
        top, bottom = primary_colours(accent, dark)
        if enabled:
            _shadow(painter, rect, radius, T.PRIMARY_SHADOWS)
            _shadow(painter, rect, radius, ((0.0, 4.0, 12.0, tokens["primary_shadow_alpha"]),), tint=top)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, tone(top))
        gradient.setColorAt(1.0, tone(bottom))
        painter.fillPath(path, gradient)
        highlight, inner, outline = T.PRIMARY_HIGHLIGHT, T.PRIMARY_INNER, T.PRIMARY_OUTLINE
    else:
        if enabled:
            _shadow(painter, rect, radius, tokens["shadows"])
        painter.save()
        painter.setClipPath(path)
        if backdrop is not None and not backdrop.isNull():
            painter.drawImage(rect, backdrop)
        if tokens["under"] is not None:
            painter.fillPath(path, tone(tokens["under"]))
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, tone(tokens["top"]))
        gradient.setColorAt(1.0, tone(tokens["bottom"]))
        painter.fillPath(path, gradient)
        if keycap:  # inset 0 -1px 0 rgba(0,0,0,.10): the key's lower lip
            painter.fillPath(path.subtracted(_capsule(rect.translated(0, -1), radius)), qcolour((0, 0, 0), 0.10))
        painter.restore()
        highlight, inner, outline = tokens["highlight"], tokens["inner"], tokens["outline"]
    painter.fillPath(path.subtracted(_capsule(rect.translated(0, 1), radius)), qcolour(highlight))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(qcolour(inner), 0.5))
    painter.drawPath(_capsule(rect.adjusted(0.25, 0.25, -0.25, -0.25), max(0.0, radius - 0.25)))
    painter.setPen(QPen(qcolour(outline), 0.5))
    painter.drawPath(_capsule(rect.adjusted(-0.25, -0.25, 0.25, 0.25), radius + 0.25))


def ink(variant, dark, accent=None, enabled=True, material="glass", hc=None, background=None):
    """The text colour of a variant (QColor)."""
    if material == "contrast":
        hc = hc or high_contrast_colours()
        return qcolour({"primary": hc["highlight_text"], "secondary": hc["text"], "text": hc["hot"]}[variant])
    if variant == "primary":
        return qcolour(T.PRIMARY_TEXT)
    if variant == "text":
        return qcolour(text_only_colour(accent, dark, background))
    return qcolour(T.COLOURS[dark]["text"])


def paint_focus_ring(painter, rect, radius, dark, accent=None):
    """3 px of the blue at 45-60 %, 1 px outside the button. Only for keyboard focus."""
    colour = _rgb(mark_colour(accent, dark))
    half = T.FOCUS_RING / 2.0
    grow = T.FOCUS_OFFSET + half
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(qcolour(colour, T.COLOURS[dark]["ring_alpha"]), T.FOCUS_RING))
    painter.drawPath(_capsule(rect.adjusted(-grow, -grow, grow, grow), radius + grow))


def paint_glass_button(painter, rect, label, variant="secondary", dark=False, accent=None, hover=False,
                       pressed=False, focus=False, enabled=True, material="glass", backdrop=None, trailing="",
                       trailing_font=None, hc=None, background=None):
    """One button in `rect` (its layout box; pressing shrinks the drawing only, never the layout)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    if focus and material != "contrast":
        paint_focus_ring(painter, rect, T.RADIUS, dark, accent)
    if pressed:
        centre = rect.center()
        painter.translate(centre)
        painter.scale(T.PRESS_SCALE, T.PRESS_SCALE)
        painter.translate(-centre)
    if not enabled:
        painter.setOpacity(T.DISABLED_OPACITY)
    paint_surface(painter, rect, T.RADIUS, variant, dark, accent, hover, pressed, enabled, material, backdrop, hc)
    font = button_font()
    if material == "contrast" and variant == "text":
        font.setUnderline(True)
    painter.setFont(font)
    painter.setPen(ink(variant, dark, accent, enabled, material, hc, background))
    metrics = QFontMetricsF(font)
    text_w = metrics.horizontalAdvance(label)
    content = text_w + ((T.ICON_GAP + T.TRAILING_GLYPH) if trailing else 0.0)
    left = rect.center().x() - content / 2.0
    painter.drawText(QRectF(left, rect.y(), text_w + 1.0, rect.height()), Qt.AlignmentFlag.AlignVCenter, label)
    if trailing:
        if trailing_font is not None:
            painter.setFont(trailing_font)
        painter.drawText(QRectF(left + text_w + T.ICON_GAP, rect.y(), T.TRAILING_GLYPH, rect.height()),
                         Qt.AlignmentFlag.AlignCenter, trailing)
    if focus and material == "contrast":
        painter.setOpacity(1.0)
        painter.setPen(QPen(qcolour(hc["text"] if hc else high_contrast_colours()["text"]), 1.0, Qt.PenStyle.DotLine))
        painter.drawPath(_capsule(rect.adjusted(-3, -3, 3, 3), T.RADIUS + 3))
    painter.restore()


def paint_keycap(painter, rect, text, dark=False, material="glass", hc=None):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    paint_surface(painter, rect, T.KEY_RADIUS, "secondary", dark, material=material, hc=hc, keycap=True)
    painter.setFont(keycap_font())
    painter.setPen(ink("secondary", dark, material=material, hc=hc))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()


# -- the widget ------------------------------------------------------------------------------------------

class GlassButton(QAbstractButton):
    """The glass button as a widget: sized by its content, accessible by its text, focus ring only
    after keyboard focus. `material`/`dark`/`accent` default to the system's."""

    def __init__(self, text="", variant="secondary", parent=None, material=None, dark=None, accent=None,
                 trailing=""):
        super().__init__(parent)
        if variant not in VARIANTS:
            raise ValueError("unknown variant: %r" % (variant,))
        self.variant, self.trailing = variant, trailing
        self._material, self._dark, self._accent = material, dark, accent
        self._keyboard_focus = False
        self.setText(text)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(button_font())
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def setText(self, text):
        super().setText(text)
        self.setAccessibleName(text)
        self.updateGeometry()

    def material(self):
        return self._material or system_material()

    def dark(self):
        return system_dark() if self._dark is None else self._dark

    def accent(self):
        return self._accent if self._accent is not None else system_accent()

    def sizeHint(self):
        import math
        return QSize(math.ceil(button_width(self.text(), trailing=bool(self.trailing))), int(T.HEIGHT))

    def minimumSizeHint(self):
        return self.sizeHint()

    def focusInEvent(self, event):
        self._keyboard_focus = event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                                                  Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._keyboard_focus = False
        super().focusOutEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        h = T.HEIGHT
        rect = QRectF(0, (self.height() - h) / 2.0, self.width(), h)
        paint_glass_button(painter, rect, self.text(), self.variant, self.dark(), self.accent(),
                           hover=self.underMouse(), pressed=self.isDown(),
                           focus=self._keyboard_focus and self.hasFocus(), enabled=self.isEnabled(),
                           material=self.material(), trailing=self.trailing)
        painter.end()
