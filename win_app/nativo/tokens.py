"""Design tokens of the approved Mac layout, as drawn by the win-* mockups (gen/winmac.py).

Pure Python (no Qt) so tests can read them anywhere. Colors are "#rrggbb" or "rgba(r,g,b,a)"
strings with a in 0..1; `qcolor()` in style.py turns them into QColor.
"""

from __future__ import annotations

from typing import Optional

# Geometry (px). Windows 11 Settings look (pedido 23/11 14:27, mockups win11-final/*.png, gerados
# por design-nativo/win11/build.py): title bar 48 with the app name and the search box, NavigationView
# 280 wide with colored Segoe Fluent glyphs and the accent pill, page title 28 px Semibold, one Fluent
# card per row (radius 8, 1 px border, no shadow, 4 px apart). The earlier Mac-like layout of
# 22/11 (sidebar tiles, toolbar capsule) lives in git (2f970d9 and before).
SIDEBAR_W = 280            # window >= SIDEBAR_WIDE_FROM wide
SIDEBAR_W_MID = 240        # SIDEBAR_RAIL_BELOW .. SIDEBAR_WIDE_FROM - 1
SIDEBAR_RAIL = 56          # below SIDEBAR_RAIL_BELOW: icon rail (glyphs only, name in tooltip)
SIDEBAR_WIDE_FROM = 900
SIDEBAR_RAIL_BELOW = 720
WINDOW_DEFAULT = (1000, 720)
GEOMETRY_KEY = "settings_window_geometry"
GEOMETRY_DEBOUNCE_MS = 500
SIDEBAR_PAD = 8            # left/right padding of the NavigationView
SIDEBAR_TOP = 4
SIDEBAR_GROUP_GAP = 0      # Win11: one list, no gap between groups
SEARCH_GAP = 8             # search -> first nav item
ICON_COL_X = 28            # center x of the nav glyphs (from the nav edge): 8 pad + 12 + 8
APP_ICON = 48              # profile avatar
TITLEBAR_H = 48
TITLE_ICON = 16
TITLE_PAD = 16
CAPTION_W = 46             # min / max / close
SEARCH_W = 360
TOOLBAR_H = 0              # no toolbar: the page title heads the content
TOOLBAR_PAD = 36
TOOLBAR_GAP = 16
PAGE_TITLE = 28            # Segoe UI Variable Display Semibold, line 36
PAGE_TITLE_LINE = 36
PAGE_TITLE_TOP, PAGE_TITLE_BOTTOM = 12, 16
ROW_MIN_H = 56             # one line of text
ROW_SUB_H = 60             # label + subtitle
ROW_TALL_H = 112           # Appearance row (80x56 previews + names, padding 16)
ROW_PAD_H = 16
ROW_PAD_TOP = 16
ROW_GAP = 12
GROUP_RADIUS = 8           # Fluent card
GROUP_GAP = 4              # between cards
CARD_GAP = 4
SECTION_TOP = 16
SECTION_BOTTOM = 6
SECTION_LINE = 20
SWITCH_W = 40
SWITCH_H = 20
SWITCH_KNOB = 12           # 14 hover; the off knob is the text color, on = white on the accent
SWITCH_TEXT_GAP = 12       # "Ativado" left of the switch
TILE = 20                  # glyph box of a nav item (the glyph itself is 16)
TILE_RADIUS = 4
NAV_GLYPH = 16
ITEM_H = 36
ITEM_PAD = 12
ITEM_RADIUS = 4
PILL_W, PILL_H, PILL_X = 3, 16, 4
SEARCH_H = 32
SEARCH_LEAD = 16
CONTROL_H = 32
CONTROL_RADIUS = 4
CONTENT_PAD_H = 36
CONTENT_PAD_TOP = 0
WINDOW_MIN = (560, 400)     # rail of 56 + 504 of content
CHEVRON = 12

FONT_TEXT = "Segoe UI Variable Text"
FONT_DISPLAY = "Segoe UI Variable Display"
FONT_FALLBACK = "Segoe UI"
FONT_ICONS = "Segoe Fluent Icons"
FONT_ICONS_FALLBACK = "Segoe MDL2 Assets"
FONT_SIZE = 14             # Win11 Body
FONT_SMALL = 12            # Caption
FONT_TITLE = 28

# Windows 11 colors (WinUI 3 / Fluent 2 theme resources, as the mockup). The window paints these
# only when Mica is not there (Windows 10, transparency off, offscreen): with Mica the window is
# transparent and the cards are the translucent `card` layer over it. `group` is the opaque card
# over the solid fallback (used for contrast math); `card` is what is painted.
LIGHT = dict(
    win="#f3f3f3", side="#f3f3f3", group="#fbfbfb", grouphi="#f6f6f6", sel="rgba(0,0,0,.05)",
    card="rgba(255,255,255,.70)", card_b="rgba(0,0,0,.08)", card_hover="rgba(249,249,249,.50)",
    t1="#1a1a1a", t2="rgba(0,0,0,.62)", t3="rgba(0,0,0,.50)", sep="rgba(0,0,0,.08)",
    field="rgba(255,255,255,.70)", field_b="rgba(0,0,0,.10)", btn="#fbfbfb", btnb="rgba(0,0,0,.14)",
    btn_hover="#f6f6f6", glass="rgba(243,243,243,.70)", glassb="rgba(0,0,0,.10)",
    menu="rgba(252,252,252,.96)", sw_off="rgba(0,0,0,.03)", sw_off_b="rgba(0,0,0,.45)",
    sw_knob_off="rgba(0,0,0,.62)", kbd="#fbfbfb", kbd_b="rgba(0,0,0,.12)", cap="rgba(0,0,0,.70)",
    green="#0f7b0f", orange="#ca5010", red="#c42b1c", mute="rgba(0,0,0,.32)", knob="#ffffff",
)
DARK = dict(
    win="#202020", side="#202020", group="#2b2b2b", grouphi="#323232", sel="rgba(255,255,255,.08)",
    card="rgba(255,255,255,.05)", card_b="rgba(255,255,255,.09)", card_hover="rgba(255,255,255,.08)",
    t1="#ffffff", t2="rgba(255,255,255,.786)", t3="rgba(255,255,255,.55)", sep="rgba(255,255,255,.08)",
    field="rgba(255,255,255,.06)", field_b="rgba(255,255,255,.08)", btn="rgba(255,255,255,.06)",
    btnb="rgba(255,255,255,.09)", btn_hover="rgba(255,255,255,.08)", glass="rgba(32,32,32,.62)",
    glassb="rgba(255,255,255,.10)", menu="rgba(44,44,44,.96)", sw_off="rgba(0,0,0,.10)",
    sw_off_b="rgba(255,255,255,.60)", sw_knob_off="rgba(255,255,255,.786)", kbd="rgba(255,255,255,.08)",
    kbd_b="rgba(255,255,255,.09)", cap="rgba(255,255,255,.80)",
    green="#6ccb5f", orange="#ffb900", red="#ff99a4", mute="rgba(255,255,255,.40)", knob="#ffffff",
)

# Accent: the Windows 11 blue of the approved mockup, #4CC2FF with dark text #001A33 (dark) and
# #0067C0 with white text (light), as decided 22/11 06:48 ("preferi os botoes azuis"): a blue OS
# accent gets the same tones, a non-blue one does not repaint the app. BEAMER_DESTAQUE=sistema
# follows any Windows accent the way Settings does: AccentLight2 (dark) / AccentDark1 (light) of the
# system AccentPalette.
ACCENT_FALLBACK = {False: "#0067c0", True: "#4cc2ff"}   # switch on, focus ring, nav pill, primary
ACCENT_TEXT_ON = {False: "#ffffff", True: "#001a33"}    # text on the primary button
BLUE_HUE = (195.0, 230.0)
BLUE_MIN_SAT = 0.50
PRI_BLUE = {False: ("#0067c0", "#0067c0"), True: ("#4cc2ff", "#4cc2ff")}   # flat: no gradient, no glow
LINK_BLUE = {False: "#005fb8", True: "#4cc2ff"}

# ---- Buttons and keycaps (WinUI Button / AccentButton, 32 px, radius 4) ----------------------
# The ONLY place where Button / Keycaps colors live (test_nativo_glass scans glass.py).
BTN_H = 32                 # tolerance 0
BTN_PAD = 12               # left and right
BTN_RADIUS = 4
BTN_FONT = 14              # weight 400 (Body)
BTN_ICON = 16
BTN_ICON_GAP = 8
BTN_GAP = 8                # between neighbouring buttons
FOOT_H = 40                # action row under a list of cards: buttons right, top 8
KEY_H = 22
KEY_MIN_W = 22
KEY_PAD = 6
KEY_RADIUS = 4
KEY_FONT = 12
KEY_GAP = 4
POP_PAD_L, POP_PAD_R, POP_GAP, POP_CHEV = 12, 8, 8, 16
NAV_H, NAV_SEG = 34, 36
GLASS_BLUR = 16

# Layers of the Fluent controls: flat fill + 1 px stroke (+ the 1 px darker bottom stroke of
# ControlElevationBorder). Only a hairline shadow on the secondary button (pedido 23/11: "o botao
# ta com muito shade"); the primary has none.
GLASS = {
    False: dict(
        base=None, top="#fbfbfb", bottom="#fbfbfb", spec="rgba(255,255,255,0)", inner="rgba(0,0,0,0)",
        outline="rgba(0,0,0,.14)", bottom_line="rgba(0,0,0,.08)",
        shadow=[(1, 1, "rgba(0,0,0,.06)")], hover=0.985,
        pri_spec="rgba(255,255,255,0)", pri_inner="rgba(255,255,255,0)", pri_outline="rgba(0,0,0,.10)",
        pri_shadow=[], pri_shadow_a=0.0, key_under="rgba(0,0,0,.08)", txt_hover="rgba(0,0,0,.04)",
        ring_a=.90, dis_border="rgba(0,0,0,.06)",
        solid="#fbfbfb", solid_border="rgba(0,0,0,.14)",
        pri_text="#ffffff", txt_mix=0.0,
    ),
    True: dict(
        base=None, top="rgba(255,255,255,.06)", bottom="rgba(255,255,255,.06)",
        spec="rgba(255,255,255,0)", inner="rgba(255,255,255,0)", outline="rgba(255,255,255,.09)",
        bottom_line="rgba(255,255,255,.05)",
        shadow=[(1, 1, "rgba(0,0,0,.06)")], hover=1.35,
        pri_spec="rgba(255,255,255,0)", pri_inner="rgba(255,255,255,0)", pri_outline="rgba(255,255,255,.08)",
        pri_shadow=[], pri_shadow_a=0.0, key_under="rgba(0,0,0,.10)", txt_hover="rgba(255,255,255,.06)",
        ring_a=1.0, dis_border="rgba(255,255,255,.06)",
        solid="#2d2d2d", solid_border="rgba(255,255,255,.09)",
        pri_text="#001a33", txt_mix=0.0,
    ),
}
PRESSED = 0.92             # brightness
PRESSED_SCALE = 1.0        # Win11 buttons do not shrink
DISABLED_OPACITY = 0.42
DISABLED_SATURATION = 0.2
RING_W, RING_OFFSET = 2, 1
PRI_DARKEN = 0.90
AA = 4.5                   # text on primary / text-only text on the card
# High contrast (SPI_GETHIGHCONTRAST): system colors win; these are only the values used when the
# OS gives none (offscreen tests).
HC_FALLBACK = dict(face="#000000", text="#ffffff", border="#ffffff", hi="#8ee3f0", hi_text="#000000",
                   hot="#ffff00")
HC_BORDER = 2

# Segoe Fluent Icons code points (same glyphs as Windows Settings uses where there is one).
GLYPH = {
    "overview": "\ue8ab", "timeline": "\ue7c4", "capture": "\ue722", "crossing": "\ue8ab",
    "keyboard": "\ue765", "clipboard": "\uf0e3", "appearance": "\ue793", "connection": "\ue839",
    "search": "\ue721", "back": "\ue72b", "forward": "\ue72a", "pc": "\ue7f4", "laptop": "\ue7f8",
    "info": "\ue946", "updown": "\ue70d", "check": "\ue73e", "window": "\ue737",
    "region": "\ue7a8", "text": "\ue8e9", "pen": "\uedc6", "rect": "\ue739", "ellipse": "\uea3a",
    "line": "\ue738", "arrow": "\ue8ad", "font": "\ue8d2", "pixelate": "\ue7b3",
    "eyedropper": "\uef3c", "undo": "\ue7a7", "redo": "\ue7a6", "copy": "\ue8c8", "pin": "\ue718",
    "save": "\ue74e", "close": "\ue8bb", "chevron": "\ue76c", "minimize": "\ue921",
    "maximize": "\ue922", "restore": "\ue923", "home": "\ue80f", "crop": "\ue7a8",
}

# NavigationView: (page id, label source string, glyph, glyph color per theme {False: light, True:
# dark}). None = gap. Same order as the Mac (Permissions is macOS only and left out on the PC).
SIDEBAR = [
    ("overview", "Overview", "overview", {False: "#0078d4", True: "#4cc2ff"}),
    ("timeline", "Windows", "timeline", {False: "#6b69d6", True: "#b9abef"}),  # shown as trc("section")
    ("capture", "Capture", "capture", {False: "#5d5d5d", True: "#c8c8c8"}),
    ("crossing", "Crossing", "crossing", {False: "#107c10", True: "#6ccb5f"}),
    ("keyboard", "Keyboard", "keyboard", {False: "#5d5d5d", True: "#c8c8c8"}),
    ("clipboard", "Clipboard", "clipboard", {False: "#ca5010", True: "#ffb900"}),
    None,
    ("appearance", "Appearance and Language", "appearance", {False: "#8764b8", True: "#c8a8ff"}),
    ("connection", "Connection", "connection", {False: "#0078d4", True: "#4cc2ff"}),
]

THEMES = ("system", "light", "dark")

# Families of the rejected look are listed only in core/tests/test_aceite_redesign.py (SINAL guard),
# never here, so this file stays clean under that scan.


def tile_color(color, dark: bool) -> str:
    """A SIDEBAR color entry for the theme (a plain string stays as it is)."""
    return color[dark] if isinstance(color, dict) else color


def palette(dark: bool, accent: str | None = None, material: str = "glass", hc: dict | None = None,
            accent_palette: Optional[list] = None) -> dict:
    """`material` = "glass" (default), "solid" (transparency effects off) or "hc" (high contrast;
    `hc` = system colors, HC_FALLBACK when None). `accent_palette` = Windows' AccentPalette
    (8 "#rrggbb": Light3, Light2, Light1, Accent, Dark1, Dark2, Dark3, -)."""
    p = dict(DARK if dark else LIGHT)
    p["dark"] = dark
    p["accent"] = windows_accent(accent, dark, accent_palette)
    p["pri"] = p["pri2"] = p["accent"]
    p["pri_text"] = accent_text(p["accent"], dark)
    p["acctxt"] = LINK_BLUE[dark] if p["accent"] == ACCENT_FALLBACK[dark] else \
        lighten_until(p["accent"], p["group"], AA, dark)
    p["material"] = material if material in ("glass", "solid", "hc") else "glass"
    p["hc"] = dict(HC_FALLBACK, **(hc or {}))
    return p


def windows_accent(accent: Optional[str], dark: bool, accent_palette: Optional[list] = None) -> str:
    """The accent tone the controls use: the mockup's #4CC2FF / #0067C0, unless BEAMER_DESTAQUE=sistema
    and a non-blue accent: then AccentLight2 (dark) / AccentDark1 (light) of the system palette, or
    the accent itself lightened/darkened until it reads (3:1 against the card)."""
    import os

    if not accent or is_blue(accent) or os.environ.get("BEAMER_DESTAQUE", "").lower() != "sistema":
        return ACCENT_FALLBACK[dark]
    tone = None
    if accent_palette and len(accent_palette) >= 5:
        tone = accent_palette[1] if dark else accent_palette[4]
    try:
        tone = (tone or accent).lower()
        _rgb(tone)
    except (ValueError, IndexError, AttributeError):
        return ACCENT_FALLBACK[dark]
    card = (DARK if dark else LIGHT)["group"]
    for _ in range(30):
        if contrast(tone, card) >= 3.0:
            return tone
        tone = mix_hex(tone, "#ffffff", .1) if dark else scale_hex(tone, 0.9)
    return ACCENT_FALLBACK[dark]


def accent_text(accent: str, dark: bool) -> str:
    """Text on the primary button: the mockup's pair for the default tones, else white or near
    black, whichever reads better on the accent."""
    if accent == ACCENT_FALLBACK[dark]:
        return ACCENT_TEXT_ON[dark]
    return "#ffffff" if contrast(accent, "#ffffff") >= contrast(accent, "#001a33") else "#001a33"


def hue_sat(c: str) -> tuple:
    """(hue in degrees, HSV saturation 0..1) of "#rrggbb"."""
    import colorsys

    r, g, b = (v / 255 for v in _rgb(c))
    h, s, _v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360.0, s


def is_blue(c: Optional[str]) -> bool:
    try:
        h, s = hue_sat(c)
    except (TypeError, ValueError, IndexError, AttributeError):
        return False
    return BLUE_HUE[0] <= h <= BLUE_HUE[1] and s >= BLUE_MIN_SAT


def native_accent(accent: Optional[str], dark: bool) -> str:
    """The OS accent when it is blue, else systemBlue (no purple, pink, green or graphite)."""
    if accent and is_blue(accent) and accent.lower() not in ("#007aff", "#0a84ff"):
        return accent.lower()
    return ACCENT_FALLBACK[dark]


def scale_hex(c: str, f: float) -> str:
    r, g, b = _rgb(c)
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v * f)))) for v in (r, g, b))


def mix_hex(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * t)) for x, y in zip(ra, rb))


def darken_until(c: str, against: str, ratio: float) -> str:
    for _ in range(40):
        if contrast(c, against) >= ratio:
            return c
        c = scale_hex(c, 0.95)
    return c


def lighten_until(c: str, against: str, ratio: float, dark: bool) -> str:
    """Text-only color: lighter on dark cards, darker on light ones, until it reaches `ratio`."""
    for _ in range(40):
        if contrast(c, against) >= ratio:
            return c
        c = mix_hex(c, "#ffffff", .1) if dark else scale_hex(c, 0.93)
    return c


def _rgb(hex_color: str) -> tuple:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(hex_color: str) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def accessible_accent(accent: str, dark: bool) -> str:
    """The user's accent, darkened step by step until white text on it reaches 3:1 (WCAG for
    large/bold text and UI components). An unreadable accent never ships as is."""
    try:
        r, g, b = _rgb(accent)
    except (ValueError, IndexError):
        return ACCENT_FALLBACK[dark]
    for _ in range(20):
        cur = "#%02x%02x%02x" % (r, g, b)
        if contrast(cur, "#ffffff") >= 3.0:
            return cur
        r, g, b = int(r * 0.9), int(g * 0.9), int(b * 0.9)
    return ACCENT_FALLBACK[dark]
