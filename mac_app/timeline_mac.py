"""Tela "Janelas" (sobreposicao em tela cheia, estilo Mission Control) em AppKit. Primeira versao.

Geometria: `nativo_layout.timeline_layout` (topo-esquerdo, view flipped). Estado/busca/selecao:
`timeline_model.TimelineState`. Sem miniatura (sem permissao): `nativo_mac.no_permission_card`.
Dados entram por injecao; este modulo nao le disco, nao pede permissao e nao fecha janela sozinho.
A parte pura (`overlay_frames`, `cover_source_rect`) roda no PC sem AppKit.
"""
from datetime import datetime

import glass_tokens_mac as G
import nativo_layout as L
from core import timeline_model as tm
from core.i18n import N_

try:  # AppKit so no Mac
    import AppKit
    import objc
except ImportError:  # pragma: no cover - PC
    AppKit = None

SEGMENT_W = 232      # "Tudo · Abertas · Capturas"
SEARCH_W = 176
CONTROL_H = 24
CONTROL_GAP = 12
KEYCAP_GAP_TO_TITLE = 10
SELECTION_WIDTH = 3
CARD_RADIUS = 10
DARK_ALPHA = 0.35
HINT_KEYS = (("Tab", N_("navigate")), ("Return", N_("open")), (N_("Space"), N_("preview")), ("esc", N_("close")))  # os mesmos do PC
CHIP_BY_SEGMENT = (tm.CHIP_ALL, tm.CHIP_WINDOWS, tm.CHIP_CAPTURES)

# keyCode do macOS -> nome do TimelineState.handle_key
KEYCODES = {53: "escape", 48: "tab", 36: "enter", 76: "enter", 123: "left", 124: "right", 125: "down",
            126: "up", 49: "space"}


def overlay_frames(screen, n_windows):
    """Rects (topo-esquerdo) que a view usa. Alem do `TimelineLayout`, devolve os controles da barra do
    topo (titulo no x da grade, filtro e busca centrados na barra) e o cabecalho do painel."""
    lay = L.timeline_layout(screen, n_windows)
    gx = lay.grid[0]
    bar = lay.top_bar
    cy = bar[1] + (bar[3] - CONTROL_H) / 2
    total = SEGMENT_W + CONTROL_GAP + SEARCH_W
    sx = bar[0] + (bar[2] - total) / 2
    return {
        "layout": lay,
        "title": (gx, bar[1], 0, bar[3]),                      # largura vem do texto (so no Mac)
        "segmented": (sx, cy, SEGMENT_W, CONTROL_H),
        "search": (sx + SEGMENT_W + CONTROL_GAP, cy, SEARCH_W, CONTROL_H),
        "header": lay.header,
        "grid": lay.grid,
        "thumbs": lay.thumbs,
        "labels": lay.labels,
        "panel": lay.panel,
        "panel_header": (gx, lay.panel[1] + L.CAPTURE_PANEL_PAD, lay.grid[2], L.PANEL_HEADER_H),
        "captures": lay.captures,
        "shortcut_bar": lay.shortcut_bar,
    }


def cover_source_rect(image_size, box_size):
    """Recorte `cover` ancorado no topo: (x, y_a_partir_do_topo, w, h) na imagem de origem."""
    iw, ih = float(image_size[0]), float(image_size[1])
    bw, bh = float(box_size[0]), float(box_size[1])
    if iw <= 0 or ih <= 0 or bw <= 0 or bh <= 0:
        return (0.0, 0.0, max(iw, 0.0), max(ih, 0.0))
    scale = max(bw / iw, bh / ih)
    w, h = bw / scale, bh / scale
    return ((iw - w) / 2, 0.0, w, h)


def split_items(state):
    """(janelas, capturas) visiveis no estado, na ordem das raias."""
    flat = [i for lane in state.lanes for i in lane.items]
    return ([i for i in flat if isinstance(i, tm.WindowItem)],
            [i for i in flat if isinstance(i, tm.CaptureItem)])


def page_start(wins, selected, screen):
    """Indice da 1a janela da pagina que contem a selecao (a grade mostra `capacity` por pagina)."""
    cap = max(1, L.timeline_layout(screen, len(wins)).capacity)
    if selected not in wins:
        return 0
    return (wins.index(selected) // cap) * cap


# -- textos do mockup (rodada 13:45, item 6) ------------------------------------------------------
LOCAL_ORIGIN = "mac"
LANE_LABELS = {tm.LANE_TODAY: N_("Today"), tm.LANE_YESTERDAY: N_("Yesterday")}
KIND_TAGS = {"ocr": N_("Text")}   # print/recorte sem selo de tipo (mockup: so "Texto" e a maquina)
BADGE_FONT, BADGE_H, BADGE_PAD, BADGE_INSET, BADGE_RADIUS, BADGE_ICON_GAP = 11, 20, 7, 8, 7, 4
CAP_TAG_FONT, CAP_TAG_H, CAP_TAG_PAD, CAP_TAG_INSET, CAP_TAG_RADIUS = 10, 16, 6, 6, 5
PANEL_TITLE_FONT, PANEL_SUB_FONT, PANEL_SUB_GAP = 15, 12, 8


def peer_label(peer_name, tr):
    """Nome da outra maquina (o que o usuario deu); sem nome, o generico "PC"."""
    return peer_name or tr("PC")


def windows_subtitle(windows, tr, peer_name=None):
    """"· 3 neste Mac, 2 em Meu PC" sobre TODAS as janelas filtradas (nao so a pagina)."""
    local = sum(1 for i in windows if i.origin == LOCAL_ORIGIN)
    parts = [tr("{n} on this Mac").format(n=local)]
    if local != len(windows):
        parts.append(tr("{n} on {name}").format(n=len(windows) - local, name=peer_label(peer_name, tr)))
    return "· " + ", ".join(parts)


def origin_badge(item, tr, peer_name=None):
    """Selo no canto da miniatura de janela de outra maquina; None nas deste Mac."""
    return None if item.origin == LOCAL_ORIGIN else peer_label(peer_name, tr)


def capture_tag(item, tr, peer_name=None):
    """Etiqueta da captura: hora, depois o tipo (Texto) e a maquina quando nao e este Mac."""
    parts = [item.time_label]
    if item.kind in KIND_TAGS:
        parts.append(tr(KIND_TAGS[item.kind]))
    if item.origin != LOCAL_ORIGIN:
        parts.append(peer_label(peer_name, tr))
    return " · ".join(parts)


def lane_label(lane, tr):
    return tr(LANE_LABELS[lane.key]) if lane.key in LANE_LABELS else lane.key


def panel_header(state, tr):
    """(esquerda, direita) do painel de capturas: a 1a faixa ("Hoje") e, a direita, a seguinte com a
    contagem ("Ontem · 12"); com uma faixa so, a contagem dela."""
    lanes = [lane for lane in state.lanes if lane.key != tm.LANE_NOW and lane.items]
    if not lanes:
        return "", ""
    nxt = lanes[1] if len(lanes) > 1 else None
    right = f"{lane_label(nxt, tr)} · {len(nxt.items)}" if nxt else str(len(lanes[0].items))
    return lane_label(lanes[0], tr), right


def item_at(point, shown, thumbs):
    """Janela sob o ponto (topo-esquerdo) entre as miniaturas desenhadas, ou None."""
    for item, (x, y, w, h) in zip(shown, thumbs):
        if x <= point[0] < x + w and y <= point[1] < y + h:
            return item
    return None


def select_item(state, item):
    """Poe `item` como selecionado se estiver nas raias visiveis."""
    if any(item == i for lane in state.lanes for i in lane.items):
        state._sel = item
        return True
    return False


# -- alternador real (mesma interface do window_switcher_mac.WindowSwitcherUI) ---------------------
def windows_to_items(windows):
    """`core.window_switcher.Window` -> WindowItem. id = wid; titulo = "App — Titulo" (Window.label)."""
    return [tm.WindowItem(str(w.wid), w.label(), w.app, "mac") for w in windows]


def switcher_class(environ=None):
    """TimelineSwitcherUI por padrao (BackOS); com BEAMER_NATIVO=0/antigo, o alternador antigo."""
    import nativo_mac
    if nativo_mac.enabled(environ):
        return TimelineSwitcherUI
    import window_switcher_mac
    return window_switcher_mac.WindowSwitcherUI


def build_state(windows, captures, now=None):
    return tm.TimelineState(tm.build_lanes(list(windows), list(captures), now or datetime.now()),
                            columns=L.THUMB_COLUMNS)


if AppKit is not None:  # pragma: no cover - so roda no Mac
    import nativo_mac as N

    class TimelineCoverView(N.FlippedView):
        """Miniatura `cover` ancorada no topo, cantos arredondados, borda do separador."""

        def initWithFrame_(self, frame):
            self = objc.super(TimelineCoverView, self).initWithFrame_(frame)
            if self is None:
                return None
            self.image = None
            self.setWantsLayer_(True)
            self.layer().setCornerRadius_(CARD_RADIUS)
            self.layer().setMasksToBounds_(True)
            return self

        def drawRect_(self, _dirty):
            img = self.image
            if img is None:
                return
            b = self.bounds().size
            sx, sy, sw, sh = cover_source_rect((img.size().width, img.size().height), (b.width, b.height))
            src_y = img.size().height - sy - sh   # origem da imagem e embaixo
            img.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
                self.bounds(), AppKit.NSMakeRect(sx, src_y, sw, sh), AppKit.NSCompositingOperationSourceOver,
                1.0, True, None)

    class TimelineRootView(N.FlippedView):
        """Raiz: recebe o teclado e o repassa ao overlay."""

        def acceptsFirstResponder(self):
            return True

        def keyDown_(self, event):
            overlay = getattr(self, "overlay", None)
            if overlay is None or not overlay.key_down(event):
                objc.super(TimelineRootView, self).keyDown_(event)

        def mouseDown_(self, event):
            overlay = getattr(self, "overlay", None)
            if overlay is not None:
                p = self.convertPoint_fromView_(event.locationInWindow(), None)
                overlay.click_at((p.x, p.y))

    class TimelineKeyPanel(AppKit.NSPanel):
        """Painel sem borda que aceita ser chave: no modo clique (item Janelas da lateral) nao ha tecla
        segurada nem SwitcherInjector, entao esc/setas/Return chegam pelo proprio painel."""

        def canBecomeKeyWindow(self):
            return True

    class TimelineOverlay:
        on_background = None  # modo clique: clique fora das miniaturas fecha (Mission Control)

        def __init__(self, screen_size, windows, captures, thumbnail_for, tr, trc, on_activate, on_close,
                     now=None, peer_name=None):
            self.peer_name = peer_name   # nome da outra maquina no selo/contagem; None = "PC"
            self.screen = (float(screen_size[0]), float(screen_size[1]))
            self.thumbnail_for, self.tr, self.trc = thumbnail_for, tr, trc
            self.on_activate, self.on_close = on_activate, on_close
            self.state = build_state(windows, captures, now)
            self.chip, self.query = tm.CHIP_ALL, ""
            self._targets = []
            self.view = TimelineRootView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, *self.screen))
            self.view.overlay = self
            self.view.setAccessibilityIdentifier_("beamer.timeline")
            self._background()
            self.content = N.FlippedView.alloc().initWithFrame_(self.view.bounds())
            self.content.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
            self.view.addSubview_(self.content)
            self.rebuild()

        # -- construcao -----------------------------------------------------------------------
        @objc.python_method
        def _background(self):
            blur = AppKit.NSVisualEffectView.alloc().initWithFrame_(self.view.bounds())
            blur.setMaterial_(AppKit.NSVisualEffectMaterialFullScreenUI)
            blur.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
            blur.setState_(AppKit.NSVisualEffectStateActive)
            blur.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
            dark = N.FlippedView.alloc().initWithFrame_(self.view.bounds())
            dark.setWantsLayer_(True)
            dark.layer().setBackgroundColor_(AppKit.NSColor.blackColor().colorWithAlphaComponent_(DARK_ALPHA).CGColor())
            dark.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
            self.view.addSubview_(blur)
            self.view.addSubview_(dark)

        @objc.python_method
        def _add(self, sub, rect):
            sub.setFrame_(N._r(rect))
            self.content.addSubview_(sub)
            return sub

        @objc.python_method
        def rebuild(self):
            for sub in list(self.content.subviews()):
                sub.removeFromSuperview()
            self._targets = []
            wins, caps = split_items(self.state)
            all_wins = wins
            self.page_start = page_start(wins, self.state.selected, self.screen)
            wins = wins[self.page_start:]
            frames = overlay_frames(self.screen, len(wins))
            self.frames = frames
            lay = frames["layout"]
            wins = wins[:len(lay.thumbs)]
            self.shown = wins
            self._top_bar(frames)
            self._header(frames["header"], all_wins)
            sel = self.state.selected
            self.card_views = {}
            for item, trect, lrect in zip(wins, lay.thumbs, lay.labels):
                self._add(self._window_card(item, trect), trect)
                badge = origin_badge(item, self.tr, self.peer_name)
                if badge:
                    self._badge(badge, trect)
                name = N.text(item.title, 12)
                name.setAlignment_(AppKit.NSTextAlignmentCenter)
                self._add(name, lrect)
                self._select_ring(item, sel, trect)
            if caps:
                self._panel(frames, caps, sel)
            self._hints(frames)

        @objc.python_method
        def _header(self, rect, all_wins):
            """"Janelas abertas" (13 semibold) e, 8 px depois, a contagem (13 regular, 75%)."""
            x, y, w, h = rect
            head = N.text(self.tr("Open windows"), 13, AppKit.NSFontWeightSemibold)
            head.setTextColor_(AppKit.NSColor.whiteColor())
            hw = int(head.fittingSize().width) + 2
            self._add(head, (x, y, hw, h))
            if all_wins:
                sub = N.text(windows_subtitle(all_wins, self.tr, self.peer_name), 13)
                sub.setTextColor_(AppKit.NSColor.whiteColor().colorWithAlphaComponent_(0.75))
                sub.setAccessibilityIdentifier_("beamer.timeline.count")
                self._add(sub, (x + hw + PANEL_SUB_GAP, y, max(0, w - hw - PANEL_SUB_GAP), h))

        @objc.python_method
        def _chip(self, label, size, height, pad, radius, alpha, symbol=None):
            """Etiqueta escura translucida com texto branco (selo de origem / hora da captura)."""
            lab = N.text(label, size, AppKit.NSFontWeightSemibold)
            lab.setTextColor_(AppKit.NSColor.whiteColor())
            lw = int(lab.fittingSize().width) + 1
            icon_w = 0
            image = None
            if symbol is not None:
                image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, None)
                if image is not None:
                    cfg = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(size, AppKit.NSFontWeightSemibold)
                    image = image.imageWithSymbolConfiguration_(cfg)
                    icon_w = size + BADGE_ICON_GAP
            w = pad * 2 + icon_w + lw
            chip = N.FlippedView.alloc().initWithFrame_(N._r((0, 0, w, height)))
            chip.setWantsLayer_(True)
            chip.layer().setCornerRadius_(radius)
            chip.layer().setBackgroundColor_(AppKit.NSColor.blackColor().colorWithAlphaComponent_(alpha).CGColor())
            if image is not None:
                iv = AppKit.NSImageView.imageViewWithImage_(image)
                iv.setContentTintColor_(AppKit.NSColor.whiteColor())
                iv.setFrame_(N._r((pad, (height - size) / 2, size, size)))
                chip.addSubview_(iv)
            th = lab.fittingSize().height
            lab.setFrame_(N._r((pad + icon_w, (height - th) / 2, lw, th)))
            chip.addSubview_(lab)
            return chip, w

        @objc.python_method
        def _badge(self, label, trect):
            """Selo "Meu PC" no canto superior direito da miniatura (8 px), como no mockup."""
            chip, w = self._chip(label, BADGE_FONT, BADGE_H, BADGE_PAD, BADGE_RADIUS, 0.55, "pc")
            chip.setAccessibilityIdentifier_("beamer.timeline.origin")
            self._add(chip, (trect[0] + trect[2] - BADGE_INSET - w, trect[1] + BADGE_INSET, w, BADGE_H))

        @objc.python_method
        def _select_ring(self, item, sel, rect):
            if item != sel:
                return
            ring = N.FlippedView.alloc().initWithFrame_(N._r((rect[0] - 4, rect[1] - 4, rect[2] + 8, rect[3] + 8)))
            ring.setWantsLayer_(True)
            ring.layer().setBorderWidth_(SELECTION_WIDTH)
            ring.layer().setCornerRadius_(CARD_RADIUS + 3)
            ring.layer().setBorderColor_(AppKit.NSColor.controlAccentColor().CGColor())
            ring.setAccessibilityIdentifier_("beamer.timeline.selection")
            self.content.addSubview_(ring)

        @objc.python_method
        def _window_card(self, item, rect):
            image = self.thumbnail_for(item)
            if image is None:
                return N.no_permission_card((rect[2], rect[3]), item.title, self.tr)
            card = TimelineCoverView.alloc().initWithFrame_(N._r((0, 0, rect[2], rect[3])))
            card.image = image
            card.setAccessibilityIdentifier_("beamer.timeline.thumb")
            return card

        @objc.python_method
        def _top_bar(self, frames):
            title = N.text(self.trc("section", "Windows"), 17, AppKit.NSFontWeightSemibold)
            tw = int(title.fittingSize().width) + 2
            x, y, _, h = frames["title"]
            self._add(title, (x, y + (h - title.fittingSize().height) / 2, tw, title.fittingSize().height))
            cap_label = "⌥ Tab"
            probe = N.text(cap_label, G.KEYCAP_FONT, AppKit.NSFontWeightMedium)
            cw = G.keycap_width(probe.fittingSize().width)
            cap = N.glass_keycap(cap_label, cw)
            self._add(cap, (x + tw + KEYCAP_GAP_TO_TITLE, y + (h - G.KEYCAP_HEIGHT) / 2, cw, G.KEYCAP_HEIGHT))
            seg = AppKit.NSSegmentedControl.alloc().initWithFrame_(N._r(frames["segmented"]))
            labels = (self.tr("All"), self.trc("filter", "Open"), self.tr("Captures"))
            seg.setSegmentCount_(3)
            for i, lab in enumerate(labels):
                seg.setLabel_forSegment_(lab, i)
                seg.setWidth_forSegment_(SEGMENT_W / 3.0, i)
            seg.setSegmentStyle_(AppKit.NSSegmentStyleRounded)
            seg.setTrackingMode_(AppKit.NSSegmentSwitchTrackingSelectOne)
            seg.setSelectedSegment_(CHIP_BY_SEGMENT.index(self.chip) if self.chip in CHIP_BY_SEGMENT else 0)
            seg.setRefusesFirstResponder_(True)
            target = N.action_target(lambda s: self._filter_changed(s.selectedSegment()))
            seg.setTarget_(target)
            seg.setAction_("fire:")
            self._targets.append(target)
            seg.setAccessibilityIdentifier_("beamer.timeline.filter")
            self.content.addSubview_(seg)
            self.segmented = seg
            search = AppKit.NSSearchField.alloc().initWithFrame_(N._r(frames["search"]))
            search.setStringValue_(self.query)
            search.setSendsSearchStringImmediately_(True)
            target2 = N.action_target(lambda s: self._search_changed(str(s.stringValue())))
            search.setTarget_(target2)
            search.setAction_("fire:")
            self._targets.append(target2)
            search.setAccessibilityIdentifier_("beamer.timeline.search")
            self.content.addSubview_(search)
            self.search = search

        @objc.python_method
        def _panel(self, frames, caps, sel):
            panel = AppKit.NSVisualEffectView.alloc().initWithFrame_(N._r(frames["panel"]))
            panel.setMaterial_(AppKit.NSVisualEffectMaterialHUDWindow)
            panel.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
            panel.setState_(AppKit.NSVisualEffectStateActive)
            panel.setWantsLayer_(True)
            panel.layer().setCornerRadius_(L.PANEL_RADIUS)
            panel.layer().setMasksToBounds_(True)
            panel.setAccessibilityIdentifier_("beamer.timeline.panel")
            self.content.addSubview_(panel)
            x, y, w, h = frames["panel_header"]
            title = N.text(self.tr("Captures"), PANEL_TITLE_FONT, AppKit.NSFontWeightBold)
            tw = int(title.fittingSize().width) + 2
            self._add(title, (x, y, tw, h))
            left, right = panel_header(self.state, self.tr)
            day = N.text(left, PANEL_SUB_FONT, secondary=True)
            dw = int(day.fittingSize().width) + 2
            self._add(day, (x + tw + PANEL_SUB_GAP, y + 2, dw, h - 2))   # na linha de base do titulo
            more = N.text(right, PANEL_SUB_FONT, secondary=True)
            more.setAlignment_(AppKit.NSTextAlignmentRight)
            more.setAccessibilityIdentifier_("beamer.timeline.panel.count")
            mw = int(more.fittingSize().width) + 2
            self._add(more, (x + w - mw, y + 2, mw, h - 2))
            for item, rect in zip(caps, frames["captures"]):
                image = self.thumbnail_for(item)
                if image is None:
                    ph = N.fill_view(N._r((0, 0, rect[2], rect[3])), N._group_fill, CARD_RADIUS)
                    lab = N.text(capture_tag(item, self.tr, self.peer_name), 12, secondary=True)
                    lab.setAlignment_(AppKit.NSTextAlignmentCenter)
                    lab.setFrame_(N._r((0, rect[3] / 2 - 8, rect[2], 16)))
                    ph.addSubview_(lab)
                    view = ph
                else:
                    view = TimelineCoverView.alloc().initWithFrame_(N._r((0, 0, rect[2], rect[3])))
                    view.image = image
                self._add(view, rect)
                if image is not None:
                    chip, cw = self._chip(capture_tag(item, self.tr, self.peer_name), CAP_TAG_FONT, CAP_TAG_H,
                                          CAP_TAG_PAD, CAP_TAG_RADIUS, 0.5)
                    chip.setAccessibilityIdentifier_("beamer.timeline.capture.tag")
                    self._add(chip, (rect[0] + CAP_TAG_INSET, rect[1] + rect[3] - CAP_TAG_INSET - CAP_TAG_H,
                                     min(cw, rect[2] - 2 * CAP_TAG_INSET), CAP_TAG_H))
                self._select_ring(item, sel, rect)

        @objc.python_method
        def _hints(self, frames):
            bar = frames["shortcut_bar"]
            parts = []
            for key, label in HINT_KEYS:
                probe = N.text(self.tr(key), G.KEYCAP_FONT, AppKit.NSFontWeightMedium)
                cw = G.keycap_width(probe.fittingSize().width)
                lab = N.text(self.tr(label), 12, secondary=True)
                parts.append((self.tr(key), cw, lab, int(lab.fittingSize().width) + 2))
            gap_in, gap_out = 6, 22
            total = sum(cw + gap_in + lw for _k, cw, _l, lw in parts) + gap_out * (len(parts) - 1)
            x = bar[0] + (bar[2] - total) / 2
            for key, cw, lab, lw in parts:
                self._add(N.glass_keycap(key, cw), (x, bar[1] + (bar[3] - G.KEYCAP_HEIGHT) / 2, cw, G.KEYCAP_HEIGHT))
                x += cw + gap_in
                self._add(lab, (x, bar[1] + (bar[3] - 16) / 2, lw, 16))
                x += lw + gap_out

        # -- interacao ------------------------------------------------------------------------
        @objc.python_method
        def _refresh(self):
            self.state.refilter(self.chip, self.query)
            self.rebuild()

        @objc.python_method
        def _filter_changed(self, segment):
            self.chip = CHIP_BY_SEGMENT[max(0, min(int(segment), 2))]
            self._refresh()

        @objc.python_method
        def _search_changed(self, text):
            self.query = text
            self._refresh()

        @objc.python_method
        def select_item(self, item):
            """Move a selecao para `item` (se visivel) e redesenha."""
            if select_item(self.state, item):
                self.rebuild()

        @objc.python_method
        def click_at(self, point):
            item = item_at(point, self.shown, self.frames["thumbs"])
            if item is not None:
                self.state._sel = item
                self.rebuild()
                self.on_activate(item)
            elif self.on_background is not None:
                self.on_background()

        @objc.python_method
        def key_down(self, event):
            name = KEYCODES.get(int(event.keyCode()))
            if name is None or name == "space":
                return False
            shift = bool(event.modifierFlags() & AppKit.NSEventModifierFlagShift)
            action = self.state.handle_key(name, shift=shift)
            if action == "close":
                self.on_close()
            elif action in ("focus_window", "open_editor"):
                self.on_activate(self.state.selected)
            else:
                self.rebuild()
            return True


class TimelineSwitcherUI:
    """Mesma interface do WindowSwitcherUI: `show(windows, index)`, `select(index)`, `hide()` de qualquer
    thread; AppKit so na main (AppHelper.callAfter). Desenha a TimelineOverlay na tela do mouse, sem
    capturas. `thumbnails` = window_thumbs_mac.WindowThumbnails (sem permissao: cartao sem permissao)."""

    def __init__(self, logger, on_choose=None, schedule=None, thumbnails=None, tr=None, trc=None) -> None:
        self.logger = logger
        self.on_choose = on_choose
        if schedule is None:
            try:
                from PyObjCTools import AppHelper
                schedule = AppHelper.callAfter
            except ImportError:
                schedule = lambda f, *a: f(*a)  # noqa: E731
        self._schedule = schedule
        self.thumbnails = thumbnails
        self._tr, self._trc = tr, trc
        self._panel = None
        self._overlay = None
        self._windows = []
        self._click_focus = None  # modo clique: foca a janela escolhida (sem SwitcherInjector)
        self.peer_name = None     # o app poe o nome da maquina ligada (selo e contagem)

    @property
    def click_open(self):
        """A tela esta aberta pelo item Janelas da lateral (nao pela tecla segurada)."""
        return self._click_focus is not None

    # -- qualquer thread
    def show(self, windows, index):
        self._schedule(self._show, list(windows), index)

    def open_click(self, windows, focus):
        """Item Janelas da lateral: abre a tela sem tecla segurada. O painel vira chave (esc fecha,
        setas andam, Return ou clique foca a janela por `focus(window)` e fecha; clique fora fecha)."""
        self._schedule(self._show, list(windows), 0, focus)

    def select(self, index):
        self._schedule(self._select, index)

    def hide(self):
        self._schedule(self._hide)

    # -- main
    def _screen(self):
        mouse = AppKit.NSEvent.mouseLocation()
        for screen in AppKit.NSScreen.screens() or ():
            if AppKit.NSMouseInRect(mouse, screen.frame(), False):
                return screen
        return AppKit.NSScreen.mainScreen()

    def _translators(self):
        if self._tr is None or self._trc is None:
            from core import i18n
            return self._tr or i18n.tr, self._trc or i18n.trc
        return self._tr, self._trc

    def _thumb(self, item):
        if self.thumbnails is None:
            return None
        try:
            return self.thumbnails.cached(int(item.id))
        except Exception:
            return None

    def _captures(self):
        """Capturas do historico comum (core.capture_history, frente 04); vazio se nao houver."""
        try:
            from core.capture_history import MACHINES, CaptureHistory, default_root
            history = getattr(self, "history", None) or CaptureHistory(default_root(), machine=MACHINES[1])
            return tm.captures_from_history(history)
        except Exception:
            return []

    def _show(self, windows, index, focus=None):
        try:
            self._windows = windows
            self._click_focus = focus
            screen = self._screen()
            frame = screen.frame()
            tr, trc = self._translators()
            self._hide_panel()
            self._overlay = TimelineOverlay((frame.size.width, frame.size.height), windows_to_items(windows), self._captures(),
                                            self._thumb, tr, trc, self._activated, self._closed,
                                            peer_name=self.peer_name)
            if focus is not None:
                self._overlay.on_background = self._hide
            self._select(index)
            style = AppKit.NSWindowStyleMaskBorderless
            if focus is None:
                style |= AppKit.NSWindowStyleMaskNonactivatingPanel
            panel = (TimelineKeyPanel if focus is not None else AppKit.NSPanel).alloc() \
                .initWithContentRect_styleMask_backing_defer_(frame, style, AppKit.NSBackingStoreBuffered, False)
            panel.setReleasedWhenClosed_(False)
            panel.setLevel_(AppKit.NSPopUpMenuWindowLevel)
            panel.setOpaque_(False)
            panel.setBackgroundColor_(AppKit.NSColor.clearColor())
            # Modo clique: trocar de app esconde a tela (nao fica cobrindo o monitor).
            panel.setHidesOnDeactivate_(focus is not None)
            panel.setCollectionBehavior_(
                AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
                | AppKit.NSWindowCollectionBehaviorIgnoresCycle
                | AppKit.NSWindowCollectionBehaviorTransient)
            panel.setContentView_(self._overlay.view)
            self._panel = panel
            self._ask_thumbs()
            if focus is not None:
                panel.makeKeyAndOrderFront_(None)
                panel.makeFirstResponder_(self._overlay.view)
            else:
                panel.orderFrontRegardless()
        except Exception:
            self.logger.exception("could not show the window switcher")
            self._hide()

    def _ask_thumbs(self):
        if self.thumbnails is None or self._overlay is None:
            return
        try:
            self.thumbnails.request(self._windows[self._overlay.page_start:][:len(self._overlay.shown)],
                                    self._thumb_ready)
        except Exception:
            self.logger.exception("could not ask for the window thumbnails")

    def _thumb_ready(self, wid, image):
        if self._overlay is not None and self._windows:
            self._overlay.rebuild()

    def _select(self, index):
        if self._overlay is None or not self._windows or not 0 <= index < len(self._windows):
            return
        try:
            before = self._overlay.page_start
            self._overlay.select_item(windows_to_items([self._windows[index]])[0])
            if self._overlay.page_start != before:
                self._ask_thumbs()
        except Exception:
            self.logger.exception("could not move the window switcher's selection")

    def _hide_panel(self):
        if self._panel is not None:
            self._panel.orderOut_(None)
            self._panel = None

    def _hide(self):
        self._windows = []
        self._click_focus = None
        if self.thumbnails is not None:
            try:
                self.thumbnails.cancel()
            except Exception:
                pass
        self._hide_panel()
        self._overlay = None

    def _activated(self, item):
        ids = [str(w.wid) for w in self._windows]
        if self._click_focus is not None:
            if item is not None and item.id in ids:
                focus, window = self._click_focus, self._windows[ids.index(item.id)]
                self._hide()
                try:
                    focus(window)
                except Exception:
                    self.logger.exception("could not focus the chosen window")
            return
        if self.on_choose is not None and item is not None and item.id in ids:
            try:
                self.on_choose(ids.index(item.id))
            except Exception:
                self.logger.exception("could not focus the clicked window")

    def _closed(self):
        # Pela tecla quem fecha e o SwitcherInjector (soltar a tecla / esc chegam por ele); no modo
        # clique o esc chega pelo painel chave e fecha aqui.
        if self._click_focus is not None:
            self._hide()
