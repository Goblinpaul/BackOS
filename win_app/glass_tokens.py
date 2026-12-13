"""WindowsOS 1.1: the glass button's tokens on the PC, the only place its colours and sizes live.

From SPEC-NATIVO "Botoes de vidro padronizados (pedido 22/11 06:25)" and the mockup generator
(docs/redesign/nativo/gen/winmac.py: .btn, .btn.pri, .btn.txt, .kbd kbd, .solid, .hc). Sizes are
device independent pixels at 1x. Colours are (r, g, b, alpha 0..1). glass_button.py paints from
here and the tests read this file; no colour of the button is written anywhere else.
"""

from __future__ import annotations

# -- geometry (the same for every variant) ----------------------------------------------------------
HEIGHT = 28.0          # tolerance 0
PADDING = 14.0         # left and right
RADIUS = 14.0          # capsule
FONT_FAMILIES = ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Arial")
FONT_PX = 13
FONT_WEIGHT = 500      # Segoe UI Variable Text Medium
LINE_HEIGHT = 16.0
GAP = 8.0              # between neighbour buttons
ICON = 16.0            # a leading icon, 6 px from the text
ICON_GAP = 6.0
TRAILING_GLYPH = 9.0   # the chevron of a menu button (Options), 6 px after the text
FOOTER_ROW = 52.0      # actions under a list: last row of the card, right edge = card - 12
FOOTER_INSET = 12.0

KEY_HEIGHT = 22.0
KEY_MIN_WIDTH = 24.0
KEY_PADDING = 7.0
KEY_RADIUS = 6.0
KEY_FONT_PX = 12
KEY_GAP = 4.0

NAV_HEIGHT = 34.0      # back/forward capsule keeps the toolbar size
POPUP_ARROW = 18.0

FOCUS_RING = 3.0
FOCUS_OFFSET = 1.0

# -- states -----------------------------------------------------------------------------------------
HOVER_BRIGHTNESS = {False: 1.05, True: 1.18}  # by dark
PRESS_BRIGHTNESS = 0.88
PRESS_SCALE = 0.985
DISABLED_OPACITY = 0.42
DISABLED_SATURATION = 0.2

# -- contrast ---------------------------------------------------------------------------------------
AA = 4.5

# -- the accent: native blue on both systems (owner, 22/11 06:48) -----------------------------------
# The system accent is followed only when it is a blue: hue 200..230 degrees, saturation >= 50 %.
# Any other accent (purple, green...) gives way to the blue below.
BLUE_HUE = (200.0, 230.0)
BLUE_MIN_SATURATION = 0.50

# -- colours by appearance (False = light, True = dark) ---------------------------------------------
_WHITE = (255, 255, 255)
_BLACK = (0, 0, 0)

COLOURS = {
    False: {
        "text": (0, 0, 0, 0.86),
        "sep": (0, 0, 0, 0.07),
        "field": (0, 0, 0, 0.055),                   # text-only hover
        "under": None,                                # what the gradient sits on (dark only)
        "top": _WHITE + (0.80,), "bottom": _WHITE + (0.56,),
        "highlight": _WHITE + (1.0,),                 # 1 px inside, top edge
        "inner": _WHITE + (0.55,),                    # 0.5 px inside
        "outline": _BLACK + (0.13,),                  # 0.5 px outside
        "shadows": ((0.0, 1.0, 2.0, 0.08), (0.0, 4.0, 12.0, 0.06)),  # (x, y, blur, black alpha)
        "primary": ((0x00, 0x71, 0xE3), (0x00, 0x62, 0xC6)),          # native blue, white 4.70 -> 5.89:1
        "primary_shadow_alpha": 0.30,
        "text_only": (0x00, 0x62, 0xCC),                              # link, 5.33:1 on the group
        "focus": (0x00, 0x7A, 0xFF),                                  # systemBlue: switch and focus
        "ring_alpha": 0.45,
        "solid": (255, 255, 255, 1.0), "solid_border": (0, 0, 0, 0.12),
        "bar_solid": (246, 246, 248, 1.0),            # the HUD/Markup bars without transparency
        "card": (0xF5, 0xF5, 0xF7),                   # the group text-only text is read against
    },
    True: {
        "text": (255, 255, 255, 0.88),
        "sep": (255, 255, 255, 0.07),
        "field": (255, 255, 255, 0.07),
        "under": (44, 44, 48, 0.62),
        "top": _WHITE + (0.16,), "bottom": _WHITE + (0.07,),
        "highlight": _WHITE + (0.26,),
        "inner": _WHITE + (0.10,),
        "outline": _BLACK + (0.60,),
        "shadows": ((0.0, 2.0, 8.0, 0.35),),
        "primary": ((0x0A, 0x6C, 0xE0), (0x09, 0x59, 0xC4)),          # white 4.96 -> 6.49:1
        "primary_shadow_alpha": 0.38,
        "text_only": (0x4D, 0xA3, 0xFF),                              # link, 5.99:1 on #232323
        "focus": (0x0A, 0x84, 0xFF),
        "ring_alpha": 0.60,
        "solid": (0x3A, 0x3A, 0x3C, 1.0), "solid_border": (255, 255, 255, 0.06),
        "bar_solid": (50, 50, 52, 1.0),
        "card": (0x23, 0x23, 0x23),
    },
}

PRIMARY_HIGHLIGHT = _WHITE + (0.38,)
PRIMARY_INNER = _WHITE + (0.22,)
PRIMARY_OUTLINE = _BLACK + (0.18,)
PRIMARY_SHADOWS = ((0.0, 1.0, 2.0, 0.14),)  # plus 0 4 12 in the accent's tone
PRIMARY_TEXT = _WHITE + (1.0,)

# High contrast: the system's own colours (GetSysColor indexes); a fixed copy of the default
# "Night sky" theme only for tests and when the system cannot be asked.
SYSCOLOR = {"face": 15, "text": 18, "highlight": 13, "highlight_text": 14, "hot": 26}
HIGH_CONTRAST_FALLBACK = {"face": (0, 0, 0), "text": (255, 255, 255), "highlight": (0x8E, 0xE3, 0xF0),
                          "highlight_text": (0, 0, 0), "hot": (255, 255, 0)}
HIGH_CONTRAST_BORDER = 2.0
