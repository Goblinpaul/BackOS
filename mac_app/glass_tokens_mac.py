"""Tokens do GlassButton do Mac (SPEC-NATIVO, "Botões de vidro padronizados", pedido 22/11 06:25).

Um arquivo só com as cores, a geometria e as decisões do botão de vidro e do keycap; o código AppKit lê
daqui e os testes também (nenhuma cor solta no código). Python puro: roda e é testado fora do Mac.

Cores em RGBA 0..1. O destaque real vem do sistema (NSColor.controlAccentColor); `primary_fill` escurece
o tom até o texto branco passar de 4,5:1 (WCAG AA), como pede a SPEC.
"""

from typing import Dict, Sequence, Tuple

RGBA = Tuple[float, float, float, float]

# -- geometria (pt, 1x)
HEIGHT = 28
PAD_X = 14
RADIUS = 14
FONT_SIZE = 13
FONT_WEIGHT = 500              # NSFontWeightMedium
LINE_HEIGHT = 16
ICON = 16
ICON_GAP = 6
GAP = 8                        # entre botões vizinhos
KEYCAP_HEIGHT = 22
KEYCAP_MIN_W = 24
KEYCAP_PAD_X = 7
KEYCAP_RADIUS = 6
KEYCAP_FONT = 12
KEYCAP_GAP = 4
POPUP_ARROW = 18              # cápsula da seta (mockup gen/mac.py:64-65: .pop / .pop .chev)
POPUP_ARROW_RADIUS = 9
POPUP_CHEVRON = 10             # chevron.up.chevron.down
POPUP_PAD_LEFT = 14
POPUP_PAD_RIGHT = 6
POPUP_GAP = 8                  # texto -> cápsula da seta
POPUP_MIN_W = 120
CAPSULE_HEIGHT = 34            # voltar/avançar: mantém o tamanho de barra de ferramentas
CAPSULE_RADIUS = 17            # mockup gen/mac.py:37-39 (.navcap): 2 x 36, chevron 13, filete 0,5
CAPSULE_SEGMENT = 36
CAPSULE_CHEVRON = 13
CAPSULE_SEPARATOR = 0.5
FOCUS_RING = 3
FOCUS_OFFSET = 1
FOCUS_ALPHA = 0.5              # 45–60 %

# -- estados
HOVER_BRIGHTNESS = {"light": 1.05, "dark": 1.18}
PRESSED_BRIGHTNESS = 0.88
PRESSED_SCALE = 0.985
DISABLED_ALPHA = 0.42
DISABLED_SATURATION = 0.20
TEXT_ONLY_HOVER = {"light": (0.0, 0.0, 0.0, 0.055), "dark": (1.0, 1.0, 1.0, 0.07)}
POPUP_ARROW_FILL = {"light": (0.0, 0.0, 0.0, 0.055), "dark": (1.0, 1.0, 1.0, 0.07)}   # `field` do mockup

VARIANTS = ("primary", "secondary", "text")
MATERIALS = ("glass", "vibrancy", "solid", "contrast")


def _hex(value: str, alpha: float = 1.0) -> RGBA:
    value = value.lstrip("#")
    return (int(value[0:2], 16) / 255, int(value[2:4], 16) / 255, int(value[4:6], 16) / 255, alpha)


WHITE = (1.0, 1.0, 1.0, 1.0)

# Material de vidro (tabela da SPEC), por tema.
GLASS: Dict[str, Dict[str, object]] = {
    "light": {
        "fill_top": (1.0, 1.0, 1.0, 0.80), "fill_bottom": (1.0, 1.0, 1.0, 0.56),
        "base": None,
        "highlight": (1.0, 1.0, 1.0, 1.0), "inner_border": (1.0, 1.0, 1.0, 0.55),
        "outline": (0.0, 0.0, 0.0, 0.13),
        "shadows": (((0, 1), 2, (0.0, 0.0, 0.0, 0.08)), ((0, 4), 12, (0.0, 0.0, 0.0, 0.06))),
        "text": _hex("#1d1d1f"),
        "primary": (_hex("#0071e3"), _hex("#0062c6")), "text_only": _hex("#0062cc"),
        "card": _hex("#ffffff"),
    },
    "dark": {
        "fill_top": (1.0, 1.0, 1.0, 0.16), "fill_bottom": (1.0, 1.0, 1.0, 0.07),
        "base": (44 / 255, 44 / 255, 48 / 255, 0.62),
        "highlight": (1.0, 1.0, 1.0, 0.26), "inner_border": (1.0, 1.0, 1.0, 0.10),
        "outline": (0.0, 0.0, 0.0, 0.60),
        "shadows": (((0, 2), 8, (0.0, 0.0, 0.0, 0.35)),),
        "text": _hex("#f5f5f7"),
        "primary": (_hex("#0a6ce0"), _hex("#0959c4")), "text_only": _hex("#4da3ff"),
        "card": _hex("#2c2c2e"),
    },
}
# -- azul nativo (nota do dono 22/11 06:48): primários, switches, foco e links em systemBlue, igual no PC.
# O destaque do sistema só vale se ele for azul (matiz 200–230°, saturação ≥ 50 %); senão, azul padrão.
SYSTEM_BLUE = {"light": _hex("#007AFF"), "dark": _hex("#0A84FF")}
# BackOS v2 (pedido 23/11 15:19): o ciano da marca (533579b) saiu do Mac; volta o destaque do sistema
# (NSColor.controlAccentColor, quando azul) e os cinzas do sistema, como nos mockups design-nativo/mac-*.png.
# A marca fica no símbolo (lateral, Visão geral) e no título centrado da barra 52.
SWITCH_ON = SYSTEM_BLUE                      # 3,69 / 4,31:1 contra o grupo
FOCUS = SYSTEM_BLUE
LINK = {"light": _hex("#0062cc"), "dark": _hex("#4da3ff")}
GROUP = {"light": _hex("#f5f5f7"), "dark": _hex("#232323")}
BLUE_HUE = (200.0, 230.0)
BLUE_MIN_SATURATION = 0.50
BLUE_SAME = 0.02                             # distância (0..1 por canal) que ainda conta como o systemBlue

BLUR_RADIUS = 16
BLUR_SATURATION = 1.8
PRIMARY_HIGHLIGHT = (1.0, 1.0, 1.0, 0.38)
PRIMARY_INNER_BORDER = (1.0, 1.0, 1.0, 0.22)
PRIMARY_SHADOW = ((0, 4), 12, 0.35)     # no tom do destaque

# Sólido ("Reduzir transparência") e alto contraste ("Aumentar contraste").
SOLID = {
    "light": {"fill": _hex("#ffffff"), "outline": (0.0, 0.0, 0.0, 0.12), "outline_width": 1.0},
    "dark": {"fill": _hex("#3a3a3c"), "outline": (1.0, 1.0, 1.0, 0.12), "outline_width": 1.0},
}
CONTRAST_OUTLINE_ALPHA = 0.40
CONTRAST_OUTLINE_WIDTH = 1.0


def material(reduce_transparency: bool, increase_contrast: bool, has_glass_effect: bool) -> str:
    """Qual material desenhar. Alto contraste ganha (contorno forte, sem gradiente); reduzir
    transparência cai para sólido; senão NSGlassEffectView (macOS 26) ou NSVisualEffectView + camadas."""
    if increase_contrast:
        return "contrast"
    if reduce_transparency:
        return "solid"
    return "glass" if has_glass_effect else "vibrancy"


def uses_blur(kind: str) -> bool:
    return kind in ("glass", "vibrancy")


def uses_gradient(kind: str) -> bool:
    return kind in ("glass", "vibrancy")


# -- contraste (WCAG 2.x)
def _channel(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color: Sequence[float]) -> float:
    r, g, b = (_channel(float(c)) for c in color[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def over(top: Sequence[float], bottom: Sequence[float]) -> RGBA:
    """`top` (com alfa) composto sobre `bottom` opaco."""
    a = float(top[3]) if len(top) > 3 else 1.0
    return tuple(top[i] * a + bottom[i] * (1 - a) for i in range(3)) + (1.0,)


AA = 4.5


def darken(color: Sequence[float], factor: float) -> RGBA:
    return tuple(max(0.0, c * factor) for c in color[:3]) + (1.0,)


def primary_fill(accent: Sequence[float], theme: str = "light") -> Tuple[RGBA, RGBA]:
    """Gradiente do primário a partir do destaque do sistema: destaque→destaque escuro (×0,875), os dois
    escurecidos até o texto branco passar de 4,5:1 no tom mais claro."""
    top = tuple(accent[:3]) + (1.0,)
    for _ in range(64):
        if contrast(WHITE, top) >= AA:
            break
        top = darken(top, 0.96)
    return top, darken(top, 0.875)


def text_only_color(accent: Sequence[float], theme: str = "light") -> RGBA:
    """Cor do só-texto: o destaque, escurecido (claro) ou clareado (escuro) até 4,5:1 sobre o cartão."""
    card = GLASS[theme]["card"]
    color = tuple(accent[:3]) + (1.0,)
    for _ in range(64):
        if contrast(color, card) >= AA:
            break
        if theme == "dark":
            color = tuple(min(1.0, c + (1 - c) * 0.08) for c in color[:3]) + (1.0,)
        else:
            color = darken(color, 0.95)
    return color


def hue_saturation(color: Sequence[float]) -> Tuple[float, float]:
    """Matiz em graus e saturação (HSV) de uma cor sRGB 0..1."""
    import colorsys
    h, s, _v = colorsys.rgb_to_hsv(float(color[0]), float(color[1]), float(color[2]))
    return h * 360.0, s


def is_blue(color) -> bool:
    if color is None:
        return False
    hue, sat = hue_saturation(color)
    return BLUE_HUE[0] <= hue <= BLUE_HUE[1] and sat >= BLUE_MIN_SATURATION


def accent_blue(accent, theme: str = "light") -> RGBA:
    """Destaque efetivo: o do sistema se for azul; senão systemBlue do tema (roxo, rosa, grafite… caem aqui)."""
    if is_blue(accent):
        return tuple(float(c) for c in accent[:3]) + (1.0,)
    return SYSTEM_BLUE[theme]


def _is_system_blue(color, theme: str) -> bool:
    ref = SYSTEM_BLUE[theme]
    return all(abs(float(color[i]) - ref[i]) <= BLUE_SAME for i in range(3))


def primary_colors(accent, theme: str = "light") -> Tuple[RGBA, RGBA]:
    """Gradiente do primário: com o azul padrão, as cores medidas da SPEC (#0071e3→#0062c6 claro,
    #0a6ce0→#0959c4 escuro, branco ≥ 4,7:1); com outro azul do sistema, ele escurecido até AA."""
    blue = accent_blue(accent, theme)
    if _is_system_blue(blue, theme):
        return GLASS[theme]["primary"]
    return primary_fill(blue, theme)


def primary_title(kind: str = "glass") -> RGBA:
    """Cor do título do primário: branco (o primário é escurecido até o branco passar de 4,5:1)."""
    return WHITE


def link_color(accent, theme: str = "light") -> RGBA:
    """Link / só-texto: #0062cc claro, #4da3ff escuro com o azul padrão; outro azul, levado a AA sobre o cartão."""
    blue = accent_blue(accent, theme)
    if _is_system_blue(blue, theme):
        return LINK[theme]
    return text_only_color(blue, theme)


def control_blue(accent, theme: str = "light") -> RGBA:
    """Switch ligado e anel de foco: systemBlue (ou o azul do sistema)."""
    return accent_blue(accent, theme)


def secondary_text_contrast(theme: str) -> float:
    """Contraste do texto do secundário sobre o vidro composto no cartão do tema."""
    g = GLASS[theme]
    under = g["card"] if g["base"] is None else over(g["base"], g["card"])
    mid = tuple((g["fill_top"][i] + g["fill_bottom"][i]) / 2 for i in range(4))
    return contrast(g["text"], over(mid, under))


# -- geometria do conteúdo
def button_width(text_width: float, icon: bool = False) -> int:
    """Largura do botão pelo texto medido (nunca fixa: os textos crescem em de/fr/ru)."""
    inner = float(text_width) + ((ICON + ICON_GAP) if icon else 0)
    return int(-(-(inner + 2 * PAD_X) // 1))


def popup_width(text_width: float) -> int:
    """Popup de vidro pelo texto mais largo do menu (padding 0 6 0 14, 8 até a cápsula da seta de 18):
    a largura não muda quando a escolha muda, como no NSPopUpButton."""
    inner = float(text_width) + POPUP_GAP + POPUP_ARROW
    return max(POPUP_MIN_W, int(-(-(inner + POPUP_PAD_LEFT + POPUP_PAD_RIGHT) // 1)))


def popup_layout(width: float) -> Dict[str, Tuple[float, float, float, float]]:
    """Frames (topo-esquerdo, dentro da cápsula de 28) do título e da cápsula da seta, centrados na vertical."""
    arrow_x = float(width) - POPUP_PAD_RIGHT - POPUP_ARROW
    title_w = max(0.0, arrow_x - POPUP_GAP - POPUP_PAD_LEFT)
    return {"title": (float(POPUP_PAD_LEFT), (HEIGHT - LINE_HEIGHT) / 2, title_w, float(LINE_HEIGHT)),
            "arrow": (arrow_x, (HEIGHT - POPUP_ARROW) / 2, float(POPUP_ARROW), float(POPUP_ARROW))}


def capsule_layout() -> Dict[str, object]:
    """Cápsula voltar/avançar (topo-esquerdo): dois segmentos de 36 e o filete de 0,5 no início do segundo."""
    s, h = float(CAPSULE_SEGMENT), float(CAPSULE_HEIGHT)
    return {"segments": ((0.0, 0.0, s, h), (s, 0.0, s, h)), "separator": (s, 0.0, CAPSULE_SEPARATOR, h),
            "size": (2 * s, h)}


def capsule_segment_at(x: float) -> int:
    """Segmento sob o x do clique (0 voltar, 1 avançar), -1 fora da cápsula."""
    if x < 0 or x >= 2 * CAPSULE_SEGMENT:
        return -1
    return 0 if x < CAPSULE_SEGMENT else 1


def keycap_width(text_width: float) -> int:
    return max(KEYCAP_MIN_W, int(-(-(float(text_width) + 2 * KEYCAP_PAD_X) // 1)))


def keycaps_width(text_widths: Sequence[float]) -> int:
    widths = [keycap_width(w) for w in text_widths]
    return sum(widths) + KEYCAP_GAP * max(len(widths) - 1, 0)
