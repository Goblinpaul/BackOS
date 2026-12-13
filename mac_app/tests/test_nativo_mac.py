"""Parte pura de nativo_mac: identificadores nativo.* -> auditoria (roda no PC, sem AppKit)."""

import unittest

import nativo_layout as L
import nativo_mac as N

W = 900


class AuditWindow(unittest.TestCase):
    def _ids(self, blocks):
        return N.layout_ids(W - L.SIDEBAR_WIDTH, blocks)

    def test_promised_frames_pass_for_both_pages(self):
        for blocks in (L.overview_blocks(), L.appearance_blocks()):
            a = N.audit_window(self._ids(blocks), W)
            self.assertTrue(a.ok, a.findings)
            self.assertIn("lateral.icone[10].centro_x", a.measured)

    def test_label_block_centered_in_double_row(self):
        ids = self._ids(L.overview_blocks())
        row = ids["nativo.row.1.0.double"]
        lab = ids["nativo.part.1.0.9"]
        self.assertEqual(row[3], 52)
        self.assertLessEqual(abs((lab[1] + lab[3] / 2) - (row[1] + row[3] / 2)), 1)

    def test_part_ids_match_place_control(self):
        # place_control marca controle como .1 (ícone .0); layout_ids precisa prometer o mesmo id.
        for blocks in (L.overview_blocks(), L.appearance_blocks()):
            for b, block in enumerate(L.form_layout(W - L.SIDEBAR_WIDTH, blocks)):
                ids = self._ids(blocks)
                for r, row in enumerate(block.rows):
                    self.assertEqual(f"nativo.part.{b}.{r}.1" in ids, bool(row.control))
                    self.assertEqual(f"nativo.part.{b}.{r}.0" in ids, bool(row.icon))

    def test_bites_shifted_label_capsule_and_missing(self):
        ids = self._ids(L.overview_blocks())
        lab = ids["nativo.part.1.0.9"]
        ids["nativo.part.1.0.9"] = (lab[0], lab[1] - 9, lab[2], 16)  # só a 1a linha no topo do bloco
        cap = ids["nativo.capsule"]
        ids["nativo.capsule"] = (cap[0] - 10,) + cap[1:]
        a = N.audit_window(ids, W)
        joined = "\n".join(a.findings)
        self.assertIn("centro_y", joined)
        self.assertIn("capsula_x_vs_cartao", joined)
        self.assertFalse(N.audit_window({}, W).ok)
        self.assertIn("não encontrada", "\n".join(N.audit_window({}, W).findings))


class LateralDoApp(unittest.TestCase):
    """As páginas reais do app (pages.PAGES) viram a lateral Nativa."""

    KEYS = ["overview", "permissions", "crossing", "keyboard", "design", "connection"]

    def test_groups_daily_then_system_after_gap(self):
        items = N.app_sidebar_items(self.KEYS)
        self.assertEqual([i and i[0] for i in items],
                         ["overview", "crossing", "keyboard", "design", None, "permissions", "connection"])
        s = L.sidebar_layout(items)
        self.assertEqual(len(s.items), 6)
        # Mesma coluna de ícones (x=26) da spec para os itens reais.
        self.assertEqual(set(s.icon_centers_x()), {L.SIDEBAR_ICON_CENTER_X})

    def test_unknown_page_keeps_a_row(self):
        self.assertEqual(N.app_sidebar_items(["nova"]), [("nova", "gearshape", "systemGray")])
        self.assertEqual(N.app_sidebar_items(["permissions"]), [("permissions", "hand.raised.fill", "systemBlue")])

    def test_step_stops_at_ends(self):
        self.assertEqual(N.step_key(self.KEYS, "overview", -1), "overview")
        self.assertEqual(N.step_key(self.KEYS, "connection", 1), "connection")
        self.assertEqual(N.step_key(self.KEYS, "crossing", 1), "keyboard")
        self.assertEqual(N.step_key(self.KEYS, None, 1), "overview")
        self.assertIsNone(N.step_key([], "x", 1))

    def test_enabled_by_default(self):
        # BackOS: ligada por padrao; BEAMER_NATIVO=0/antigo volta a janela anterior.
        self.assertTrue(N.enabled({}))
        self.assertTrue(N.enabled({"BEAMER_NATIVO": "1"}))
        self.assertFalse(N.enabled({"BEAMER_NATIVO": "0"}))
        self.assertFalse(N.enabled({"BEAMER_NATIVO": "antigo"}))


    def test_min_window_is_compact_560x400(self):
        # Pedido 22/11 06:53: mínimo 560x400 com a lateral em trilho de 56 (504 para o conteúdo).
        self.assertEqual(N.min_window_width(), 560)
        self.assertEqual(N.min_window_size(), (560, 400))
        self.assertEqual(L.sidebar_width_for(560), L.SIDEBAR_RAIL)
        self.assertEqual(560 - L.sidebar_width_for(560), 504)


class Capsula(unittest.TestCase):
    """Voltar/avançar da barra 52: histórico de páginas sem volta nas pontas."""

    def test_back_forward_and_ends(self):
        h = N.PageHistory()
        self.assertFalse(h.can_back() or h.can_forward())
        self.assertIsNone(h.move(-1))
        for k in ("overview", "crossing", "crossing", "keyboard"):
            h.visit(k)
        self.assertEqual(h.items, ["overview", "crossing", "keyboard"])  # repetir não empilha
        self.assertEqual(h.move(-1), "crossing")
        self.assertEqual(h.move(-1), "overview")
        self.assertIsNone(h.move(-1))  # ponta: não dá a volta
        self.assertEqual(h.at, 0)
        self.assertTrue(h.can_forward())
        self.assertEqual(h.move(1), "crossing")

    def test_visit_cuts_forward(self):
        h = N.PageHistory()
        for k in ("a", "b", "c"):
            h.visit(k)
        h.move(-1)
        h.move(-1)
        h.visit("d")
        self.assertEqual(h.items, ["a", "d"])
        self.assertFalse(h.can_forward())
        self.assertIsNone(h.move(1))

    def test_visit_of_history_target_is_noop(self):
        # _select_page chama visit() também quando a cápsula navegou: não pode cortar o avanço.
        h = N.PageHistory()
        for k in ("a", "b"):
            h.visit(k)
        h.visit(h.move(-1))
        self.assertEqual(h.items, ["a", "b"])
        self.assertTrue(h.can_forward())

    def test_segment_direction(self):
        self.assertEqual([N.toolbar_segment_direction(s) for s in (0, 1, -1, 5)], [-1, 1, 0, 0])


class InterfaceDaLateral(unittest.TestCase):
    """NativeSidebar precisa oferecer tudo que kvm_bridge_app lê em `sidebar.<x>` (achado da revisão:
    Tab lia `rows[k][1]` e quebrava). Lido por AST: roda no PC sem AppKit."""

    @staticmethod
    def _tree(name):
        import ast
        from pathlib import Path
        return ast.parse((Path(N.__file__).resolve().parent / name).read_text(encoding="utf-8"))

    def test_native_sidebar_covers_app_usage(self):
        import ast
        used = set()
        for node in ast.walk(self._tree("kvm_bridge_app.py")):
            if isinstance(node, ast.Attribute) and isinstance(node.value, (ast.Attribute, ast.Name)):
                owner = node.value.attr if isinstance(node.value, ast.Attribute) else node.value.id
                if owner == "sidebar":
                    used.add(node.attr)
        self.assertIn("set_dots", used)  # controle positivo: a varredura acha os usos
        self.assertIn("rows", used)  # (o formato rows[k][1] não se prova por AST: comentário na classe)
        offered = set()
        cls = next(n for n in ast.walk(self._tree("nativo_mac.py"))
                   if isinstance(n, ast.ClassDef) and n.name == "NativeSidebar")
        for node in ast.walk(cls):
            if isinstance(node, ast.FunctionDef):
                offered.add(node.name)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self" \
                    and isinstance(node.ctx, ast.Store):
                offered.add(node.attr)
        self.assertEqual(used - offered, set())

    def test_capsule_selector_exists(self):
        # build_toolbar(..., self, "navigateHistory:"): sem o método, o clique na cápsula não faz nada.
        import ast
        tree = self._tree("kvm_bridge_app.py")
        sels = {a.value for n in ast.walk(tree) if isinstance(n, ast.Call)
                and getattr(n.func, "attr", None) == "build_toolbar"
                for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.endswith(":")}
        self.assertEqual(sels, {"navigateHistory:"})
        cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "ControlWindow")
        methods = {f.name for f in cls.body if isinstance(f, ast.FunctionDef)}
        for sel in sels:
            self.assertIn(sel.replace(":", "_"), methods)


class NomesObjC(unittest.TestCase):
    """PyObjC não aceita duas classes ObjC com o mesmo nome no processo: as de nativo_mac não
    podem repetir nome de classe de outro módulo do app (kvm_bridge_app importa nativo_mac)."""

    @staticmethod
    def _classes(path):
        import ast
        tree = ast.parse(path.read_text(encoding="utf-8"))
        return {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}

    def test_unique_against_other_modules(self):
        from pathlib import Path
        here = Path(N.__file__).resolve().parent
        ours = {c for c in self._classes(here / "nativo_mac.py") if c != "NativeSidebar"}
        others = set()
        for path in here.glob("*.py"):
            if path.name != "nativo_mac.py":
                others |= self._classes(path)
        self.assertIn("FlippedView", others)  # controle positivo: o nome antigo colidiria
        self.assertEqual(ours & others, set())


class PaginaVisaoGeral(unittest.TestCase):
    """Visão Geral (mockup mac-overview) com machines.Row reais e só as linhas que o app faz."""

    # Campos de machines.Row que o modelo lê (machines puxa nacl, ausente no PC: linha sintética).
    FIELDS = ("token", "label", "platform", "address", "state", "phone")

    def _rows(self):
        from types import SimpleNamespace as Row
        from link_state import LinkState
        on = LinkState("connected", "signal", "Connected", "Live", "", "signal")
        off = LinkState("dormant", "amber", "Needs re-pair", "Needs re-pair", "", "amber")
        return [Row(token="t1", label="Meu PC", platform="Windows", address="10.0.0.5 · port 1", state=on, phone=False),
                Row(token="t2", label="Notebook", platform="Mac", address="x", state=off, phone=False),
                Row(token="t3", label="Phone", platform="iPhone", address="y", state=on, phone=True)]

    def test_fields_exist_in_machines_row(self):
        import ast
        from pathlib import Path
        tree = ast.parse((Path(N.__file__).resolve().parent / "machines.py").read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Row")
        fields = {s.target.id for s in cls.body if isinstance(s, ast.AnnAssign)}
        self.assertTrue(set(self.FIELDS) <= fields, set(self.FIELDS) - fields)
        src = (Path(N.__file__).resolve().parent / "machines.py").read_text(encoding="utf-8")
        self.assertIn('"macos": N_("Mac")', src)  # peer_symbol compara com tr("Mac")

    def test_blocks_pass_the_audit(self):
        for page in (N.overview_page_rows(self._rows(), "Meu Mac", "On this Mac", sharing=True, timeline_keys=("⌥", "Tab")),
                     N.overview_page_rows([], "Meu Mac", "On this Mac")):
            ids = N.layout_ids(W - L.SIDEBAR_WIDTH, N.overview_blocks(page))
            a = N.audit_window(ids, W)
            self.assertTrue(a.ok, a.findings)

    def test_heights_and_titles(self):
        page = N.overview_page_rows(self._rows(), "Meu Mac", "On this Mac", sharing=True, timeline_keys=("⌥", "Tab"))
        blocks = N.overview_blocks(page)
        self.assertEqual([[L.row_height(s) for s in b.rows] for b in blocks], [[88, 40], [52, 52, 52], [40, 40, 52]])
        self.assertEqual([b.title for b in blocks], [None, "Computers", "This Mac"])
        self.assertEqual(blocks[1].buttons, (132, 116))  # Parear por Perto, Digitar Código (mockup)
        self.assertTrue(all(h % 4 == 0 for b in blocks for h in (L.row_height(s) for s in b.rows)))

    def test_windows_section_name(self):
        """Nota 22/11 09:20: a linha do atalho chama-se Janelas (contexto "section"), não Linha do Tempo,
        e "Windows" sem contexto continua sendo o sistema (subtítulo do PC)."""
        from core import i18n
        try:
            for lang, want in (("en", "Windows"), ("pt", "Janelas"), ("it", "Finestre")):
                i18n.install(lang)
                page = N.overview_page_rows(self._rows(), "Meu Mac", "x", timeline_keys=("⌥", "Tab"))
                keys = [line for line in page[2][1] if line["kind"] == "keys"]
                self.assertEqual([k["label"] for k in keys], [want], lang)
                self.assertTrue(keys[0]["translated"])
                self.assertEqual(i18n.tr("Windows"), "Windows", lang)  # o sistema não vira "Janelas"
        finally:
            i18n.install("en")

    def test_peers_keep_order_symbol_and_dot(self):
        page = N.overview_page_rows(self._rows(), "Meu Mac", "On this Mac")
        peers = page[1][1]
        self.assertEqual([p["token"] for p in peers], ["t1", "t2", "t3"])  # ordem recebida
        self.assertEqual([p["symbol"] for p in peers], ["pc", "desktopcomputer", "iphone"])
        self.assertEqual([p["dot"] for p in peers], ["systemGreen", "systemOrange", "systemGreen"])
        # Rodada 13:45, item 2: sem IP/porta na Visão Geral (o endereço fica em Conexão e no ⓘ).
        self.assertEqual(peers[0]["subtitle"], "Windows")
        self.assertEqual(peers[2]["subtitle"], "iPhone")
        self.assertTrue(all("10.0.0.5" not in p["subtitle"] for p in peers))
        self.assertEqual(N.status_dot("roxo"), "tertiaryLabelColor")

    def test_keycaps_follow_keys(self):
        self.assertEqual(N.keycaps_size(("⌥", "Tab")), N.KEYCAPS)  # medida do mockup
        wide = N.keycaps_size(("⌃", "⌥", "Space"))
        self.assertGreaterEqual(wide[0], sum(N.keycap_widths(("⌃", "⌥", "Space"))) + 2 * N.KEYCAP_GAP)
        self.assertEqual(wide[0] % 4, 0)

    def test_page_targets_hold_no_strong_self(self):
        # Achado da revisão: lambda guardado em alvo ObjC que lê `self` fecha um ciclo que o PyObjC
        # não coleta (a página se refaz a cada largura). Nas duas páginas, só `call=self._call`.
        import ast
        from pathlib import Path
        tree = ast.parse(Path(N.__file__).read_text(encoding="utf-8"))
        for name in ("NativeOverviewPage", "NativeAppearancePage"):
            cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == name)
            for lam in (n for n in ast.walk(cls) if isinstance(n, ast.Lambda)):
                used = {n.id for n in ast.walk(lam.body) if isinstance(n, ast.Name)}
                self.assertNotIn("self", used, f"{name}: lambda na linha {lam.lineno} prende self")

    def test_hero_fits_three_lines(self):
        # Descrição do herói (12 pt, linha ~15) sob o nome: pt/it chegam a 3 linhas na largura mínima.
        h = L.row_height(N.overview_blocks(N.overview_page_rows([], "S", "x"))[0].rows[0])
        room = h - (L.ROW_HEADER_PAD + L.LABEL_LINE + 4) - 4
        self.assertGreaterEqual(room, 3 * 15)

    def test_no_dead_rows(self):
        # Sem liga/desliga global nem atalho ligado: as linhas do mockup não entram como controle morto.
        page = N.overview_page_rows([], "Meu Mac", "On this Mac")
        kinds = [line["kind"] for _t, lines, _b in page for line in lines]
        self.assertNotIn("switch", kinds)
        self.assertNotIn("keys", kinds)
        self.assertEqual(page[1][1][0]["kind"], "empty")  # lista vazia: linha que diz, não cartão vazio

    def test_layout_bites_on_wrong_height(self):
        # Controle positivo: uma linha de máquina com 51 é recusada pela régua.
        page = N.overview_page_rows(self._rows(), "Meu Mac", "On this Mac")
        blocks = N.overview_blocks(page)
        bad = [blocks[0], L.Block((L.RowSpec("header", icon=N.PEER_ICON, height=51),), title="Machines"), blocks[2]]
        a = N.audit_window(N.layout_ids(W - L.SIDEBAR_WIDTH, bad), W)
        self.assertEqual(L.row_height(bad[1].rows[0]), 52)  # round_up4 já corrige 51 -> 52
        ids = N.layout_ids(W - L.SIDEBAR_WIDTH, blocks)
        key = next(k for k in ids if k.startswith("nativo.row.1.0"))
        x, y, w, h = ids[key]
        ids[key] = (x, y, w, h - 1)
        self.assertFalse(N.audit_window(ids, W).ok)
        self.assertTrue(a.ok, a.findings)


class PaginaAparencia(unittest.TestCase):
    """Aparência e Idioma (mockup mac-aparencia) com as linhas reais do app."""

    def test_blocks_pass_the_audit(self):
        a = N.audit_window(N.layout_ids(W - L.SIDEBAR_WIDTH, N.appearance_blocks()), W)
        self.assertTrue(a.ok, a.findings)

    def test_row_heights_follow_spec(self):
        heights = [[L.row_height(s) for s in b.rows] for b in N.appearance_blocks()]
        self.assertEqual(heights, [[92, 40], [52, 40], [40]])
        self.assertEqual([b.title for b in N.appearance_blocks()], [None, "Language", "Menu bar"])

    def test_rows_match_blocks(self):
        rows = N.appearance_page_rows()
        self.assertEqual([len(r) for _t, r in rows], [len(b.rows) for b in N.appearance_blocks()])
        controls = [c for _t, r in rows for _l, _s, c in r]
        # A linha "ícone na barra de menus" do mockup não existe no app: não entra como switch morto.
        self.assertNotIn("menu_bar", controls)
        self.assertEqual([c for c in controls if isinstance(c, str)], ["themes", "language", "login"])

    def test_theme_thumbs_fill_control(self):
        frames = N.theme_thumb_frames((0, 0) + N.THEMES_CONTROL)
        self.assertEqual([k for k, _t, _l in frames], ["system", "light", "dark"])
        self.assertEqual(N.THEMES_CONTROL, (236, 64))
        last = frames[-1][1]
        self.assertEqual(last[0] + last[2], 236)
        for _k, thumb, label in frames:
            self.assertEqual(label[1] + label[3], 64)
            self.assertEqual(label[0] + label[2] / 2, thumb[0] + thumb[2] / 2)  # rótulo centrado

    def test_ring_and_caption_inside_row(self):
        # Anel (-4) e rótulo (-8) passam do controle; vão na linha, então precisam caber nela.
        row = L.form_layout(W - L.SIDEBAR_WIDTH, N.appearance_blocks())[0].rows[0]
        origin = (row.control[0] - row.frame[0], row.control[1] - row.frame[1], *row.control[2:])
        for _k, thumb, label in N.theme_thumb_frames(origin):
            ring = (thumb[0] - 4, thumb[1] - 4, thumb[2] + 8, thumb[3] + 8)
            for x, y, w, h in (ring, label):
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(x + w, row.frame[2])
                self.assertLessEqual(y + h, row.frame[3])

    def test_page_sits_before_connection(self):
        # pages.PAGES puxa core.pairing (nacl, ausente no PC): as mesmas chaves, na mesma ordem.
        base = [(k, k, "", "") for k in LateralDoApp.KEYS]
        keys = [p[0] for p in N.nativo_pages(base)]
        self.assertEqual(keys.count("appearance"), 1)
        self.assertEqual(keys.index("appearance") + 1, keys.index("connection"))
        self.assertEqual(N.nativo_pages(N.nativo_pages(base)), N.nativo_pages(base))  # sem duplicar
        items = N.app_sidebar_items(keys)
        system = [i[0] for i in items[items.index(None) + 1:]]
        self.assertEqual(system, ["permissions", "appearance", "connection"])
        self.assertEqual(N.nativo_pages([("overview",)])[-1][0], "appearance")

    def test_sidebar_order_from_spec(self):
        # SPEC-NATIVO linha 20: Visão Geral · Janelas · Captura · Travessia · Teclado … | Permissões ·
        # Aparência e Idioma · Conexão. Os itens de tela cheia só entram quando pedidos.
        base = [(k, k, "", "") for k in LateralDoApp.KEYS]
        both = [p[0] for p in N.nativo_pages(base, N.ACTION_ITEMS)]
        shown = [i and i[0] for i in N.app_sidebar_items(both)]  # a lateral agrupa o sistema depois do respiro
        self.assertEqual(shown, ["overview", "windows", "capture", "crossing", "keyboard", "design", None,
                                 "permissions", "appearance", "connection"])
        only = [i and i[0] for i in N.app_sidebar_items([p[0] for p in N.nativo_pages(base, ("capture",))])]
        self.assertEqual(only[:3], ["overview", "capture", "crossing"])
        self.assertNotIn("windows", only)
        self.assertNotIn("capture", [p[0] for p in N.nativo_pages(base)])  # menu Ver: só páginas
        self.assertEqual(N.nativo_pages(N.nativo_pages(base, N.ACTION_ITEMS), N.ACTION_ITEMS),
                         N.nativo_pages(base, N.ACTION_ITEMS))
        items = N.app_sidebar_items(both)
        self.assertEqual(items[1:3], [("windows", "square.grid.2x2.fill", "systemIndigo"),
                                      ("capture", "camera.viewfinder", "systemGray")])
        # Janelas pelo contexto "section" (nota 09:20); o resto por tr.
        self.assertEqual(N.page_title("windows", "Windows", lambda s: "X" + s, lambda c, s: c + ":" + s),
                         "section:Windows")
        self.assertEqual(N.page_title("capture", "Capture", lambda s: "X" + s, lambda c, s: c + ":" + s),
                         "section:Capture")
        self.assertEqual(N.page_title("crossing", "Crossing", lambda s: "X" + s, lambda c, s: c), "XCrossing")

    def test_sidebar_actions_do_not_open_pages(self):
        import ast
        from pathlib import Path
        src = (Path(N.__file__).resolve().parent / "kvm_bridge_app.py").read_text(encoding="utf-8")
        funcs = {f.name: ast.get_source_segment(src, f) for f in ast.walk(ast.parse(src))
                 if isinstance(f, ast.FunctionDef)}
        select = funcs["_select_page"]
        # O desvio vem antes de `self.page = key` (senão self.pages[key] dá KeyError, achado 10:08).
        self.assertLess(select.index("nativo_mac.ACTION_ITEMS"), select.index("self.page = key"))
        self.assertIn("self.on_capture", select)
        self.assertIn("self.on_windows", select)
        self.assertIn("self.control_window.on_capture = self._open_capture", src)
        self.assertIn("self.control_window.on_windows = self.windows_input.open_windows_screen", src)
        self.assertIn('self.nativo_actions = ("windows", "capture")', src)
        self.assertIn("nativo_mac.nativo_pages(pages.PAGES, self.nativo_actions)", src)

    def test_kvm_uses_page_methods_that_exist(self):
        # kvm_bridge_app chama métodos da página e do app que não rodam no PC: prova por AST que existem.
        import ast
        from pathlib import Path
        here = Path(N.__file__).resolve().parent
        tree = ast.parse((here / "kvm_bridge_app.py").read_text(encoding="utf-8"))
        cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "ControlWindow")
        methods = {f.name for f in cls.body if isinstance(f, ast.FunctionDef)}
        for name in ("_layout_appearance_page", "_nativo_theme_chosen", "_nativo_language_chosen",
                     "_nativo_login_chosen", "_appearance_chosen", "_set_language", "_set_login"):
            self.assertIn(name, methods)
        page_tree = ast.parse((here / "nativo_mac.py").read_text(encoding="utf-8"))
        page = next(n for n in ast.walk(page_tree) if isinstance(n, ast.ClassDef) and n.name == "NativeAppearancePage")
        page_methods = {f.name for f in page.body if isinstance(f, ast.FunctionDef)}
        called = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                  and isinstance(n.value, ast.Attribute) and n.value.attr == "appearance_page"}
        self.assertTrue(called)
        self.assertLessEqual(called, page_methods)

    def test_view_menu_and_reopen_know_the_nativo_page(self):
        # ⌘N da dica da lateral tem de abrir a mesma página (menu Ver e showPage_ pela mesma lista),
        # e reabrir a janela na Aparência não pode cair na Visão Geral (pages.KEYS não a tem).
        import ast
        from pathlib import Path
        src = (Path(N.__file__).resolve().parent / "kvm_bridge_app.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        funcs = {f.name: ast.get_source_segment(src, f) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
        self.assertIn("nativo_mac.nativo_pages(pages.PAGES)", funcs["view_pages"])
        self.assertIn("view_pages()", funcs["showPage_"])
        self.assertNotIn("pages.KEYS", funcs["showPage_"])
        self.assertIn("enumerate(view_pages())", src)
        self.assertNotIn("enumerate(pages.PAGES)", src)
        self.assertIn("APPEARANCE_PAGE[0]", funcs["show"])

    def test_theme_appearance(self):
        self.assertIsNone(N.theme_appearance("system"))
        self.assertEqual(N.theme_appearance("dark"), "NSAppearanceNameDarkAqua")
        self.assertEqual(N.theme_appearance("light"), "NSAppearanceNameAqua")
        self.assertIsNone(N.theme_appearance("roxo"))

    def test_language_menu_order_and_automatic(self):
        langs = {"en": "English", "it": "Italiano", "pt": "Português (Brasil)", "xx": "Xx", "zh_CN": "简体中文",
                 "ja": "日本語"}
        menu = N.language_menu(langs, "Automatic", "pt")
        self.assertEqual(menu[0], ("auto", "Automatic — Português (Brasil)"))
        self.assertIsNone(menu[1])
        self.assertEqual([c for c, _n in menu[2:]], ["pt", "en", "it", "ja", "zh_CN", "xx"])
        self.assertEqual(N.language_menu({}, "Automatic", "en"), [("auto", "Automatic"), None])

    def test_language_menu_with_app_catalogs(self):
        from core.i18n import LANGUAGES
        menu = N.language_menu(LANGUAGES, "Automatic", "en")
        self.assertEqual({c for c, _n in menu[2:]}, set(LANGUAGES))


class VisaoGeralLigada(unittest.TestCase):
    """Visão Geral em cartões ligada na janela (BEAMER_NATIVO=1). AppKit não roda no PC: o que se
    prova aqui é a fiação (AST), não o desenho."""

    @staticmethod
    def _src():
        import ast
        from pathlib import Path
        here = Path(N.__file__).resolve().parent
        src = (here / "kvm_bridge_app.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        funcs = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
        panel = ast.parse((here / "machines_panel.py").read_text(encoding="utf-8"))
        return src, tree, funcs, panel

    def test_callbacks_exist(self):
        import ast
        src, tree, funcs, panel = self._src()
        call = next(n for n in ast.walk(funcs["_layout_overview_page"]) if isinstance(n, ast.Call)
                    and getattr(n.func, "attr", None) == "NativeOverviewPage")
        given = {k.arg: ast.unparse(k.value) for k in call.keywords}
        self.assertEqual(given, {"on_pair": "self._nativo_pair", "on_rename": "self._nativo_rename_own",
                                 "on_info": "self._nativo_machine_info",
                                 "on_sharing": "self._nativo_sharing", "on_nearby": "self._nativo_nearby"})
        # Print real 10:19: o módulo antigo MÁQUINAS repetia o cartão; nasce escondido e o ⓘ o mostra.
        doc = ast.get_source_segment(src, funcs["_nativo_overview_document"])
        self.assertIn("self.panel.machines_module.view.setHidden_(True)", doc)
        info = ast.get_source_segment(src, funcs["_nativo_machine_info"])
        self.assertIn("self.panel.machines_module.view", info)
        self.assertIn("setHidden_(not view.isHidden())", info)
        panel_methods = {f.name for f in ast.walk(panel) if isinstance(f, ast.FunctionDef)}
        self.assertIn("_toggle_sheet", panel_methods)
        self.assertIn("self.panel._toggle_sheet()", ast.get_source_segment(src, funcs["_nativo_pair"]))
        self.assertIn("_nativo_rename_own", funcs)
        # Renomear salva pelo mesmo caminho do módulo antigo.
        self.assertIn("self._rename_own(", ast.get_source_segment(src, funcs["_nativo_rename_own"]))

    def test_place_machines_returns_before_moving_in_nativo(self):
        # Sem o cabeçalho antigo, o índice 1 poria as máquinas abaixo da folha de pareamento.
        import ast
        src, _tree, funcs, _panel = self._src()
        body = funcs["_place_machines"].body
        guard = next(i for i, s in enumerate(body) if isinstance(s, ast.If) and ast.unparse(s.test) == "self.nativo")
        self.assertIsInstance(body[guard].body[-1], ast.Return)
        moves = [i for i, s in enumerate(body) if "insertArrangedSubview" in ast.unparse(s)]
        self.assertTrue(moves)  # controle positivo: a varredura acha o movimento
        self.assertLess(guard, min(moves))

    def test_document_takes_header_and_own_name_out_and_is_called(self):
        import ast
        src, _tree, funcs, _panel = self._src()
        doc = ast.get_source_segment(src, funcs["_nativo_overview_document"])
        self.assertIn("(header, self._own_name_view)", doc)
        self.assertIn('self.pages["overview"] = scroll', doc)
        # Revisão: a coluna antiga (≤ 880 obrigatória) brigaria com 24/24; a ponte ao clip fica em 490.
        self.assertIn("deactivateConstraints_", doc)
        self.assertIn("NSLayoutAttributeWidth", doc)
        self.assertIn("setPriority_(490)", doc)
        self.assertIn("self._own_name_view", ast.get_source_segment(src, funcs["_overview_page"]))
        init = ast.get_source_segment(src, funcs["initWithController_settingsStore_logger_"]) \
            if "initWithController_settingsStore_logger_" in funcs else src
        self.assertIn("self._nativo_overview_document(host)", init)
        # Refaz pela chave em refresh e no redimensionar, só no Nativo.
        self.assertIn("self._relayout_overview()", ast.get_source_segment(src, funcs["refresh"]))
        self.assertIn('self.nativo and self.page == "overview"', ast.get_source_segment(src, funcs["windowDidResize_"]))


class Rodada1345(unittest.TestCase):
    """Itens 1, 3, 4 e 5 da nota da rodada 22/11 13:45 (prints reais da integração f778ad2)."""

    PAGES = [("overview", "Overview"), ("crossing", "Crossing"), ("keyboard", "Keyboard"),
             ("design", "Design"), ("permissions", "Permissions"), ("appearance", "Appearance and Language"),
             ("connection", "Connection")]

    def test_sidebar_drops_design_and_permissions_but_view_menu_keeps_them(self):
        side = [p[0] for p in N.sidebar_pages(self.PAGES)]
        self.assertEqual(side, ["overview", "crossing", "keyboard", "appearance", "connection"])
        # Controle positivo: a lista de entrada tinha as duas, e o atalho do menu Ver ainda as alcança.
        view = N.view_shortcuts([p[0] for p in self.PAGES])
        self.assertEqual((view["design"], view["permissions"], view["connection"]), (4, 5, 7))
        self.assertNotIn("windows", view)  # tela cheia não tem ⌘N do menu Ver

    def test_overview_title_uses_section_context_like_the_pc(self):
        calls = []
        tr = lambda s: ("tr", s)
        trc = lambda c, s: calls.append((c, s)) or ("trc", c, s)
        self.assertEqual(N.page_title("overview", "Overview", tr, trc), ("trc", "section", "Overview"))
        self.assertEqual(N.page_title("crossing", "Crossing", tr, trc), ("tr", "Crossing"))  # controle
        from core import i18n
        try:
            i18n.install("pt")
            self.assertEqual(i18n.trc("section", "Overview"), "Visão Geral")
            self.assertEqual(i18n.tr("Overview"), "Visão geral")  # controle: sem contexto é a antiga
        finally:
            i18n.install("en")

    def test_sidebar_account_says_name_and_link_like_the_pc(self):
        tr = lambda s: s
        self.assertEqual(N.sidebar_account("Meu Mac", "Meu PC", True, tr), ("Meu Mac", "Linked to Meu PC"))
        self.assertEqual(N.sidebar_account("Meu Mac", "Meu PC", False, tr), ("Meu Mac", "Not linked"))
        self.assertEqual(N.sidebar_account("Meu Mac", "", True, tr), ("Meu Mac", "Not linked"))
        self.assertEqual(N.sidebar_account("", "Meu PC", True, tr)[0], "Mac")
        self.assertNotIn("WindowsOS", N.sidebar_account("Meu Mac", "Meu PC", True, tr))

    def test_sharing_row_follows_the_flag(self):
        rows = N.overview_page_rows([], "Meu Mac", "Aqui", sharing=True)
        hero = rows[0][1]
        self.assertEqual([(l["kind"], l.get("on")) for l in hero][1], ("switch", True))
        off = N.overview_page_rows([], "Meu Mac", "Aqui", sharing=False)[0][1]
        self.assertIs(off[1]["on"], False)
        none = N.overview_page_rows([], "Meu Mac", "Aqui")[0][1]
        self.assertEqual([l["kind"] for l in none], ["header"])  # controle: sem estado, sem switch

    def test_wiring_in_the_app(self):
        import ast
        src, _tree, funcs, _panel = VisaoGeralLigada._src()
        rows = ast.get_source_segment(src, funcs["_overview_rows"])
        self.assertIn("sharing=not self.controller.crossing_paused", rows)
        sharing = ast.get_source_segment(src, funcs["_nativo_sharing"])
        self.assertIn("self.togglePause_", sharing)
        # Item 1: fundo da janela Nativa = cor de janela do sistema (segue o NSAppearance).
        self.assertIn("NSColor.windowBackgroundColor() if self.nativo", src)
        # Iter 28: as camadas de fundo levam textBackgroundColor (mockup "win" #ffffff/#1c1c1c) só no Nativo,
        # pintadas na criação e a cada troca de tema; controle positivo: sem Nativo a lista é vazia.
        self.assertIn("self._nativo_ground_layers = (content.layer(), top.layer()) if self.nativo else ()", src)
        paint = ast.get_source_segment(src, funcs["_paint_nativo_ground"])
        self.assertIn("NSColor.textBackgroundColor()", paint)
        self.assertIn("if not layers:\n            return", paint)
        self.assertIn("self._paint_nativo_ground()", ast.get_source_segment(src, funcs["_apply_appearance"]))
        # Item 4: o refresh do Nativo escreve o cabeçalho pelo sidebar_account.
        self.assertIn("self.sidebar.set_account(*nativo_mac.sidebar_account(", ast.get_source_segment(src, funcs["refresh"]))
        # Item 5: a lateral Nativa é sidebar_pages; o menu Ver continua view_pages (todas).
        self.assertIn("nativo_mac.sidebar_pages(nativo_mac.nativo_pages(pages.PAGES, self.nativo_actions))", src)
        self.assertIn("return nativo_mac.nativo_pages(pages.PAGES) if nativo_mac.enabled()",
                      ast.get_source_segment(src, funcs["view_pages"]))


class PaginaPermissoes(unittest.TestCase):
    """Permissões em cartões: mesma decisão do módulo antigo, linhas altas pela altura medida do texto."""

    def _src(self):
        from pathlib import Path
        return (Path(N.__file__).resolve().parent / "kvm_bridge_app.py").read_text(encoding="utf-8")

    def test_capture_status_matches_old_refresh(self):
        # As 5 saídas do refresh antigo, na mesma ordem de precedência.
        self.assertEqual(N.capture_status(True, True, False, True)[2], "amber")  # dadas depois de abrir
        self.assertEqual(N.capture_status(True, True, True, True)[0], "Input capture ready.")
        self.assertEqual(N.capture_status(True, True, True, False, "boom"),
                         ("Retrying input capture… {detail}", "boom", "fault"))
        self.assertEqual(N.capture_status(True, True, True, False)[0], "Retrying input capture…")
        self.assertEqual(N.capture_status(False, True, True, False)[2], "ink_2")
        src = self._src()
        for t in (N.capture_status(True, True, False, True), N.capture_status(True, True, True, True),
                  N.capture_status(True, True, True, False, "x"), N.capture_status(True, True, True, False),
                  N.capture_status(False, False, True, False)):
            self.assertIn(t[0].split("{")[0][:40], src)  # mesma mensagem (já traduzida) do módulo antigo

    def test_grant_only_when_missing_and_relaunch_only_when_due(self):
        page = N.permissions_page_rows(True, False, True, False)
        grants = page[0][1]
        self.assertEqual([g["button"] for g in grants], [None, "Grant"])
        self.assertEqual([g["status"] for g in grants], ["Granted", "Required"])
        self.assertEqual(page[1][2], ())
        self.assertEqual(N.permissions_page_rows(True, True, False, False)[1][2], ("Relaunch BackOS",))
        noted = N.permissions_page_rows(True, True, True, True, note="Quit BackOS and start it again.")[1][1][0]
        self.assertEqual((noted["label"], noted["dot"]), ("Quit BackOS and start it again.", "systemOrange"))
        blocks = N.permissions_blocks(page)
        self.assertEqual(blocks[0].rows[0].control, (0, 0))  # concedida: sem botão morto
        self.assertEqual(blocks[0].rows[1].control, N.GRANT_BUTTON)

    def test_heights_follow_measured_text_and_pass_audit(self):
        for access, listening in ((False, False), (True, True)):
            page = N.permissions_page_rows(access, listening, False, False)
            widths = N.permissions_text_widths(W - L.SIDEBAR_WIDTH, page)
            self.assertEqual(set(widths), {(0, 0), (0, 1), (1, 0), (2, 0)})
            self.assertTrue(all(w > 200 for w in widths.values()), widths)
            # Texto de 3 linhas de 14 = 42: 12 + 16 + 2 + 42 + 4 + 14 + 12 = 102 -> 104.
            heights = {k: 42 for k in widths}
            blocks = N.permissions_blocks(page, heights)
            self.assertEqual(L.row_height(blocks[0].rows[0]), 104)
            self.assertEqual(L.row_height(blocks[1].rows[0]), 68)  # 42 + 24 = 66 -> 68
            self.assertEqual(L.row_height(N.permissions_blocks(page)[2].rows[0]), 40)  # 1 linha: mínimo 40
            self.assertTrue(N.audit_window(N.layout_ids(W - L.SIDEBAR_WIDTH, blocks), W).ok)

    def test_text_fits_inside_row(self):
        page = N.permissions_page_rows(False, False, True, False)
        heights = {(0, 0): 28, (0, 1): 28, (1, 0): 48, (2, 0): 32}
        blocks = N.permissions_blocks(page, heights)
        for b, block in enumerate(L.form_layout(W - L.SIDEBAR_WIDTH, blocks)):
            for r, row in enumerate(block.rows):
                line = page[b][1][r]
                x, y, w, h = N.permission_text_frame(row, line)
                self.assertGreaterEqual(h, heights[(b, r)], (b, r))
                self.assertLessEqual(x + w, row.frame[0] + row.frame[2] - L.CARD_TEXT_INSET)
                if row.control:
                    self.assertLessEqual(x + w, row.control[0] - L.ROW_ICON_GAP)
                    self.assertEqual(row.control[1], row.frame[1] + L.ROW_TOP_PAD)  # alto: pelo topo
        # Controle positivo: texto maior que a medida que a linha recebeu não cabe.
        small = N.permissions_blocks(page, {(0, 0): 14})
        row = L.form_layout(W - L.SIDEBAR_WIDTH, small)[0].rows[0]
        self.assertLess(N.permission_text_frame(row, page[0][1][0])[3], 28)

    def test_targets_hold_no_strong_self(self):
        import ast
        from pathlib import Path
        tree = ast.parse(Path(N.__file__).read_text(encoding="utf-8"))
        cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "NativePermissionsPage")
        lambdas = [n for n in ast.walk(cls) if isinstance(n, ast.Lambda)]
        self.assertTrue(lambdas)
        for lam in lambdas:
            self.assertNotIn("self", {n.id for n in ast.walk(lam.body) if isinstance(n, ast.Name)}, lam.lineno)

    def test_wired_in_window(self):
        import ast
        src = self._src()
        funcs = {f.name: f for f in ast.walk(ast.parse(src)) if isinstance(f, ast.FunctionDef)}
        call = next(n for n in ast.walk(funcs["_layout_permissions_page"]) if isinstance(n, ast.Call)
                    and getattr(n.func, "attr", None) == "NativePermissionsPage")
        self.assertEqual({k.arg: ast.unparse(k.value) for k in call.keywords},
                         {"on_grant": "self._nativo_grant", "on_relaunch": "self._nativo_relaunch"})
        grant = ast.get_source_segment(src, funcs["_nativo_grant"])
        self.assertIn("self.requestAccessibility_", grant)
        self.assertIn("self.requestInputMonitoring_", grant)
        # Revisão: a ação sai do clique (callAfter) e, sem .app, o recado vai para o cartão novo.
        self.assertIn("AppHelper.callAfter(self.requestAccessibility_", grant)
        relaunch = ast.get_source_segment(src, funcs["_nativo_relaunch"])
        self.assertIn("AppHelper.callAfter(self.relaunch_, None)", relaunch)
        self.assertIn('self._permissions_note = N_("Quit BackOS and start it again.")', relaunch)
        self.assertIn('note=getattr(self, "_permissions_note", None)', ast.get_source_segment(src, funcs["_permissions_rows"]))
        layout = ast.get_source_segment(src, funcs["_layout_permissions_page"])
        self.assertLess(layout.index("NativePermissionsPage("), layout.index("self._permissions_key = key"))
        self.assertIn("self._relayout_permissions()", ast.get_source_segment(src, funcs["refresh"]))
        self.assertIn('self.nativo and self.page == "permissions"', ast.get_source_segment(src, funcs["windowDidResize_"]))
        self.assertIn('self.pages["permissions"] = scroll', src)


class Rodada1345Item2(unittest.TestCase):
    """Item 2: a Visão Geral Nativa é só o mockup; os módulos antigos mudam de página, não somem."""

    def _src(self):
        import ast
        from pathlib import Path
        src = (Path(N.__file__).resolve().parent / "kvm_bridge_app.py").read_text(encoding="utf-8")
        funcs = {f.name: f for f in ast.walk(ast.parse(src)) if isinstance(f, ast.FunctionDef)}
        return src, funcs, ast

    def test_relocation_is_nativo_only_and_keeps_every_module(self):
        mods = [("connection", "dock"), ("connection", "link"), ("keyboard", "send"), ("connection", "same")]
        moved = N.relocated_overview_modules(mods, True)
        self.assertEqual(moved, {"connection": ["dock", "link", "same"], "keyboard": ["send"]})
        self.assertEqual(sorted(m for ms in moved.values() for m in ms), sorted(m for _t, m in mods))
        # Controle positivo: sem o Nativo nada muda de página (a pilha antiga inteira na Visão Geral).
        self.assertEqual(N.relocated_overview_modules(mods, False), {})

    def test_overview_page_adds_old_modules_only_without_nativo_and_pages_take_them(self):
        src, funcs, ast = self._src()
        page = ast.get_source_segment(src, funcs["_overview_page"])
        for name in ("_dock_module", "_status_module", "_keyboard_module", "_same_module", "_login_module",
                     "_updates_module"):
            self.assertIn(f"self.{name}()", page)  # todos seguem construídos
        self.assertIn('("keyboard", self._keyboard_module())', page)
        self.assertIn('("connection", self._status_module())', page)
        self.assertIn("if target not in self._nativo_relocated", page)
        self.assertIn("self._nativo_relocated = nativo_mac.relocated_overview_modules(modules, self.nativo)", page)
        # O loop de páginas os acrescenta depois do builder (overview vem antes em pages.PAGES).
        self.assertIn('getattr(self, "_nativo_relocated", {}).get(key, ())', src)
        import re
        from pathlib import Path
        pages_src = (Path(N.__file__).resolve().parent / "pages.py").read_text(encoding="utf-8")  # pages puxa nacl
        keys = re.findall(r'^    \("(\w+)", N_\(', pages_src.split("PAGES = (", 1)[1], re.M)
        self.assertLess(keys.index("overview"), min(keys.index("keyboard"), keys.index("connection")))

    def test_computers_card_has_pc_actions_and_no_address(self):
        rows = PaginaVisaoGeral._rows(None)[:1]  # machines puxa nacl, ausente no PC: linha sintética
        page = N.overview_page_rows(rows, "Meu Mac", "x")
        title, lines, buttons = page[1]
        self.assertEqual((title, buttons), ("Computers", ("Pair Nearby…", "Enter Code…")))
        self.assertEqual(N.PAIR_ACTION_CALL["Pair Nearby…"], ("on_nearby", "primary"))
        self.assertEqual(N.PAIR_ACTION_CALL["Enter Code…"], ("on_pair", "secondary"))
        self.assertEqual(lines[0]["subtitle"], "Windows")
        # Controle positivo: o endereço estava na Row e não chega à linha.
        self.assertIn("10.0.0.5", rows[0].address)
        self.assertNotIn("10.0.0.5", repr(page))
        _src, funcs, ast = self._src()
        nearby = ast.get_source_segment(_src, funcs["_nativo_nearby"])
        self.assertIn("self.panel.pair_nearby()", nearby)

    def test_two_buttons_fit_inside_card_right_to_left(self):
        page = N.overview_page_rows([], "Meu Mac", "x")
        block = L.form_layout(W - L.SIDEBAR_WIDTH, N.overview_blocks(page))[1]
        (x1, y1, w1, h1), (x2, _y2, w2, _h2) = block.buttons
        card = block.card
        self.assertEqual(x1 + w1, card[0] + card[2] - L.CARD_TEXT_INSET)  # direita = cartão − 12
        self.assertEqual(x1 - (x2 + w2), L.BUTTON_GAP)                     # 8 entre botões
        self.assertEqual((w1, w2, h1), (132, 116, L.BUTTON_HEIGHT))


class Rodada1345Item2Lado(unittest.TestCase):
    """Item 2 (resto): subtítulo "sistema · lado" do mockup ("Windows 11 · à esquerda deste Mac")."""

    def _rows(self):
        return PaginaVisaoGeral._rows(None)

    def test_side_from_settings_goes_after_system(self):
        rows = self._rows()
        sides = N.peer_sides({"peers": [{"token": "t1", "side": "left"}, {"token": "t2", "side": "top"},
                                        {"token": "t3", "side": "nowhere"}, {"side": "right"}]})
        self.assertEqual(sides, {"t1": "left", "t2": "top"})  # lado inválido e sem token ficam de fora
        lines = N.overview_page_rows(rows, "Meu Mac", "x", sides=sides)[1][1]
        self.assertEqual([l["subtitle"] for l in lines],
                         ["Windows · to the left of this Mac", "Mac · above this Mac", "iPhone"])
        # Controle positivo: sem `sides` (ou sem lado salvo) sai só o sistema, como antes.
        self.assertEqual([l["subtitle"] for l in N.overview_page_rows(rows, "Meu Mac", "x")[1][1]],
                         ["Windows", "Mac", "iPhone"])
        self.assertEqual(N.peer_sides({}), {})

    def test_side_words_are_translated_in_pt(self):
        from core import i18n
        try:
            i18n.install("pt")
            line = N.overview_page_rows(self._rows()[:1], "Meu Mac", "x", sides={"t1": "left"})[1][1][0]
            self.assertEqual(line["subtitle"], "Windows · à esquerda deste Mac")
            self.assertEqual({k: i18n.tr(v) for k, v in N.SIDE_WORDS.items()},
                             {"left": "à esquerda deste Mac", "right": "à direita deste Mac",
                              "top": "acima deste Mac", "bottom": "abaixo deste Mac"})
        finally:
            i18n.install("en")

    def test_app_passes_sides_from_settings(self):
        import ast
        from pathlib import Path
        src = (Path(N.__file__).resolve().parent / "kvm_bridge_app.py").read_text(encoding="utf-8")
        fn = next(f for f in ast.walk(ast.parse(src)) if isinstance(f, ast.FunctionDef) and f.name == "_overview_rows")
        body = ast.get_source_segment(src, fn)
        self.assertIn("sides=nativo_mac.peer_sides(self.settings_store.current())", body)


if __name__ == "__main__":
    unittest.main()
