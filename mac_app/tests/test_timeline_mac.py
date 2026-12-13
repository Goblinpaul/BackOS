import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nativo_layout as L
import timeline_mac as T
from core import timeline_model as tm

try:
    import AppKit
except ImportError:
    AppKit = None

SCREENS = ((1440, 900), (1920, 1080), (1280, 800))
NOW = datetime(2026, 11, 22, 10, 0)


def wins(n):
    return [tm.WindowItem(f"w{i}", f"Janela {i}", "App", "mac") for i in range(n)]


def caps(n):
    return [tm.CaptureItem(f"c{i}", f"/c/{i}.png", "print", datetime(2026, 11, 22, 9, i), "mac") for i in range(n)]


class PureTests(unittest.TestCase):
    def test_frames_match_layout(self):
        for screen in SCREENS:
            f = T.overlay_frames(screen, 6)
            lay = L.timeline_layout(screen, 6)
            self.assertEqual(f["thumbs"], lay.thumbs)
            self.assertEqual(f["panel"], lay.panel)
            self.assertEqual(f["captures"], lay.captures)
            self.assertEqual(f["shortcut_bar"], lay.shortcut_bar)
            self.assertEqual(len(f["thumbs"]), min(6, lay.capacity))

    def test_grid_centered_exactly(self):
        for screen in SCREENS:
            g = T.overlay_frames(screen, 6)["grid"]
            self.assertEqual(g[0], screen[0] - (g[0] + g[2]))

    def test_header_and_title_at_first_thumb_x(self):
        for screen in SCREENS:
            f = T.overlay_frames(screen, 6)
            self.assertEqual(f["header"][0], f["thumbs"][0][0])
            self.assertEqual(f["title"][0], f["thumbs"][0][0])
            self.assertEqual(f["panel_header"][0], f["thumbs"][0][0])

    def test_thumb_size_and_controls_inside_top_bar(self):
        f = T.overlay_frames((1440, 900), 6)
        self.assertTrue(all((t[2], t[3]) == L.THUMB_SIZE for t in f["thumbs"]))
        bar = f["layout"].top_bar
        for key in ("segmented", "search"):
            r = f[key]
            self.assertGreaterEqual(r[0], bar[0])
            self.assertLessEqual(r[0] + r[2], bar[0] + bar[2])
            self.assertGreaterEqual(r[1], bar[1])
            self.assertLessEqual(r[1] + r[3], bar[1] + bar[3])
        self.assertLess(f["segmented"][0] + f["segmented"][2], f["search"][0])

    def test_cover_source_rect_top_anchored(self):
        x, y, w, h = T.cover_source_rect((1000, 1000), (360, 225))
        self.assertEqual((x, y, w), (0.0, 0.0, 1000.0))
        self.assertAlmostEqual(h, 625.0)
        x, y, w, h = T.cover_source_rect((1600, 900), (360, 225))
        self.assertEqual(y, 0.0)
        self.assertAlmostEqual(w / h, 360 / 225)
        self.assertAlmostEqual(x, (1600 - w) / 2)

    def test_split_items_and_nav_no_wrap(self):
        state = T.build_state(wins(3), caps(2), NOW)
        w, c = T.split_items(state)
        self.assertEqual((len(w), len(c)), (3, 2))
        self.assertEqual(state.selected, w[0])
        state.handle_key("left")
        self.assertEqual(state.selected, w[0])
        for _ in range(10):
            state.handle_key("tab")
        self.assertEqual(state.selected, c[-1])
        self.assertEqual(state.handle_key("enter"), "open_editor")

    def test_filter_segments(self):
        self.assertEqual(T.CHIP_BY_SEGMENT, (tm.CHIP_ALL, tm.CHIP_WINDOWS, tm.CHIP_CAPTURES))
        state = T.build_state(wins(3), caps(2), NOW)
        state.refilter(tm.CHIP_CAPTURES, "")
        w, c = T.split_items(state)
        self.assertEqual((len(w), len(c)), (0, 2))

    def test_escape_closes(self):
        self.assertEqual(T.KEYCODES[53], "escape")
        self.assertEqual(T.build_state(wins(1), [], NOW).handle_key("escape"), "close")


def _tr_pt(s):
    return {"{n} on this Mac": "{n} neste Mac", "{n} on {name}": "{n} em {name}", "PC": "PC",
            "Today": "Hoje", "Yesterday": "Ontem", "Text": "Texto"}.get(s, s)


class MockupTextTests(unittest.TestCase):
    """Rodada 13:45, item 6: contagem, selo de origem, hora/tipo e cabecalho Hoje/Ontem."""

    def mixed(self):
        return wins(3) + [tm.WindowItem(f"p{i}", f"Planilha {i}", "Excel", "pc") for i in range(2)]

    def test_count_subtitle_like_mockup(self):
        self.assertEqual(T.windows_subtitle(self.mixed(), _tr_pt, "Meu PC"), "· 3 neste Mac, 2 em Meu PC")
        # controle positivo: so janelas deste Mac -> sem a parte da outra maquina
        self.assertEqual(T.windows_subtitle(wins(3), _tr_pt, "Meu PC"), "· 3 neste Mac")
        # sem nome da maquina ligada: o generico
        self.assertEqual(T.windows_subtitle(self.mixed(), _tr_pt), "· 3 neste Mac, 2 em PC")

    def test_badge_only_on_other_machine(self):
        badges = [T.origin_badge(i, _tr_pt, "Meu PC") for i in self.mixed()]
        self.assertEqual(badges, [None, None, None, "Meu PC", "Meu PC"])

    def test_capture_tag_time_kind_origin(self):
        t = datetime(2026, 11, 22, 14, 32)
        plain = tm.CaptureItem("a", "/a.png", "print", t, "mac")
        text = tm.CaptureItem("b", "/b.png", "ocr", t, "mac")
        remote = tm.CaptureItem("c", "/c.png", "recorte", t, "pc")
        self.assertEqual(T.capture_tag(plain, _tr_pt, "Meu PC"), "14:32")
        self.assertEqual(T.capture_tag(text, _tr_pt, "Meu PC"), "14:32 · Texto")
        self.assertEqual(T.capture_tag(remote, _tr_pt, "Meu PC"), "14:32 · Meu PC")

    def test_panel_header_today_and_yesterday_count(self):
        today = caps(2)
        yesterday = [tm.CaptureItem(f"y{i}", f"/y/{i}.png", "print", datetime(2026, 11, 21, 9, i), "mac")
                     for i in range(12)]
        self.assertEqual(T.panel_header(T.build_state(wins(1), today + yesterday, NOW), _tr_pt), ("Hoje", "Ontem · 12"))
        # uma faixa so: a contagem dela; nenhuma: vazio
        self.assertEqual(T.panel_header(T.build_state(wins(1), today, NOW), _tr_pt), ("Hoje", "2"))
        self.assertEqual(T.panel_header(T.build_state(wins(1), [], NOW), _tr_pt), ("", ""))
        # dia mais antigo: a data ISO da faixa
        old = [tm.CaptureItem("o", "/o.png", "print", datetime(2026, 11, 18, 9, 0), "mac")]
        self.assertEqual(T.panel_header(T.build_state([], old, NOW), _tr_pt), ("2026-11-18", "1"))

    def test_strings_are_marked_for_translation(self):
        src = (Path(__file__).resolve().parents[1] / "timeline_mac.py").read_text(encoding="utf-8")
        for s in ("{n} on this Mac", "{n} on {name}", "PC", "Open windows"):
            self.assertIn(f'tr("{s}")', src)
        for s in ("Today", "Yesterday", "Text"):
            self.assertIn(f'N_("{s}")', src)


@unittest.skipUnless(AppKit is not None, "AppKit so no Mac")
class AppKitTests(unittest.TestCase):
    def make(self, n_win=6, n_cap=4, thumb=None, **kw):
        log = {"act": [], "close": 0}
        ov = T.TimelineOverlay((1440, 900), wins(n_win), caps(n_cap), thumb or (lambda i: None),
                               lambda s: s, lambda c, s: s, lambda i: log["act"].append(i),
                               lambda: log.__setitem__("close", log["close"] + 1), now=NOW)
        return ov, log

    def test_builds_and_card_frames(self):
        ov, _ = self.make()
        f = ov.frames
        found = [v for v in ov.content.subviews() if v.accessibilityIdentifier() == "beamer.timeline.panel"]
        self.assertEqual(len(found), 1)
        fr = found[0].frame()
        self.assertEqual((fr.origin.x, fr.origin.y), (f["panel"][0], f["panel"][1]))
        cards = [v for v in ov.content.subviews() if v.accessibilityIdentifier() == "beamer.thumb-no-permission"]
        self.assertEqual(len(cards), 6)
        self.assertEqual(cards[0].frame().origin.x, f["thumbs"][0][0])

    def test_image_card_and_selection_ring(self):
        img = AppKit.NSImage.alloc().initWithSize_((800, 600))
        ov, _ = self.make(thumb=lambda i: img)
        ids = [v.accessibilityIdentifier() for v in ov.content.subviews()]
        self.assertEqual(ids.count("beamer.timeline.thumb"), 6)
        self.assertEqual(ids.count("beamer.timeline.selection"), 1)

    def test_keys_navigate_activate_close(self):
        ov, log = self.make()
        first = ov.state.selected
        self.assertIsNotNone(first)
        ov.state.handle_key("tab")
        self.assertNotEqual(ov.state.selected, first)
        ov._filter_changed(2)
        self.assertEqual(ov.state.chip, tm.CHIP_CAPTURES)
        ov._search_changed("zzz")
        self.assertIsNone(ov.state.selected)

    def _click_ui(self):
        from core.window_switcher import Window
        AppKit.NSApplication.sharedApplication()
        ui = T.TimelineSwitcherUI(mock.Mock(), schedule=lambda f, *a: f(*a), tr=lambda s: s,
                                  trc=lambda c, s: s)
        chosen, focused = [], []
        ui.on_choose = chosen.append
        w = [Window(wid=900 + i, pid=1, app="Notas", title=f"Lista {i}") for i in range(3)]
        return ui, w, chosen, focused

    def test_click_mode_real_panel(self):
        ui, w, chosen, focused = self._click_ui()
        ui.open_click(w, focused.append)
        panel = ui._panel
        self.assertIsInstance(panel, T.TimelineKeyPanel)
        self.assertTrue(panel.canBecomeKeyWindow())
        self.assertFalse(panel.styleMask() & AppKit.NSWindowStyleMaskNonactivatingPanel)
        self.assertTrue(panel.hidesOnDeactivate())
        self.assertTrue(ui.click_open)
        # Return foca a selecionada (a 1a) e fecha
        ui._overlay.on_activate(ui._overlay.state.selected)
        self.assertEqual(focused, [w[0]])
        self.assertEqual(chosen, [])
        self.assertIsNone(ui._panel)
        # esc fecha
        ui.open_click(w, focused.append)
        ui._overlay.on_close()
        self.assertIsNone(ui._panel)
        # clique fora das miniaturas fecha; numa miniatura foca aquela
        ui.open_click(w, focused.append)
        ui._overlay.click_at((1, 1))
        self.assertIsNone(ui._panel)
        ui.open_click(w, focused.append)
        t = ui._overlay.frames["thumbs"][2]
        ui._overlay.click_at((t[0] + 5, t[1] + 5))
        self.assertEqual(focused[-1], w[2])
        self.assertIsNone(ui._panel)

    def test_key_mode_panel_unchanged(self):
        # controle: pela tecla segue o painel nao ativante, que nao vira chave nem fecha no clique fora
        ui, w, chosen, focused = self._click_ui()
        ui.show(w, 1)
        panel = ui._panel
        self.assertNotIsInstance(panel, T.TimelineKeyPanel)
        self.assertTrue(panel.styleMask() & AppKit.NSWindowStyleMaskNonactivatingPanel)
        self.assertFalse(ui.click_open)
        ui._overlay.click_at((1, 1))
        self.assertIs(ui._panel, panel)
        ui.hide()
        self.assertIsNone(ui._panel)


class SwitcherWiringTests(unittest.TestCase):
    def test_windows_to_items(self):
        from core.window_switcher import Window
        items = T.windows_to_items([Window(wid=7, pid=1, app="Notas", title="Lista"),
                                    Window(wid=8, pid=2, app="Terminal", title="Terminal")])
        self.assertEqual(items[0], tm.WindowItem("7", "Notas — Lista", "Notas", "mac"))
        self.assertEqual(items[1], tm.WindowItem("8", "Terminal", "Terminal", "mac"))

    def test_class_by_env(self):
        import window_switcher_mac
        self.assertIs(T.switcher_class({}), T.TimelineSwitcherUI)   # BackOS: sem env, a nova
        self.assertIs(T.switcher_class({"BEAMER_NATIVO": "0"}), window_switcher_mac.WindowSwitcherUI)
        self.assertIs(T.switcher_class({"BEAMER_NATIVO": "1"}), T.TimelineSwitcherUI)

    def test_same_interface(self):
        import window_switcher_mac
        for name in ("show", "select", "hide", "on_choose", "thumbnails"):
            self.assertTrue(hasattr(T.TimelineSwitcherUI(None), name) or name == "on_choose")
        ui = T.TimelineSwitcherUI(None)
        self.assertTrue(hasattr(ui, "on_choose"))
        self.assertTrue(callable(window_switcher_mac.WindowSwitcherUI.show))

    def test_show_select_hide_schedule_through_injected_scheduler(self):
        calls = []
        ui = T.TimelineSwitcherUI(None, schedule=lambda f, *a: calls.append((f.__name__, a)))
        ui.show([1, 2], 1)
        ui.select(0)
        ui.hide()
        self.assertEqual([c[0] for c in calls], ["_show", "_select", "_hide"])
        self.assertEqual(calls[0][1], ([1, 2], 1))

    def test_click_mode_schedules_show_with_focus(self):
        calls = []
        ui = T.TimelineSwitcherUI(None, schedule=lambda f, *a: calls.append((f.__name__, a)))
        focus = object()
        self.assertFalse(ui.click_open)
        ui.open_click([1, 2], focus)
        self.assertEqual(calls, [("_show", ([1, 2], 0, focus))])

    def test_click_mode_choose_focuses_and_closes(self):
        from core.window_switcher import Window
        ui = T.TimelineSwitcherUI(mock.Mock(), schedule=lambda f, *a: None)
        chosen, focused = [], []
        ui.on_choose = chosen.append
        w = [Window(wid=7, pid=1, app="Notas", title="Lista"), Window(wid=8, pid=2, app="Terminal", title="T")]
        ui._windows, ui._click_focus = list(w), focused.append
        self.assertTrue(ui.click_open)
        ui._activated(T.windows_to_items([w[1]])[0])
        self.assertEqual(focused, [w[1]])
        self.assertEqual(chosen, [])          # o SwitcherInjector nao entra no modo clique
        self.assertFalse(ui.click_open)        # e a tela fecha
        # controle: pela tecla (sem focus) a escolha vai ao on_choose e a tela nao se fecha sozinha
        ui._windows = list(w)
        ui._activated(T.windows_to_items([w[0]])[0])
        self.assertEqual(chosen, [0])
        self.assertEqual(ui._windows, w)

    def test_click_mode_esc_closes_key_mode_does_not(self):
        ui = T.TimelineSwitcherUI(mock.Mock(), schedule=lambda f, *a: None)
        ui._windows = [1]
        ui._closed()
        self.assertEqual(ui._windows, [1])     # pela tecla quem fecha e o SwitcherInjector
        ui._click_focus = lambda w: None
        ui._closed()
        self.assertEqual(ui._windows, [])
        self.assertFalse(ui.click_open)

    def test_windows_input_opens_click_mode(self):
        try:
            import windows_input
        except ImportError as e:  # PC sem nacl/AppKit: roda no Mac
            self.skipTest(f"windows_input nao importa aqui: {e}")
        fake = mock.Mock(spec=["_switcher_ui", "_windows", "_logger"])
        fake._switcher_ui = mock.Mock(spec=["open_click"])
        fake._windows = mock.Mock()
        fake._windows.list.return_value = ["a", "b"]
        self.assertTrue(windows_input.WindowsInput.open_windows_screen(fake))
        fake._switcher_ui.open_click.assert_called_once_with(["a", "b"], fake._windows.focus)
        fake._switcher_ui = mock.Mock(spec=["show", "select", "hide"])   # alternador antigo: sem a tela
        self.assertFalse(windows_input.WindowsInput.open_windows_screen(fake))

    def test_paging_and_click_hit(self):
        wins = wins_n = [tm.WindowItem(f"w{i}", "x", "a", "mac") for i in range(8)]
        self.assertEqual(T.page_start(wins_n, wins[7], (1440, 900)), 6)
        self.assertEqual(T.page_start(wins_n, wins[5], (1440, 900)), 0)
        thumbs = T.overlay_frames((1440, 900), 6)["thumbs"]
        t = thumbs[4]
        self.assertEqual(T.item_at((t[0] + 5, t[1] + 5), wins[:6], thumbs), wins[4])
        self.assertIsNone(T.item_at((0, 0), wins[:6], thumbs))

    def test_select_item(self):
        state = T.build_state(wins(3), [], NOW)
        target = tm.WindowItem("w2", "Janela 2", "App", "mac")
        self.assertTrue(T.select_item(state, target))
        self.assertEqual(state.selected, target)
        self.assertFalse(T.select_item(state, tm.WindowItem("zz", "", "", "mac")))


if __name__ == "__main__":
    unittest.main()
