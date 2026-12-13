"""GlassButton do Mac (tokens) e enquadramento das miniaturas: SPEC-NATIVO, pedido 22/11 06:25.

Python puro: roda no PC. A janela fictícia é uma grade de pixels com conteúdo conhecido (nenhuma
captura real, nenhum dado pessoal)."""

import ast
import unittest
from pathlib import Path

import glass_tokens_mac as G
import nativo_layout as L
import window_thumbs_mac as T

HERE = Path(__file__).resolve().parent.parent


class Geometria(unittest.TestCase):
    def test_spec_values(self):
        self.assertEqual((G.HEIGHT, G.PAD_X, G.RADIUS, G.FONT_SIZE, G.FONT_WEIGHT, G.GAP),
                         (28, 14, 14, 13, 500, 8))
        self.assertEqual((G.KEYCAP_HEIGHT, G.KEYCAP_MIN_W, G.KEYCAP_PAD_X, G.KEYCAP_RADIUS, G.KEYCAP_GAP),
                         (22, 24, 7, 6, 4))
        self.assertEqual((L.BUTTON_HEIGHT, L.BUTTON_GAP), (G.HEIGHT, G.GAP))

    def test_width_follows_text(self):
        self.assertEqual(G.button_width(80), 108)
        self.assertEqual(G.button_width(80.2), 109)       # nunca corta o texto
        self.assertEqual(G.button_width(80, icon=True), 130)
        self.assertGreater(G.button_width(112), G.button_width(80))  # de/fr/ru crescem
        self.assertEqual(G.keycap_width(5), 24)
        self.assertEqual(G.keycap_width(20), 34)
        self.assertEqual(G.keycaps_width((5, 20)), 24 + 4 + 34)


class RodapeNoCartao(unittest.TestCase):
    def test_actions_inside_card(self):
        width = 900 - L.SIDEBAR_WIDTH
        blocks = L.form_layout(width, L.overview_blocks(button_w=(132, 116)))
        b = blocks[1]
        card_x, card_y, card_w, card_h = b.card
        last_row = b.rows[-1].frame
        self.assertEqual(card_y + card_h, last_row[1] + last_row[3] + L.FOOTER_ROW)  # linha de 52 dentro
        right = b.buttons[0]
        self.assertEqual(right[0] + right[2], card_x + card_w - 12)
        self.assertEqual(right[1] + right[3], card_y + card_h - 12)
        self.assertEqual(right[3], 28)
        self.assertEqual(right[0] - (b.buttons[1][0] + b.buttons[1][2]), 8)
        for bx, by, bw, bh in b.buttons:      # nenhum botão solto fora do cartão
            self.assertTrue(card_x <= bx and bx + bw <= card_x + card_w)
            self.assertTrue(card_y <= by and by + bh <= card_y + card_h)
        self.assertEqual(blocks[2].card[1], card_y + card_h + L.SECTION_ABOVE + L.SECTION_LINE + L.SECTION_BELOW)


class Material(unittest.TestCase):
    def test_fallbacks(self):
        self.assertEqual(G.material(False, False, True), "glass")
        self.assertEqual(G.material(False, False, False), "vibrancy")
        self.assertEqual(G.material(True, False, True), "solid")
        self.assertEqual(G.material(True, True, True), "contrast")
        self.assertEqual(G.material(False, True, False), "contrast")
        for kind in ("solid", "contrast"):
            self.assertFalse(G.uses_blur(kind) or G.uses_gradient(kind))
        self.assertTrue(G.uses_blur("glass") and G.uses_gradient("vibrancy"))
        self.assertEqual(G.SOLID["light"]["fill"], (1.0, 1.0, 1.0, 1.0))
        self.assertEqual([round(c * 255) for c in G.SOLID["dark"]["fill"][:3]], [0x3a, 0x3a, 0x3c])


class ContrasteAA(unittest.TestCase):
    def test_spec_table(self):
        for theme, want in (("light", 4.7), ("dark", 5.0)):
            top, _bottom = G.GLASS[theme]["primary"]
            self.assertGreaterEqual(round(G.contrast(G.WHITE, top), 1), want - 0.05, theme)
        self.assertGreaterEqual(G.contrast(G.GLASS["light"]["text_only"], G.GLASS["light"]["card"]), 4.5)
        self.assertGreaterEqual(G.contrast(G.GLASS["dark"]["text_only"], G.GLASS["dark"]["card"]), 4.5)
        for theme in ("light", "dark"):
            self.assertGreaterEqual(G.secondary_text_contrast(theme), 4.5, theme)

    def test_system_accent_darkened_until_aa(self):
        yellow = (1.0, 0.8, 0.0, 1.0)            # destaque amarelo: texto branco não passa cru
        self.assertLess(G.contrast(G.WHITE, yellow), 4.5)   # controle positivo: a régua morde
        top, bottom = G.primary_fill(yellow)
        self.assertGreaterEqual(G.contrast(G.WHITE, top), 4.5)
        self.assertGreater(G.contrast(G.WHITE, bottom), G.contrast(G.WHITE, top))
        self.assertGreaterEqual(G.contrast(G.text_only_color(yellow, "light"), G.GLASS["light"]["card"]), 4.5)
        self.assertGreaterEqual(G.contrast(G.text_only_color((0.0, 0.2, 0.5, 1), "dark"), G.GLASS["dark"]["card"]), 4.5)
        blue = G.GLASS["light"]["primary"][0]
        self.assertEqual(G.primary_fill(blue)[0], blue)      # já passa: não mexe

    def test_no_loose_color_in_nativo(self):
        """Cores do botão só no arquivo de tokens: nada de hex/RGB do vidro solto nas páginas nativas."""
        for name in ("nativo_mac.py", "nativo_layout.py"):
            src = (HERE / name).read_text(encoding="utf-8")
            for token in ("#0071e3", "#0062c6", "#0a6ce0", "#4da3ff", "#3a3a3c"):
                self.assertNotIn(token, src.lower(), name)


def push_button_calls(src):
    """Chamadas a push_button (o NSButton de bezel antigo) no código das páginas."""
    tree = ast.parse(src)
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id == "push_button"]


class TodasAsPaginasUsamGlass(unittest.TestCase):
    def test_no_bezel_button_in_native_pages(self):
        src = (HERE / "nativo_mac.py").read_text(encoding="utf-8")
        self.assertEqual(push_button_calls(src), [])
        self.assertGreaterEqual(src.count("glass_button("), 5)   # def + Parear, Renomear, Conceder, Reabrir
        self.assertIn('call("on_relaunch")), rect[2:], "primary")', src)   # passo que falta = primário

    def test_positive_control_old_pages(self):
        old = ("def page():\n    b = push_button('Pair', None, (132, 24))\n"
               "    c = push_button('Rename', None, (84, 24))\n")
        self.assertEqual(len(push_button_calls(old)), 2)       # a régua morde no código antigo

    def test_glass_button_reads_only_tokens(self):
        src = (HERE / "nativo_mac.py").read_text(encoding="utf-8")
        start = src.index("    def _srgb(")
        end = src.index("    def grow_left(")
        body = src[start:end]       # _srgb, NativoGlassInner, NativoGlassButton, glass_button
        self.assertIn("class NativoGlassButton", body)
        self.assertNotRegex(body, r"#[0-9a-fA-F]{6}")
        self.assertEqual(body.count("colorWithSRGBRed"), 1)   # só dentro de _srgb(token)
        self.assertNotIn("colorWithRed", body)
        for name in ("G.RADIUS", "G.HEIGHT", "G.PRESSED_SCALE", "G.DISABLED_ALPHA", "G.material(",
                     "G.SOLID", "G.CONTRAST_OUTLINE_ALPHA", "NSGlassEffectView", "NSVisualEffectView",
                     "NSFontWeightMedium", "G.FONT_SIZE", "NSWorkspaceAccessibilityDisplayOptionsDidChangeNotification"):
            self.assertIn(name, body, name)

    def test_build_form_bottom_is_last_card(self):
        src = (HERE / "nativo_mac.py").read_text(encoding="utf-8")
        start = src.index("    def build_form(")
        body = src[start:src.index("    def place_label(")]
        self.assertNotIn("block.buttons", body)   # ações dentro do cartão: a margem conta do cartão


def _language_popup_calls(src):
    """Chamadas a NSPopUpButton.alloc() dentro da NativeAppearancePage (o popup cru do sistema)."""
    tree = ast.parse(src)
    page = next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "NativeAppearancePage"), None)
    if page is None:
        return []
    return [n for n in ast.walk(page) if isinstance(n, ast.Attribute) and n.attr == "alloc"
            and isinstance(n.value, ast.Attribute) and n.value.attr == "NSPopUpButton"]


class CapsulaVoltarAvancar(unittest.TestCase):
    """Tokens da cápsula voltar/avançar (mockup gen/mac.py:37-39 .navcap: 34, raio 17, 2 x 36, filete 0,5).
    O vidro em AppKit ainda não usa estes tokens (pendente iter 20)."""

    def test_tokens(self):
        self.assertEqual((G.CAPSULE_HEIGHT, G.CAPSULE_RADIUS, G.CAPSULE_SEGMENT), (34, 17, 36))
        self.assertEqual((G.CAPSULE_CHEVRON, G.CAPSULE_SEPARATOR), (13, 0.5))
        self.assertEqual(G.CAPSULE_RADIUS * 2, G.CAPSULE_HEIGHT)   # cápsula inteira

    def test_layout_bate_com_a_barra(self):
        lay = G.capsule_layout()
        self.assertEqual(lay["size"], (72.0, 34.0))
        self.assertEqual(lay["segments"], ((0.0, 0.0, 36.0, 34.0), (36.0, 0.0, 36.0, 34.0)))
        self.assertEqual(lay["separator"], (36.0, 0.0, 0.5, 34.0))
        cap = L.toolbar_layout(700).capsule
        self.assertEqual((cap[2], cap[3]), lay["size"])

    def test_segmento_pelo_x(self):
        self.assertEqual([G.capsule_segment_at(x) for x in (-1, 0, 35.9, 36, 71.9, 72)], [-1, 0, 0, 1, 1, -1])


class PopupDeVidro(unittest.TestCase):
    """SPEC-NATIVO: popup "com o mesmo material e a mesma altura de 28/raio 14, com a cápsula da seta
    de 18 px"; mockup gen/mac.py:64-65 (padding 0 6 0 14, 8 até a seta, seta 18/raio 9 em `field`)."""

    def test_tokens(self):
        self.assertEqual((G.POPUP_PAD_LEFT, G.POPUP_PAD_RIGHT, G.POPUP_GAP, G.POPUP_ARROW, G.POPUP_ARROW_RADIUS,
                          G.POPUP_CHEVRON), (14, 6, 8, 18, 9, 10))
        self.assertEqual(G.POPUP_ARROW_FILL, {"light": (0.0, 0.0, 0.0, 0.055), "dark": (1.0, 1.0, 1.0, 0.07)})

    def test_width_follows_widest_item(self):
        self.assertEqual(G.popup_width(200), 14 + 200 + 8 + 18 + 6)
        self.assertEqual(G.popup_width(200.2), 247)               # nunca corta o texto
        self.assertEqual(G.popup_width(10), G.POPUP_MIN_W)

    def test_layout_inside_capsule(self):
        lay = G.popup_layout(240)
        self.assertEqual(lay["title"], (14.0, 6.0, 194.0, 16.0))
        self.assertEqual(lay["arrow"], (216.0, 5.0, 18.0, 18.0))
        title, arrow = lay["title"], lay["arrow"]
        self.assertEqual(arrow[0] - (title[0] + title[2]), G.POPUP_GAP)
        self.assertEqual(240 - (arrow[0] + arrow[2]), G.POPUP_PAD_RIGHT)
        for x, y, w, h in lay.values():                         # centro vertical na cápsula de 28
            self.assertEqual(y + h / 2, G.HEIGHT / 2)
        texto = G.popup_layout(G.popup_width(200))["title"]
        self.assertEqual(texto[2], 200)                           # a largura pelo texto cabe o texto

    def test_page_uses_glass_popup(self):
        src = (HERE / "nativo_mac.py").read_text(encoding="utf-8")
        self.assertEqual(_language_popup_calls(src), [])
        self.assertIn("glass_popup()", src)
        start = src.index("    class NativoGlassPopupCell(")
        body = src[start:src.index("    def glass_popup(")]
        self.assertNotRegex(body, r"#[0-9a-fA-F]{6}")
        self.assertNotIn("colorWith", body)                       # cores só pelos tokens (_srgb)
        for name in ("G.POPUP_ARROW_FILL", "G.popup_layout(", "G.popup_width(", "G.POPUP_CHEVRON",
                     "chevron.up.chevron.down", "NativoGlassButton"):
            self.assertIn(name, body, name)

    def test_positive_control_raw_popup(self):
        old = ("class NativeAppearancePage:\n    def _language_popup(self):\n"
               "        return AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (240, 24)), False)\n")
        self.assertEqual(len(_language_popup_calls(old)), 1)    # a régua morde no popup cru


try:
    import AppKit  # noqa: F401
except ImportError:  # PC: sem AppKit
    AppKit = None


@unittest.skipIf(AppKit is None, "AppKit só no Mac")
class PopupDeVidroAppKit(unittest.TestCase):
    LANGS = {"pt": "Português (Brasil)", "en": "English", "it": "Italiano"}

    def _page(self, appearance=None, width=700):
        import nativo_mac as N
        window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (width, 600)), AppKit.NSWindowStyleMaskTitled, AppKit.NSBackingStoreBuffered, False)
        if appearance:
            window.setAppearance_(AppKit.NSAppearance.appearanceNamed_(appearance))
        self.chosen = []
        page = N.NativeAppearancePage(width, "system", "auto", "pt", self.LANGS, False, lambda k: None,
                                      self.chosen.append, lambda on: None, lambda s: s, lambda c, s: s)
        window.contentView().addSubview_(page.view)
        page.window = window
        return page

    def test_geometry_title_and_arrow(self):
        page = self._page()
        glass, popup = page.language_glass, page.popup
        self.assertIsInstance(popup, AppKit.NSPopUpButton)
        self.assertIs(popup.superview(), glass)
        frame = glass.frame()
        self.assertEqual(frame.size.height, G.HEIGHT)
        self.assertEqual(frame.origin.y, (L.ROW_DOUBLE - G.HEIGHT) / 2)        # centro da linha de 52
        self.assertGreaterEqual(frame.size.width, glass.fittingSize().width)
        lay = G.popup_layout(frame.size.width)
        t, a = glass.title_field.frame(), glass.arrow.frame()
        self.assertEqual((t.origin.x, t.origin.y, t.size.width, t.size.height), lay["title"])
        self.assertEqual((a.origin.x, a.origin.y, a.size.width, a.size.height), lay["arrow"])
        self.assertEqual(glass.title_field.stringValue(), "Automatic — Português (Brasil)")
        self.assertLessEqual(glass.title_field.attributedStringValue().size().width, t.size.width)
        holder = next(v for v in glass.superview().subviews() if (v.accessibilityIdentifier() or "").endswith(".9"))
        self.assertLessEqual(holder.frame().origin.x + holder.frame().size.width, frame.origin.x - L.ROW_ICON_GAP)

    def test_title_follows_choice(self):
        page = self._page()
        page.set_language("it")
        self.assertEqual(page.language_glass.title_field.stringValue(), "Italiano")
        page.popup.selectItemAtIndex_(2)            # pt (depois de Automático e do separador)
        page.popup.sendAction_to_(page.popup.action(), page.popup.target())
        self.assertEqual(self.chosen, ["pt"])
        self.assertEqual(page.language_glass.title_field.stringValue(), "Português (Brasil)")
        # VoiceOver: o papel mora na célula (no popup cru o controle também dá AXUnknown, medido).
        cell = page.popup.cell()
        self.assertEqual(cell.accessibilityRole(), AppKit.NSAccessibilityPopUpButtonRole)
        self.assertEqual(cell.accessibilityValue(), "Português (Brasil)")
        self.assertFalse(page.language_glass.title_field.isAccessibilityElement())   # sem leitura dupla

    def test_arrow_fill_per_theme(self):
        for name, theme in ((AppKit.NSAppearanceNameAqua, "light"), (AppKit.NSAppearanceNameDarkAqua, "dark")):
            glass = self._page(name).language_glass
            glass.restyle()
            color = glass.arrow.fill()
            self.assertAlmostEqual(color.alphaComponent(), G.POPUP_ARROW_FILL[theme][3], places=3)


def _fake_window(w, h, titlebar=28):
    """Janela fictícia: barra de título cinza vazia em cima, conteúdo com faixas de cor conhecidas
    (vermelho no topo do conteúdo, azul no resto, verde nas últimas linhas)."""
    rows = []
    for y in range(h):
        if y < titlebar:
            rows.append([(230, 230, 230)] * w)
        elif y < titlebar + 20:
            rows.append([(255, 0, 0)] * w)
        elif y >= h - 10:
            rows.append([(0, 255, 0)] * w)
        else:
            rows.append([(0, 0, 255)] * w)
    return rows


def _crop(img, rect):
    x, y, w, h = (int(round(v)) for v in rect)
    return [row[x:x + w] for row in img[y:y + h]]


class Miniatura(unittest.TestCase):
    def test_cover_top_anchored_without_titlebar(self):
        img = _fake_window(400, 600)                     # janela alta
        rect = T.cover_source_rect((400, 600), T.TIMELINE_THUMB)
        self.assertEqual(rect[1], 28)                    # barra de título vazia fora
        part = _crop(img, rect)
        colors = {px for row in part for px in row}
        self.assertNotIn((230, 230, 230), colors)        # sem barra vazia
        self.assertEqual(part[0][0], (255, 0, 0))        # o topo do conteúdo está lá (âncora no topo)
        self.assertIn((0, 0, 255), colors)
        aspect = (rect[2] / rect[3]) / (360 / 225)
        self.assertLess(abs(aspect - 1), 0.01)

    def test_wide_window_crops_sides(self):
        rect = T.cover_source_rect((1600, 528), T.TIMELINE_THUMB)
        self.assertEqual((rect[1], rect[3]), (28, 500))
        self.assertAlmostEqual(rect[0] * 2 + rect[2], 1600)
        self.assertLess(abs((rect[2] / rect[3]) / 1.6 - 1), 0.01)
        cap = T.cover_source_rect((400, 300), T.CAPTURE_THUMB)
        self.assertLess(abs((cap[2] / cap[3]) / (184 / 115) - 1), 0.01)

    def test_positive_control_titlebar_kept_when_not_empty(self):
        img = _fake_window(400, 600)
        rect = T.cover_source_rect((400, 600), T.TIMELINE_THUMB, titlebar_empty=False)
        self.assertEqual(_crop(img, rect)[0][0], (230, 230, 230))   # a régua vê a barra quando ela fica

    def test_capture_at_screen_scale_never_upscaled(self):
        src = T.cover_source_rect((1440, 928), T.TIMELINE_THUMB)
        self.assertEqual(T.capture_pixels(T.TIMELINE_THUMB, 2.0, src), (720, 450))
        small = T.cover_source_rect((200, 153), T.TIMELINE_THUMB)
        w, h = T.capture_pixels(T.TIMELINE_THUMB, 2.0, small)
        self.assertLessEqual(w, small[2] * 2 + 1)
        self.assertEqual(T.cover_source_rect((100, 20), T.TIMELINE_THUMB), (34.0, 0.0, 32.0, 20.0))
        self.assertEqual(T.cover_source_rect((0, 0), T.TIMELINE_THUMB), (0.0, 0.0, 0.0, 0.0))

    def _sck_with_source_rect(self):
        import logging
        from test_window_thumbs_mac import FakeSCK
        sck = FakeSCK({11: (1440, 928), 12: (400, 600)})
        made = []
        plain = sck.SCStreamConfiguration

        class WithSource:
            @staticmethod
            def alloc():
                conf = plain.alloc()
                conf.setSourceRect_ = lambda rect, c=conf: setattr(c, "source", rect)
                made.append(conf)
                return conf
        sck.SCStreamConfiguration = WithSource
        return sck, made, logging.getLogger("test")

    def test_sck_asked_for_cover_crop_at_screen_scale(self):
        from types import SimpleNamespace as W
        sck, made, log = self._sck_with_source_rect()
        got = []
        t = T.WindowThumbnails(log, enabled=lambda: True, preflight=lambda: True, sck=sck,
                               to_image=lambda cg: cg, schedule=lambda f, *a: f(*a),
                               framing=(T.TIMELINE_THUMB, 2.0, True))
        t.request([W(wid=11), W(wid=12)], lambda wid, img: got.append(wid))
        self.assertEqual(sorted(got), [11, 12])
        by = {c[0]: c for c in sck.captures}
        self.assertEqual(by[11][1:3], (720, 450))                    # 2x da caixa 360x225
        sources = [c.source for c in made]
        self.assertIn(((0.0, 28.0), (1440.0, 900.0)), sources)      # sem a barra vazia de 28
        tall = [s for s in sources if s[1][0] == 400.0][0]
        self.assertEqual(tall[0], (0.0, 28.0))                      # âncora no topo
        self.assertLess(abs((tall[1][0] / tall[1][1]) / 1.6 - 1), 0.01)

    def test_without_permission_nothing_captured(self):
        from types import SimpleNamespace as W
        sck, made, log = self._sck_with_source_rect()
        t = T.WindowThumbnails(log, enabled=lambda: True, preflight=lambda: False, sck=sck,
                               framing=(T.TIMELINE_THUMB, 2.0, True))
        t.request([W(wid=11)], lambda *a: self.fail("sem Gravação de Tela não há miniatura"))
        self.assertEqual((sck.content_asks, sck.captures, made), (0, [], []))

    def test_switcher_keeps_whole_window(self):
        from types import SimpleNamespace as W
        sck, made, log = self._sck_with_source_rect()
        t = T.WindowThumbnails(log, enabled=lambda: True, preflight=lambda: True, sck=sck,
                               to_image=lambda cg: cg, schedule=lambda f, *a: f(*a))
        t.request([W(wid=11)], lambda *a: None)
        self.assertFalse(any(hasattr(c, "source") for c in made))   # sem framing: como antes

    def test_never_requests_permission(self):
        tree = ast.parse((HERE / "window_thumbs_mac.py").read_text(encoding="utf-8"))
        names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertNotIn("CGRequestScreenCaptureAccess", names)


if __name__ == "__main__":
    unittest.main()
