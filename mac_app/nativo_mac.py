"""Peças AppKit do visual Nativo (Ajustes do Sistema) montadas na geometria de `nativo_layout`.

Tudo em views "flipped" (topo-esquerdo) com frames fixos vindos do layout, para que o
alinhamento seja exatamente o da spec e não dependa de constraints. Cada peça medível leva um
identificador de acessibilidade `nativo.*`; `frames_by_id(window)` lê os frames reais e
`audit_window(ids, largura)` devolve os desvios. A parte de identificadores é pura e roda no PC.

Cores e fontes só do sistema: labelColor/secondaryLabelColor, controlAccentColor, NSColor.systemX,
systemFont, SF Symbols (só no Mac; nada é copiado para o PC).

Identificadores:
  nativo.sidebar.icon.<i>         busca (0), ícone do app (1), itens (2..)
  nativo.capsule                  voltar/avançar
  nativo.card.<b>                 cartão do bloco b
  nativo.section.<b>              título de secção acima do cartão b
  nativo.row.<b>.<r>.<tipo>       linha r do cartão b (tipo single/double/top/header)
  nativo.part.<b>.<r>.<k>         rótulo/controle/ícone k dentro da linha
"""

import math
import re
import time
import weakref
from typing import Dict, List, Sequence, Tuple

import glass_tokens_mac as G
import nativo_layout as L
from core.i18n import N_

Rect = Tuple[float, float, float, float]

_ROW = re.compile(r"^nativo\.row\.(\d+)\.(\d+)\.(\w+)$")
_PART = re.compile(r"^nativo\.part\.(\d+)\.(\d+)\.(\d+)$")
_NUM = re.compile(r"^nativo\.(card|section|sidebar\.icon)\.(\d+)$")


def audit_window(ids: Dict[str, Rect], window_width: float, detail_x: float = L.SIDEBAR_WIDTH) -> L.Audit:
    """Frames por identificador (janela inteira, topo-esquerdo) -> auditoria da spec."""
    icons, cards, sections, rows, parts = {}, {}, {}, {}, {}
    capsule = ids.get("nativo.capsule")
    for key, rect in ids.items():
        m = _NUM.match(key)
        if m:
            {"card": cards, "section": sections, "sidebar.icon": icons}[m.group(1)][int(m.group(2))] = rect
            continue
        m = _ROW.match(key)
        if m:
            rows[(int(m.group(1)), int(m.group(2)))] = (m.group(3), rect)
            continue
        m = _PART.match(key)
        if m:
            parts.setdefault((int(m.group(1)), int(m.group(2))), []).append(rect)
    card_list = [cards[k] for k in sorted(cards)]
    titles = [(sections[k], cards[k]) for k in sorted(sections) if k in cards]
    row_list = [(kind, rect, parts.get(k, [])) for k, (kind, rect) in sorted(rows.items())]
    a = L.audit_settings(window_width, [icons[k] for k in sorted(icons)], capsule or (0, 0, 0, 0), card_list,
                         titles, row_list, detail_x=detail_x)
    if capsule is None:
        a.findings.append("nativo.capsule: não encontrada")
    if not card_list:
        a.findings.append("nativo.card.*: nenhum cartão encontrado")
    return a


def layout_ids(detail_width: float, blocks, sidebar=None) -> Dict[str, Rect]:
    """Os identificadores e frames que o layout promete (janela inteira): o que as views devem medir."""
    s = sidebar or L.sidebar_layout()
    out = {"nativo.sidebar.icon.0": s.search_lead, "nativo.sidebar.icon.1": s.app_icon}
    for i, (_, _, icon) in enumerate(s.items):
        out[f"nativo.sidebar.icon.{i + 2}"] = icon
    shift = lambda r: (r[0] + L.SIDEBAR_WIDTH, r[1], r[2], r[3])
    out["nativo.capsule"] = shift(L.toolbar_layout(detail_width).capsule)
    for b, block in enumerate(L.form_layout(detail_width, blocks)):
        out[f"nativo.card.{b}"] = shift(block.card)
        if block.title:
            out[f"nativo.section.{b}"] = shift(block.title)
        for r, row in enumerate(block.rows):
            out[f"nativo.row.{b}.{r}.{row.kind}"] = shift(row.frame)
            # Índices fixos, os mesmos de place_control: 0 = ícone, 1 = controle, 9 = bloco do rótulo.
            for k, part in ((0, row.icon), (1, row.control)):
                if part:
                    out[f"nativo.part.{b}.{r}.{k}"] = shift(part)
            out[f"nativo.part.{b}.{r}.9"] = shift(L.label_block(row, row.kind == "double"))
    return out


# Páginas reais do app -> item da lateral (chave, SF Symbol, cor do sistema). Primeiro grupo: uso
# diário; depois do respiro (None): sistema. Mesma família de símbolos/cores do mockup mac-*.
APP_PAGE_ICONS = {
    "overview": ("display.2", "systemBlue"),
    # Mockup gen/mac.py:83: Janelas square.grid.2x2.fill #5e5ce6 (systemIndigo), Captura camera.viewfinder cinza.
    "windows": ("square.grid.2x2.fill", "systemIndigo"),
    "capture": ("camera.viewfinder", "systemGray"),
    "crossing": ("arrow.left.arrow.right", "systemGreen"),
    "keyboard": ("keyboard", "systemGray"),
    # Design (efeitos da travessia) cede o círculo meio cheio à Aparência e Idioma, como no mockup.
    "design": ("paintpalette.fill", "systemPurple"),
    "permissions": ("hand.raised.fill", "systemBlue"),
    "appearance": ("circle.lefthalf.filled", "labelColor"),
    "connection": ("network", "systemBlue"),
}
_SYSTEM_GROUP = ("permissions", "appearance", "connection")

# Página só do Nativo (o caminho antigo tem Aparência no Design e Idioma na Conexão), no formato
# de pages.PAGES: (chave, nome, símbolo, para que serve).
APPEARANCE_PAGE = ("appearance", N_("Appearance and Language"), "circle.lefthalf.filled", "")


# Itens da lateral que abrem uma tela cheia em vez de uma página da janela (SPEC-NATIVO: Janelas é a
# sobreposição ⌥Tab, Captura é o HUD ⇧⌘5). O nome de Janelas usa o contexto "section" (nota 09:20).
WINDOWS_ITEM = ("windows", "Windows", "square.grid.2x2.fill", "")
CAPTURE_ITEM = ("capture", "Capture", "camera.viewfinder", "")
ACTION_ITEMS = (WINDOWS_ITEM[0], CAPTURE_ITEM[0])


def nativo_pages(base: Sequence, actions: Sequence[str] = ()) -> List:
    """Ordem da SPEC: Visão Geral · Janelas · Captura · resto de pages.PAGES | Permissões · Aparência e
    Idioma · Conexão (Aparência logo antes de Conexão; sem Conexão, no fim). `actions` diz quais itens
    de tela cheia entram (só a lateral os pede; o menu Ver e o título da barra ficam nas páginas; um
    item sem tela real não entra)."""
    out = [p for p in base if p[0] != APPEARANCE_PAGE[0] and p[0] not in ACTION_ITEMS]
    at = next((i for i, p in enumerate(out) if p[0] == "connection"), len(out))
    out = out[:at] + [APPEARANCE_PAGE] + out[at:]
    extra = [item for item in (WINDOWS_ITEM, CAPTURE_ITEM) if item[0] in actions]
    first = next((i + 1 for i, p in enumerate(out) if p[0] == "overview"), 0)
    return out[:first] + extra + out[first:]


def page_title(key: str, name: str, tr, trc) -> str:
    """Nome visível do item: Janelas e Captura saem do contexto "section" ("Windows" sozinho colide com
    o sistema; "Capture" sozinho é o verbo do HUD, pt "Capturar"). Visão Geral também (rodada 13:45,
    item 4): a mesma string do PC (win_app/nativo/texts.py), pt "Visão Geral" e não "Visão geral"."""
    return trc("section", name) if key in SECTION_TITLES else tr(name)


SECTION_TITLES = ACTION_ITEMS + ("overview",)

# Rodada 13:45, item 5: o mockup não tem Design nem Permissões na lateral. As páginas e o código ficam
# (o menu Ver e ⌘N seguem view_pages, com todas); para onde vai o efeito de borda é a D-PAG-2, pendente.
SIDEBAR_HIDDEN = ("design", "permissions")


def sidebar_pages(pages: Sequence) -> List:
    """As páginas da lateral Nativa: as de nativo_pages sem SIDEBAR_HIDDEN, na mesma ordem."""
    return [p for p in pages if p[0] not in SIDEBAR_HIDDEN]


def relocated_overview_modules(modules: Sequence, nativo: bool) -> Dict[str, List]:
    """Rodada 13:45, item 2: {página: [módulo, ...]} dos módulos antigos que saem da Visão Geral Nativa
    (modules = ((página destino, módulo), ...)), na ordem dada. Sem o Nativo, {}: a pilha antiga fica
    inteira na Visão Geral, como antes. Nada some; só muda a página."""
    moved: Dict[str, List] = {}
    if nativo:
        for target, module in modules:
            moved.setdefault(target, []).append(module)
    return moved


def view_shortcuts(view_keys: Sequence[str]) -> Dict[str, int]:
    """⌘N de cada página, pela ordem do menu Ver (a dica da lateral diz o atalho que funciona)."""
    return {key: index + 1 for index, key in enumerate(view_keys) if index < 9}


def sidebar_account(own_name: str, peer: str, connected: bool, tr) -> Tuple[str, str]:
    """Cabeçalho da lateral como o do PC (settings_window._account): nome deste Mac e "Ligado a {nome}"
    ou "Não ligado" (rodada 13:45, item 4). Nome vazio cai em "Mac"."""
    name = own_name or tr("Mac")
    return name, (tr("Linked to {name}").format(name=peer) if connected and peer else tr("Not linked"))


def app_sidebar_items(keys: Sequence[str]) -> List:
    """Itens de `sidebar_layout` para as páginas `keys` (ordem de pages.PAGES mantida em cada grupo).
    Página sem ícone mapeado leva `gearshape` cinza em vez de sumir."""
    def item(k):
        symbol, color = APP_PAGE_ICONS.get(k, ("gearshape", "systemGray"))
        return (k, symbol, color)
    daily = [item(k) for k in keys if k not in _SYSTEM_GROUP]
    system = [item(k) for k in keys if k in _SYSTEM_GROUP]
    return daily + ([None] + system if daily and system else system)


def enabled(environ=None) -> bool:
    """Lateral Nativa ligada na janela? BackOS: ligada por padrão (ordem do dono, 23/11);
    BEAMER_NATIVO=0 (ou antigo/off/false/nao/no) volta a janela anterior."""
    import os
    value = (environ if environ is not None else os.environ).get("BEAMER_NATIVO", "")
    return value.strip().lower() not in ("0", "off", "false", "nao", "não", "no", "antigo", "legado", "old")


def min_window_width() -> float:
    """Largura mínima da janela compacta (pedido 22/11 06:53): 560 = trilho de 56 + 504 de conteúdo."""
    return float(L.WINDOW_MIN[0])


def min_window_size() -> Tuple[float, float]:
    return (float(L.WINDOW_MIN[0]), float(L.WINDOW_MIN[1]))


def step_key(keys: Sequence[str], current, direction: int):
    """Seta acima/abaixo na lateral: próxima chave, sem dar a volta nas pontas."""
    if not keys:
        return None
    if current not in keys:
        return keys[0]
    return keys[min(max(keys.index(current) + direction, 0), len(keys) - 1)]


class PageHistory:
    """Voltar/avançar da cápsula, como nos Ajustes do Sistema: abrir página nova corta o avanço;
    nas pontas não dá a volta (devolve None). Repetir a página atual não empilha."""

    def __init__(self):
        self.items: List[str] = []
        self.at = -1

    def visit(self, key):
        if 0 <= self.at < len(self.items) and self.items[self.at] == key:
            return
        del self.items[self.at + 1:]
        self.items.append(key)
        self.at = len(self.items) - 1

    def can_back(self) -> bool:
        return self.at > 0

    def can_forward(self) -> bool:
        return 0 <= self.at < len(self.items) - 1

    def move(self, direction: int):
        """-1 voltar, +1 avançar: a chave destino, ou None na ponta."""
        target = self.at + direction
        if direction == 0 or not 0 <= target < len(self.items):
            return None
        self.at = target
        return self.items[target]


def toolbar_segment_direction(segment: int) -> int:
    """Segmento clicado da cápsula -> direção (0 voltar = -1, 1 avançar = +1, outro = 0)."""
    return {0: -1, 1: 1}.get(segment, 0)


# ------------------------------------------------------------------------------------------------
# Página Aparência e Idioma (mockup mac-aparencia), parte pura.
# ------------------------------------------------------------------------------------------------

# Temas na ordem do mockup; os rótulos são as mesmas mensagens do seletor antigo (sem string nova).
THEMES = ("system", "light", "dark")
# NSAppearance que cada tema força em NSApp; Sistema = None (segue o Mac).
THEME_APPEARANCE = {"system": None, "light": "NSAppearanceNameAqua", "dark": "NSAppearanceNameDarkAqua"}
# Ordem da spec: pt-BR, en, es, fr, de, it, ja, zh-CN, ko, ru (só entram os que o app tem catálogo).
LANGUAGE_ORDER = ("pt", "en", "es", "fr", "de", "it", "ja", "zh", "ko", "ru")
# Miniatura do tema (68×46) + 6 + rótulo de 12: a coluna de 3 com gap 16 dá os 236×64 do layout.
THEME_THUMB = (68, 46)
THEME_THUMB_GAP = 16
THEME_LABEL_GAP = 6
THEME_LABEL_H = 12


def theme_appearance(choice) -> object:
    """Nome do NSAppearance para NSApp.setAppearance_ (None = segue o Mac). Valor desconhecido = Sistema."""
    return THEME_APPEARANCE.get(choice if choice in THEMES else "system")


def theme_thumb_frames(control: Rect) -> List[Tuple[str, Rect, Rect]]:
    """(tema, miniatura, rótulo) dentro do controle de 236×64, da esquerda para a direita."""
    x0, y0 = control[0], control[1]
    tw, th = THEME_THUMB
    out = []
    for i, key in enumerate(THEMES):
        x = x0 + i * (tw + THEME_THUMB_GAP)
        out.append((key, (x, y0, tw, th), (x - 8, y0 + th + THEME_LABEL_GAP, tw + 16, THEME_LABEL_H)))
    return out


def _lang_rank(code: str):
    base = code.replace("-", "_").split("_")[0].lower()
    return (LANGUAGE_ORDER.index(base) if base in LANGUAGE_ORDER else len(LANGUAGE_ORDER), code)


def language_menu(languages: Dict[str, str], automatic_label: str, resolved: str):
    """Itens do popup "Idioma": [("auto", "Automático — <nome do resolvido>"), None, (código, nome)...].
    Nomes no próprio idioma (vêm de core.i18n.LANGUAGES); só idiomas com catálogo, na ordem da spec;
    código fora da lista da spec vai para o fim, por código. None = separador."""
    own = languages.get(resolved)
    head = f"{automatic_label} — {own}" if own else automatic_label
    rest = [(code, languages[code]) for code in sorted(languages, key=_lang_rank)]
    return [("auto", head), None, *rest]


def appearance_page_rows():
    """Conteúdo da página: por bloco (título da secção ou None, [(rótulo, subtítulo ou None, controle)]),
    mensagens marcadas com N_ (traduz quem monta). Controle: "themes", "language", "login" ou
    ("info", mensagem) para texto secundário à direita.
    Só linhas que fazem algo de verdade: o idioma ainda pede reabrir (o subtítulo diz isso, não
    "muda na hora" como o mockup); cor de destaque e data/hora são do sistema e só informam.
    O mockup tem "Mostrar ícone na barra de menus", mas o app não tem essa opção: a linha fica de
    fora em vez de virar um switch que não faz nada."""
    return [
        (None, [(N_("Appearance"), N_("System follows your Mac's light or dark setting."), "themes"),
                (N_("Accent color"), None, ("info", N_("From System Settings")))]),
        (N_("Language"), [(N_("Language"), N_("BackOS changes language when it next opens."), "language"),
                          (N_("Date and time format"), None, ("info", N_("Same as the system")))]),
        (N_("Menu bar"), [(N_("Start BackOS when you log in"), None, "login")]),
    ]


POPUP_SIZE = (240, G.HEIGHT)   # popup de vidro: 28, cresce para a esquerda pelo idioma mais largo
THEMES_CONTROL = (3 * THEME_THUMB[0] + 2 * THEME_THUMB_GAP, THEME_THUMB[1] + THEME_LABEL_GAP + THEME_LABEL_H)
INFO_SIZE = (200, 16)


def appearance_blocks() -> List:
    """Blocos de `nativo_layout` para `appearance_page_rows()`: a forma do mockup com as linhas reais."""
    sizes = {"language": POPUP_SIZE, "login": L.SWITCH_SIZE}
    blocks = []
    for title, rows in appearance_page_rows():
        specs = []
        for _label, subtitle, control in rows:
            if control == "themes":
                specs.append(L.RowSpec("top", control=THEMES_CONTROL, height=L.APPEARANCE_ROW))
                continue
            size = INFO_SIZE if isinstance(control, tuple) else sizes[control]
            specs.append(L.RowSpec("double" if subtitle else "single", control=size))
        blocks.append(L.Block(tuple(specs), title=title))
    return blocks


# ------------------------------------------------------------------------------------------------
# Página Visão Geral (mockup mac-overview), parte pura: linhas com os dados reais do app.
# ------------------------------------------------------------------------------------------------

# Tom do LinkState (link_state.SIGNAL/AMBER/FAULT/INK) -> cor do sistema do ponto de estado.
STATUS_DOT = {"signal": "systemGreen", "amber": "systemOrange", "fault": "systemRed", "ink": "tertiaryLabelColor"}
HERO_ICON = (56, 56)
PEER_ICON = (28, 28)
PEER_STATUS = (160, 16)        # ponto + palavra do estado + ⓘ, alinhados à direita
RENAME_BUTTON = (84, L.BUTTON_HEIGHT)
PAIR_BUTTON_W = 132
# Ações do cartão Computadores, da direita para a esquerda (nativo_layout.form_layout): (palavras, callback,
# variante). Larguras do mockup (overview_blocks: 132, 116); a página alarga para a esquerda se o idioma pedir.
PAIR_ACTIONS = (N_("Pair Nearby…"), N_("Enter Code…"))
PAIR_ACTION_CALL = {PAIR_ACTIONS[0]: ("on_nearby", "primary"), PAIR_ACTIONS[1]: ("on_pair", "secondary")}
PAIR_ACTION_W = {PAIR_ACTIONS[0]: 132, PAIR_ACTIONS[1]: 116}
KEYCAPS = (64, G.KEYCAP_HEIGHT)   # ⌥ + Tab: 24 + 4 + 35, em múltiplo de 4
KEYCAP_GAP = G.KEYCAP_GAP


KEYCAP_CHAR_W = 7   # estimativa do avanço de 12/500 por letra; no Mac a capa mede o texto de verdade


def keycap_widths(keys) -> List[int]:
    """Keycap de vidro (22 de alto, mínimo 24, padding 0 7): um glifo (⌥) fica no mínimo de 24."""
    return [G.keycap_width(0 if len(k) == 1 else KEYCAP_CHAR_W * len(k)) for k in keys]


def keycaps_size(keys) -> Tuple[int, int]:
    """Controle das capas na medida das teclas (("⌥", "Tab") dá os 56×22 do mockup), múltiplo de 4."""
    widths = keycap_widths(keys)
    return (L.round_up4(sum(widths) + KEYCAP_GAP * max(len(widths) - 1, 0)), KEYCAPS[1])
OWN_VALUE = INFO_SIZE


def status_dot(tone) -> str:
    """Cor do sistema do ponto; tom desconhecido fica no cinza terciário (não inventa verde)."""
    return STATUS_DOT.get(tone, STATUS_DOT["ink"])


def peer_symbol(row) -> str:
    """SF Symbol da máquina: telefone, Mac ou PC (Windows/Linux/outro), pelo Row de machines.py."""
    if getattr(row, "phone", False):
        return "iphone"
    # Mesma mensagem de machines.PLATFORMS["macos"]; sem importar machines (puxa nacl, ausente no PC).
    from core.i18n import tr
    return "desktopcomputer" if row.platform == tr("Mac") else "pc"


# Rodada 13:45, item 2 (resto): o lado do mockup ("Windows 11 · à esquerda deste Mac"), espelho do
# SIDE_WORDS do PC (win_app/pages_win.py) com "this Mac"; frase inteira para cada idioma flexionar.
SIDE_WORDS = {"left": N_("to the left of this Mac"), "right": N_("to the right of this Mac"),
              "top": N_("above this Mac"), "bottom": N_("below this Mac")}


def peer_sides(settings) -> dict:
    """{token: lado} das máquinas com lado salvo nos ajustes (o mesmo `side` de core.ways.ways: onde a
    máquina fica em relação a este Mac). Sem lado válido, a máquina não entra."""
    return {entry["token"]: entry["side"] for entry in (settings or {}).get("peers", ()) or ()
            if isinstance(entry, dict) and entry.get("token") and entry.get("side") in SIDE_WORDS}


def peer_subtitle(row, shown=lambda text: text, side=None) -> str:
    """O sistema ("Windows", "iPhone") e, se houver, o lado: rodada 13:45, item 2, sem IP/porta na Visão
    Geral (o endereço fica em Conexão, no Vínculo e no ⓘ da máquina). `shown` fica pela assinatura."""
    del shown
    from core.i18n import tr
    return " · ".join(part for part in (row.platform, tr(SIDE_WORDS[side]) if side in SIDE_WORDS else "") if part)


def overview_page_rows(rows, own_name, pointer_word, *, sharing=None, timeline_keys=None,
                       empty_label=None, shown=lambda text: text, sides=None):
    """Conteúdo da Visão Geral, no formato de appearance_page_rows: por bloco (título N_ ou None,
    linhas, botões). Cada linha é um dict com kind (header/peer/switch/value/keys/empty), label,
    subtitle e o que o construtor precisa. Só entra o que o app faz de verdade:
    - `sharing` None = sem a linha "Compartilhar teclado e mouse" (o app ainda não expõe um liga/desliga
      global; o mockup tem, mas switch que não faz nada fica de fora);
    - `timeline_keys` None = sem a linha da Linha do Tempo (atalho desligado nos ajustes);
    - lista de máquinas vazia vira uma linha com `empty_label` em vez de cartão vazio.
    `rows` são machines.Row na ordem recebida; `pointer_word` é LinkState.word já traduzido."""
    hero = [{"kind": "header", "label": "BackOS", "symbol": "display.2",
             "subtitle": N_("Use one keyboard, mouse and clipboard across this Mac and your other "
                            "computers. Move the pointer to the edge of the screen to cross.")}]
    if sharing is not None:
        hero.append({"kind": "switch", "label": N_("Share keyboard and mouse"), "on": bool(sharing)})
    machines = [{"kind": "peer", "token": r.token, "label": r.label, "subtitle": peer_subtitle(r, shown, (sides or {}).get(r.token)),
                 "symbol": peer_symbol(r), "dot": status_dot(r.state.tone), "status": r.state.word}
                for r in rows]
    if not machines:
        machines = [{"kind": "empty", "label": empty_label or N_("No machines paired yet")}]
    own = [{"kind": "value", "label": N_("Name"), "value": own_name, "button": N_("Rename…")},
           {"kind": "value", "label": N_("Pointer now"), "value": pointer_word, "button": None}]
    if timeline_keys:
        # Nota 22/11 09:20: a seção chama-se Janelas (só o nome; ids timeline_* ficam). Contexto "section"
        # porque "Windows" sozinho é o sistema operacional; o rótulo já sai traduzido (`translated`).
        from core.i18n import trc
        # Translators: the name of Beamer's window switcher section (Option-Tab), not the operating system.
        own.append({"kind": "keys", "label": trc("section", "Windows"), "translated": True,
                    "keys": tuple(timeline_keys),
                    "subtitle": N_("Open windows and recent captures from both computers")})
    # Rodada 13:45, item 2: cartão "Computadores" do mockup com as ações do PC, da direita para a esquerda:
    # Parear por Perto (primário) e Digitar Código (secundário, abre a folha de pareamento).
    return [(None, hero, ()), (N_("Computers"), machines, PAIR_ACTIONS), (N_("This Mac"), own, ())]


def _overview_spec(line) -> "L.RowSpec":
    kind = line["kind"]
    if kind == "header":
        return L.RowSpec("header", icon=HERO_ICON, height=HERO_ICON[1] + 2 * L.ROW_HEADER_PAD)
    if kind == "switch":
        return L.RowSpec("single", control=L.SWITCH_SIZE)
    if kind == "peer":
        return L.RowSpec("double", icon=PEER_ICON, control=PEER_STATUS)
    if kind == "keys":
        return L.RowSpec("double", control=keycaps_size(line["keys"]))
    if kind == "value":
        return L.RowSpec("single", control=RENAME_BUTTON if line.get("button") else OWN_VALUE)
    return L.RowSpec("single")


def overview_blocks(page_rows) -> List:
    """Blocos de `nativo_layout` para `overview_page_rows(...)`; botões abaixo do cartão de máquinas."""
    return [L.Block(tuple(_overview_spec(line) for line in lines), title=title,
                    buttons=tuple(PAIR_ACTION_W.get(b, PAIR_BUTTON_W) for b in buttons))
            for title, lines, buttons in page_rows]


# ------------------------------------------------------------------------------------------------
# Página Permissões (sem mockup próprio: o padrão de Privacidade dos Ajustes do Sistema nos mesmos
# cartões, linhas e margens da spec), parte pura.
# ------------------------------------------------------------------------------------------------

PERMISSION_ICON = PEER_ICON
GRANT_BUTTON = (88, L.BUTTON_HEIGHT)
RELAUNCH_BUTTON_W = 132
STATUS_LINE = 14
PERMISSION_STATUS_GAP = 4
CAPTURE_DOT = 8
CAPTURE_DOT_GAP = 6
# Tom do texto da captura (as mesmas tintas do módulo antigo) -> cor do sistema do ponto; ink_2 = sem ponto.
CAPTURE_TONE = {"amber": "systemOrange", "signal": "systemGreen", "fault": "systemRed"}


def capture_status(access, listening, granted_at_launch, input_ready, input_error=""):
    """(mensagem N_, detalhe, tom) da captura de entrada: a mesma decisão do refresh antigo."""
    if access and listening and not granted_at_launch:
        return N_("Both granted. Relaunch BackOS so macOS passes it the keyboard."), "", "amber"
    if input_ready:
        return N_("Input capture ready."), "", "signal"
    if access and listening:
        if input_error:
            # Translators: {detail} is a diagnostic reason supplied by macOS.
            return N_("Retrying input capture… {detail}"), input_error, "fault"
        return N_("Retrying input capture…"), "", "fault"
    return (N_("BackOS needs both, granted separately. macOS only delivers keyboard events to a process "
               "started after the grant, so relaunch BackOS once you have given them."), "", "ink_2")


def permissions_page_rows(access, listening, granted_at_launch, input_ready, input_error="", note=None):
    """Conteúdo de Permissões no formato de overview_page_rows: (título N_ ou None, linhas, botões).
    Linha "permission": ícone, nome, para que serve (quebra), estado com ponto; "Conceder" só se falta
    (concedida, o estado já diz). Linha "text": parágrafo que quebra, com ponto quando tem tom.
    "Reabrir o Beamer" só aparece quando as duas foram dadas depois de abrir, como no módulo antigo."""
    def perm(key, label, purpose, symbol, color, granted):
        return {"kind": "permission", "key": key, "label": label, "subtitle": purpose, "symbol": symbol,
                "color": color, "granted": bool(granted), "status": N_("Granted") if granted else N_("Required"),
                "dot": "systemGreen" if granted else "systemOrange", "button": None if granted else N_("Grant")}
    grants = [
        perm("accessibility", N_("Accessibility"),
             N_("Lets BackOS move this Mac's pointer and type on it when another machine drives."),
             "accessibility", "systemBlue", access),
        perm("input", N_("Input Monitoring"),
             N_("Lets BackOS read this keyboard and trackpad, to send them to another machine."),
             "keyboard", "systemGray", listening),
    ]
    message, detail, tone = capture_status(access, listening, granted_at_launch, input_ready, input_error)
    if note:  # recado do app no lugar do estado (ex.: "Saia do Beamer e abra de novo" sem .app), em âmbar
        message, detail, tone = note, "", "amber"
    capture = [{"kind": "text", "label": message, "detail": detail, "dot": CAPTURE_TONE.get(tone)}]
    relaunch = (N_("Relaunch BackOS"),) if access and listening and not granted_at_launch else ()
    login = [{"kind": "text", "label": N_("On Overview, turn on Start BackOS when you log in. If macOS needs "
                                          "approval, that page shows the status and opens Login Items settings."),
              "detail": "", "dot": None}]
    return [(None, grants, ()), (None, capture, relaunch), (N_("At login"), login, ())]


def _permission_spec(line, text_h) -> "L.RowSpec":
    """Linha alta (topo, padding 12) com altura pelo texto medido: rótulo 16 + 2 + texto + 4 + estado 14
    numa permissão; só o texto (com o recuo do ponto) numa linha de texto. Mínimo 52 / 40, múltiplo de 4."""
    if line["kind"] == "permission":
        content = L.LABEL_LINE + L.SUBTITLE_GAP + text_h + PERMISSION_STATUS_GAP + STATUS_LINE
        return L.RowSpec("top", icon=PERMISSION_ICON, control=GRANT_BUTTON if line["button"] else (0, 0),
                         height=max(L.ROW_DOUBLE, content + 2 * L.ROW_TOP_PAD))
    return L.RowSpec("top", height=max(L.ROW_SINGLE, text_h + 2 * L.ROW_TOP_PAD))


def permissions_blocks(page_rows, text_heights=None) -> List:
    """Blocos para `permissions_page_rows`; `text_heights[(b, r)]` = altura medida do texto que quebra
    (sem medida: uma linha de 14 / 16). O AppKit mede na largura de `permissions_text_widths`."""
    heights = text_heights or {}
    blocks = []
    for b, (title, lines, buttons) in enumerate(page_rows):
        specs = []
        for r, line in enumerate(lines):
            default = STATUS_LINE if line["kind"] == "permission" else L.LABEL_LINE
            specs.append(_permission_spec(line, heights.get((b, r), default)))
        blocks.append(L.Block(tuple(specs), title=title, buttons=tuple(RELAUNCH_BUTTON_W for _b in buttons)))
    return blocks


def permission_text_frame(row: "L.RowLayout", line) -> Rect:
    """Onde vai o texto que quebra (janela, topo-esquerdo): sob o rótulo na permissão; na linha de texto,
    depois do ponto quando tem tom. Vai até o controle (-8) ou até o recuo de 12 do cartão."""
    right = (row.control[0] - L.ROW_ICON_GAP) if row.control else row.frame[0] + row.frame[2] - L.CARD_TEXT_INSET
    top = row.frame[1] + L.ROW_TOP_PAD
    x = row.text_x
    if line["kind"] == "permission":
        top += L.LABEL_LINE + L.SUBTITLE_GAP
    elif line.get("dot"):
        x += CAPTURE_DOT + CAPTURE_DOT_GAP
    return (x, top, right - x, row.frame[1] + row.frame[3] - L.ROW_TOP_PAD - top
            - (PERMISSION_STATUS_GAP + STATUS_LINE if line["kind"] == "permission" else 0))


def permissions_text_widths(detail_width, page_rows) -> Dict[Tuple[int, int], float]:
    """Largura do texto que quebra em cada linha: não depende da altura, então serve para medir antes."""
    blocks = permissions_blocks(page_rows)
    out = {}
    for b, block in enumerate(L.form_layout(detail_width, blocks)):
        for r, row in enumerate(block.rows):
            out[(b, r)] = permission_text_frame(row, page_rows[b][1][r])[2]
    return out


# -- Cartão de miniatura sem permissão (SPEC-NATIVO "Sem permissão ou sem imagem"; mockup gen/mac.py:257-259)
# Ícone do app 32 (raio 8) + nome 12 semibold + aviso 11 secundário, coluna centrada com 6 entre itens e
# padding 12; cartão raio 10, borda 0,5 do separador. Abaixo, o botão secundário "Abrir Ajustes…" (8 de
# respiro, a regra de 8 entre botões), que só abre o painel de Gravação de Tela.
SCREEN_RECORDING_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
NO_PERMISSION_ICON = 32
NO_PERMISSION_ICON_RADIUS = 8
NO_PERMISSION_GAP = 6
NO_PERMISSION_BUTTON_GAP = 8
NO_PERMISSION_PAD = 12
NO_PERMISSION_RADIUS = 10
NO_PERMISSION_NAME_SIZE = 12
NO_PERMISSION_WARNING_SIZE = 11
NO_PERMISSION_TEXT = N_("No Screen Recording permission.\nTurn it on in System Settings › Privacy.")
NO_PERMISSION_BUTTON = N_("Open Settings…")


def no_permission_layout(box: Tuple[float, float], name_h: float, warning_h: float,
                         button_w: float = 0.0, button_h: float = 28.0) -> Dict[str, Rect]:
    """Frames (x, y, w, h), origem no topo, do cartão sem permissão em `box`. Coluna centrada na
    vertical e na horizontal; textos com a largura útil (box - 2 x 12). Sem `button_w` não há botão.
    Se a coluna não couber, o botão sai primeiro e depois o aviso: o cartão nunca corta o nome."""
    width, height = (float(v) for v in box)
    inner_w = max(width - 2 * NO_PERMISSION_PAD, 0.0)
    inner_h = max(height - 2 * NO_PERMISSION_PAD, 0.0)
    parts = [("icon", NO_PERMISSION_ICON, NO_PERMISSION_ICON, 0),
             ("name", inner_w, math.ceil(name_h), NO_PERMISSION_GAP),
             ("warning", inner_w, math.ceil(warning_h), NO_PERMISSION_GAP)]
    if button_w > 0:
        parts.append(("button", min(float(button_w), inner_w), math.ceil(button_h), NO_PERMISSION_BUTTON_GAP))

    def total(items):
        return sum(h + gap for _k, _w, h, gap in items)

    while len(parts) > 2 and total(parts) > inner_h:
        parts.pop()
    # Ponto inteiro: o topo arredonda uma vez e as alturas já são inteiras, então os vãos ficam 6/6/8.
    y = int(NO_PERMISSION_PAD + max((inner_h - total(parts)) // 2, 0))
    out = {"card": (0.0, 0.0, width, height)}
    for key, w, h, gap in parts:
        y += gap
        out[key] = (round((width - w) / 2), y, w, h)
        y += h
    return out


def open_screen_recording_settings(open_url=None) -> bool:
    """Só abre o painel de Gravação de Tela dos Ajustes do Sistema. Não pede a permissão
    (`CGRequestScreenCaptureAccess` não é chamado), não repete e não usa API privada."""
    if open_url is None:
        import AppKit as _AppKit
        workspace = _AppKit.NSWorkspace.sharedWorkspace()
        return bool(workspace.openURL_(_AppKit.NSURL.URLWithString_(SCREEN_RECORDING_PANE)))
    return bool(open_url(SCREEN_RECORDING_PANE))


try:  # AppKit só no Mac
    import AppKit
    import objc
except ImportError:  # pragma: no cover - PC
    AppKit = None


def _r(rect):
    return AppKit.NSMakeRect(rect[0], rect[1], rect[2], rect[3])


def _tag(view, ident):
    view.setAccessibilityIdentifier_(ident)
    return view


if AppKit is not None:  # pragma: no cover - só roda no Mac

    # Nomes ObjC únicos: kvm_bridge_app já registra `FlippedView` (NSTableRowView) e o PyObjC não
    # aceita duas classes com o mesmo nome no processo. Os nomes Python curtos ficam como apelido.
    class NativoFlippedView(AppKit.NSView):
        def isFlipped(self):
            return True

    FlippedView = NativoFlippedView

    class NativoCardView(FlippedView):
        """Cartão agrupado: fundo do sistema para grupos, raio 12. `updateLayer` roda de novo a cada
        troca de aparência, então as cores (CGColor fixas) acompanham Claro/Escuro."""

        def initWithFrame_(self, frame):
            self = objc.super(NativoCardView, self).initWithFrame_(frame)
            if self is None:
                return None
            self.setWantsLayer_(True)
            return self

        def wantsUpdateLayer(self):
            return True

        def updateLayer(self):
            layer = self.layer()
            layer.setCornerRadius_(L.CARD_RADIUS)
            layer.setBackgroundColor_(_group_fill().CGColor())
            layer.setBorderWidth_(0.5)
            layer.setBorderColor_(AppKit.NSColor.separatorColor().CGColor())

    def separator(card, y, width):
        """Separador entre linhas, de +12 a -12 (coluna do texto), cor do sistema."""
        line = AppKit.NSBox.alloc().initWithFrame_(((L.CARD_TEXT_INSET, y), (width - 2 * L.CARD_TEXT_INSET, 1)))
        line.setBoxType_(AppKit.NSBoxSeparator)
        card.addSubview_(line)
        return line

    def _group_fill():
        # Ajustes do Sistema usa o fundo de "conteúdo agrupado"; no macOS sem ele, o de controle.
        for name in ("quaternarySystemFillColor", "controlBackgroundColor"):
            getter = getattr(AppKit.NSColor, name, None)
            if getter is not None:
                return getter()
        return AppKit.NSColor.windowBackgroundColor()

    def system_color(name):
        getter = getattr(AppKit.NSColor, name if name.endswith("Color") else name + "Color", None)
        return getter() if getter is not None else AppKit.NSColor.systemGrayColor()

    CardView = NativoCardView

    class NativoFillView(FlippedView):
        """View com fundo de cor do sistema que se reavalia em `updateLayer` (troca Claro/Escuro ao vivo).
        `fill` é chamado a cada troca; CGColor fixa na criação congelaria a aparência."""

        def initWithFrame_(self, frame):
            self = objc.super(NativoFillView, self).initWithFrame_(frame)
            if self is None:
                return None
            self.fill = None
            self.radius = 0
            self.setWantsLayer_(True)
            return self

        def wantsUpdateLayer(self):
            return True

        def updateLayer(self):
            layer = self.layer()
            layer.setCornerRadius_(self.radius)
            color = self.fill() if self.fill is not None else None
            layer.setBackgroundColor_(color.CGColor() if color is not None else None)

    FillView = NativoFillView

    class NativoPressRow(FillView):
        """Linha da lateral: o clique chama `on_press`. Com `on_step` (linhas de página), aceita o
        foco do teclado: setas cima/baixo chamam `on_step(-1/+1)`, espaço/Enter chamam `on_press`."""

        def mouseDown_(self, _event):
            press = getattr(self, "on_press", None)
            if press is not None:
                if getattr(self, "on_step", None) is not None and self.window() is not None:
                    self.window().makeFirstResponder_(self)
                press()

        def acceptsFirstResponder(self):
            return getattr(self, "on_step", None) is not None

        def keyDown_(self, event):
            keys = event.charactersIgnoringModifiers() or ""
            step = getattr(self, "on_step", None)
            arrows = {AppKit.NSUpArrowFunctionKey: -1, AppKit.NSDownArrowFunctionKey: 1}
            if step is not None and keys and keys[0] in arrows:
                if self.window() is not None:
                    self.window().keyboard_navigation = True
                step(arrows[keys[0]])
            elif keys in (" ", "\r") and getattr(self, "on_press", None) is not None:
                self.on_press()
            else:
                objc.super(NativoPressRow, self).keyDown_(event)

        def acceptsFirstMouse_(self, _event):
            return True

    def fill_view(frame, fill, radius, cls=None):
        view = (cls or FillView).alloc().initWithFrame_(frame)
        view.fill = fill
        view.radius = radius
        view.setNeedsDisplay_(True)
        return view

    def symbol_tile(symbol, color_name, size=L.ITEM_ICON, glyph=13):
        """SF Symbol num quadrado de cor do sistema, raio 5 (a 20 pt). Glifo branco; no quadrado
        labelColor (Aparência), que fica branco no Escuro, o glifo usa o fundo da janela para não sumir."""
        tile = fill_view(((0, 0), (size, size)), lambda: system_color(color_name), size / 4)
        image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, None)
        if image is not None:
            config = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(glyph, AppKit.NSFontWeightRegular)
            image = image.imageWithSymbolConfiguration_(config)
            view = AppKit.NSImageView.imageViewWithImage_(image)
            view.setContentTintColor_(AppKit.NSColor.windowBackgroundColor() if color_name == "labelColor"
                                      else AppKit.NSColor.whiteColor())
            view.setFrame_(((0, 0), (size, size)))
            view.setImageScaling_(AppKit.NSImageScaleProportionallyDown)
            tile.addSubview_(view)
        return tile

    def _brand_image():
        """O símbolo BackOS (tools/backos_icone.py): assets/backos/icon-1024.png ao lado do código ou em
        Contents/Resources/backos do .app (setup.py). None quando falta: quem chama cai no SF Symbol."""
        import os
        res = AppKit.NSBundle.mainBundle().resourcePath()
        for path in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "backos", "icon-1024.png"),
                     os.path.join(str(res or ""), "backos", "icon-1024.png")):
            if os.path.isfile(path):
                image = AppKit.NSImage.alloc().initWithContentsOfFile_(path)
                if image is not None:
                    return image
        return None

    def brand_tile(size, fallback_symbol, glyph):
        """BackOS: o símbolo da marca na cabeça da lateral e na Visão geral (FillView transparente com a
        imagem dentro, para manter .radius e a etiqueta). Sem o arquivo, o quadrado de antes em systemBlue."""
        image = _brand_image()
        if image is None:
            return symbol_tile(fallback_symbol, "systemBlue", size=size, glyph=glyph)
        tile = fill_view(((0, 0), (size, size)), lambda: None, size / 4)
        view = AppKit.NSImageView.imageViewWithImage_(image)
        view.setFrame_(((0, 0), (size, size)))
        view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        view.setAccessibilityLabel_("BackOS")
        tile.addSubview_(view)
        return tile

    def text(value, size=13, weight=AppKit.NSFontWeightRegular, secondary=False):
        field = AppKit.NSTextField.labelWithString_(value)
        field.setFont_(AppKit.NSFont.systemFontOfSize_weight_(size, weight))
        field.setTextColor_(AppKit.NSColor.secondaryLabelColor() if secondary else AppKit.NSColor.labelColor())
        field.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
        return field

    def _view_theme(view) -> str:
        names = [AppKit.NSAppearanceNameAqua, AppKit.NSAppearanceNameDarkAqua]
        best = view.effectiveAppearance().bestMatchFromAppearancesWithNames_(names)
        return "dark" if best == AppKit.NSAppearanceNameDarkAqua else "light"

    def _reduce_motion() -> bool:
        ws = AppKit.NSWorkspace.sharedWorkspace()
        return bool(getattr(ws, "accessibilityDisplayShouldReduceMotion", lambda: False)())

    _SWITCH_SUBROLE = getattr(AppKit, "NSAccessibilitySwitchSubrole", "AXSwitch")

    class NativoSwitch(AppKit.NSControl):
        """Switch do Nativo desenhado por nós (pedido 23/11 19:54). O NSSwitch do sistema fica cinza quando
        a janela não é a ativa; este fica no azul do sistema sempre que ligado (L.switch_track_color) e
        cinza desligado. Mesma interface que o resto do app usa do NSSwitch: state()/setState_,
        target/action, setEnabled_. Clique, espaço/Return (com o foco do teclado) e VoiceOver
        (papel checkbox, subpapel switch, valor 0/1, AXPress) alternam e mandam a ação."""

        def initWithFrame_(self, frame):
            self = objc.super(NativoSwitch, self).initWithFrame_(frame)
            if self is None:
                return None
            self._on = False
            self._progress = 0.0
            self._from = 0.0
            self._start = 0.0
            self._timer = None
            self._enabled = True
            self._target_obj = None
            self._action_sel = None
            self.setFocusRingType_(AppKit.NSFocusRingTypeDefault)
            return self

        # --- estado, alvo e ação (a interface do NSSwitch que o app usa) -----------------------------
        def state(self):
            return AppKit.NSControlStateValueOn if self._on else AppKit.NSControlStateValueOff

        def setState_(self, value):
            self._set_on(value == AppKit.NSControlStateValueOn, animate=False)

        def setTarget_(self, target):
            self._target_obj = target

        def target(self):
            return self._target_obj

        def setAction_(self, action):
            self._action_sel = action

        def action(self):
            return self._action_sel

        def setEnabled_(self, value):
            self._enabled = bool(value)
            self.setNeedsDisplay_(True)

        def isEnabled(self):
            return self._enabled

        def intrinsicContentSize(self):
            return AppKit.NSMakeSize(*L.SWITCH_SIZE)

        def progress(self):
            return self._progress

        # --- animação ---------------------------------------------------------------------------------
        def _set_on(self, on, animate):
            self._on = bool(on)
            end = 1.0 if self._on else 0.0
            if not animate or _reduce_motion() or self.window() is None:
                self._stop()
                self._progress = end
                self.setNeedsDisplay_(True)
                return
            self._from, self._start = self._progress, time.monotonic()
            if self._timer is None:
                self._timer = AppKit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                    1 / 60, self, "switchTick:", None, True)
                AppKit.NSRunLoop.currentRunLoop().addTimer_forMode_(self._timer, AppKit.NSRunLoopCommonModes)

        def switchTick_(self, _timer):
            t = (time.monotonic() - self._start) / L.SWITCH_ANIM
            self._progress = L.switch_progress(self._from, 1.0 if self._on else 0.0, t)
            if t >= 1:
                self._stop()
            self.setNeedsDisplay_(True)

        def _stop(self):
            if self._timer is not None:
                self._timer.invalidate()
                self._timer = None

        def viewWillMoveToWindow_(self, window):
            if window is None:      # o timer retém o controle: solta ao sair da janela
                self._stop()
                self._progress = 1.0 if self._on else 0.0

        # --- desenho ----------------------------------------------------------------------------------
        def viewDidChangeEffectiveAppearance(self):
            self.setNeedsDisplay_(True)

        def drawRect_(self, _rect):
            b = self.bounds()
            track, knob = L.switch_geometry(b.size.width, b.size.height, self._progress)
            theme = _view_theme(self)
            _srgb(L.switch_track_color(_accent_rgba(), theme, self._progress, self._enabled)).setFill()
            r = track[3] / 2
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(_r(track), r, r).fill()
            alpha = 1.0 if self._enabled else L.SWITCH_DISABLED_ALPHA
            AppKit.NSGraphicsContext.saveGraphicsState()
            shadow = AppKit.NSShadow.alloc().init()
            shadow.setShadowBlurRadius_(1.5)
            shadow.setShadowOffset_((0, -0.5))
            shadow.setShadowColor_(AppKit.NSColor.colorWithWhite_alpha_(0, 0.3 * alpha))
            shadow.set()
            AppKit.NSColor.colorWithWhite_alpha_(1, alpha).setFill()
            AppKit.NSBezierPath.bezierPathWithOvalInRect_(_r(knob)).fill()
            AppKit.NSGraphicsContext.restoreGraphicsState()

        def drawFocusRingMask(self):
            r = self.bounds().size.height / 2
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(self.bounds(), r, r).fill()

        def focusRingMaskBounds(self):
            return self.bounds()

        # --- clique e teclado -------------------------------------------------------------------------
        def acceptsFirstMouse_(self, _event):
            return True

        def mouseDown_(self, _event):
            if self._enabled:
                self.toggleFromUser()

        def acceptsFirstResponder(self):
            return self._enabled

        def canBecomeKeyView(self):
            # Como os controles do sistema: entra no Tab com "Navegação pelo teclado" ligada.
            app = AppKit.NSApp()
            full = app.isFullKeyboardAccessEnabled() if app is not None else True
            return self._enabled and bool(full) and not self.isHiddenOrHasHiddenAncestor()

        def keyDown_(self, event):
            if self._enabled and event.charactersIgnoringModifiers() in (" ", "\r", "\x03"):
                self.toggleFromUser()
                return
            objc.super(NativoSwitch, self).keyDown_(event)

        def performClick_(self, _sender):
            if self._enabled:
                self.toggleFromUser()

        def toggleFromUser(self):
            self._set_on(not self._on, animate=True)
            AppKit.NSAccessibilityPostNotification(self, AppKit.NSAccessibilityValueChangedNotification)
            if self._action_sel:
                self.sendAction_to_(self._action_sel, self._target_obj)

        # --- acessibilidade ---------------------------------------------------------------------------
        def isAccessibilityElement(self):
            return True

        def accessibilityRole(self):
            return AppKit.NSAccessibilityCheckBoxRole

        def accessibilitySubrole(self):
            return _SWITCH_SUBROLE

        def accessibilityRoleDescription(self):
            return AppKit.NSAccessibilityRoleDescription(AppKit.NSAccessibilityCheckBoxRole, _SWITCH_SUBROLE)

        def accessibilityValue(self):
            return 1 if self._on else 0

        def isAccessibilityEnabled(self):
            return self._enabled

        def accessibilityPerformPress(self):
            if not self._enabled:
                return False
            self.toggleFromUser()
            return True

    def mini_switch(on=False, target=None, action=None, label=None):
        """Switch do Nativo (NativoSwitch, 32x18 = SWITCH_SIZE): azul do sistema ligado mesmo com a janela
        inativa. `label` = o rótulo da linha, lido pelo VoiceOver."""
        sw = NativoSwitch.alloc().initWithFrame_(((0, 0), L.SWITCH_SIZE))
        sw.setState_(AppKit.NSControlStateValueOn if on else AppKit.NSControlStateValueOff)
        if label:
            sw.setAccessibilityLabel_(label)
        if target is not None:
            sw.setTarget_(target)
            sw.setAction_(action)
        return sw

    def build_sidebar(items, titles, selected, account_name, account_status, app_symbol="display.2"):
        """Lateral (200 pt; 184 e trilho 56 por set_width) com vibrancy (material da barra lateral). `titles` = {chave: nome traduzido}."""
        s = L.sidebar_layout(items)
        root = AppKit.NSVisualEffectView.alloc().initWithFrame_(((0, 0), (L.SIDEBAR_WIDTH, 600)))
        root.setMaterial_(AppKit.NSVisualEffectMaterialSidebar)
        root.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
        root.setAutoresizingMask_(AppKit.NSViewHeightSizable)
        body = FlippedView.alloc().initWithFrame_(((0, 0), (L.SIDEBAR_WIDTH, 600)))
        # Largura também: a lateral vai de 200 a 184 e ao trilho de 56 (janela compacta, 22/11 06:53).
        body.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
        root.addSubview_(body)

        search = AppKit.NSSearchField.alloc().initWithFrame_(_r(s.search))
        search.setPlaceholderString_(titles.get("search", ""))
        body.addSubview_(search)
        # Marcador oculto (não engole clique) da coluna da lupa: mede o frame PROMETIDO. A lupa real é
        # desenhada pela célula do NSSearchField; conferir na captura do Mac que ela cai em x=26.
        lead = _tag(AppKit.NSView.alloc().initWithFrame_(_r(s.search_lead)), "nativo.sidebar.icon.0")
        lead.setHidden_(True)
        body.addSubview_(lead)

        icon = _tag(brand_tile(L.APP_ICON, app_symbol, 20), "nativo.sidebar.icon.1")
        icon.setFrame_(_r(s.app_icon))
        icon.radius = 8
        body.addSubview_(icon)
        tx = s.app_icon[0] + s.app_icon[2] + L.ITEM_ICON_GAP
        name = text(account_name, weight=AppKit.NSFontWeightSemibold)
        name.setFrame_(((tx, s.app_icon[1] + 2), (L.SIDEBAR_WIDTH - tx - L.SIDEBAR_PAD, 16)))
        status = text(account_status, size=11, secondary=True)
        status.setFrame_(((tx, s.app_icon[1] + 19), (L.SIDEBAR_WIDTH - tx - L.SIDEBAR_PAD, 14)))
        body.addSubview_(name)
        body.addSubview_(status)

        rows, tiles, labels = {}, {}, {}
        spec = {it[0]: it for it in items if it}
        for i, (key, row, icon_rect) in enumerate(s.items):
            _, symbol, color = spec[key]
            fill = ((lambda: AppKit.NSColor.selectedContentBackgroundColor().colorWithAlphaComponent_(0.25))
                    if key == selected else None)
            cell = fill_view(_r(row), fill, L.ITEM_RADIUS, NativoPressRow)
            tile = _tag(symbol_tile(symbol, color), f"nativo.sidebar.icon.{i + 2}")
            tile.setFrame_(((icon_rect[0] - row[0], icon_rect[1] - row[1]), (L.ITEM_ICON, L.ITEM_ICON)))
            cell.addSubview_(tile)
            label = text(titles.get(key, key))
            lx = L.ITEM_PAD + L.ITEM_ICON + L.ITEM_ICON_GAP
            label.setFrame_(((lx, (L.ITEM_HEIGHT - 16) / 2), (row[2] - lx - L.ITEM_PAD, 16)))
            cell.addSubview_(label)
            body.addSubview_(cell)
            rows[key] = cell
            tiles[key], labels[key] = tile, label
        return root, rows, {"body": body, "name": name, "status": status, "app_icon": icon,
                            "search": search, "lead": lead, "tiles": tiles, "labels": labels}

    def build_toolbar(detail_width, title, target=None, action=None):
        """Barra 52 com cápsula voltar/avançar. `action` recebe o NSSegmentedControl; o segmento
        clicado vem de `selectedSegment()` (0 = voltar, 1 = avançar)."""
        tb = L.toolbar_layout(detail_width)
        bar = FlippedView.alloc().initWithFrame_(_r(tb.frame))
        bar.setAutoresizingMask_(AppKit.NSViewWidthSizable)
        images = [AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, None)
                  or AppKit.NSImage.alloc().initWithSize_((16, 16)) for name in ("chevron.left", "chevron.right")]
        nav = AppKit.NSSegmentedControl.segmentedControlWithImages_trackingMode_target_action_(
            images, AppKit.NSSegmentSwitchTrackingMomentary, target, action)
        nav.setSegmentStyle_(AppKit.NSSegmentStyleSeparated)
        nav.setFrame_(_r(tb.capsule))
        _tag(nav, "nativo.capsule")
        bar.addSubview_(nav)
        head = text(title, size=15, weight=AppKit.NSFontWeightSemibold)
        head.setFrame_(((tb.title_x, (L.TOOLBAR_HEIGHT - 20) / 2), (detail_width - tb.title_x - L.CONTENT_MARGIN, 20)))
        bar.addSubview_(head)
        return bar, nav, head

    class ToolbarMessage:
        """Mensagem da janela no Nativo (o `_say`: salvo, erros, avisos). Pedido 23/11 16:07: saiu da barra
        52 (lá ficam só as setas, o título da página e a marca centrada) e foi para um rodapé do painel
        (`bar`, 30 de altura, texto a 24 da borda, 11 pt). As dicas fixas das páginas (tinta ink_2) não
        aparecem, como no mockup; o rodapé só surge com um aviso de verdade (fault/amber/signal) e some
        de novo sem ele. Mesma API do widgets.Label (`.view`, `.text`, `.set(text, ink)`)."""

        def __init__(self, text_value=""):
            self.text = text_value
            self.ink = "ink_2"
            self.bar = _tag(FlippedView.alloc().initWithFrame_(((0, 0), (700, L.FOOTER_MESSAGE_HEIGHT))),
                            "nativo.footer.message")
            self.bar.setTranslatesAutoresizingMaskIntoConstraints_(False)
            self.bar.heightAnchor().constraintEqualToConstant_(L.FOOTER_MESSAGE_HEIGHT).setActive_(True)
            self.view = text(text_value, size=L.TOOLBAR_MESSAGE_SIZE, secondary=True)
            self.view.setAlignment_(AppKit.NSTextAlignmentLeft)
            self.view.setFrame_(((L.CONTENT_MARGIN, (L.FOOTER_MESSAGE_HEIGHT - L.TOOLBAR_MESSAGE_HEIGHT) / 2),
                                 (700 - 2 * L.CONTENT_MARGIN, L.TOOLBAR_MESSAGE_HEIGHT)))
            self.view.setAutoresizingMask_(AppKit.NSViewWidthSizable)
            _tag(self.view, "nativo.toolbar.message")
            self.bar.addSubview_(self.view)
            self._render()

        def set(self, text=None, ink=None, **_ignored):
            if text is not None:
                self.text = text
            if ink is not None:
                self.ink = ink
            self._render()

        def _render(self):
            self.view.setStringValue_(self.text or "")
            self.view.setToolTip_(self.text or None)
            self.view.setTextColor_(getattr(AppKit.NSColor, L.message_color_name(self.ink))())
            self.bar.setHidden_(not L.footer_message_shown(self.text, self.ink))

    def brand_icon_image():
        """O símbolo BackOS (icon-1024.png ao lado do código ou no Resources do .app, _brand_image); no
        .app sem o arquivo, o ícone do próprio app (BackOS.icns). Nunca o ícone do Python."""
        image = _brand_image()
        if image is None and AppKit.NSApp is not None:
            bundle = AppKit.NSBundle.mainBundle()
            if "backos" in str(bundle.bundleIdentifier() or "").lower():
                image = AppKit.NSApp.applicationIconImage()
        return image

    class ToolbarBrand:
        """Título da janela no Nativo: ícone BackOS 16 + "BackOS" 13, centrado na janela (L.toolbar_brand_frames)."""

        def __init__(self, name="BackOS"):
            self.view = _tag(FlippedView.alloc().initWithFrame_(((0, 0), (10, L.TOOLBAR_TITLE_HEIGHT))), "nativo.brand")
            icon = AppKit.NSImageView.alloc().initWithFrame_(
                ((0, (L.TOOLBAR_TITLE_HEIGHT - L.BRAND_ICON) / 2), (L.BRAND_ICON, L.BRAND_ICON)))
            image = brand_icon_image()
            if image is not None:
                icon.setImage_(image)
            icon.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
            self.label = text(name, size=L.BRAND_SIZE, weight=AppKit.NSFontWeightMedium, secondary=True)
            self.text_width = self.label.fittingSize().width
            self.label.setFrame_(((L.BRAND_ICON + L.BRAND_GAP, 0), (self.text_width, L.TOOLBAR_TITLE_HEIGHT)))
            self.icon = icon
            self.view.addSubview_(icon)
            self.view.addSubview_(self.label)
            self.view.setAccessibilityLabel_(name)

    def layout_toolbar(detail_width, head, message, brand=None, sidebar_width=0):
        """Título com a largura medida, marca no centro da janela, mensagem no resto
        (L.toolbar_brand_frames)."""
        title_w = head.fittingSize().width if head.stringValue() else 0
        title, br, msg = L.toolbar_brand_frames(detail_width, title_w, brand.text_width if brand else 0,
                                                sidebar_width)
        if brand is not None:
            brand.view.setAutoresizingMask_(AppKit.NSViewMinXMargin | AppKit.NSViewMaxXMargin)
            brand.view.setHidden_(br[2] <= 0)
            if br[2] > 0:
                brand.view.setFrame_(_r(br))
        # Largura fixa e margem flexível: as constraints traduzidas do autoresizing não prendem a
        # largura da barra (com WidthSizable o título brigava com a barra e alargava a janela, iter 14).
        # A mensagem não fica mais na barra (rodapé do painel, ToolbarMessage.bar, 23/11 16:07).
        head.setAutoresizingMask_(AppKit.NSViewMaxXMargin)
        head.setFrame_(_r(title))

    def build_form(detail_width, blocks, section_titles, fill_row):
        """Cartões nos frames do layout. `fill_row(b, r, row_layout, row_view)` põe rótulo e controle;
        use `place_label` e `place_control` para que caiam no centro vertical medido."""
        content = FlippedView.alloc().initWithFrame_(((0, 0), (detail_width, 10)))
        bottom = 0
        for b, block in enumerate(L.form_layout(detail_width, blocks)):
            if block.title:
                t = _tag(text(section_titles.get(blocks[b].title, blocks[b].title), weight=AppKit.NSFontWeightBold),
                         f"nativo.section.{b}")
                t.setFrame_(_r(block.title))
                content.addSubview_(t)
            card = _tag(CardView.alloc().initWithFrame_(_r(block.card)), f"nativo.card.{b}")
            for r, row in enumerate(block.rows):
                local = (0, row.frame[1] - block.card[1], row.frame[2], row.frame[3])
                rv = _tag(FlippedView.alloc().initWithFrame_(_r(local)), f"nativo.row.{b}.{r}.{row.kind}")
                card.addSubview_(rv)
                fill_row(b, r, row, rv)
                if r:
                    separator(card, local[1], row.frame[2])
            content.addSubview_(card)
            bottom = block.card[1] + block.card[3]   # as ações ficam dentro do cartão
        content.setFrameSize_((detail_width, bottom + L.CONTENT_MARGIN))
        return content

    def place_label(row_view, row, b, r, title, subtitle=None):
        """Rótulo (e subtítulo) centrados na vertical da linha; em linha alta, no topo do controle."""
        # O bloco (rótulo + subtítulo) é o que se mede: é ele que centra na linha de 52.
        bx, by, bw, bh = L.label_block(row, bool(subtitle))
        holder = _tag(FlippedView.alloc().initWithFrame_(((bx - row.frame[0], by - row.frame[1]), (bw, bh))),
                      f"nativo.part.{b}.{r}.9")
        label = text(title)
        label.setFrame_(((0, 0), (bw, L.LABEL_LINE)))
        holder.addSubview_(label)
        if subtitle:
            sub = text(subtitle, size=11, secondary=True)
            sub.setFrame_(((0, L.LABEL_LINE + L.SUBTITLE_GAP), (bw, L.SUBTITLE_LINE)))
            holder.addSubview_(sub)
        row_view.addSubview_(holder)
        return label

    def place_control(row_view, row, b, r, control, k=1):
        rect = row.control
        control.setFrame_(((rect[0] - row.frame[0], rect[1] - row.frame[1]), (rect[2], rect[3])))
        _tag(control, f"nativo.part.{b}.{r}.{k}")
        row_view.addSubview_(control)
        return control

    def frames_by_id(window) -> Dict[str, Rect]:
        """Frames reais (janela inteira, topo-esquerdo) de toda view com identificador nativo.*."""
        root = window.contentView()
        height = root.bounds().size.height
        out = {}

        def walk(view):
            ident = view.accessibilityIdentifier() or ""
            if ident.startswith("nativo."):
                f = view.convertRect_toView_(view.bounds(), root)
                y = f.origin.y if root.isFlipped() else height - f.origin.y - f.size.height
                out[str(ident)] = (f.origin.x, y, f.size.width, f.size.height)
            for child in view.subviews():
                walk(child)

        walk(root)
        return out

    _DOT_COLORS = {"fault": "systemRed", "amber": "systemOrange"}

    class NativeSidebar:
        """Lateral Nativa com a interface de `widgets.Sidebar` que kvm_bridge_app usa: `view`, `keys`,
        `select`, `step`, `refresh_focus`, `set_collapsed`, `set_link`, `set_dots`, `footer_icon`.
        Largura 200/184/56 pela janela (set_width); fica sob os semáforos (a janela usa conteúdo de altura cheia).
        `titles` = {chave: nome traduzido, "search": dica da busca}."""

        def __init__(self, pages, on_select, titles, account_name="BackOS", footer_text=None,
                     footer_label=None, on_footer=None, shortcuts=None):
            self.on_select = on_select
            self.keys = [p[0] for p in pages]
            self.selected = None
            self.titles = dict(titles)
            root, self.cells, parts = build_sidebar(app_sidebar_items(self.keys), self.titles, None, account_name, "")
            root.setTranslatesAutoresizingMaskIntoConstraints_(False)
            self.view = root
            self.parts = parts
            self.status = parts["status"]
            body = parts["body"]
            # kvm_bridge_app põe aqui o glifo da barra de menus; na lateral Nativa o ícone do app é o
            # quadrado azul, então o NSImageView fica fora da árvore (chamada inofensiva).
            self.footer_icon = AppKit.NSImageView.alloc().initWithFrame_(((0, 0), (18, 18)))
            self.dots = {}
            # Mesmo formato de widgets.Sidebar.rows (a célula no índice 1): kvm_bridge_app
            # (navigate_key_view, Tab) lê `rows[k][1]`.
            self.rows = {key: (self.titles.get(key, key), self.cells[key]) for key in self.keys}
            for index, key in enumerate(self.keys):
                cell = self.cells[key]
                name = self.titles.get(key, key)
                cell.on_press = (lambda key=key: self._choose(key))
                cell.on_step = self.step
                cell.setAccessibilityElement_(True)
                cell.setAccessibilityRole_(AppKit.NSAccessibilityRadioButtonRole)
                cell.setAccessibilityLabel_(name)
                number = (shortcuts or {}).get(key) if shortcuts is not None else index + 1
                cell.setToolTip_(f"{name}  ⌘{number}" if number else name)
                width = cell.frame().size.width
                dot = fill_view(((width - L.ITEM_PAD - 6, (L.ITEM_HEIGHT - 6) / 2), (6, 6)), None, 3)
                dot.setHidden_(True)
                cell.addSubview_(dot)
                self.dots[key] = dot
            if footer_text and on_footer is not None:
                foot = fill_view(((L.SIDEBAR_PAD, 600 - L.SIDEBAR_PAD - 36), (L.SIDEBAR_WIDTH - 2 * L.SIDEBAR_PAD, 36)),
                                 None, L.ITEM_RADIUS, NativoPressRow)
                # Corpo "flipped": a margem flexível de cima (MinY) mantém o rodapé colado ao pé.
                foot.setAutoresizingMask_(AppKit.NSViewMinYMargin)
                foot.on_press = on_footer
                foot.setAccessibilityElement_(True)
                foot.setAccessibilityRole_(AppKit.NSAccessibilityButtonRole)
                foot.setAccessibilityLabel_(footer_label or footer_text)
                foot.setToolTip_(footer_label or footer_text)
                # Duas linhas (versão / site), 23/11 16:07: numa linha só "BackOS 1.5.21 · Site do BackOS"
                # não cabia nos 200 da lateral e saía "Site do Back...".
                words = text(footer_text, size=11, secondary=True)
                words.setUsesSingleLineMode_(False)
                words.setLineBreakMode_(AppKit.NSLineBreakByWordWrapping)
                words.cell().setWraps_(True)
                words.setMaximumNumberOfLines_(2)
                words.setFrame_(((L.ITEM_PAD, 3), (L.SIDEBAR_WIDTH - 2 * L.SIDEBAR_PAD - 2 * L.ITEM_PAD, 30)))
                foot.addSubview_(words)
                body.addSubview_(foot)
                parts["foot"], parts["foot_words"] = foot, words

        def _fill_selected(self):
            return AppKit.NSColor.selectedContentBackgroundColor().colorWithAlphaComponent_(0.25)

        def select(self, key):
            self.selected = key
            for page, cell in self.cells.items():
                on = page == key
                cell.fill = self._fill_selected if on else None
                cell.setAccessibilityValue_(1 if on else 0)
                cell.setNeedsDisplay_(True)
            # Foco do teclado acompanha a seleção quando já estava numa linha (como widgets.Sidebar).
            window = self.view.window()
            if window is not None and key in self.cells and window.firstResponder() in self.cells.values():
                window.makeFirstResponder_(self.cells[key])

        def refresh_focus(self):
            pass  # sem anel próprio: a seleção já é o realce do sistema

        def set_collapsed(self, collapsed):
            self.set_width(L.SIDEBAR_RAIL if collapsed else L.SIDEBAR_WIDTH)

        def set_width(self, width):
            """Janela compacta (22/11 06:53): 200/184 com texto; 56 = trilho só de ícones (centro x=28),
            o nome fica na dica e no nome acessível (já postos em __init__)."""
            if getattr(self, "_width", None) == width:
                return
            self._width = width
            rail = L.is_rail(width)
            s = L.sidebar_layout(app_sidebar_items(self.keys), width=width)
            parts = self.parts
            parts["search"].setFrame_(_r(s.search))
            parts["search"].setHidden_(rail)
            parts["lead"].setFrame_(_r(s.search_lead))
            parts["app_icon"].setFrame_(_r(s.app_icon))
            tx = s.app_icon[0] + s.app_icon[2] + L.ITEM_ICON_GAP
            name = parts["name"]
            f = name.frame()
            name.setFrame_(((tx, f.origin.y), (max(0, width - tx - L.SIDEBAR_PAD), f.size.height)))
            name.setHidden_(rail)
            # O status é uma caixa de pedaços (set_link); muda a caixa e reparte de novo.
            box = getattr(self, "_status_box", None) or self.status.frame()
            self._status_box = AppKit.NSMakeRect(tx, box.origin.y, max(0, width - tx - L.SIDEBAR_PAD),
                                                 box.size.height)
            self._layout_status()
            for key, row, icon_rect in s.items:
                cell = self.cells[key]
                cell.setFrame_(_r(row))
                tile, label = parts["tiles"][key], parts["labels"][key]
                tile.setFrameOrigin_((icon_rect[0] - row[0], icon_rect[1] - row[1]))
                lx = L.ITEM_PAD + L.ITEM_ICON + L.ITEM_ICON_GAP
                label.setFrame_(((lx, (L.ITEM_HEIGHT - 16) / 2), (max(0, row[2] - lx - L.ITEM_PAD), 16)))
                label.setHidden_(rail)
                dot = self.dots.get(key)
                if dot is not None:
                    # No trilho o ponto vai para o canto do ícone; com texto, à direita da linha.
                    dx = (icon_rect[0] - row[0] + L.ITEM_ICON - 4) if rail else (row[2] - L.ITEM_PAD - 6)
                    dy = (icon_rect[1] - row[1] - 2) if rail else (L.ITEM_HEIGHT - 6) / 2
                    dot.setFrameOrigin_((dx, dy))
                cell.setNeedsDisplay_(True)
            foot = parts.get("foot")
            if foot is not None:
                f = foot.frame()
                foot.setFrame_(((L.SIDEBAR_PAD, f.origin.y), (width - 2 * L.SIDEBAR_PAD, f.size.height)))
                parts["foot_words"].setHidden_(rail)
                parts["foot_words"].setFrameSize_((max(0, width - 2 * L.SIDEBAR_PAD - 2 * L.ITEM_PAD), 30))  # 2 linhas

        def step(self, direction):
            key = step_key(self.keys, self.selected, direction)
            if key is not None and key != self.selected:
                self._choose(key)

        def _choose(self, key):
            self.select(key)
            self.on_select(key)

        def set_link(self, state, peer, response_time_ms=None, connected=False):
            """«estado · nome · 12 ms» em campos separados (L.status_runs): o estado traduzido, o nome
            dado pelo usuário e a latência não viram uma string só. A linha inteira fica na dica e no
            nome acessível da lateral."""
            latency = f"{response_time_ms} ms" if connected and response_time_ms is not None else ""
            runs = L.status_runs([state.word, peer, latency])
            line = "".join(runs)
            if getattr(self, "_status_line", None) == line:
                return
            self._status_line = line
            self._status_runs = runs
            # O nome (pedaço do meio quando há estado) é o que encolhe se faltar espaço.
            self._status_flexible = runs.index(peer) if peer and peer in runs else -1
            fields = self._status_fields()
            while len(fields) < len(runs):
                extra = text("", size=11, secondary=True)
                self.parts["body"].addSubview_(extra)
                fields.append(extra)
            for field, value in zip(fields, runs):
                field.setStringValue_(value)
                field.setToolTip_(line)
            for field in fields[len(runs):]:
                field.setStringValue_("")
            self._layout_status()
            self.view.setAccessibilityLabel_(line)

        def set_account(self, name, status):
            """Cabeçalho como o do PC: nome deste Mac e uma linha de estado (sidebar_account)."""
            field = self.parts["name"]
            if field.stringValue() != name:
                field.setStringValue_(name)
                field.setToolTip_(name)
            self._status_flexible = 0
            if getattr(self, "_status_line", None) != status:
                self._status_line = status
                self._status_runs = [status]
                fields = self._status_fields()
                fields[0].setStringValue_(status)
                fields[0].setToolTip_(status)
                for extra in fields[1:]:
                    extra.setStringValue_("")
                self._layout_status()
            self.view.setAccessibilityLabel_(f"{name}, {status}")

        def _status_fields(self):
            fields = getattr(self, "_fields", None)
            if fields is None:
                fields = self._fields = [self.status]
            return fields

        def _layout_status(self):
            """Pedaços lado a lado na caixa do status (x do texto do cabeçalho, largura da lateral)."""
            fields = self._status_fields()
            runs = getattr(self, "_status_runs", [])
            box = self.status.frame() if not hasattr(self, "_status_box") else self._status_box
            x, y = box.origin.x, box.origin.y
            width, height = box.size.width, box.size.height
            self._status_box = AppKit.NSMakeRect(x, y, width, height)
            # +4: o NSTextField de rótulo desenha o texto com 2 de recuo de cada lado.
            need = [fields[i].attributedStringValue().size().width + 4 for i in range(len(runs))]
            rail = L.is_rail(getattr(self, "_width", L.SIDEBAR_WIDTH))
            placed = L.inline_runs(x, width, need, getattr(self, "_status_flexible", -1))
            for index, field in enumerate(fields):
                if index < len(placed):
                    fx, fw = placed[index]
                    field.setFrame_(((fx, y), (fw, height)))
                    field.setHidden_(rail or fw <= 0)
                else:
                    field.setHidden_(True)

        def set_dots(self, marks):
            for page, dot in self.dots.items():
                tone = marks.get(page)
                dot.setHidden_(tone is None)
                if tone is not None:
                    color = _DOT_COLORS.get(tone, "systemOrange")
                    dot.fill = (lambda color=color: system_color(color))
                    dot.setNeedsDisplay_(True)
                name = self.titles.get(page, page)
                cell = self.cells.get(page)
                if cell is not None:
                    cell.setAccessibilityLabel_(
                        name if tone is None else self.titles.get("attention", "{name}").format(name=name))

    class NativoAction(AppKit.NSObject):
        """Alvo ObjC de um controle que chama uma função Python (`fire:`)."""

        def fire_(self, sender):
            callback = getattr(self, "callback", None)
            if callback is not None:
                callback(sender)

    def action_target(callback):
        target = NativoAction.alloc().init()
        target.callback = callback
        return target

    # Desenho das miniaturas de tema: papel de parede em degradê + janela clara/escura, como no
    # mockup e nos Ajustes do Sistema. São ilustração (não interface), por isso cores fixas.
    _THUMB_SKY = {"light": ((0.557, 0.773, 0.988), (0.878, 0.765, 0.988)),
                  "dark": ((0.078, 0.118, 0.188), (0.141, 0.231, 0.333))}
    _THUMB_WINDOW = {"light": (1, 1, 1), "dark": (0.165, 0.165, 0.173)}

    def _cg(rgb):
        return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], 1).CGColor()

    def _theme_art(kind, size):
        import Quartz
        w, h = size
        root = Quartz.CALayer.layer()
        root.setFrame_(((0, 0), (w, h)))
        halves = (("light", 0, w / 2), ("dark", w / 2, w / 2)) if kind == "system" else ((kind, 0, w),)
        for tone, x, hw in halves:
            sky = Quartz.CAGradientLayer.layer()
            sky.setFrame_(((x, 0), (hw, h)))
            sky.setColors_([_cg(c) for c in _THUMB_SKY[tone]])
            root.addSublayer_(sky)
            win = Quartz.CALayer.layer()
            left, right = max(10, x), min(w - 14, x + hw)
            if right > left:
                # A view é flipped, então o AppKit liga geometryFlipped na camada dela e as subcamadas
                # medem do topo: janela a 9 do topo até o pé (SUPOSIÇÃO até a captura no Mac).
                win.setFrame_(((left, 9), (right - left, h - 9)))
                win.setBackgroundColor_(_cg(_THUMB_WINDOW[tone]))
                root.addSublayer_(win)
        return root

    class NativoThemeRing(FillView):
        """Anel da miniatura escolhida: 2 pt na cor de destaque do usuário, 2 pt fora da miniatura."""

        def updateLayer(self):
            layer = self.layer()
            layer.setCornerRadius_(self.radius)
            on = getattr(self, "on", False)
            layer.setBorderWidth_(2 if on else 0)
            best = self.effectiveAppearance().bestMatchFromAppearancesWithNames_(
                [AppKit.NSAppearanceNameAqua, AppKit.NSAppearanceNameDarkAqua])
            theme = "dark" if best == AppKit.NSAppearanceNameDarkAqua else "light"
            layer.setBorderColor_(_srgb(G.control_blue(_accent_rgba(), theme)).CGColor() if on else None)

    class NativeAppearancePage:
        """Página Aparência e Idioma em cartões (`appearance_blocks`), nos frames do layout.
        `on_theme(chave)`, `on_language(código)`, `on_login(bool)` levam a escolha ao app."""

        def __init__(self, detail_width, theme_choice, language_choice, resolved, languages,
                     login_on, on_theme, on_language, on_login, tr, trc):
            self.on_theme, self.on_language, self.on_login = on_theme, on_language, on_login
            # Alvos e cliques chegam à página por weakref: um ciclo que passa por atributo de NSObject
            # o PyObjC não coleta, e a página se refaz a cada largura nova.
            me = weakref.ref(self)
            self._call = lambda name, *args: (getattr(me(), name)(*args) if me() is not None else None)
            self.rings = {}
            self.targets = []
            self.tr, self.trc = tr, trc
            self.theme_labels = {"system": tr("System"), "light": trc("appearance", "Light"), "dark": tr("Dark")}
            self.languages, self.resolved = dict(languages), resolved
            rows = appearance_page_rows()
            titles = {title: tr(title) for title, _rows in rows if title}
            self.blocks = appearance_blocks()

            def fill(b, r, row, view):
                label, subtitle, control = rows[b][1][r]
                head = place_label(view, row, b, r, tr(label), tr(subtitle) if subtitle else None)
                if control == "themes":
                    self._themes(view, row, b, r)
                elif control == "language":
                    glass = place_control(view, row, b, r, self._language_popup())
                    self.popup = glass.button
                    # Largura pelo idioma mais largo (nunca fixa); o rótulo acaba 8 antes do popup.
                    px = grow_left(glass)
                    holder = head.superview()
                    lx = holder.frame().origin.x
                    label_w = max(0.0, min(holder.frame().size.width, px - L.ROW_ICON_GAP - lx))
                    holder.setFrameSize_((label_w, holder.frame().size.height))
                    for part in holder.subviews():
                        part.setFrameSize_((label_w, part.frame().size.height))
                elif control == "login":
                    self.login = place_control(view, row, b, r, mini_switch(
                        login_on, self._target(lambda s, call=self._call: call("on_login", s.state() == AppKit.NSControlStateValueOn)),
                        "fire:", label=tr(label)))
                else:
                    info = text(tr(control[1]), secondary=True)
                    info.setAlignment_(AppKit.NSTextAlignmentRight)
                    place_control(view, row, b, r, info)

            self.view = build_form(detail_width, self.blocks, titles, fill)
            self.set_theme(theme_choice)
            self.set_language(language_choice)

        def _target(self, callback):
            target = action_target(callback)
            self.targets.append(target)  # o controle não retém o alvo
            return target

        def _themes(self, row_view, row, b, r):
            # O contêiner vazio só marca o frame do controle para a régua (fica por baixo, então não
            # engole clique). Anel (-4) e rótulo (-8) passam da borda do controle e uma NSView antes
            # do macOS 14 recorta os filhos: por isso tudo vai na linha, deslocado para o controle.
            holder = FlippedView.alloc().initWithFrame_(((0, 0), (row.control[2], row.control[3])))
            place_control(row_view, row, b, r, holder)
            origin = (row.control[0] - row.frame[0], row.control[1] - row.frame[1], *row.control[2:])
            for key, thumb, label in theme_thumb_frames(origin):
                ring = fill_view(_r((thumb[0] - 4, thumb[1] - 4, thumb[2] + 8, thumb[3] + 8)), None, 11,
                                 NativoThemeRing)
                row_view.addSubview_(ring)
                self.rings[key] = ring
                press = fill_view(_r(thumb), None, 7, NativoPressRow)
                press.setWantsLayer_(True)
                art = _theme_art(key, thumb[2:])
                press.layer().setMasksToBounds_(True)
                press.layer().addSublayer_(art)
                press.on_press = (lambda key=key, call=self._call: call("_theme_pressed", key))
                press.setAccessibilityRole_(AppKit.NSAccessibilityRadioButtonRole)
                press.setAccessibilityLabel_(self.theme_labels[key])
                row_view.addSubview_(press)
                caption = text(self.theme_labels[key], size=11)
                caption.setAlignment_(AppKit.NSTextAlignmentCenter)
                caption.setFrame_(_r(label))
                row_view.addSubview_(caption)
                ring.caption = caption
                ring.press = press

        def _theme_pressed(self, key):
            self.set_theme(key)
            self.on_theme(key)

        def set_theme(self, key):
            key = key if key in THEMES else "system"
            self.theme = key
            for k, ring in self.rings.items():
                on = k == key
                ring.on = on
                ring.setNeedsDisplay_(True)
                ring.caption.setFont_(AppKit.NSFont.systemFontOfSize_weight_(
                    11, AppKit.NSFontWeightSemibold if on else AppKit.NSFontWeightRegular))
                ring.caption.setTextColor_(AppKit.NSColor.labelColor() if on else AppKit.NSColor.secondaryLabelColor())
                ring.press.setAccessibilityValue_(1 if on else 0)

        def _language_popup(self):
            """Popup de vidro (o NSPopUpButton fica em `.button`); a página guarda os dois."""
            self.language_glass = holder = glass_popup()
            holder.setFrame_(((0, 0), POPUP_SIZE))
            popup = holder.button
            menu = popup.menu()
            menu.setAutoenablesItems_(False)  # itens sem ação ficariam cinza
            for item in language_menu(self.languages, self.tr("Automatic"), self.resolved):
                if item is None:
                    menu.addItem_(AppKit.NSMenuItem.separatorItem())
                    continue
                code, name = item
                entry = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(name, None, "")
                entry.setRepresentedObject_(code)
                menu.addItem_(entry)
            popup.setTarget_(self._target(lambda s, call=self._call: call("_language_picked", s)))
            popup.setAction_("fire:")
            return holder

        def _language_picked(self, sender):
            self.language_glass.restyle()   # escolha pelo menu: o título do vidro segue antes do app
            self.on_language(sender.selectedItem().representedObject())

        def set_login(self, on, enabled=True):
            self.login.setState_(AppKit.NSControlStateValueOn if on else AppKit.NSControlStateValueOff)
            self.login.setEnabled_(bool(enabled))

        def set_language(self, code):
            for item in self.popup.itemArray():
                if item.representedObject() == (code if code in self.languages else "auto"):
                    self.popup.selectItem_(item)
                    self.language_glass.restyle()   # o título do vidro segue a escolha
                    return

    def plain_tile(symbol, size, glyph):
        """Quadrado neutro (preenchimento do sistema) com o glifo em labelColor: máquina na lista."""
        tile = fill_view(((0, 0), (size, size)), lambda: system_color("quaternaryLabelColor"), size / 4)
        image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, None)
        if image is not None:
            config = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(glyph, AppKit.NSFontWeightRegular)
            view = AppKit.NSImageView.imageViewWithImage_(image.imageWithSymbolConfiguration_(config))
            view.setContentTintColor_(AppKit.NSColor.labelColor())
            view.setFrame_(((0, 0), (size, size)))
            view.setImageScaling_(AppKit.NSImageScaleProportionallyDown)
            tile.addSubview_(view)
        return tile

    def push_button(title, target, size):
        button = AppKit.NSButton.buttonWithTitle_target_action_(title, target, "fire:")
        button.setBezelStyle_(AppKit.NSBezelStyleRounded)
        button.setFrame_(((0, 0), size))
        return button

    def _srgb(rgba):
        return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba)

    def _accessibility_display():
        ws = AppKit.NSWorkspace.sharedWorkspace()
        reduce = bool(getattr(ws, "accessibilityDisplayShouldReduceTransparency", lambda: False)())
        contrast = bool(getattr(ws, "accessibilityDisplayShouldIncreaseContrast", lambda: False)())
        return reduce, contrast

    def _accent_rgba():
        color = AppKit.NSColor.controlAccentColor().colorUsingColorSpace_(AppKit.NSColorSpace.sRGBColorSpace())
        if color is None:
            return G.GLASS["light"]["primary"][0]
        return (color.redComponent(), color.greenComponent(), color.blueComponent(), 1.0)

    class NativoGlassInner(AppKit.NSButton):
        """O botão de verdade (acessibilidade, teclado, ação) por cima do vidro: sem bezel, título em
        13/500. Pressionado: brilho ×0,88 e escala 0,985 só na camada (o layout não mexe)."""

        def mouseDown_(self, event):
            holder = self.superview()
            if holder is not None and self.isEnabled():
                holder.set_pressed(not holder.static)
            objc.super(NativoGlassInner, self).mouseDown_(event)   # laço de rastreio até soltar
            if holder is not None:
                holder.set_pressed(False)

        def drawFocusRingMask(self):
            r = getattr(self.superview(), "radius", G.RADIUS)
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(self.bounds(), r, r).fill()

        def focusRingMaskBounds(self):
            return self.bounds()

    class NativoGlassButton(FlippedView):
        """GlassButton (SPEC-NATIVO 22/11 06:25): cápsula 28/raio 14, padding 0 14, 13/500. Variantes
        primary/secondary/text; vidro do sistema (NSGlassEffectView no macOS 26, senão NSVisualEffectView
        `.withinWindow`) + gradiente, realce de 1 px, borda interna e sombra das `glass_tokens_mac`.
        Reduzir transparência → sólido; Aumentar contraste → contorno 1 px a 40 %, sem gradiente."""

        def initWithFrame_(self, frame):
            self = objc.super(NativoGlassButton, self).initWithFrame_(frame)
            if self is None:
                return None
            self.ready = False   # setFrame_/restyle antes do fim do init não desenham
            self.variant, self.hover, self.pressed, self.static = "secondary", False, False, False
            self.radius, self.font_size = G.RADIUS, G.FONT_SIZE
            self.setWantsLayer_(True)
            self.backdrop, self.backdrop_kind = None, None
            self.tint = FlippedView.alloc().initWithFrame_(self.bounds())
            self.tint.setWantsLayer_(True)
            self.addSubview_(self.tint)
            self.button = NativoGlassInner.alloc().initWithFrame_(self.bounds())
            self.button.setTitle_("")   # sem isso nasce com o «Button» do sistema («Botão» em pt-BR)
            self.button.setBordered_(False)
            self.button.setButtonType_(AppKit.NSButtonTypeMomentaryChange)
            self.addSubview_(self.button)
            self.area = None
            self.ready = True
            return self

        # -- API que as páginas usam (como o NSButton antigo)
        def setKeyEquivalent_(self, key):
            self.button.setKeyEquivalent_(key)

        def setEnabled_(self, on):
            self.button.setEnabled_(on)
            self.restyle()

        def fittingSize(self):
            width = self.button.attributedTitle().size().width
            return AppKit.NSMakeSize(G.button_width(width), G.HEIGHT)

        def setFrame_(self, frame):
            objc.super(NativoGlassButton, self).setFrame_(frame)
            self.restyle()

        # -- estados
        @objc.python_method
        def set_pressed(self, on):
            self.pressed = bool(on)
            self.restyle()

        def updateTrackingAreas(self):
            if self.area is not None:
                self.removeTrackingArea_(self.area)
            opts = (AppKit.NSTrackingMouseEnteredAndExited | AppKit.NSTrackingActiveInKeyWindow
                    | AppKit.NSTrackingInVisibleRect)
            self.area = AppKit.NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
                self.bounds(), opts, self, None)
            self.addTrackingArea_(self.area)
            objc.super(NativoGlassButton, self).updateTrackingAreas()

        def mouseEntered_(self, _event):
            self.hover = not self.static
            self.restyle()

        def mouseExited_(self, _event):
            self.hover = False
            self.restyle()

        def viewDidChangeEffectiveAppearance(self):
            self.restyle()

        def viewWillMoveToWindow_(self, window):
            if window is None and self.area is not None:   # a área de rastreio não prende o botão fora da janela
                self.removeTrackingArea_(self.area)
                self.area = None
            if window is None and getattr(self, "watching", False):
                AppKit.NSWorkspace.sharedWorkspace().notificationCenter().removeObserver_(self)
                self.watching = False

        def accessibilityDisplayChanged_(self, _note):
            self.restyle()   # Reduzir transparência / Aumentar contraste ao vivo

        def viewDidMoveToWindow(self):
            if self.window() is not None and not getattr(self, "watching", False):
                AppKit.NSWorkspace.sharedWorkspace().notificationCenter().addObserver_selector_name_object_(
                    self, "accessibilityDisplayChanged:",
                    AppKit.NSWorkspaceAccessibilityDisplayOptionsDidChangeNotification, None)
                self.watching = True
            self.restyle()

        # -- desenho (só tokens)
        @objc.python_method
        def _theme(self):
            best = self.effectiveAppearance().bestMatchFromAppearancesWithNames_(
                [AppKit.NSAppearanceNameAqua, AppKit.NSAppearanceNameDarkAqua])
            return "dark" if best == AppKit.NSAppearanceNameDarkAqua else "light"

        @objc.python_method
        def _ensure_backdrop(self, kind):
            want = None
            if kind in ("glass", "vibrancy") and self.variant != "text":
                want = "glass" if kind == "glass" else "vibrancy"
            have = self.backdrop_kind if self.backdrop is not None else None
            if have == want:
                return
            if self.backdrop is not None:
                self.backdrop.removeFromSuperview()
                self.backdrop = None
            if want == "glass":
                view = AppKit.NSGlassEffectView.alloc().initWithFrame_(self.bounds())
                if hasattr(view, "setCornerRadius_"):
                    view.setCornerRadius_(self.radius)
            elif want == "vibrancy":
                view = AppKit.NSVisualEffectView.alloc().initWithFrame_(self.bounds())
                view.setMaterial_(AppKit.NSVisualEffectMaterialPopover)
                view.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
                view.setState_(AppKit.NSVisualEffectStateActive)
                view.setWantsLayer_(True)
                view.layer().setCornerRadius_(self.radius)
                view.layer().setMasksToBounds_(True)
            else:
                return
            self.backdrop, self.backdrop_kind = view, want
            self.addSubview_positioned_relativeTo_(view, AppKit.NSWindowBelow, self.tint)

        def restyle(self):
            if not getattr(self, "ready", False):
                return
            import Quartz
            theme = self._theme()
            reduce, contrast = _accessibility_display()
            kind = G.material(reduce, contrast, hasattr(AppKit, "NSGlassEffectView"))
            self._ensure_backdrop(kind)
            bounds = self.bounds()
            w, h = bounds.size.width, bounds.size.height
            for view in (self.tint, self.button, self.backdrop):
                if view is not None:
                    view.setFrame_(bounds)
            g = G.GLASS[theme]
            enabled = self.button.isEnabled()
            layer, tint = self.layer(), self.tint.layer()
            tint.setSublayers_(None)
            tint.setCornerRadius_(self.radius)
            tint.setMasksToBounds_(True)
            tint.setBackgroundColor_(None)
            tint.setBorderWidth_(0)
            layer.setShadowOpacity_(0)
            layer.setBorderWidth_(0)
            accent = _accent_rgba()
            if self.variant == "text":
                # Alto contraste: o destaque acessível do sistema; senão o azul nativo da nota 06:48.
                title_color = (G.text_only_color(accent, theme) if kind == "contrast"
                               else G.link_color(accent, theme))
                if self.hover and enabled and kind != "contrast":
                    tint.setBackgroundColor_(_srgb(G.TEXT_ONLY_HOVER[theme]).CGColor())
            elif kind in ("solid", "contrast"):
                solid = G.SOLID[theme]
                fill = ((G.primary_fill(accent, theme) if kind == "contrast" else G.primary_colors(accent, theme))[0]
                        if self.variant == "primary" else solid["fill"])
                tint.setBackgroundColor_(_srgb(fill).CGColor())
                tint.setBorderWidth_(G.CONTRAST_OUTLINE_WIDTH if kind == "contrast" else solid["outline_width"])
                edge = ((0.0, 0.0, 0.0, G.CONTRAST_OUTLINE_ALPHA) if theme == "light"
                        else (1.0, 1.0, 1.0, G.CONTRAST_OUTLINE_ALPHA)) if kind == "contrast" else solid["outline"]
                tint.setBorderColor_(_srgb(edge).CGColor())
                title_color = G.primary_title(kind) if self.variant == "primary" else g["text"]
            else:
                grad = Quartz.CAGradientLayer.layer()
                grad.setFrame_(bounds)
                if self.variant == "primary":
                    top, bottom = G.primary_colors(accent, theme)
                    highlight, inner = G.PRIMARY_HIGHLIGHT, G.PRIMARY_INNER_BORDER
                    title_color = G.primary_title(kind)
                    (dx, dy), blur, alpha = G.PRIMARY_SHADOW
                    layer.setShadowColor_(_srgb(top).CGColor())
                    layer.setShadowOpacity_(alpha)
                else:
                    top, bottom = g["fill_top"], g["fill_bottom"]
                    highlight, inner = g["highlight"], g["inner_border"]
                    title_color = g["text"]
                    (dx, dy), blur, shadow = g["shadows"][-1]
                    layer.setShadowColor_(_srgb(shadow[:3] + (1.0,)).CGColor())
                    layer.setShadowOpacity_(shadow[3])
                    if g["base"] is not None:
                        tint.setBackgroundColor_(_srgb(g["base"]).CGColor())
                flip = tint.isGeometryFlipped()
                grad.setColors_([_srgb(top).CGColor(), _srgb(bottom).CGColor()])
                grad.setStartPoint_((0.5, 0.0 if flip else 1.0))
                grad.setEndPoint_((0.5, 1.0 if flip else 0.0))
                tint.addSublayer_(grad)
                shine = Quartz.CALayer.layer()
                shine.setFrame_(((self.radius / 2, 0 if flip else h - 1), (w - self.radius, 1)))
                shine.setBackgroundColor_(_srgb(highlight).CGColor())
                tint.addSublayer_(shine)
                tint.setBorderWidth_(0.5)
                tint.setBorderColor_(_srgb(inner).CGColor())
                layer.setShadowOffset_((dx, dy if layer.isGeometryFlipped() else -dy))   # sombra para baixo
                layer.setShadowRadius_(blur / 2)
                layer.setCornerRadius_(self.radius)
                if self.variant != "primary":
                    layer.setBorderWidth_(0.5)
                    layer.setBorderColor_(_srgb(g["outline"]).CGColor())
            brightness = 1.0
            if self.pressed:
                brightness = G.PRESSED_BRIGHTNESS
            elif self.hover and enabled:
                brightness = G.HOVER_BRIGHTNESS[theme]
            if brightness != 1.0 and self.variant != "text":   # brilho: véu branco (hover) ou preto (pressionado)
                veil = Quartz.CALayer.layer()
                veil.setFrame_(bounds)
                veil.setBackgroundColor_(_srgb((1.0, 1.0, 1.0, brightness - 1.0) if brightness > 1
                                               else (0.0, 0.0, 0.0, 1.0 - brightness)).CGColor())
                tint.addSublayer_(veil)
            scale = G.PRESSED_SCALE if self.pressed else 1.0
            # Escala em torno do centro (a âncora da camada de uma view é o canto): só a camada, o
            # frame não muda.
            layer.setAffineTransform_(Quartz.CGAffineTransformMake(
                scale, 0, 0, scale, (1 - scale) * w / 2, (1 - scale) * h / 2))
            self.setAlphaValue_(1.0 if enabled else G.DISABLED_ALPHA)
            if not enabled:
                layer.setShadowOpacity_(0)
            self._title(title_color)

        @objc.python_method
        def _title(self, color):
            style = AppKit.NSMutableParagraphStyle.alloc().init()
            style.setAlignment_(AppKit.NSTextAlignmentCenter)
            style.setMinimumLineHeight_(G.LINE_HEIGHT)
            style.setMaximumLineHeight_(G.LINE_HEIGHT)
            attrs = {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_weight_(self.font_size, AppKit.NSFontWeightMedium),
                     AppKit.NSForegroundColorAttributeName: _srgb(color),
                     AppKit.NSParagraphStyleAttributeName: style}
            title = self.button.title() or ""
            if self.button.image() is not None:   # símbolo junto do texto (Opções ⌃⌄ do HUD): mesma cor
                self.button.setContentTintColor_(_srgb(color))
            self.button.setAttributedTitle_(AppKit.NSAttributedString.alloc().initWithString_attributes_(title, attrs))

    def glass_button(title, target, size, variant="secondary"):
        """O único botão das páginas nativas (Renomear…, Parear…, Conceder, Reabrir, diálogos)."""
        holder = NativoGlassButton.alloc().initWithFrame_(((0, 0), (size[0], G.HEIGHT)))
        holder.variant = variant if variant in G.VARIANTS else "secondary"
        holder.button.setTitle_(title)
        holder.button.setTarget_(target)
        holder.button.setAction_("fire:")
        holder.restyle()
        return holder

    def grow_left(control):
        """Botão de vidro rente à direita do seu lugar, crescendo para a esquerda até caber o texto
        (múltiplo de 4). Devolve o novo x."""
        frame = control.frame()
        right = frame.origin.x + frame.size.width
        w = max(frame.size.width, L.round_up4(control.fittingSize().width))
        control.setFrame_(_r((right - w, frame.origin.y, w, frame.size.height)))
        return right - w

    def glass_keycap(key, width):
        """Keycap de vidro (22, raio 6, 12/500): o mesmo material do botão, sem ação nem foco."""
        cap = NativoGlassButton.alloc().initWithFrame_(((0, 0), (width, G.KEYCAP_HEIGHT)))
        cap.static, cap.radius, cap.font_size = True, G.KEYCAP_RADIUS, G.KEYCAP_FONT
        cap.button.setTitle_(key)
        cap.button.setRefusesFirstResponder_(True)
        cap.button.setEnabled_(True)
        cap.restyle()
        return cap

    class NativoGlassPopupCell(AppKit.NSPopUpButtonCell):
        """Célula que não desenha nada: o vidro, o título e a cápsula da seta são do holder. O menu,
        o teclado e a acessibilidade continuam do NSPopUpButton do sistema."""

        def drawWithFrame_inView_(self, _frame, _view):
            pass

    class NativoGlassPopupInner(AppKit.NSPopUpButton):
        """NSPopUpButton real por cima do vidro (como NativoGlassInner): pressionado na camada do
        holder, anel de foco na cápsula, e o título do holder segue a escolha."""

        def mouseDown_(self, event):
            holder = self.superview()
            if holder is not None and self.isEnabled():
                holder.set_pressed(True)
            objc.super(NativoGlassPopupInner, self).mouseDown_(event)   # o menu rastreia até fechar
            if holder is not None:
                holder.set_pressed(False)

        def synchronizeTitleAndSelectedItem(self):
            objc.super(NativoGlassPopupInner, self).synchronizeTitleAndSelectedItem()
            holder = self.superview()
            if holder is not None and hasattr(holder, "restyle"):
                holder.restyle()

        def drawFocusRingMask(self):
            r = getattr(self.superview(), "radius", G.RADIUS)
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(self.bounds(), r, r).fill()

        def focusRingMaskBounds(self):
            return self.bounds()

    class NativoGlassPopup(NativoGlassButton):
        """Popup de vidro (SPEC-NATIVO: "o mesmo material e a mesma altura de 28/raio 14, com a
        cápsula da seta de 18 px"; mockup gen/mac.py:64-65): secundário, padding 0 6 0 14, título
        13/500, 8 até a cápsula 18/raio 9 com o chevron.up.chevron.down de 10. `self.button` é o
        NSPopUpButton (menu, teclado, VoiceOver); ele não desenha."""

        def initWithFrame_(self, frame):
            self = objc.super(NativoGlassPopup, self).initWithFrame_(frame)
            if self is None:
                return None
            self.ready = False
            self.button.removeFromSuperview()
            self.title_field = text("", weight=AppKit.NSFontWeightMedium)
            self.title_field.setAccessibilityElement_(False)
            self.addSubview_(self.title_field)
            self.arrow = fill_view(((0, 0), (G.POPUP_ARROW, G.POPUP_ARROW)), None, G.POPUP_ARROW_RADIUS)
            self.arrow.setAccessibilityElement_(False)
            image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_("chevron.up.chevron.down", None)
            self.chevron = None
            if image is not None:
                config = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(
                    G.POPUP_CHEVRON, AppKit.NSFontWeightSemibold)
                self.chevron = AppKit.NSImageView.imageViewWithImage_(image.imageWithSymbolConfiguration_(config))
                self.chevron.setFrame_(((0, 0), (G.POPUP_ARROW, G.POPUP_ARROW)))
                self.chevron.setAccessibilityElement_(False)
                self.arrow.addSubview_(self.chevron)
            self.addSubview_(self.arrow)
            popup = NativoGlassPopupInner.alloc().initWithFrame_pullsDown_(self.bounds(), False)
            popup.setCell_(NativoGlassPopupCell.alloc().initTextCell_pullsDown_("", False))
            popup.setBordered_(False)
            popup.setFont_(AppKit.NSFont.systemFontOfSize_weight_(G.FONT_SIZE, AppKit.NSFontWeightMedium))
            self.button = popup
            self.addSubview_(popup)      # por cima: recebe o clique e o foco
            self.ready = True
            return self

        def fittingSize(self):
            font = AppKit.NSFont.systemFontOfSize_weight_(G.FONT_SIZE, AppKit.NSFontWeightMedium)
            widest = 0.0
            for item in self.button.itemArray():
                if item.isSeparatorItem():
                    continue
                size = AppKit.NSAttributedString.alloc().initWithString_attributes_(
                    item.title() or "", {AppKit.NSFontAttributeName: font}).size()
                widest = max(widest, size.width)
            return AppKit.NSMakeSize(G.popup_width(widest), G.HEIGHT)

        @objc.python_method
        def _title(self, color):
            theme = self._theme()
            lay = G.popup_layout(self.bounds().size.width)
            self.title_field.setFrame_(_r(lay["title"]))
            self.title_field.setStringValue_(self.button.titleOfSelectedItem() or "")
            self.title_field.setTextColor_(_srgb(color))
            self.arrow.setFrame_(_r(lay["arrow"]))
            fill = G.POPUP_ARROW_FILL[theme]
            self.arrow.fill = lambda: _srgb(fill)
            self.arrow.setNeedsDisplay_(True)
            if self.chevron is not None:
                self.chevron.setContentTintColor_(_srgb(color))

    def glass_popup(target=None, action="fire:"):
        """O popup das páginas nativas (Idioma). Itens entram em `holder.button` (o NSPopUpButton)."""
        holder = NativoGlassPopup.alloc().initWithFrame_(((0, 0), (G.POPUP_MIN_W, G.HEIGHT)))
        holder.variant = "secondary"
        if target is not None:
            holder.button.setTarget_(target)
            holder.button.setAction_(action)
        holder.restyle()
        return holder

    class NativoThumbCard(FillView):
        """Fundo de grupo + borda 0,5 do separador, as duas reavaliadas a cada troca de aparência."""

        def updateLayer(self):
            objc.super(NativoThumbCard, self).updateLayer()
            self.layer().setBorderWidth_(0.5)
            self.layer().setBorderColor_(AppKit.NSColor.separatorColor().CGColor())

    def no_permission_card(size, window_name, tr, app_icon=None, open_url=None):
        """Cartão de miniatura sem a permissão de Gravação de Tela (`no_permission_layout`): ícone do
        app (ou macwindow num quadrado neutro) + nome + aviso + "Abrir Ajustes…" secundário, que só
        chama `open_screen_recording_settings`. Fundo e borda do sistema: segue Claro/Escuro."""
        card = fill_view(((0, 0), size), _group_fill, NO_PERMISSION_RADIUS, NativoThumbCard)
        _tag(card, "beamer.thumb-no-permission")
        inner = max(size[0] - 2 * NO_PERMISSION_PAD, 1)
        name = text(window_name, NO_PERMISSION_NAME_SIZE, AppKit.NSFontWeightSemibold)
        name.setAlignment_(AppKit.NSTextAlignmentCenter)
        warning_text = tr(NO_PERMISSION_TEXT)
        warning = wrapped(warning_text, NO_PERMISSION_WARNING_SIZE)
        warning.setAlignment_(AppKit.NSTextAlignmentCenter)
        warning_h = wrapped_height(warning_text, inner, NO_PERMISSION_WARNING_SIZE)
        target = action_target(lambda _s: open_screen_recording_settings(open_url))
        card.action_target = target   # o NSButton guarda o alvo fraco: o cartão o mantém vivo
        button = glass_button(tr(NO_PERMISSION_BUTTON), target, (0, G.HEIGHT))
        button_w = L.round_up4(button.fittingSize().width)
        frames = no_permission_layout(size, math.ceil(name.fittingSize().height), math.ceil(warning_h),
                                      button_w, G.HEIGHT)
        if app_icon is not None:
            icon = AppKit.NSImageView.imageViewWithImage_(app_icon)
            icon.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        else:
            icon = symbol_tile("macwindow", "systemGray", NO_PERMISSION_ICON, 16)
        for key, view in (("icon", icon), ("name", name), ("warning", warning), ("button", button)):
            if key in frames:
                view.setFrame_(_r(frames[key]))
                card.addSubview_(_tag(view, "beamer.thumb-no-permission." + key))
        card.setAccessibilityLabel_(window_name + ". " + warning_text.replace("\n", " "))
        return card

    class NativeOverviewPage:
        """Visão Geral em cartões (`overview_blocks(overview_page_rows(...))`), nos frames do layout.
        Callbacks (todos opcionais): on_pair() (Digitar Código), on_nearby() (Parear por Perto),
        on_rename(), on_sharing(bool), on_info(token)."""

        def __init__(self, detail_width, page_rows, tr, on_pair=None, on_rename=None, on_sharing=None,
                     on_info=None, on_nearby=None):
            self.on_pair, self.on_rename, self.on_sharing, self.on_info = on_pair, on_rename, on_sharing, on_info
            self.on_nearby = on_nearby
            me = weakref.ref(self)  # mesmo motivo da página de Aparência: sem ciclo via NSObject
            self._call = lambda name, *args: (getattr(me(), name)(*args) if getattr(me(), name, None) else None)
            self.targets, self.values, self.status = [], {}, {}
            self.page_rows, self.tr = page_rows, tr
            titles = {title: tr(title) for title, _lines, _b in page_rows if title}
            self.blocks = overview_blocks(page_rows)

            def fill(b, r, row, view):
                self._fill(tr, b, r, row, view, page_rows[b][1][r])

            self.view = build_form(detail_width, self.blocks, titles, fill)
            for (_title, _lines, buttons), block in zip(page_rows, L.form_layout(detail_width, self.blocks)):
                right = None
                for words, rect in zip(buttons, block.buttons):
                    # Nota 22/11 06:48: Parear por Perto é o primário azul; Digitar Código é secundário.
                    name, variant = PAIR_ACTION_CALL.get(words, ("on_pair", "primary"))
                    button = glass_button(tr(words), self._target(lambda _s, call=self._call, n=name: call(n)),
                                          rect[2:], variant)
                    # Larguras do inglês; um idioma mais longo alarga para a esquerda, em múltiplo de 4, e
                    # empurra o vizinho (8 entre botões), rente à direita do cartão.
                    w = max(rect[2], L.round_up4(button.fittingSize().width))
                    right = rect[0] + rect[2] if right is None else right
                    button.setFrame_(_r((right - w, rect[1], w, rect[3])))
                    right -= w + L.BUTTON_GAP
                    self.view.addSubview_(button)

        def _target(self, callback):
            target = action_target(callback)
            self.targets.append(target)
            return target

        def _fill(self, tr, b, r, row, view, line):
            kind = line["kind"]
            subtitle = tr(line["subtitle"]) if line.get("subtitle") and kind != "peer" else line.get("subtitle")
            label = line["label"] if kind in ("peer", "header") or line.get("translated") else tr(line["label"])
            if kind == "header":
                tile = brand_tile(HERO_ICON[0], line["symbol"], 30)
                tile.setFrame_(((row.icon[0] - row.frame[0], row.icon[1] - row.frame[1]), HERO_ICON))
                view.addSubview_(_tag(tile, f"nativo.part.{b}.{r}.0"))
                head = place_label(view, row, b, r, label)
                head.setFont_(AppKit.NSFont.systemFontOfSize_weight_(13, AppKit.NSFontWeightSemibold))
                # A descrição quebra em linhas sob o nome, até o pé da linha (padding 16).
                x = row.text_x - row.frame[0]
                top = L.ROW_HEADER_PAD + L.LABEL_LINE + 4
                body = AppKit.NSTextField.wrappingLabelWithString_(subtitle)
                body.setFont_(AppKit.NSFont.systemFontOfSize_(12))
                body.setTextColor_(AppKit.NSColor.secondaryLabelColor())
                # 88 − 36 − 4 = 48: três linhas de 12 pt (pt/it na largura mínima de 816) sem cortar.
                body.setFrame_(((x, top), (row.frame[2] - x - L.CARD_TEXT_INSET, row.frame[3] - top - 4)))
                view.addSubview_(body)
                return
            head = place_label(view, row, b, r, label, subtitle if kind in ("peer", "keys") else None)
            if kind == "switch":
                switch = place_control(view, row, b, r, mini_switch(line["on"], self._target(
                    lambda s, call=self._call: call("on_sharing", s.state() == AppKit.NSControlStateValueOn)), "fire:",
                    label=label))
                switch.setEnabled_(self.on_sharing is not None)  # sem quem ouça, não finge que liga
            elif kind == "peer":
                tile = plain_tile(line["symbol"], PEER_ICON[0], 17)
                tile.setFrame_(((row.icon[0] - row.frame[0], row.icon[1] - row.frame[1]), PEER_ICON))
                view.addSubview_(_tag(tile, f"nativo.part.{b}.{r}.0"))
                place_control(view, row, b, r, self._peer_status(line))
                view.setAccessibilityElement_(True)
                view.setAccessibilityLabel_(f"{label}, {tr(line['status'])}")
            elif kind == "keys":
                place_control(view, row, b, r, self._keycaps(line["keys"]))
            elif kind == "value":
                value = text(line["value"], secondary=True)
                value.setAlignment_(AppKit.NSTextAlignmentRight)
                self.values[r] = value
                if line.get("button"):
                    rename = place_control(view, row, b, r, glass_button(
                        tr(line["button"]), self._target(lambda _s, call=self._call: call("on_rename")), RENAME_BUTTON))
                    bx = grow_left(rename)   # nunca largura fixa: o texto traduzido manda
                    # O valor mede o texto e fica 8 antes do botão; o rótulo acaba 8 antes do valor
                    # (`value_beside_button`): a caixa fixa de 200 cobria o rótulo (iter 11).
                    holder = head.superview()
                    lx = holder.frame().origin.x
                    label_w, vx, vw = L.value_beside_button(
                        lx, math.ceil(head.intrinsicContentSize().width),
                        math.ceil(value.intrinsicContentSize().width), bx, INFO_SIZE[0])
                    holder.setFrameSize_((label_w, holder.frame().size.height))
                    head.setFrameSize_((label_w, head.frame().size.height))
                    value.setLineBreakMode_(AppKit.NSLineBreakByTruncatingMiddle)
                    value.setFrame_(((vx, (row.frame[3] - INFO_SIZE[1]) / 2), (vw, INFO_SIZE[1])))
                    view.addSubview_(value)
                else:
                    place_control(view, row, b, r, value)

        def _peer_status(self, line):
            """Ponto 8 + palavra do estado + ⓘ, rentes à direita no controle de 160×16."""
            w, h = PEER_STATUS
            holder = FlippedView.alloc().initWithFrame_(((0, 0), PEER_STATUS))
            right = w
            if self.on_info is not None:
                image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_("info.circle", None)
                info = AppKit.NSButton.buttonWithImage_target_action_(
                    image or AppKit.NSImage.alloc().initWithSize_((16, 16)),
                    self._target(lambda _s, t=line["token"], call=self._call: call("on_info", t)), "fire:")
                info.setBordered_(False)
                # buttonWithImage deixa o «Button» do sistema no título e o símbolo diz «informações»
                # em pt-BR fixo; o ⓘ abre o módulo das máquinas, e é isso que ele diz, traduzido.
                info.setTitle_("")
                info.setAccessibilityLabel_(self.tr("Machines"))
                info.setFrame_(((w - 16, 0), (16, 16)))
                holder.addSubview_(info)
                right = w - 16 - L.ROW_ICON_GAP
            # A palavra do LinkState vem de N_ (machines._state): traduz aqui, como machines_panel.
            word = text(self.tr(line["status"]), secondary=True)
            word.setAlignment_(AppKit.NSTextAlignmentRight)
            word.setFrame_(((0, 0), (right, h)))
            holder.addSubview_(word)
            used = min(word.intrinsicContentSize().width, right - 14)
            dot = fill_view(((right - used - 6 - 8, 4), (8, 8)), (lambda c=line["dot"]: system_color(c)), 4)
            holder.addSubview_(dot)
            self.status[line["token"]] = (word, dot)
            return holder

        def _keycaps(self, keys):
            """Keycaps de vidro (`glass_keycap`), rentes à direita no controle (`keycaps_size`); a largura
            de cada uma é a do texto medido + 14 (mínimo 24), nunca menor que a estimada."""
            size = keycaps_size(keys)
            holder = FlippedView.alloc().initWithFrame_(((0, 0), size))
            x = size[0]
            for key, cw in reversed(list(zip(keys, keycap_widths(keys)))):
                cap = glass_keycap(key, cw)
                cw = max(cw, G.keycap_width(cap.button.attributedTitle().size().width))
                x -= cw
                cap.setFrame_(_r((x, 0, cw, G.KEYCAP_HEIGHT)))
                holder.addSubview_(cap)
                x -= KEYCAP_GAP
            return holder

    def wrapped(value, size=11, secondary=True):
        field = AppKit.NSTextField.wrappingLabelWithString_(value)
        field.setSelectable_(False)  # o rótulo que quebra nasce selecionável e pegaria o clique
        field.setFont_(AppKit.NSFont.systemFontOfSize_(size))
        field.setTextColor_(AppKit.NSColor.secondaryLabelColor() if secondary else AppKit.NSColor.labelColor())
        return field

    def wrapped_height(value, width, size=11, secondary=True):
        """Altura do texto quebrado na largura dada (o que a linha precisa para não cortar em nenhum idioma)."""
        cell = wrapped(value, size, secondary).cell()
        return float(cell.cellSizeForBounds_(((0, 0), (max(width, 1), 100000))).height)

    class NativePermissionsPage:
        """Permissões em cartões (`permissions_blocks(permissions_page_rows(...))`). As linhas altas medem
        o texto na largura da coluna antes de montar, então nada corta nos 10 idiomas.
        Callbacks: on_grant(chave "accessibility"/"input"), on_relaunch()."""

        def __init__(self, detail_width, page_rows, tr, on_grant=None, on_relaunch=None):
            self.on_grant, self.on_relaunch = on_grant, on_relaunch
            me = weakref.ref(self)  # mesmo motivo das outras páginas: sem ciclo via NSObject
            self._call = lambda name, *args: (getattr(me(), name)(*args) if getattr(me(), name, None) else None)
            self.targets, self.tr = [], tr
            self.texts = {}
            widths = permissions_text_widths(detail_width, page_rows)
            heights = {}
            for (b, r), width in widths.items():
                line = page_rows[b][1][r]
                heights[(b, r)] = wrapped_height(self._words(line), width,
                                                 size=11 if line["kind"] == "permission" else 13)
            self.blocks = permissions_blocks(page_rows, heights)
            titles = {title: tr(title) for title, _lines, _b in page_rows if title}

            def fill(b, r, row, view):
                self._fill(b, r, row, view, page_rows[b][1][r])

            self.view = build_form(detail_width, self.blocks, titles, fill)
            for (_title, _lines, buttons), block in zip(page_rows, L.form_layout(detail_width, self.blocks)):
                for words, rect in zip(buttons, block.buttons):
                    button = glass_button(tr(words), self._target(lambda _s, call=self._call: call("on_relaunch")), rect[2:], "primary")
                    button.setKeyEquivalent_("\r")  # o passo que falta: botão padrão, como o primário antigo
                    w = max(rect[2], L.round_up4(button.fittingSize().width))
                    button.setFrame_(_r((rect[0] + rect[2] - w, rect[1], w, rect[3])))
                    self.view.addSubview_(button)

        def _words(self, line):
            if line["kind"] == "permission":
                return self.tr(line["subtitle"])
            words = self.tr(line["label"])
            return words.format(detail=line["detail"]) if "{detail}" in words else words

        def _target(self, callback):
            target = action_target(callback)
            self.targets.append(target)
            return target

        def _fill(self, b, r, row, view, line):
            ox, oy = row.frame[0], row.frame[1]
            tx, ty, tw, th = permission_text_frame(row, line)
            if line["kind"] == "permission":
                tile = symbol_tile(line["symbol"], line["color"], PERMISSION_ICON[0], 17)
                tile.setFrame_(((row.icon[0] - ox, row.icon[1] - oy), PERMISSION_ICON))
                view.addSubview_(_tag(tile, f"nativo.part.{b}.{r}.0"))
                place_label(view, row, b, r, self.tr(line["label"]))
                purpose = wrapped(self._words(line))
                purpose.setFrame_(((tx - ox, ty - oy), (tw, th)))
                view.addSubview_(purpose)
                # Estado: ponto 8 + palavra, na linha de 14 sob o texto.
                sy = ty - oy + th + PERMISSION_STATUS_GAP
                dot = fill_view(((tx - ox, sy + 3), (8, 8)), (lambda c=line["dot"]: system_color(c)), 4)
                view.addSubview_(dot)
                word = text(self.tr(line["status"]), size=11, secondary=True)
                word.setFrame_(((tx - ox + 8 + CAPTURE_DOT_GAP, sy), (tw - 8 - CAPTURE_DOT_GAP, STATUS_LINE)))
                view.addSubview_(word)
                self.texts[line["key"]] = (purpose, word)
                # Grupo com rótulo (não elemento folha): o VoiceOver segue chegando ao botão Conceder.
                view.setAccessibilityRole_(AppKit.NSAccessibilityGroupRole)
                view.setAccessibilityLabel_(f"{self.tr(line['label'])}, {self.tr(line['status'])}")
                if line["button"]:
                    place_control(view, row, b, r, glass_button(
                        self.tr(line["button"]),
                        self._target(lambda _s, k=line["key"], call=self._call: call("on_grant", k)), GRANT_BUTTON))
                return
            body = wrapped(self._words(line), size=13, secondary=False)
            body.setFrame_(((tx - ox, ty - oy), (tw, th)))
            view.addSubview_(body)
            self.texts[(b, r)] = body
            if line.get("dot"):
                # Ponto no centro da 1a linha (16): 4 abaixo do topo do texto.
                dot = fill_view(((row.text_x - ox, ty - oy + 4), (CAPTURE_DOT, CAPTURE_DOT)),
                                (lambda c=line["dot"]: system_color(c)), CAPTURE_DOT / 2)
                view.addSubview_(dot)
