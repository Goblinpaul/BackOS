"""Geometria pura do visual "Nativo" aprovado (Ajustes do Sistema), com o alinhamento de 22/11 05:05.

Sem AppKit/objc: importável e testável no PC. Os valores são os da secção "Alinhamento" da
SPEC-NATIVO (pt a 1x). Dois usos:
  1. As views AppKit pedem aqui os frames (sidebar, barra de ferramentas, cartões, linhas,
     grade da Linha do Tempo, barra de Marcação) em vez de espalhar números mágicos.
  2. `audit_settings` / `audit_timeline` / `audit_capture` recebem frames MEDIDOS (das views
     reais, no Mac, ou de uma captura) e devolvem a lista de desvios acima da tolerância.
     É a régua do critério de aceite; vazia = dentro de +-1 pt.

Coordenadas:
  - janela de ajustes e Linha do Tempo: origem no topo-esquerdo, y para baixo (NSView isFlipped);
  - captura: origem embaixo-esquerda, y para cima (como `capture_mac.toolbar_origin`).
Um retângulo é sempre (x, y, largura, altura).
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

Rect = Tuple[float, float, float, float]

GRID = 8
HALF_STEP = 4
TOLERANCE = 1

# --- janela de ajustes -------------------------------------------------------------------------
# Janela compacta (pedido 22/11 06:53): 900x640 como o Beamer; lateral 200 (antes 232), 184 de 720 a 759,
# trilho de ícones de 56 abaixo de 720; mínimo 560x400 (trilho 56 + 504 de conteúdo).
# 23/11 19:54: padrão 960x640, para a marca BackOS no centro da janela ter folga do título da página.
SIDEBAR_WIDTH = 200
SIDEBAR_NARROW = 184
SIDEBAR_RAIL = 56
SIDEBAR_WIDE_FROM = 760
SIDEBAR_RAIL_BELOW = 720
WINDOW_DEFAULT = (960, 640)
WINDOW_MIN = (560, 400)
WINDOW_TOLERANCE = 0.10
SCROLL_FADE = 24
SIDEBAR_PAD = 8
SIDEBAR_ICON_CENTER_X = 26
SIDEBAR_RAIL_ICON_CENTER_X = 28
LIGHTS_BLOCK = 48            # semáforos: 20 acima + 12 + 16 abaixo
SEARCH_HEIGHT = 28
SEARCH_LEAD_BOX = 20
SEARCH_GAP_BELOW = 12
ACCOUNT_PAD_TOP = 4
ACCOUNT_PAD_BOTTOM = 12
APP_ICON = 36
ITEM_HEIGHT = 32
ITEM_PAD = 8
ITEM_RADIUS = 8
ITEM_ICON = 20
ITEM_ICON_GAP = 8
SIDEBAR_GROUP_GAP = 16

TOOLBAR_HEIGHT = 52
CONTENT_MARGIN = 24
CONTENT_TOP = 4
CAPSULE_HEIGHT = 34
CAPSULE_SEGMENT = 36
CAPSULE_WIDTH = 2 * CAPSULE_SEGMENT
TITLE_GAP = 16

CARD_RADIUS = 12
CARD_GAP = 8
CARD_TEXT_INSET = 12
SECTION_ABOVE = 16
SECTION_LINE = 16
SECTION_BELOW = 8

ROW_SINGLE = 40
ROW_DOUBLE = 52
ROW_TOP_PAD = 12
ROW_HEADER_PAD = 16
APPEARANCE_ROW = 92
ROW_ICON_GAP = 8
BUTTON_GAP = 8
BUTTON_HEIGHT = 28           # GlassButton (pedido 22/11 06:25): 28, padding 0 14, raio 14
FOOTER_ROW = ROW_DOUBLE      # linha de ações dentro do cartão

SWITCH_SIZE = (32, 18)

# Itens da barra lateral: (chave, SF Symbol, cor do sistema). None = separação de grupo.
# Cores por nome (NSColor.systemXColor) para seguir claro/escuro e Contraste Alto do sistema.
SIDEBAR_ITEMS = (
    ("overview", "display.2", "systemBlue"),
    ("timeline", "square.grid.2x2.fill", "systemIndigo"),
    ("capture", "camera.viewfinder", "systemGray"),
    ("crossing", "arrow.left.arrow.right", "systemGreen"),
    ("keyboard", "keyboard", "systemGray"),
    ("clipboard", "doc.on.clipboard", "systemOrange"),
    None,
    ("permissions", "hand.raised.fill", "systemBlue"),
    ("appearance", "circle.lefthalf.filled", "labelColor"),
    ("connection", "network", "systemBlue"),
)

# --- Linha do Tempo ------------------------------------------------------------------------------
THUMB_SIZE = (360, 225)
THUMB_COLUMNS = 3
THUMB_GAP_X = 32
THUMB_GAP_Y = 24
THUMB_LABEL_GAP = 8
CAPTURE_THUMB = (184, 115)
CAPTURE_COUNT = 6
CAPTURE_GAP = 8
CAPTURE_PANEL_PAD = 16

# --- Captura -----------------------------------------------------------------------------------
MARKUP_GAP = 16
SIZE_LABEL_GAP = 8


def _center_y(rect: Rect) -> float:
    return rect[1] + rect[3] / 2


def _center_x(rect: Rect) -> float:
    return rect[0] + rect[2] / 2


def _right(rect: Rect) -> float:
    return rect[0] + rect[2]


def center_in(outer: Rect, size: Tuple[float, float]) -> Rect:
    """`size` centrado na vertical dentro de `outer`, encostado à esquerda; y arredondado ao pt."""
    w, h = size
    return (outer[0], float(round(outer[1] + (outer[3] - h) / 2)), w, h)


# ================================================================================================
# Janela de ajustes
# ================================================================================================

@dataclass(frozen=True)
class SidebarLayout:
    width: float
    search: Rect
    search_lead: Rect
    app_icon: Rect
    items: Tuple[Tuple[str, Rect, Rect], ...]  # (chave, linha, ícone)

    def icon_centers_x(self) -> List[float]:
        return [_center_x(self.search_lead), _center_x(self.app_icon)] + [_center_x(i) for _, _, i in self.items]


def sidebar_width_for(window_width: float) -> float:
    """Largura da lateral pela largura da janela (conteúdo): 200 a partir de 760, 184 de 720 a 759, 56 abaixo."""
    if window_width >= SIDEBAR_WIDE_FROM:
        return SIDEBAR_WIDTH
    if window_width >= SIDEBAR_RAIL_BELOW:
        return SIDEBAR_NARROW
    return SIDEBAR_RAIL


def is_rail(sidebar_width: float) -> bool:
    return sidebar_width <= SIDEBAR_RAIL


def icon_center_x(sidebar_width: float = SIDEBAR_WIDTH) -> float:
    return SIDEBAR_RAIL_ICON_CENTER_X if is_rail(sidebar_width) else SIDEBAR_ICON_CENTER_X


def item_icon_inset(sidebar_width: float = SIDEBAR_WIDTH) -> float:
    """x do ícone dentro da linha: ITEM_PAD na lateral larga; centrado (centro x=28) no trilho de 56."""
    if is_rail(sidebar_width):
        return (sidebar_width - 2 * SIDEBAR_PAD - ITEM_ICON) / 2
    return ITEM_PAD


def sidebar_layout(items: Sequence = SIDEBAR_ITEMS, width: float = SIDEBAR_WIDTH) -> SidebarLayout:
    """Lateral na largura dada. No trilho (56) o ritmo vertical é o mesmo; só somem os textos e a busca
    (o nome do item fica na dica e no nome acessível)."""
    inner_x = SIDEBAR_PAD
    inner_w = width - 2 * SIDEBAR_PAD
    cx = icon_center_x(width)
    y = LIGHTS_BLOCK
    search = (inner_x, y, inner_w, SEARCH_HEIGHT)
    lead = (cx - SEARCH_LEAD_BOX / 2, y + (SEARCH_HEIGHT - SEARCH_LEAD_BOX) / 2,
            SEARCH_LEAD_BOX, SEARCH_LEAD_BOX)
    y += SEARCH_HEIGHT + SEARCH_GAP_BELOW + ACCOUNT_PAD_TOP
    app_icon = (cx - APP_ICON / 2, y, APP_ICON, APP_ICON)
    y += APP_ICON + ACCOUNT_PAD_BOTTOM
    rows = []
    inset = item_icon_inset(width)
    for it in items:
        if it is None:
            y += SIDEBAR_GROUP_GAP
            continue
        key = it[0]
        row = (inner_x, y, inner_w, ITEM_HEIGHT)
        icon = (inner_x + inset, y + (ITEM_HEIGHT - ITEM_ICON) / 2, ITEM_ICON, ITEM_ICON)
        rows.append((key, row, icon))
        y += ITEM_HEIGHT
    return SidebarLayout(width, search, lead, app_icon, tuple(rows))


def content_width(window_width: float, divider: float = 1) -> float:
    """Largura dos cartões: janela − lateral − divisória − 24 − 24 (652 numa janela de 900 sem divisória)."""
    return window_width - sidebar_width_for(window_width) - divider - 2 * CONTENT_MARGIN


def within_tolerance(size: Tuple[float, float], target: Tuple[float, float] = WINDOW_DEFAULT,
                     tol: float = WINDOW_TOLERANCE) -> bool:
    return all(abs(s - t) <= t * tol for s, t in zip(size, target))


def _overlap(a: Rect, b: Rect) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def restore_window_frame(saved, works: Sequence[Rect], fallback: Rect,
                         default: Tuple[float, float] = WINDOW_DEFAULT,
                         minimum: Tuple[float, float] = WINDOW_MIN) -> Rect:
    """Quadro normal da janela ao abrir (D-KEY-2). `works` = áreas úteis (visibleFrame) dos monitores que
    existem agora; `fallback` = área útil do monitor do cursor.

    - Sem quadro salvo (ou inválido): `default` centrado em `fallback`.
    - Com quadro salvo: no monitor que mais o cobre; se nenhum o cobre (monitor sumiu), centraliza de novo
      no `fallback` com o tamanho salvo.
    - Sempre limitado à área útil (tamanho entre `minimum` e a área; posição dentro dela)."""
    import math
    frame = None
    try:
        x, y, w, h = (float(v) for v in saved)
        if all(math.isfinite(v) for v in (x, y, w, h)) and w > 0 and h > 0:
            frame = (x, y, w, h)
    except (TypeError, ValueError):
        frame = None
    if frame is None:
        work, (w, h), center = fallback, default, True
    else:
        scored = [(_overlap(frame, tuple(wk)), tuple(wk)) for wk in works]
        best = max(scored, key=lambda s: s[0]) if scored else (0.0, None)
        if best[0] > 0:
            work, (x, y, w, h), center = best[1], frame, False
        else:
            work, (w, h), center = fallback, frame[2:], True
    wx, wy, ww, wh = (float(v) for v in work)
    w = min(ww, max(minimum[0], w))
    h = min(wh, max(minimum[1], h))
    if center:
        x, y = wx + (ww - w) / 2, wy + (wh - h) / 2
    x = min(max(x, wx), wx + ww - w)
    y = min(max(y, wy), wy + wh - h)
    return (x, y, w, h)


@dataclass(frozen=True)
class Toolbar:
    frame: Rect
    capsule: Rect
    title_x: float


def toolbar_layout(detail_width: float) -> Toolbar:
    """Barra de ferramentas do painel de detalhe (x relativo ao painel, sem a lateral)."""
    cap = (CONTENT_MARGIN, (TOOLBAR_HEIGHT - CAPSULE_HEIGHT) / 2, CAPSULE_WIDTH, CAPSULE_HEIGHT)
    return Toolbar((0, 0, detail_width, TOOLBAR_HEIGHT), cap, CONTENT_MARGIN + CAPSULE_WIDTH + TITLE_GAP)


# Mensagem da janela (salvo, erros, dica da página) na barra 52, à direita do título. No Nativo
# ela substitui a barra de pé legada, que não está no mockup; o texto continua o mesmo (_say).
TOOLBAR_TITLE_HEIGHT = 20
TOOLBAR_MESSAGE_SIZE = 11
TOOLBAR_MESSAGE_HEIGHT = 14
TOOLBAR_MESSAGE_GAP = 16


def toolbar_message_frames(detail_width: float, title_width: float) -> Tuple[Rect, Rect]:
    """(título, mensagem). O título fica com a largura medida (até o que couber); a mensagem
    ocupa o resto até a margem direita de 24, alinhada à direita e truncada no fim. Os dois
    centram na vertical da barra; sem espaço, a mensagem tem largura 0 (o título não corta)."""
    tb = toolbar_layout(detail_width)
    right = detail_width - CONTENT_MARGIN
    title_w = max(0.0, min(float(title_width), right - tb.title_x))
    title = (tb.title_x, (TOOLBAR_HEIGHT - TOOLBAR_TITLE_HEIGHT) / 2, title_w, TOOLBAR_TITLE_HEIGHT)
    mx = tb.title_x + title_w + TOOLBAR_MESSAGE_GAP
    message = (min(mx, right), (TOOLBAR_HEIGHT - TOOLBAR_MESSAGE_HEIGHT) / 2, max(0.0, right - mx),
               TOOLBAR_MESSAGE_HEIGHT)
    return title, message


# Título da janela (pedido 23/11 14:50, "centraliza o nome do app"): ícone BackOS 16 + "BackOS" 13
# medium em cinza secundário (lê como título da janela, não como parte do título da página), CENTRADO NA JANELA
# INTEIRA (lateral + painel), na faixa 52 dos semáforos. O título da página continua à esquerda, depois da
# cápsula (Ajustes do Sistema); se o centro encostar nele ou na margem direita, a marca some (janela estreita)
# em vez de cobrir o título.
# 23/11 19:54: com a janela de 960 a marca volta a 13 pt e ícone 16; depois de "Visão Geral" sobram ~44 de folga.
BRAND_ICON = 16
BRAND_GAP = 5
BRAND_CLEAR = 20           # mínimo entre as caixas medidas do título e da marca
BRAND_SIZE = 13
NO_RECT: Rect = (0.0, 0.0, 0.0, 0.0)


def toolbar_brand_frames(detail_width: float, title_width: float, brand_text_width: float,
                         sidebar_width: float) -> Tuple[Rect, Rect, Rect]:
    """(título, marca, mensagem), x relativos à barra do painel. A marca centra em
    (lateral + painel) / 2; a mensagem fica entre a marca e a margem direita."""
    title, message = toolbar_message_frames(detail_width, title_width)
    if brand_text_width <= 0:
        return title, NO_RECT, message
    bw = BRAND_ICON + BRAND_GAP + float(brand_text_width)
    bx = (sidebar_width + detail_width) / 2 - sidebar_width - bw / 2
    right = detail_width - CONTENT_MARGIN
    title_end = title[0] + title[2]
    if bx < title_end + BRAND_CLEAR or bx + bw > right:
        return title, NO_RECT, message
    brand = (bx, (TOOLBAR_HEIGHT - TOOLBAR_TITLE_HEIGHT) / 2, bw, TOOLBAR_TITLE_HEIGHT)
    mx = bx + bw + TOOLBAR_MESSAGE_GAP
    message = (min(mx, right), (TOOLBAR_HEIGHT - TOOLBAR_MESSAGE_HEIGHT) / 2, max(0.0, right - mx),
               TOOLBAR_MESSAGE_HEIGHT)
    return title, brand, message


# Rodapé do painel com a mensagem do _say (23/11 16:07: fora da barra 52). Só avisos de verdade
# aparecem; as dicas fixas das páginas (ink_2) ficam escondidas, como no mockup sem rodapé.
FOOTER_MESSAGE_HEIGHT = 30


def footer_message_shown(text: str, ink: str) -> bool:
    return bool(text) and ink in MESSAGE_INK


# Tinta legada de _say -> cor do sistema na barra Nativa (sem cor solta: NSColor por nome).
MESSAGE_INK = {"fault": "systemRedColor", "amber": "systemOrangeColor", "signal": "labelColor"}


def message_color_name(ink: str) -> str:
    return MESSAGE_INK.get(ink, "secondaryLabelColor")


# Tipos de linha do formulário.
ROW_KINDS = ("single", "double", "top", "header")


@dataclass(frozen=True)
class RowSpec:
    kind: str = "single"
    control: Tuple[float, float] = (0, 0)   # tamanho do controle à direita (0 = sem controle)
    icon: Tuple[float, float] = (0, 0)      # ícone à esquerda (0 = sem ícone)
    height: Optional[float] = None          # só para "top"/"header": altura pedida (vira múltiplo de 4)


@dataclass(frozen=True)
class Block:
    """Um bloco do formulário: título de secção opcional, um cartão com linhas e botões abaixo."""
    rows: Tuple[RowSpec, ...]
    title: Optional[str] = None
    buttons: Tuple[float, ...] = ()          # larguras dos botões da linha de ações (direita->esquerda na tela)


@dataclass(frozen=True)
class RowLayout:
    frame: Rect
    kind: str
    text_x: float
    control: Optional[Rect]
    icon: Optional[Rect]


@dataclass(frozen=True)
class BlockLayout:
    title: Optional[Rect]
    card: Rect
    rows: Tuple[RowLayout, ...]
    buttons: Tuple[Rect, ...]


def round_up4(value: float) -> int:
    return int(-(-value // HALF_STEP) * HALF_STEP)


def row_height(spec: RowSpec) -> int:
    if spec.kind == "single":
        return ROW_SINGLE
    if spec.kind == "double":
        return ROW_DOUBLE
    if spec.kind in ("top", "header"):
        pad = ROW_HEADER_PAD if spec.kind == "header" else ROW_TOP_PAD
        wanted = spec.height if spec.height is not None else spec.control[1] + 2 * pad
        return round_up4(max(wanted, ROW_SINGLE))
    raise ValueError(f"tipo de linha desconhecido: {spec.kind}")


def _row_layout(x: float, y: float, width: float, spec: RowSpec) -> RowLayout:
    h = row_height(spec)
    frame = (x, y, width, h)
    text_x = x + CARD_TEXT_INSET
    icon = None
    if spec.icon[0]:
        if spec.kind in ("top", "header"):
            pad = ROW_HEADER_PAD if spec.kind == "header" else ROW_TOP_PAD
            icon = (text_x, y + pad, *spec.icon)
        else:
            icon = center_in((text_x, y, 0, h), spec.icon)
        text_x = icon[0] + icon[2] + ROW_ICON_GAP
    control = None
    if spec.control[0]:
        cw, ch = spec.control
        cx = x + width - CARD_TEXT_INSET - cw
        if spec.kind in ("top", "header"):
            pad = ROW_HEADER_PAD if spec.kind == "header" else ROW_TOP_PAD
            control = (cx, y + pad, cw, ch)
        else:
            control = (cx, float(round(y + (h - ch) / 2)), cw, ch)
    return RowLayout(frame, spec.kind, text_x, control, icon)


LABEL_LINE = 16
SUBTITLE_LINE = 14
SUBTITLE_GAP = 2


def label_block(row: RowLayout, subtitle: bool) -> Rect:
    """Bloco rótulo(+subtítulo): centrado na vertical da linha; em linha alta, no topo (padding)."""
    h = LABEL_LINE + (SUBTITLE_GAP + SUBTITLE_LINE if subtitle else 0)
    right = (row.control[0] - ROW_ICON_GAP) if row.control else row.frame[0] + row.frame[2] - CARD_TEXT_INSET
    if row.kind in ("top", "header"):
        top = row.frame[1] + (ROW_HEADER_PAD if row.kind == "header" else ROW_TOP_PAD)
    else:
        top = float(round(row.frame[1] + (row.frame[3] - h) / 2))
    return (row.text_x, top, right - row.text_x, h)


def value_beside_button(label_x: float, label_need: float, value_need: float, button_x: float,
                        value_max: float = 200, gap: float = ROW_ICON_GAP) -> Tuple[float, float, float]:
    """Linha «rótulo … valor [Botão]» (Este Mac: Nome … 192.0.2.20 [Renomear…]).

    O valor mede o próprio texto (não uma caixa fixa de 200) e fica rente ao botão, 8 antes; o
    rótulo termina 8 antes do valor. Nenhuma moldura cobre a outra em largura nenhuma (iter 11: a
    caixa fixa de 200 invadia o rótulo, «labels overlap: 'Nome' e '192'»). Se não couber tudo, o
    rótulo ganha a largura do texto dele e o valor encolhe (trunca no meio no AppKit), nunca o
    contrário. Devolve (largura do rótulo, x do valor, largura do valor)."""
    right = button_x - gap
    value_w = min(value_need, value_max)
    value_x = right - value_w
    label_w = value_x - gap - label_x
    if label_w < label_need:
        value_w = max(0.0, right - gap - label_x - label_need)
        value_x = right - value_w
        label_w = max(0.0, value_x - gap - label_x)
    return label_w, value_x, value_w


STATUS_SEPARATOR = " · "


def status_runs(parts: Sequence[str]) -> List[str]:
    """Rodapé da lateral «estado · nome · 12 ms» em pedaços separados (iter 13): cada pedaço é um
    campo próprio, então o estado traduzido, o nome que o usuário deu e a latência nunca se misturam
    numa string só (o pseudo-idioma reprovava '⟦Wàîtîng⟧ · Windows PC'). Vazios caem fora; o
    separador entra entre dois pedaços."""
    out: List[str] = []
    for part in parts:
        if not part:
            continue
        if out:
            out.append(STATUS_SEPARATOR)
        out.append(part)
    return out


def inline_runs(x: float, available: float, widths: Sequence[float],
                flexible: int = -1) -> List[Tuple[float, float]]:
    """Pedaços lado a lado numa linha (x, largura) a partir de `x`. Cada um mede o próprio texto;
    se a soma passar de `available`, só o pedaço `flexible` encolhe (trunca no AppKit) e os seguintes
    andam junto; se nem assim couber, os do fim encolhem até 0. Nenhum pedaço cobre o outro."""
    widths = [max(0.0, float(w)) for w in widths]
    if not widths:
        return []
    over = sum(widths) - max(0.0, available)
    if over > 0 and -len(widths) <= flexible < len(widths):
        i = flexible % len(widths)
        cut = min(widths[i], over)
        widths[i] -= cut
        over -= cut
    out, cursor, room = [], x, max(0.0, available)
    for w in widths:
        w = min(w, room)
        out.append((cursor, w))
        cursor += w
        room -= w
    return out


def form_layout(detail_width: float, blocks: Sequence[Block]) -> List[BlockLayout]:
    """Cartões do formulário no painel de detalhe, abaixo da barra de ferramentas."""
    x = CONTENT_MARGIN
    width = detail_width - 2 * CONTENT_MARGIN
    y = TOOLBAR_HEIGHT + CONTENT_TOP
    out = []
    for i, block in enumerate(blocks):
        title = None
        if block.title:
            y += SECTION_ABOVE - (CARD_GAP if i else 0)  # o cartão anterior já deixou 8 abaixo
            title = (x + CARD_TEXT_INSET, y, width - 2 * CARD_TEXT_INSET, SECTION_LINE)
            y += SECTION_LINE + SECTION_BELOW
        rows = []
        ry = y
        for spec in block.rows:
            r = _row_layout(x, ry, width, spec)
            rows.append(r)
            ry += r.frame[3]
        buttons = []
        if block.buttons:
            # Pedido 22/11 06:25: as ações ficam DENTRO do cartão, como última linha de 52; botões de
            # vidro à direita, borda direita = cartão − 12 e base = base do cartão − 12. Nunca soltos.
            bx = x + width - CARD_TEXT_INSET
            by = ry + FOOTER_ROW - CARD_TEXT_INSET - BUTTON_HEIGHT
            for bw in block.buttons:
                bx -= bw
                buttons.append((bx, by, bw, BUTTON_HEIGHT))
                bx -= BUTTON_GAP
            ry += FOOTER_ROW
        card = (x, y, width, ry - y)
        y = ry + CARD_GAP
        out.append(BlockLayout(title, card, tuple(rows), tuple(buttons)))
    return out


# Páginas aprovadas (mockups mac-overview / mac-aparencia), em termos de RowSpec.
def overview_blocks(switch=SWITCH_SIZE, button_w=(132, 116)) -> List[Block]:
    return [
        Block((RowSpec("header", icon=(56, 56), height=56 + 2 * ROW_HEADER_PAD), RowSpec("single", control=switch))),
        Block((RowSpec("double", icon=(28, 28), control=(16, 16)), RowSpec("double", icon=(28, 28), control=(16, 16))),
              title="computers", buttons=button_w),
        Block((RowSpec("single", control=(84, BUTTON_HEIGHT)), RowSpec("single"), RowSpec("double", control=(50, 22))),
              title="this_mac"),
    ]


def appearance_blocks(switch=SWITCH_SIZE, popup=(240, 24)) -> List[Block]:
    return [
        Block((RowSpec("top", control=(236, 64), height=APPEARANCE_ROW), RowSpec("single"))),
        Block((RowSpec("double", control=popup), RowSpec("single")), title="language"),
        Block((RowSpec("single", control=switch), RowSpec("single", control=switch)), title="menu_bar"),
    ]


# ================================================================================================
# Linha do Tempo
# ================================================================================================

# Ritmo vertical do mockup mac-timeline (1440x900): barra do topo a 22, cabeçalho 24 abaixo dela,
# grade 8 abaixo do cabeçalho, painel de capturas a 56 do pé (com o próprio cabeçalho), atalhos a 14.
TIMELINE_TOP = 22
TIMELINE_BAR_H = 32
TIMELINE_HEADER_ABOVE = 24
TIMELINE_HEADER_H = 16
TIMELINE_HEADER_BELOW = 8
THUMB_LABEL_H = 16
PANEL_BOTTOM = 56
PANEL_HEADER_H = 20
PANEL_HEADER_BELOW = 8
PANEL_RADIUS = 20
HINTS_BOTTOM = 14
HINTS_H = 28


@dataclass(frozen=True)
class TimelineLayout:
    grid: Rect
    thumbs: Tuple[Rect, ...]
    labels: Tuple[Rect, ...]
    header: Rect
    panel: Rect
    captures: Tuple[Rect, ...]
    top_bar: Rect
    shortcut_bar: Rect
    capacity: int  # quantas janelas cabem acima do painel (o resto vai para a página seguinte)

    @property
    def header_x(self) -> float:
        return self.header[0]


def grid_width(columns: int = THUMB_COLUMNS) -> int:
    return columns * THUMB_SIZE[0] + (columns - 1) * THUMB_GAP_X


def _row_pitch() -> int:
    return THUMB_SIZE[1] + THUMB_LABEL_GAP + THUMB_LABEL_H + THUMB_GAP_Y


def timeline_layout(screen: Tuple[float, float], windows: int, top_bar=(420, TIMELINE_BAR_H),
                    shortcut_bar=(560, HINTS_H)) -> TimelineLayout:
    """Tela cheia, topo-esquerdo. `windows` = janelas na página; `capacity` diz quantas cabem."""
    sw, sh = screen
    gw = grid_width()
    gx = float(round((sw - gw) / 2))
    tw, th = THUMB_SIZE
    top = (float(round((sw - top_bar[0]) / 2)), TIMELINE_TOP, *top_bar)
    header = (gx, TIMELINE_TOP + top_bar[1] + TIMELINE_HEADER_ABOVE, gw, TIMELINE_HEADER_H)
    grid_top = header[1] + TIMELINE_HEADER_H + TIMELINE_HEADER_BELOW
    cw, ch = CAPTURE_THUMB
    panel_h = 2 * CAPTURE_PANEL_PAD + PANEL_HEADER_H + PANEL_HEADER_BELOW + ch
    panel = (gx - CAPTURE_PANEL_PAD, sh - PANEL_BOTTOM - panel_h, gw + 2 * CAPTURE_PANEL_PAD, panel_h)
    caps_y = panel[1] + CAPTURE_PANEL_PAD + PANEL_HEADER_H + PANEL_HEADER_BELOW
    caps = tuple((gx + i * (cw + CAPTURE_GAP), caps_y, cw, ch) for i in range(CAPTURE_COUNT))
    room = panel[1] - THUMB_GAP_Y - grid_top + THUMB_GAP_Y  # a última linha não leva gap abaixo
    rows_fit = max(1, int(room // _row_pitch()))
    capacity = rows_fit * THUMB_COLUMNS
    shown = min(windows, capacity)
    thumbs, labels = [], []
    for i in range(shown):
        c, r = i % THUMB_COLUMNS, i // THUMB_COLUMNS
        x = gx + c * (tw + THUMB_GAP_X)
        y = grid_top + r * _row_pitch()
        thumbs.append((x, y, tw, th))
        labels.append((x, y + th + THUMB_LABEL_GAP, tw, THUMB_LABEL_H))
    rows = max(1, -(-shown // THUMB_COLUMNS))
    grid_h = rows * _row_pitch() - THUMB_GAP_Y
    sc = (float(round((sw - shortcut_bar[0]) / 2)), sh - HINTS_BOTTOM - shortcut_bar[1], *shortcut_bar)
    return TimelineLayout((gx, grid_top, gw, grid_h), tuple(thumbs), tuple(labels), header, panel, caps, top, sc,
                          capacity)


# ================================================================================================
# Captura (origem embaixo-esquerda)
# ================================================================================================

def _overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def markup_bar_origin(selection: Rect, bar_size: Tuple[float, float], bounds: Tuple[float, float],
                      gap: float = MARKUP_GAP, avoid: Optional[Rect] = None) -> Tuple[float, float]:
    """Barra de Marcação centrada na seleção, `gap` acima. Sem espaço acima: abaixo, mesmo gap.
    Sem espaço nem abaixo: dentro do topo da seleção. Sempre na tela (o centro só cede na borda).
    `avoid` (a barra de modos, sempre visível) conta como falta de espaço: a posição que a cobriria
    é pulada; se todas cobrirem, desce dentro da seleção até ficar `gap` abaixo dela."""
    x, y, w, h = selection
    bw, bh = bar_size
    W, H = bounds
    left = float(round(min(max(x + (w - bw) / 2, 0), max(W - bw, 0))))
    inside = max(min(y + h - gap - bh, H - bh), 0)
    for bottom, fits in ((y + h + gap, y + h + gap + bh <= H), (y - gap - bh, y - gap - bh >= 0), (inside, True)):
        if fits and (avoid is None or not _overlap((left, bottom, bw, bh), avoid)):
            return left, float(bottom)
    return left, float(max(min(inside, avoid[1] - gap - bh), 0))


def size_label_origin(selection: Rect, label_size: Tuple[float, float], bounds: Tuple[float, float],
                      gap: float = SIZE_LABEL_GAP, avoid: Optional[Rect] = None) -> Tuple[float, float]:
    """Etiqueta LxA com a borda direita na borda direita da seleção, `gap` abaixo. Dentro do pé
    da seleção quando não cabe abaixo ou quando cobriria `avoid` (a barra de Marcação que desceu)."""
    x, y, w, h = selection
    lw, lh = label_size
    W, _ = bounds
    left = min(max(x + w - lw, 0), max(W - lw, 0))
    bottom = y - gap - lh
    if bottom < 0 or (avoid is not None and _overlap((left, bottom, lw, lh), avoid)):
        bottom = y + gap
    return float(left), float(bottom)


def hud_origin(hud_size: Tuple[float, float], bounds: Tuple[float, float], bottom: float = 48) -> Tuple[float, float]:
    """HUD de instrução centrado na horizontal da tela."""
    return float(round((bounds[0] - hud_size[0]) / 2)), float(bottom)


# ================================================================================================
# Auditor: frames medidos -> desvios
# ================================================================================================

@dataclass
class Audit:
    findings: List[str] = field(default_factory=list)
    measured: Dict[str, object] = field(default_factory=dict)

    def check(self, name: str, got: float, want: float, tol: float = TOLERANCE):
        self.measured[name] = got
        if abs(got - want) > tol:
            self.findings.append(f"{name}: medido {got:g}, esperado {want:g} (+-{tol:g})")

    @property
    def ok(self) -> bool:
        return not self.findings


def audit_settings(window_width: float, sidebar_icons: Sequence[Rect], capsule: Rect, cards: Sequence[Rect],
                   section_titles: Sequence[Tuple[Rect, Rect]], rows: Sequence[Tuple[str, Rect, Sequence[Rect]]],
                   detail_x: float = SIDEBAR_WIDTH) -> Audit:
    """Frames medidos na janela inteira (topo-esquerdo).

    sidebar_icons: busca, ícone do app e ícones dos itens; capsule: voltar/avançar;
    cards: cartões; section_titles: (título, cartão abaixo); rows: (tipo, linha, [rótulo, controle...])."""
    a = Audit()
    for i, r in enumerate(sidebar_icons):
        a.check(f"lateral.icone[{i}].centro_x", _center_x(r), SIDEBAR_ICON_CENTER_X)
    for i, c in enumerate(cards):
        a.check(f"cartao[{i}].margem_esq", c[0] - detail_x, CONTENT_MARGIN)
        a.check(f"cartao[{i}].margem_dir", window_width - _right(c), CONTENT_MARGIN)
        a.check(f"capsula_x_vs_cartao[{i}]", capsule[0], c[0])
    for i, (t, c) in enumerate(section_titles):
        a.check(f"secao[{i}].x", t[0], c[0] + CARD_TEXT_INSET)
        a.check(f"secao[{i}].abaixo", c[1] - _right_y(t), SECTION_BELOW)
    for i, (kind, row, parts) in enumerate(rows):
        a.check(f"linha[{i}].altura_mult4", row[3] % HALF_STEP, 0, tol=0)  # 51 passaria em +-1
        if kind in ("single", "double"):
            a.check(f"linha[{i}].altura", row[3], ROW_SINGLE if kind == "single" else ROW_DOUBLE)
            for j, p in enumerate(parts):
                a.check(f"linha[{i}].parte[{j}].centro_y", _center_y(p), _center_y(row))
    return a


def _right_y(rect: Rect) -> float:
    return rect[1] + rect[3]


def audit_timeline(screen_width: float, thumbs: Sequence[Rect], header: Rect, panel: Rect, captures: Sequence[Rect],
                   centered: Dict[str, Rect]) -> Audit:
    a = Audit()
    for i, t in enumerate(thumbs):
        a.check(f"miniatura[{i}].largura", t[2], THUMB_SIZE[0])
        a.check(f"miniatura[{i}].altura", t[3], THUMB_SIZE[1])
    if thumbs:
        gx = min(t[0] for t in thumbs)
        gr = max(_right(t) for t in thumbs)
        a.check("grade.sobra_esq_vs_dir", gx - 0, screen_width - gr)
        a.check("cabecalho.x", header[0], gx)
        if captures:
            a.check("capturas.x_vs_grade", min(c[0] for c in captures), gx)
    if captures:
        left = min(c[0] for c in captures) - panel[0]
        right = _right(panel) - max(_right(c) for c in captures)
        a.check("painel.sobra_esq", left, CAPTURE_PANEL_PAD)
        a.check("painel.sobra_dir", right, CAPTURE_PANEL_PAD)
    for name, r in centered.items():
        a.check(f"{name}.centro_x", _center_x(r), screen_width / 2, tol=0)
    return a


def audit_capture(selection: Rect, markup_bar: Rect, size_label: Rect) -> Audit:
    """Origem embaixo-esquerda (AppKit)."""
    a = Audit()
    a.check("marcacao.centro_x", _center_x(markup_bar), _center_x(selection))
    a.check("marcacao.acima", markup_bar[1] - _right_y(selection), MARKUP_GAP)
    a.check("etiqueta.borda_dir", _right(size_label), _right(selection))
    a.check("etiqueta.abaixo", selection[1] - _right_y(size_label), SIZE_LABEL_GAP)
    return a


# --- switch do Nativo (23/11 19:54) ---------------------------------------------------------
# Controle desenhado por nós no lugar do NSSwitch: ligado = azul do sistema (o mesmo destaque dos botões,
# glass_tokens_mac.accent_blue) MESMO com a janela inativa; desligado = trilho cinza do sistema. Botão branco
# que desliza em SWITCH_ANIM s (sem animação com "Reduzir movimento").
SWITCH_ANIM = 0.15
SWITCH_KNOB_INSET = 1.5
SWITCH_OFF = {"dark": (1.0, 1.0, 1.0, 0.16), "light": (0.0, 0.0, 0.0, 0.09)}
SWITCH_DISABLED_ALPHA = 0.5


def switch_geometry(width: float, height: float, progress: float) -> Tuple[Rect, Rect]:
    """(trilho, botão) para um switch de `width`x`height`; `progress` 0 = desligado (botão à esquerda),
    1 = ligado (à direita)."""
    p = min(1.0, max(0.0, float(progress)))
    d = height - 2 * SWITCH_KNOB_INSET
    x = SWITCH_KNOB_INSET + p * (width - 2 * SWITCH_KNOB_INSET - d)
    return (0.0, 0.0, float(width), float(height)), (x, SWITCH_KNOB_INSET, d, d)


def switch_progress(start: float, end: float, t: float) -> float:
    """Posição animada em t (0..1 da duração), ease-out cúbico."""
    t = min(1.0, max(0.0, float(t)))
    eased = 1 - (1 - t) ** 3
    return start + (end - start) * eased


def mix_rgba(a, b, t: float):
    t = min(1.0, max(0.0, float(t)))
    if t in (0.0, 1.0):                       # pontas exatas (sem resto de ponto flutuante)
        return tuple(float(x) for x in (b if t else a))
    return tuple(float(x) + (float(y) - float(x)) * t for x, y in zip(a, b))


def switch_track_color(accent, theme: str, progress: float, enabled: bool = True):
    """Cor do trilho: cinza do sistema (desligado) → azul do sistema (ligado), sem olhar se a janela
    está ativa. Desabilitado: metade da opacidade."""
    import glass_tokens_mac as G
    on = G.accent_blue(accent, theme)
    rgba = mix_rgba(SWITCH_OFF[theme], on, progress)
    if not enabled:
        rgba = rgba[:3] + (rgba[3] * SWITCH_DISABLED_ALPHA,)
    return rgba
