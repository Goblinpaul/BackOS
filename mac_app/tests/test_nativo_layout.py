"""Alinhamento do visual Nativo (SPEC-NATIVO, "Alinhamento 22/11 05:05"), puro: roda no PC.

Dois lados: a geometria que as views pedem cumpre cada regra, e o auditor (régua do critério
de aceite) morde nos 11 erros que a auditoria de 04:52 achou nos mockups (controle positivo).
"""

import unittest

import nativo_layout as L


def _cx(r):
    return r[0] + r[2] / 2


def _cy(r):
    return r[1] + r[3] / 2


class Grade(unittest.TestCase):
    def test_layout_constants_on_grid(self):
        for name in ("SIDEBAR_WIDTH", "SIDEBAR_PAD", "ITEM_HEIGHT", "SIDEBAR_GROUP_GAP",
                     "CONTENT_MARGIN", "CARD_GAP", "SECTION_ABOVE", "SECTION_BELOW", "ROW_SINGLE",
                     "THUMB_GAP_X", "THUMB_GAP_Y", "CAPTURE_GAP", "CAPTURE_PANEL_PAD", "MARKUP_GAP",
                     "SIZE_LABEL_GAP"):
            self.assertEqual(getattr(L, name) % L.GRID, 0, name)
        for name in ("TOOLBAR_HEIGHT", "ROW_DOUBLE", "APPEARANCE_ROW", "CONTENT_TOP", "ROW_TOP_PAD", "CARD_TEXT_INSET"):
            self.assertEqual(getattr(L, name) % L.HALF_STEP, 0, name)


class Lateral(unittest.TestCase):
    def test_icon_column_at_26(self):
        s = L.sidebar_layout()
        centers = s.icon_centers_x()
        self.assertEqual(len(centers), 2 + 9)
        for c in centers:
            self.assertEqual(c, 26)

    def test_items_32_and_group_gap_16(self):
        s = L.sidebar_layout()
        rows = [r for _, r, _ in s.items]
        for r in rows:
            self.assertEqual(r[3], 32)
            self.assertEqual(r[0], 8)
            self.assertEqual(r[2], 200 - 16)   # lateral 200 (pedido 22/11 06:53; antes 232)
        gaps = [rows[i + 1][1] - (rows[i][1] + rows[i][3]) for i in range(len(rows) - 1)]
        self.assertEqual(sorted(set(gaps)), [0, 16])
        self.assertEqual(gaps.count(16), 1)
        self.assertEqual([k for k, _, _ in s.items][6], "permissions")

    def test_icons_vertically_centered(self):
        for _, row, icon in L.sidebar_layout().items:
            self.assertEqual(_cy(icon), _cy(row))
            self.assertEqual(icon[0] - row[0], L.ITEM_PAD)


class Formulario(unittest.TestCase):
    W = 900 - L.SIDEBAR_WIDTH

    def _all(self, blocks):
        return L.form_layout(self.W, blocks)

    def test_capsule_on_card_column_and_title_after(self):
        tb = L.toolbar_layout(self.W)
        self.assertEqual(tb.frame[3], 52)
        self.assertEqual(_cy(tb.capsule), 26)
        for b in self._all(L.overview_blocks()):
            self.assertEqual(tb.capsule[0], b.card[0])
        self.assertEqual(tb.title_x, tb.capsule[0] + tb.capsule[2] + 16)

    def test_margins_24_both_sides(self):
        for blocks in (L.overview_blocks(), L.appearance_blocks()):
            for b in self._all(blocks):
                self.assertEqual(b.card[0], 24)
                self.assertEqual(self.W - (b.card[0] + b.card[2]), 24)

    def test_section_title_on_text_column_16_above_8_below(self):
        out = self._all(L.overview_blocks())
        for prev, b in zip(out, out[1:]):
            if not b.title:
                continue
            self.assertEqual(b.title[0], b.card[0] + 12)
            self.assertEqual(b.title[0], b.rows[-1].text_x if not b.rows[-1].icon else b.card[0] + 12)
            above_ref = prev.card     # 22/11 06:25: as ações ficam dentro do cartão, nunca abaixo
            self.assertEqual(b.title[1] - (above_ref[1] + above_ref[3]), 16)
            self.assertEqual(b.card[1] - (b.title[1] + b.title[3]), 8)
            self.assertEqual(b.title[3], 16)

    def test_row_heights(self):
        for blocks in (L.overview_blocks(), L.appearance_blocks()):
            for b in self._all(blocks):
                for r in b.rows:
                    h = r.frame[3]
                    if r.kind == "single":
                        self.assertEqual(h, 40)
                    elif r.kind == "double":
                        self.assertEqual(h, 52)
                    else:
                        self.assertEqual(h % 4, 0)
        self.assertEqual(self._all(L.appearance_blocks())[0].rows[0].frame[3], 92)
        self.assertEqual(L.row_height(L.RowSpec("top", control=(10, 67))), 92)  # 91 vira 92

    def test_controls_and_icons_centered_vertically(self):
        for blocks in (L.overview_blocks(), L.appearance_blocks()):
            for b in self._all(blocks):
                for r in b.rows:
                    if r.kind in ("single", "double"):
                        for part in (r.control, r.icon):
                            if part:
                                self.assertLessEqual(abs(_cy(part) - _cy(r.frame)), 1)
                    elif r.control:
                        pad = 16 if r.kind == "header" else 12
                        self.assertEqual(r.control[1] - r.frame[1], pad)

    def test_cards_8_apart_and_rows_fill_card(self):
        out = self._all(L.appearance_blocks())
        for b in out:
            self.assertEqual(sum(r.frame[3] for r in b.rows), b.card[3])
        self.assertEqual(out[0].card[1], 52 + 4)

    def test_buttons_in_footer_row_inside_card_gap_8(self):
        # Pedido 22/11 06:25 (substitui "botões 8 abaixo do cartão"): última linha de 52 dentro do
        # cartão, borda direita = cartão − 12, base = base do cartão − 12, 8 entre botões.
        b = self._all(L.overview_blocks())[1]
        right = b.card[0] + b.card[2] - 12
        self.assertEqual(b.buttons[0][0] + b.buttons[0][2], right)
        self.assertEqual(b.buttons[0][0] - (b.buttons[1][0] + b.buttons[1][2]), 8)
        self.assertEqual(b.card[1] + b.card[3] - (b.buttons[0][1] + b.buttons[0][3]), 12)
        self.assertEqual(b.buttons[0][3], 28)
        self.assertEqual(b.card[1] + b.card[3] - (b.rows[-1].frame[1] + b.rows[-1].frame[3]), 52)

    def test_icon_gap_8_to_text(self):
        for b in self._all(L.overview_blocks()):
            for r in b.rows:
                if r.icon:
                    self.assertEqual(r.text_x - (r.icon[0] + r.icon[2]), 8)


class LinhaDoTempo(unittest.TestCase):
    def test_grid_1144_centered_uniform(self):
        t = L.timeline_layout((1440, 900), 5)
        self.assertEqual(L.grid_width(), 1144)
        self.assertEqual(t.grid[0], (1440 - 1144) / 2)
        self.assertEqual({(r[2], r[3]) for r in t.thumbs}, {(360, 225)})
        self.assertEqual(t.thumbs[1][0] - (t.thumbs[0][0] + 360), 32)
        self.assertEqual(t.thumbs[3][0], t.thumbs[0][0])
        self.assertEqual(t.header_x, t.thumbs[0][0])

    def test_capture_panel(self):
        t = L.timeline_layout((1440, 900), 5)
        self.assertEqual(t.panel[2], 1176)
        self.assertEqual(_cx(t.panel), 720)
        self.assertEqual(t.captures[0][0], t.grid[0])
        self.assertEqual(t.captures[0][0] - t.panel[0], 16)
        self.assertEqual(t.panel[0] + t.panel[2] - (t.captures[-1][0] + t.captures[-1][2]), 16)
        self.assertEqual({(c[2], c[3]) for c in t.captures}, {(184, 115)})

    def test_bars_centered_zero(self):
        t = L.timeline_layout((1440, 900), 5)
        self.assertEqual(_cx(t.top_bar), 720)
        self.assertEqual(_cx(t.shortcut_bar), 720)

    def test_labels_8_below_thumb_centered(self):
        t = L.timeline_layout((1440, 900), 5)
        for th, lb in zip(t.thumbs, t.labels):
            self.assertEqual(lb[1] - (th[1] + th[3]), 8)
            self.assertEqual(_cx(lb), _cx(th))

    def test_mockup_rhythm_and_capacity_at_1440x900(self):
        t = L.timeline_layout((1440, 900), 9)
        self.assertEqual(t.top_bar[1], 22)
        self.assertEqual(t.header[1], 22 + 32 + 24)
        self.assertEqual(t.grid[1], t.header[1] + 16 + 8)
        self.assertEqual(900 - (t.panel[1] + t.panel[3]), 56)
        self.assertEqual(900 - (t.shortcut_bar[1] + t.shortcut_bar[3]), 14)
        self.assertEqual(t.capacity, 6)
        self.assertEqual(len(t.thumbs), 6)
        self.assertLessEqual(t.grid[1] + t.grid[3] + 24, t.panel[1])
        self.assertEqual(t.thumbs[3][1] - (t.labels[0][1] + t.labels[0][3]), 24)

    def test_taller_screen_fits_more_rows(self):
        self.assertEqual(L.timeline_layout((1728, 1117), 12).capacity, 6)
        self.assertEqual(L.timeline_layout((1920, 1200), 12).capacity, 9)
        self.assertEqual(L.timeline_layout((1280, 600), 12).capacity, 3)


class Captura(unittest.TestCase):
    def test_markup_centered_16_above(self):
        sel = (300, 200, 600, 400)
        x, y = L.markup_bar_origin(sel, (420, 36), (1440, 900))
        self.assertEqual(x + 210, 600)
        self.assertEqual(y, 616)

    def test_markup_falls_below_when_no_room_and_stays_on_screen(self):
        x, y = L.markup_bar_origin((0, 400, 300, 490), (420, 36), (1440, 900))
        self.assertEqual(x, 0)
        self.assertEqual(y, 400 - 16 - 36)

    def test_size_label_flush_right_8_below(self):
        sel = (300, 200, 600, 400)
        x, y = L.size_label_origin(sel, (90, 20), (1440, 900))
        self.assertEqual(x + 90, 900)
        self.assertEqual(y, 200 - 8 - 20)

    def test_size_label_steps_inside_when_bar_came_below(self):
        sel = (0, 400, 300, 490)
        bx, by = L.markup_bar_origin(sel, (420, 36), (1440, 900))
        x, y = L.size_label_origin(sel, (90, 20), (1440, 900), avoid=(bx, by, 420, 36))
        self.assertEqual((x, y), (210, 408))
        self.assertEqual(L.size_label_origin(sel, (90, 20), (1440, 900))[1], 400 - 8 - 20)

    def test_markup_inside_top_when_no_room_above_or_below(self):
        x, y = L.markup_bar_origin((300, 10, 600, 880), (420, 36), (1440, 900))
        self.assertEqual(x, 390)
        self.assertEqual(y, 10 + 880 - 16 - 36)

    def test_markup_wider_than_screen_pins_left(self):
        x, _ = L.markup_bar_origin((100, 200, 300, 300), (1600, 36), (1440, 900))
        self.assertEqual(x, 0)

    def test_markup_skips_mode_bar(self):
        # Barra de modos: 200x42 centrada, 44 do topo (capture_mac.mode_bar_origin).
        mode = (620, 900 - 44 - 42, 200, 42)
        sel = (400, 300, 640, 520)  # topo em 820: a barra acima (836..872) cobriria a de modos
        bar = (420, 36)
        naive = L.markup_bar_origin(sel, bar, (1440, 900))
        self.assertTrue(L._overlap((*naive, *bar), mode))  # controle positivo: sem avoid, cobre
        x, y = L.markup_bar_origin(sel, bar, (1440, 900), avoid=mode)
        self.assertFalse(L._overlap((x, y, *bar), mode))
        self.assertEqual((x + 210, y), (720, 300 - 16 - 36))

    def test_markup_inside_below_mode_bar_when_everything_covers_it(self):
        mode = (620, 900 - 44 - 42, 200, 42)
        sel = (400, 10, 640, 870)  # sem espaço abaixo; dentro do topo cobriria a de modos
        x, y = L.markup_bar_origin(sel, (420, 36), (1440, 900), avoid=mode)
        self.assertFalse(L._overlap((x, y, 420, 36), mode))
        self.assertEqual(y, mode[1] - 16 - 36)

    def test_hud_centered(self):
        x, _ = L.hud_origin((600, 52), (1440, 900))
        self.assertEqual(x + 300, 720)


class Auditor(unittest.TestCase):
    """A régua devolve zero no certo e morde nos 11 achados de 04:52 (controle positivo)."""

    def _good_settings(self, W=900):
        s = L.sidebar_layout()
        dw = W - L.SIDEBAR_WIDTH
        out = L.form_layout(dw, L.overview_blocks())
        sh = lambda r: (r[0] + L.SIDEBAR_WIDTH, r[1], r[2], r[3])
        icons = [s.search_lead, s.app_icon] + [i for _, _, i in s.items]
        cap = sh(L.toolbar_layout(dw).capsule)
        cards = [sh(b.card) for b in out]
        titles = [(sh(b.title), sh(b.card)) for b in out if b.title]
        rows = []
        for b in out:
            for r in b.rows:
                parts = [sh(p) for p in (r.control, r.icon) if p]
                rows.append((r.kind, sh(r.frame), parts))
        return dict(window_width=W, sidebar_icons=icons, capsule=cap, cards=cards, section_titles=titles, rows=rows)

    def test_good_settings_pass(self):
        a = L.audit_settings(**self._good_settings())
        self.assertTrue(a.ok, a.findings)
        self.assertIn("cartao[0].margem_esq", a.measured)

    def test_bites_each_settings_finding(self):
        g = self._good_settings()
        bad = dict(g)
        bad["cards"] = [(c[0] - 2, c[1], c[2] + 4, c[3]) for c in g["cards"]]            # 1. margem 22
        bad["capsule"] = (g["capsule"][0] - 10,) + tuple(g["capsule"][1:])                # 2. cápsula -10
        bad["section_titles"] = [((t[0] - 8,) + t[1:], c) for t, c in g["section_titles"]]  # 3. +4
        bad["rows"] = [(k, (r[0], r[1], r[2], 51 if k == "double" else r[3]), p) for k, r, p in g["rows"]]  # 4.
        bad["sidebar_icons"] = [(14, 0, 20, 20), (17, 0, 36, 36)] + g["sidebar_icons"][2:]  # 6. 24/35
        a = L.audit_settings(**bad)
        joined = "\n".join(a.findings)
        for needle in ("margem_esq", "margem_dir", "capsula_x_vs_cartao", "secao[0].x", "altura_mult4",
                       "lateral.icone[0]", "lateral.icone[1]"):
            self.assertIn(needle, joined)
        top = L.audit_settings(**dict(g, rows=[("top", (0, 0, 10, 91), [])]))  # 5. Aparência 91
        self.assertFalse(top.ok)

    def test_timeline_good_and_bad(self):
        t = L.timeline_layout((1440, 900), 5)
        hdr = (t.header_x, 100, 200, 16)
        good = L.audit_timeline(1440, t.thumbs, hdr, t.panel, t.captures, {"topo": t.top_bar, "atalhos": t.shortcut_bar})
        self.assertTrue(good.ok, good.findings)
        thumbs = list(t.thumbs)
        thumbs[0] = (thumbs[0][0], thumbs[0][1], 372, 236)                                   # 7.
        bad = L.audit_timeline(1440, thumbs, (46, 100, 200, 16),                             # 8.
                               (t.captures[0][0] - 18, t.panel[1], 1440, t.panel[3]),          # 9.
                               t.captures, {"topo": (t.top_bar[0] + 1,) + t.top_bar[1:]})
        joined = "\n".join(bad.findings)
        for needle in ("miniatura[0].largura", "cabecalho.x", "painel.sobra_esq", "painel.sobra_dir", "topo.centro_x"):
            self.assertIn(needle, joined)

    def test_capture_good_and_bad(self):
        sel = (300, 200, 600, 400)
        bx, by = L.markup_bar_origin(sel, (420, 36), (1440, 900))
        lx, ly = L.size_label_origin(sel, (90, 20), (1440, 900))
        self.assertTrue(L.audit_capture(sel, (bx, by, 420, 36), (lx, ly, 90, 20)).ok)
        bad = L.audit_capture(sel, (bx + 25, by, 420, 36), (lx - 30, ly, 90, 20))          # 10. 11.
        self.assertEqual(len(bad.findings), 2)


if __name__ == "__main__":
    unittest.main()
