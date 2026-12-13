"""Nota do dono 22/11 06:48/06:53: azul nativo e janela compacta 900x640 (puro, roda no PC)."""

import unittest

import glass_tokens_mac as G
import nativo_layout as L

PURPLE = (0.584, 0.239, 0.588, 1.0)      # destaque roxo do macOS
GRAPHITE = (0.55, 0.55, 0.55, 1.0)
PINK = (0.97, 0.31, 0.62, 1.0)
CYAN_BLUE = (0.10, 0.55, 0.85, 1.0)      # um azul que não é o systemBlue (matiz ~205°)


class AzulNativo(unittest.TestCase):

    def test_system_blue_values(self):
        self.assertEqual(G.SYSTEM_BLUE["light"], G._hex("#007AFF"))
        self.assertEqual(G.SYSTEM_BLUE["dark"], G._hex("#0A84FF"))

    def test_only_blue_accent_is_followed(self):
        for theme in ("light", "dark"):
            for other in (PURPLE, GRAPHITE, PINK, None):
                self.assertEqual(G.accent_blue(other, theme), G.SYSTEM_BLUE[theme], (other, theme))
            self.assertEqual(G.accent_blue(CYAN_BLUE, theme), CYAN_BLUE)

    def test_hue_window_200_230_and_saturation(self):
        self.assertTrue(G.is_blue(G.SYSTEM_BLUE["light"]))
        self.assertTrue(G.is_blue(G.SYSTEM_BLUE["dark"]))
        self.assertFalse(G.is_blue((0.30, 0.30, 0.90, 1.0)))   # 240°: violeta, fora
        self.assertFalse(G.is_blue((0.45, 0.60, 0.75, 1.0)))   # 210° mas saturação 40 %

    def test_primary_spec_colors_with_default_blue(self):
        self.assertEqual(G.primary_colors(G.SYSTEM_BLUE["light"], "light"), (G._hex("#0071e3"), G._hex("#0062c6")))
        self.assertEqual(G.primary_colors(G.SYSTEM_BLUE["dark"], "dark"), (G._hex("#0a6ce0"), G._hex("#0959c4")))
        # roxo do usuário não pinta o primário: volta ao azul da SPEC
        self.assertEqual(G.primary_colors(PURPLE, "light"), G.GLASS["light"]["primary"])

    def test_primary_white_text_passes_aa(self):
        # SPEC: #0071e3 4,70:1 -> #0062c6 5,89:1; escuro #0a6ce0 4,96:1 -> #0959c4 6,49:1
        for theme, (lo, hi) in (("light", (4.70, 5.89)), ("dark", (4.96, 6.49))):
            top, bottom = G.primary_colors(None, theme)
            self.assertAlmostEqual(G.contrast(G.WHITE, top), lo, delta=0.02)
            self.assertAlmostEqual(G.contrast(G.WHITE, bottom), hi, delta=0.02)
        for theme in ("light", "dark"):
            top, _ = G.primary_colors(CYAN_BLUE, theme)
            self.assertGreaterEqual(G.contrast(G.WHITE, top), G.AA)

    def test_white_on_pure_system_blue_fails_aa(self):
        # Por isso o primário não é o systemBlue puro (SPEC: 4,02:1 e 3,65:1).
        self.assertAlmostEqual(G.contrast(G.WHITE, G.SYSTEM_BLUE["light"]), 4.02, delta=0.02)
        self.assertAlmostEqual(G.contrast(G.WHITE, G.SYSTEM_BLUE["dark"]), 3.65, delta=0.02)
        self.assertLess(G.contrast(G.WHITE, G.SYSTEM_BLUE["light"]), G.AA)

    def test_links(self):
        self.assertEqual(G.link_color(None, "light"), G._hex("#0062cc"))
        self.assertEqual(G.link_color(PURPLE, "dark"), G._hex("#4da3ff"))
        self.assertAlmostEqual(G.contrast(G.LINK["light"], G.GROUP["light"]), 5.33, delta=0.03)
        self.assertAlmostEqual(G.contrast(G.LINK["dark"], G.GROUP["dark"]), 5.99, delta=0.03)

    def test_switch_and_focus_blue(self):
        for theme in ("light", "dark"):
            self.assertEqual(G.control_blue(PURPLE, theme), G.SYSTEM_BLUE[theme])
        self.assertAlmostEqual(G.contrast(G.SWITCH_ON["light"], G.GROUP["light"]), 3.69, delta=0.03)
        self.assertAlmostEqual(G.contrast(G.SWITCH_ON["dark"], G.GROUP["dark"]), 4.31, delta=0.03)

    def test_no_backos_cyan_left(self):
        # BackOS v2 (23/11 15:19): nada do ciano da marca nos tokens do Mac (controle: o ciano é ~186°)
        cyan = G._hex("#00e5ff")
        for theme in ("light", "dark"):
            for c in (*G.GLASS[theme]["primary"], G.GLASS[theme]["text_only"], G.LINK[theme],
                      G.SWITCH_ON[theme], G.FOCUS[theme], G.accent_blue(None, theme)):
                self.assertNotEqual(c, cyan)
                self.assertGreaterEqual(G.hue_saturation(c)[0], 200, (theme, c))
            self.assertEqual(G.primary_title(), G.WHITE)
        self.assertLess(G.hue_saturation(cyan)[0], 200)

    def test_no_purple_left_in_tokens(self):
        # Controle: nenhum token de cor do botão cai na faixa do roxo (270–320°).
        for theme in ("light", "dark"):
            for c in (*G.GLASS[theme]["primary"], G.GLASS[theme]["text_only"], G.LINK[theme], G.SYSTEM_BLUE[theme]):
                hue, _ = G.hue_saturation(c)
                self.assertTrue(200 <= hue <= 230, (theme, c, hue))
        hue, _ = G.hue_saturation(PURPLE)
        self.assertFalse(200 <= hue <= 230)   # a régua morde no roxo plantado


class JanelaCompacta(unittest.TestCase):

    def test_default_960x640_within_10pct(self):
        # 23/11 19:54: 900 -> 960 (folga da marca BackOS no centro da janela)
        self.assertEqual(L.WINDOW_DEFAULT, (960, 640))
        self.assertTrue(L.within_tolerance((1056, 704)))
        self.assertTrue(L.within_tolerance((864, 576)))
        self.assertFalse(L.within_tolerance((1080, 720)))
        self.assertEqual(L.WINDOW_MIN, (560, 400))

    def test_sidebar_steps(self):
        self.assertEqual(L.sidebar_width_for(900), 200)
        self.assertEqual(L.sidebar_width_for(760), 200)
        self.assertEqual(L.sidebar_width_for(759), 184)
        self.assertEqual(L.sidebar_width_for(720), 184)
        self.assertEqual(L.sidebar_width_for(719), 56)
        self.assertEqual(L.sidebar_width_for(560), 56)

    def test_cards_652_in_900(self):
        self.assertEqual(L.content_width(900, divider=0), 652)

    def test_icon_column_26_wide_28_rail(self):
        for width, cx in ((200, 26), (184, 26), (56, 28)):
            s = L.sidebar_layout(width=width)
            self.assertEqual(s.width, width)
            self.assertEqual(set(s.icon_centers_x()), {cx}, width)
            for _, row, _ in s.items:
                self.assertEqual(row[0], 8)
                self.assertEqual(row[2], width - 16)

    def test_rail_keeps_vertical_rhythm(self):
        wide, rail = L.sidebar_layout(width=200), L.sidebar_layout(width=56)
        self.assertEqual([r[1] for _, r, _ in wide.items], [r[1] for _, r, _ in rail.items])


class RestaurarQuadro(unittest.TestCase):
    MAIN = (0, 0, 1728, 1084)
    SIDE = (1728, 200, 1920, 1050)

    def test_first_open_centered(self):
        x, y, w, h = L.restore_window_frame(None, [self.MAIN], self.MAIN)
        self.assertEqual((w, h), (960, 640))
        self.assertEqual((x, y), ((1728 - 960) / 2, (1084 - 640) / 2))

    def test_saved_size_and_position_restored(self):
        saved = (100, 120, 760, 520)
        self.assertEqual(L.restore_window_frame(saved, [self.MAIN], self.MAIN), saved)

    def test_saved_on_second_monitor_stays_there(self):
        saved = (2000, 400, 900, 640)
        self.assertEqual(L.restore_window_frame(saved, [self.MAIN, self.SIDE], self.MAIN), saved)

    def test_monitor_gone_recenters_with_saved_size(self):
        saved = (2000, 400, 800, 600)
        x, y, w, h = L.restore_window_frame(saved, [self.MAIN], self.MAIN)
        self.assertEqual((w, h), (800, 600))
        self.assertEqual((x, y), ((1728 - 800) / 2, (1084 - 600) / 2))

    def test_clamped_inside_and_to_minimum(self):
        x, y, w, h = L.restore_window_frame((1500, 900, 300, 200), [self.MAIN], self.MAIN)
        self.assertEqual((w, h), (560, 400))
        self.assertLessEqual(x + w, 1728)
        self.assertLessEqual(y + h, 1084)
        # menor que a tela (DPI subiu): limita à área útil
        small = (0, 0, 800, 500)
        self.assertEqual(L.restore_window_frame((0, 0, 1400, 900), [small], small), (0, 0, 800, 500))

    def test_bad_saved_value_falls_back(self):
        for bad in (["x"], [1, 2], [0, 0, float("nan"), 3], [0, 0, 0, 0]):
            self.assertEqual(L.restore_window_frame(bad, [self.MAIN], self.MAIN)[2:], (960, 640))


if __name__ == "__main__":
    unittest.main()


class ValorAoLadoDoBotao(unittest.TestCase):
    """Iter 12: linha Nome … valor [Renomear…] sem molduras sobrepostas em 900, 740 e 560."""

    def _row(self, window, button_w=92, label_need=34, value_need=70):
        detail = window - L.sidebar_width_for(window)
        card = L.form_layout(detail, L.overview_blocks())[2]
        row = card.rows[0]
        bx = row.control[0] + row.control[2] - button_w     # o botão cresce para a esquerda
        label_w, vx, vw = L.value_beside_button(row.text_x, label_need, value_need, bx)
        return row.text_x, label_w, vx, vw, bx

    def test_no_overlap_at_every_size(self):
        for window in (900, 740, 560):
            lx, lw, vx, vw, bx = self._row(window)
            self.assertLessEqual(lx + lw + L.ROW_ICON_GAP, vx, window)       # rótulo acaba 8 antes
            self.assertEqual(vx + vw + L.ROW_ICON_GAP, bx, window)            # valor 8 antes do botão
            self.assertEqual(vw, 70, window)                                  # o texto inteiro cabe
            self.assertGreaterEqual(lw, 34, window)

    def test_positive_control_fixed_200_box_overlaps(self):
        # A régua morde a regra antiga: caixa fixa de 200 rente ao botão contra o rótulo até o controle.
        detail = 560 - L.sidebar_width_for(560)
        row = L.form_layout(detail, L.overview_blocks())[2].rows[0]
        old_label = L.label_block(row, False)
        bx = row.control[0] + row.control[2] - 92
        old_value_x = bx - L.ROW_ICON_GAP - 200
        self.assertGreater(old_label[0] + old_label[2] + L.ROW_ICON_GAP, old_value_x)

    def test_narrow_row_value_shrinks_label_keeps_text(self):
        lw, vx, vw = L.value_beside_button(0, 120, 200, 200)
        self.assertEqual(lw, 120)                 # o rótulo não corta
        self.assertEqual(vx, 128)
        self.assertEqual(vw, 64)                  # o valor encolhe (trunca no meio)
        lw, vx, vw = L.value_beside_button(0, 300, 50, 200)
        self.assertEqual(vw, 0)
        self.assertLessEqual(lw + L.ROW_ICON_GAP, vx)


class RodapeDaLateralEmPedacos(unittest.TestCase):
    """Iter 13: «estado · nome · 12 ms» em campos separados (o pseudo-idioma reprovava o campo único
    '⟦Wàîtîng··⟧ · Windows PC')."""

    def _bracketed_or_supplied(self, field, supplied):
        # Mesma régua de test_i18n_pages._assert_translated, reduzida ao que o rodapé mostra.
        import re
        text = field.strip()
        return (not text or text in supplied or set(text) <= set("0123456789 ·:/.-%")
                or re.fullmatch(r"\d+(?:\.\d+)?(?: ms| px| pt| s|%)", text) is not None
                or (text.startswith("⟦") and text.endswith("⟧")))

    def test_every_run_passes_the_pseudo_language_rule(self):
        runs = L.status_runs(["⟦Wàîtîng··⟧", "Meu PC", "12 ms"])
        self.assertEqual(runs, ["⟦Wàîtîng··⟧", " · ", "Meu PC", " · ", "12 ms"])
        self.assertEqual("".join(runs), "⟦Wàîtîng··⟧ · Meu PC · 12 ms")   # dica/acessibilidade iguais
        for run in runs:
            self.assertTrue(self._bracketed_or_supplied(run, {"Meu PC"}), run)

    def test_positive_control_single_field_fails_the_rule(self):
        # A régua morde o campo único antigo.
        self.assertFalse(self._bracketed_or_supplied("⟦Wàîtîng··⟧ · Meu PC", {"Meu PC"}))

    def test_empty_parts_drop_and_no_dangling_separator(self):
        self.assertEqual(L.status_runs(["⟦Wàîtîng⟧", "", ""]), ["⟦Wàîtîng⟧"])
        self.assertEqual(L.status_runs(["", "Meu PC", ""]), ["Meu PC"])
        self.assertEqual(L.status_runs([]), [])

    def test_runs_sit_side_by_side_without_overlap(self):
        placed = L.inline_runs(54, 140, [40, 10, 50, 10, 30])
        self.assertEqual(placed, [(54, 40), (94, 10), (104, 50), (154, 10), (164, 30)])

    def test_only_the_name_shrinks_when_too_wide(self):
        placed = L.inline_runs(0, 100, [40, 10, 80, 10, 30], flexible=2)
        self.assertEqual(placed, [(0, 40), (40, 10), (50, 10), (60, 10), (70, 30)])  # latência inteira
        for (x, w), (nx, _) in zip(placed, placed[1:]):
            self.assertLessEqual(x + w, nx)
        self.assertEqual(sum(w for _, w in placed), 100)

    def test_overflow_beyond_the_name_cuts_the_tail_to_zero(self):
        placed = L.inline_runs(0, 50, [40, 10, 20, 10, 30], flexible=2)
        self.assertEqual([w for _, w in placed], [40, 10, 0, 0, 0])
        self.assertEqual(L.inline_runs(0, 0, [5]), [(0, 0)])
        self.assertEqual(L.inline_runs(0, 10, []), [])


class MensagemNaBarra(unittest.TestCase):
    """Iter 14: no Nativo a mensagem do _say sai da barra de pé legada (fora do mockup) e vai
    para a barra 52, à direita do título."""

    def _inside(self, frame, width):
        x, y, w, h = frame
        return x >= 0 and x + w <= width - L.CONTENT_MARGIN and y >= 0 and y + h <= L.TOOLBAR_HEIGHT

    def test_title_measured_and_message_takes_the_rest(self):
        for detail in (700, 556, 504):         # 900, 740 e 560 menos a lateral (200/184/56)
            title, msg = L.toolbar_message_frames(detail, 85)
            tb = L.toolbar_layout(detail)
            self.assertEqual(title[0], tb.title_x)
            self.assertEqual(title[2], 85)
            self.assertEqual(msg[0], title[0] + title[2] + L.TOOLBAR_MESSAGE_GAP)
            self.assertEqual(msg[0] + msg[2], detail - L.CONTENT_MARGIN)   # rente à margem de 24
            self.assertTrue(self._inside(title, detail) and self._inside(msg, detail))

    def test_vertical_centres_match_the_capsule(self):
        title, msg = L.toolbar_message_frames(700, 85)
        cap = L.toolbar_layout(700).capsule
        centre = cap[1] + cap[3] / 2
        self.assertEqual(title[1] + title[3] / 2, centre)
        self.assertEqual(msg[1] + msg[3] / 2, centre)

    def test_no_overlap_and_title_never_cut_by_the_message(self):
        for title_w in (0, 85, 300, 900):
            title, msg = L.toolbar_message_frames(504, title_w)
            self.assertLessEqual(title[0] + title[2], msg[0])
            self.assertGreaterEqual(msg[2], 0)
        title, msg = L.toolbar_message_frames(504, 900)
        self.assertEqual(title[0] + title[2], 504 - L.CONTENT_MARGIN)       # título cabe até a margem
        self.assertEqual(msg[2], 0)

    def test_positive_control_fixed_title_box_would_overlap(self):
        # Régua morde: um título com a caixa fixa até a margem (como antes) cobre a mensagem.
        tb = L.toolbar_layout(700)
        fixed_title = (tb.title_x, 16, 700 - tb.title_x - L.CONTENT_MARGIN, 20)
        _, msg = L.toolbar_message_frames(700, 85)
        self.assertGreater(fixed_title[0] + fixed_title[2], msg[0])

    def test_inks_map_to_system_colours(self):
        self.assertEqual(L.message_color_name("fault"), "systemRedColor")
        self.assertEqual(L.message_color_name("amber"), "systemOrangeColor")
        self.assertEqual(L.message_color_name("signal"), "labelColor")
        for ink in ("ink", "ink_2", "ink_3", "desconhecida"):
            self.assertEqual(L.message_color_name(ink), "secondaryLabelColor")
