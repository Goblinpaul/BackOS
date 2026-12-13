import datetime
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import capture_mac


class SelectionTests(unittest.TestCase):
    def test_either_drag_direction_gives_the_same_rectangle(self):
        self.assertEqual(capture_mac.selection_rect((10, 50), (40, 20)), (10, 20, 30, 30))
        self.assertEqual(capture_mac.selection_rect((40, 20), (10, 50)), (10, 20, 30, 30))


class HitTestTests(unittest.TestCase):
    SELECTION = (100, 100, 200, 100)  # x 100..300, y 100..200, north is up

    def test_corners_sides_inside_outside(self):
        hit = lambda x, y: capture_mac.hit_test(self.SELECTION, (x, y))
        self.assertEqual(hit(100, 200), "nw")
        self.assertEqual(hit(303, 97), "se")
        self.assertEqual(hit(200, 204), "n")
        self.assertEqual(hit(96, 150), "w")
        self.assertEqual(hit(200, 150), "inside")
        self.assertIsNone(hit(200, 220))
        self.assertIsNone(hit(50, 150))

    def test_on_a_thin_selection_the_nearer_side_wins(self):
        thin = (100, 100, 4, 100)
        self.assertEqual(capture_mac.hit_test(thin, (101, 150)), "w")
        self.assertEqual(capture_mac.hit_test(thin, (103.5, 150)), "e")


class AdjustSelectionTests(unittest.TestCase):
    BOUNDS = (1000, 500)

    def test_moving_keeps_the_size_and_stops_at_the_edge(self):
        moved = capture_mac.adjust_selection((100, 100, 200, 100), "inside", (150, 150), (2000, 120), self.BOUNDS)
        self.assertEqual(moved, (800, 70, 200, 100))

    def test_a_corner_moves_its_two_sides_only(self):
        self.assertEqual(capture_mac.adjust_selection((100, 100, 200, 100), "ne", (300, 200), (350, 260), self.BOUNDS),
                         (100, 100, 250, 160))

    def test_dragging_a_side_past_the_other_flips(self):
        self.assertEqual(capture_mac.adjust_selection((100, 100, 200, 100), "w", (100, 150), (400, 150), self.BOUNDS),
                         (300, 100, 100, 100))


class ToolbarOriginTests(unittest.TestCase):
    def test_below_with_right_edges_lined_up(self):
        self.assertEqual(capture_mac.toolbar_origin((300, 200, 200, 100), (120, 40), (1000, 500)), (380, 152))

    def test_above_when_no_room_below_and_inside_when_neither(self):
        self.assertEqual(capture_mac.toolbar_origin((300, 10, 200, 100), (120, 40), (1000, 500)), (380, 118))
        self.assertEqual(capture_mac.toolbar_origin((0, 0, 1000, 500), (120, 40), (1000, 500)), (880, 8))

    def test_never_off_the_left_edge(self):
        self.assertEqual(capture_mac.toolbar_origin((0, 200, 50, 50), (120, 40), (1000, 500))[0], 0)


class PixelCropTests(unittest.TestCase):
    def test_retina_selection_flips_to_top_left_pixels(self):
        # 100x50 pt view, 2x image. A 10x10 pt box 5 pt from the left and 5 pt from the bottom
        # sits 35 pt from the top: 70 px down, 10 px in, 20 px square.
        self.assertEqual(capture_mac.pixel_crop((5, 5, 10, 10), (100, 50), (200, 100)), (10, 70, 20, 20))

    def test_whole_view_is_whole_image(self):
        self.assertEqual(capture_mac.pixel_crop((0, 0, 1440, 900), (1440, 900), (2880, 1800)), (0, 0, 2880, 1800))

    def test_a_click_is_not_a_selection(self):
        self.assertIsNone(capture_mac.pixel_crop((5, 5, 1, 40), (100, 50), (200, 100)))
        self.assertIsNone(capture_mac.pixel_crop((5, 5, 40, 2.9), (100, 50), (200, 100)))

    def test_selection_past_the_edge_is_clamped(self):
        self.assertEqual(capture_mac.pixel_crop((90, -10, 30, 30), (100, 50), (100, 50)), (90, 30, 10, 20))


class MatchScreensTests(unittest.TestCase):
    def test_same_order_and_sizes_pair_in_order(self):
        screens = [(1, (2880, 1800)), (2, (1920, 1080))]
        images = [("a", (2880, 1800)), ("b", (1920, 1080))]
        self.assertEqual(capture_mac.match_screens(screens, images), {1: "a", 2: "b"})

    def test_swapped_order_is_matched_by_size(self):
        screens = [(1, (2880, 1800)), (2, (1920, 1080))]
        images = [("b", (1920, 1080)), ("a", (2880, 1800))]
        self.assertEqual(capture_mac.match_screens(screens, images), {1: "a", 2: "b"})

    def test_a_screen_without_a_frame_of_its_size_is_left_out(self):
        self.assertEqual(capture_mac.match_screens([(1, (100, 100))], [("a", (50, 50))]), {})


class RunCaptureTests(unittest.TestCase):
    def test_one_silent_run_with_one_file_per_display(self):
        calls = []

        def run(command, **_kwargs):
            calls.append(command)
            for path in command[2:]:
                Path(path).write_bytes(b"png")
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory() as directory:
            paths = capture_mac.run_capture(directory, 2, run=run)
            self.assertEqual(len(paths), 2)
            self.assertEqual(calls, [[capture_mac.SCREENCAPTURE, "-x", *paths]])

    def test_no_permission_is_a_failure_not_an_empty_capture(self):
        # Without Screen Recording, screencapture exits 1 and writes nothing (macOS 27, Fase 1c passo 1).
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(capture_mac.run_capture(directory, 1, run=lambda *_a, **_k: SimpleNamespace(returncode=1)))

    def test_an_empty_file_is_a_failure(self):
        def run(command, **_kwargs):
            for path in command[2:]:
                Path(path).write_bytes(b"")
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(capture_mac.run_capture(directory, 1, run=run))

    def test_a_hung_screencapture_is_a_failure(self):
        def run(command, **_kwargs):
            raise subprocess.TimeoutExpired(command, 15)

        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(capture_mac.run_capture(directory, 1, run=run))


class ScheduleOnMainTests(unittest.TestCase):
    def test_a_given_schedule_receives_the_callback_and_does_not_run_it(self):
        posted, ran = [], []
        capture_mac.schedule_on_main(lambda: ran.append(1), schedule=posted.append)
        self.assertEqual(ran, [])
        self.assertEqual(len(posted), 1)
        posted[0]()
        self.assertEqual(ran, [1])

    def test_without_appkit_the_callback_runs_now(self):
        if capture_mac.AppKit is not None:
            self.skipTest("AppKit is present; this path is for tests off the Mac")
        ran = []
        capture_mac.schedule_on_main(lambda: ran.append(1))
        self.assertEqual(ran, [1])

    def test_grab_follow_up_keeps_the_paths_until_the_schedule_runs(self):
        """The worker must not call _grabbed itself: if the hop is dropped, the UI never opens."""
        posted, got = [], []

        def grabbed(screens, pointer, windows, paths):
            got.append((screens, pointer, windows, paths))

        def hop():
            capture_mac.schedule_on_main(
                lambda: grabbed("screens", "ptr", "wins", ["tela-1.png"]),
                schedule=posted.append,
            )

        hop()
        self.assertEqual(got, [])
        posted[0]()
        self.assertEqual(got, [("screens", "ptr", "wins", ["tela-1.png"])])


class WindowRectsTests(unittest.TestCase):
    # Main display 1440x900 at the origin; a second one, 1920x1080, to its right.
    MAIN, SIDE = (0, 0, 1440, 900), (1440, 0, 1920, 1080)

    def test_top_left_bounds_become_bottom_left_view_rects(self):
        windows = [{"layer": 0, "alpha": 1.0, "bounds": (100, 50, 400, 300)}]
        self.assertEqual(capture_mac.window_rects(windows, self.MAIN, 900), [(100, 550, 400, 300)])

    def test_other_display_and_clipping(self):
        windows = [{"layer": 0, "alpha": 1.0, "bounds": (1400, 100, 200, 200)}]
        self.assertEqual(capture_mac.window_rects(windows, self.MAIN, 900), [(1400, 600, 40, 200)])
        self.assertEqual(capture_mac.window_rects(windows, self.SIDE, 900), [(0, 600, 160, 200)])

    def test_menu_bar_hidden_and_tiny_windows_are_left_out(self):
        windows = [{"layer": 25, "alpha": 1.0, "bounds": (0, 0, 1440, 24)},
                   {"layer": 0, "alpha": 0.0, "bounds": (100, 100, 400, 300)},
                   {"layer": 0, "alpha": 1.0, "bounds": (100, 100, 20, 300)}]
        self.assertEqual(capture_mac.window_rects(windows, self.MAIN, 900), [])

    def test_the_front_window_wins(self):
        rects = [(100, 100, 100, 100), (0, 0, 500, 500)]
        self.assertEqual(capture_mac.window_at(rects, (150, 150)), (100, 100, 100, 100))
        self.assertEqual(capture_mac.window_at(rects, (300, 300)), (0, 0, 500, 500))
        self.assertIsNone(capture_mac.window_at(rects, (600, 600)))


class ModeBarAndSaveTests(unittest.TestCase):
    def test_mode_bar_is_centred_near_the_top(self):
        self.assertEqual(capture_mac.mode_bar_origin((200, 42), (1440, 900)), (620, 900 - 44 - 42))

    def test_a_taken_name_gets_a_number(self):
        now = datetime.datetime(2026, 11, 15, 9, 20, 31)
        taken = {"Capture 2026-11-15 09.20.31.png"}
        self.assertEqual(capture_mac.save_name("Capture", now, exists=lambda p: p in taken),
                         "Capture 2026-11-15 09.20.31 2.png")
        self.assertEqual(capture_mac.save_name("Capture", now, exists=lambda p: False),
                         "Capture 2026-11-15 09.20.31.png")


class BarEntryTests(unittest.TestCase):
    """Nativo: o OK da Marcação é o GlassButton primário (SPEC-NATIVO 22/11 06:25, mockup
    gen/mac.py:231); o legado (ícone + legenda) não muda."""
    BASE, ROW = 36.0, 54.0   # footer 30 + pad 6; linha de 54

    def test_legacy_entry_is_unchanged(self):
        self.assertEqual(capture_mac.bar_entry(6, self.BASE, self.ROW, 12), ((6, 36, 58, 54), 58))
        self.assertEqual(capture_mac.bar_entry(6, self.BASE, self.ROW, 70), ((6, 36, 88, 54), 88))

    def test_glass_ok_is_a_28_capsule_centred_on_the_row(self):
        frame, step = capture_mac.bar_entry(100, self.BASE, self.ROW, 20.4, glass=True)
        x, y, w, h = frame
        self.assertEqual(h, 28)
        self.assertEqual(w, 49)                  # 20,4 + 14 + 14, arredondado para cima
        self.assertEqual(x, 104)                 # 4 de respiro (margin-left do mockup)
        self.assertEqual(y + h / 2, self.BASE + self.ROW / 2)   # centro vertical da linha
        self.assertEqual(step, 4 + 49)

    def test_glass_width_follows_the_translated_text(self):
        short = capture_mac.bar_entry(0, 0, 54, 20, glass=True)[0][2]
        long = capture_mac.bar_entry(0, 0, 54, 64, glass=True)[0][2]
        self.assertEqual(long - short, 44)

    def test_only_the_ok_is_glass(self):
        self.assertEqual(capture_mac.GLASS_ACTIONS, ("barOk:",))

    def test_control_the_legacy_slot_would_fail_the_28_rule(self):
        # Controle positivo: a entrada legada tem a altura da linha, não 28; a régua morde.
        self.assertNotEqual(capture_mac.bar_entry(0, 0, 54, 20)[0][3], 28)


class GlassBarLayoutTests(unittest.TestCase):
    """Nativo: a barra de Marcação é a cápsula do mockup (gen/mac.py:225-232): 40 de altura, raio
    20, padding 0 6, 2 entre entradas, ferramentas e ações só ícone 30x28, regra 4+1+4, OK vidro
    com 4 de respiro; tudo em ponto inteiro."""
    # A ordem de _result_specs: 8 ferramentas, regra, desfazer, regra, ler texto/fixar/salvar, regra, OK.
    ENTRIES = ["tool"] * 8 + ["rule", "action", "rule"] + ["action"] * 3 + ["rule", ("glass", 20.4)]

    def test_kind_of_each_action(self):
        self.assertEqual(capture_mac.glass_bar_kind("barOk:"), "glass")
        self.assertEqual(capture_mac.glass_bar_kind("toolPen:"), "tool")
        self.assertEqual(capture_mac.glass_bar_kind("barUndo:"), "action")

    def test_capsule_40_without_footer(self):
        frames, width, height = capture_mac.glass_bar_layout(self.ENTRIES)
        self.assertEqual(height, 40)
        self.assertEqual(capture_mac.GLASS_BAR_RADIUS, height / 2)
        self.assertEqual(frames[0][:2], (6, 6))                 # padding 6; 30x28 centrado em 40
        for frame, entry in zip(frames, self.ENTRIES):
            if entry in ("tool", "action"):
                self.assertEqual(frame[2:], (30, 28))
                self.assertEqual(frame[1] + frame[3] / 2, height / 2)
        ok = frames[-1]
        self.assertEqual(ok[2:], (49, 28))
        self.assertEqual(ok[1] + ok[3] / 2, height / 2)
        self.assertEqual(width, ok[0] + ok[2] + 6)              # padding 6 depois do OK

    def test_gaps_rules_and_whole_points(self):
        frames, width, height = capture_mac.glass_bar_layout(self.ENTRIES)
        self.assertEqual(frames[1][0] - (frames[0][0] + 30), 2)  # 2 entre ferramentas
        rule = frames[8]
        self.assertEqual(rule[0] - (frames[7][0] + 30), 2 + 4)   # gap + margem 4
        self.assertEqual(rule[2:], (1, 20))
        self.assertEqual(frames[9][0] - (rule[0] + 1), 4 + 2)    # margem 4 + gap
        self.assertEqual(frames[-1][0] - (frames[-2][0] + 1), 4 + 2 + 4)   # + respiro do OK
        for value in [width, height] + [v for f in frames for v in f]:
            self.assertIsInstance(value, int)
        # 12 slots de 30, 3 regras de 9, OK 4+49, 15 gaps de 2, padding 12
        self.assertEqual(width, 12 * 30 + 3 * 9 + 53 + 15 * 2 + 12)

    def test_footer_keeps_the_style_row_under_the_capsule(self):
        frames, width, height = capture_mac.glass_bar_layout(self.ENTRIES, footer=30)
        self.assertEqual(height, 30 + 6 + 40)
        self.assertEqual(frames[0][1], 36 + 6)
        # a fileira de cores (10 x 26 a partir de 14, regra 12, 3 larguras de 34) cabe na largura
        self.assertGreaterEqual(width, 14 + 10 * 26 + 12 + 3 * 34 + 6)

    def test_ok_width_follows_the_translated_text(self):
        short = capture_mac.glass_bar_layout(["tool", ("glass", 20)])[1]
        long = capture_mac.glass_bar_layout(["tool", ("glass", 64)])[1]
        self.assertEqual(long - short, 44)

    def test_control_the_legacy_entry_would_fail_the_capsule(self):
        # Controle positivo: o slot legado (ícone + legenda) tem 54 de altura e 58+ de largura.
        (x, y, w, h), _ = capture_mac.bar_entry(6, 0, 54, 12)
        self.assertNotEqual((w, h), (30, 28))


class FoldedColourTests(unittest.TestCase):
    """Rodada 13:45, item 7: no Nativo a fileira de cores fica recolhida num ponto de 20 entre duas
    regras (gen/mac.py:227); a cápsula fica com 40 e a fileira abre numa faixa própria 8 abaixo."""

    ENTRIES = (["tool"] * 8 + ["rule", "swatch", "rule", "action", "rule"] + ["action"] * 3
               + ["rule", ("glass", 20.4)])

    def test_colour_dot_is_a_swatch(self):
        self.assertEqual(capture_mac.glass_bar_kind(capture_mac.GLASS_COLOUR_ACTION), "swatch")
        self.assertEqual(capture_mac.glass_bar_kind("pickColour:"), "action")

    def test_dot_frame_and_capsule_height(self):
        frames, width, height = capture_mac.glass_bar_layout(self.ENTRIES)
        self.assertEqual(height, 40)   # sem rodapé: a cápsula do mockup
        rule, dot, rule2 = frames[8], frames[9], frames[10]
        self.assertEqual(dot[2:], (20, 20))
        self.assertEqual(dot[1], 10)   # centrado nos 40
        self.assertEqual(dot[0], rule[0] + 1 + 4 + 2 + 6)   # regra, margem 4, gap 2, margem 6
        self.assertEqual(rule2[0], dot[0] + 20 + 6 + 2 + 4)
        without = capture_mac.glass_bar_layout(GlassBarLayoutTests.ENTRIES)[1]
        self.assertEqual(width - without, 32 + 2 + 9 + 2)   # ponto 6+20+6, regra 4+1+4, 2 gaps

    def test_control_the_open_row_would_not_be_40(self):
        # Controle positivo: com a fileira aberta embaixo (rodapé 30) a cápsula passa de 40.
        self.assertNotEqual(capture_mac.glass_bar_layout(self.ENTRIES, footer=30)[2], 40)

    def test_strip_opens_centred_below(self):
        bar = (300, 500, 600, 40)
        self.assertEqual(capture_mac.style_pop_origin(bar, (398, 42), (1440, 900)), (401, 450))

    def test_strip_goes_above_without_room_below(self):
        self.assertEqual(capture_mac.style_pop_origin((300, 20, 600, 40), (398, 42), (1440, 900)), (401, 68))

    def test_strip_kept_on_screen(self):
        self.assertEqual(capture_mac.style_pop_origin((-50, 500, 200, 40), (398, 42), (1440, 900))[0], 0)
        self.assertEqual(capture_mac.style_pop_origin((1300, 500, 200, 40), (398, 42), (1440, 900))[0], 1042)

    def test_control_unclamped_would_leave_the_screen(self):
        # Controle positivo: sem o limite, a faixa começaria fora da tela (x < 0).
        bx, _, bw, _ = (-50, 500, 200, 40)
        self.assertLess(bx + (bw - 398) / 2, 0)


class HudLayoutTests(unittest.TestCase):
    """HUD ⇧⌘5 do Nativo contra o mockup gen/mac.py:233-243 (54, raio 16, padding 0 10, gap 4)."""
    ENTRIES = ["close", "rule", "mode", "mode", "mode", "mode", "rule", ("text", 46), ("primary", 60)]

    def test_frames_match_the_mockup(self):
        frames, width, height = capture_mac.hud_bar_layout(self.ENTRIES)
        self.assertEqual(height, 54)
        self.assertEqual(frames[0], (10, 10, 34, 34))           # fecha 34x34, centrado
        self.assertEqual(frames[1], (10 + 34 + 4 + 4, 13, 1, 28))  # filete 28, 4 de cada lado
        x = 10 + 34 + 4 + 9 + 4
        for i in range(4):                                      # modos 42x38, 4 entre eles
            self.assertEqual(frames[2 + i], (x + i * 46, 8, 42, 38))
        options, capture = frames[7], frames[8]
        self.assertEqual((options[1], options[3]), (13, 28))    # GlassButton 28 centrado
        self.assertEqual(options[2], 46 + 28)                   # padding 14/14
        self.assertEqual(capture[0], options[0] + options[2] + 4 + 4)  # gap + margin-left 4
        self.assertEqual(width, capture[0] + capture[2] + 10)
        for f in frames:                                        # pontos inteiros, centro vertical 27
            self.assertTrue(all(float(v).is_integer() for v in f))
            if f[3] != 28 or f[2] != 1:
                self.assertEqual(f[1] * 2 + f[3], 54)

    def test_kinds_and_order(self):
        self.assertEqual([capture_mac.hud_kind(a) for a in capture_mac.HUD_ACTIONS],
                         ["close", "mode", "mode", "mode", "mode", "text", "primary"])
        self.assertEqual(capture_mac.HUD_ACTIONS[1:5], ("modeScreen:", "modeWindow:", "modeArea:", "modeText:"))

    def test_origin_centred_34_above_the_foot(self):
        self.assertEqual(capture_mac.hud_origin((420, 54), (1440, 900)), (510, 34))
        x, _ = capture_mac.hud_origin((435, 54), (1440, 900))   # medido no Mac: 435 de largura
        self.assertEqual((x, 1440 - x - 435), (502.5, 502.5))   # 0 pt (antes 502/503)
        # Controle positivo: a barra antiga fica no topo, não a 34 do pé.
        self.assertNotEqual(capture_mac.mode_bar_origin((420, 54), (1440, 900))[1], 34)

    def test_capture_closes_with_a_selection_else_takes_the_whole_display(self):
        self.assertEqual(capture_mac.hud_capture_target((1, 2, 3, 4), (0, 0, 9, 9)), ("done", (1, 2, 3, 4)))
        self.assertEqual(capture_mac.hud_capture_target(None, (0, 0, 9, 9)), ("whole", (0, 0, 9, 9)))

    def test_options_carries_the_9pt_chevron_after_the_text(self):
        # mockup gen/mac.py:241: "Opções {chevron.up.chevron.down 9}"; padding 14/14 por fora
        self.assertEqual(capture_mac.hud_options_text_width(46), 46 + 4 + 9)
        frames, _w, _h = capture_mac.hud_bar_layout(
            self.ENTRIES[:-2] + [("text", capture_mac.hud_options_text_width(46)), ("primary", 60)])
        self.assertEqual(frames[7][2], 46 + 13 + 28)
        # Controle positivo: sem o chevron o botão fica 13 mais estreito.
        self.assertEqual(capture_mac.hud_bar_layout(self.ENTRIES)[0][7][2], 46 + 28)

    def test_options_lists_save_pin_read_greyed_without_a_selection(self):
        on = capture_mac.hud_options_items(True)
        self.assertEqual([a for _t, a, _e in on], ["barSave:", "barPin:", "barText:"])
        self.assertTrue(all(e for _t, _a, e in on))
        self.assertFalse(any(e for _t, _a, e in capture_mac.hud_options_items(False)))


class _Owner:
    """Dono falso do FreezeView: guarda o que o HUD chamou (sem captura, sem TCC)."""

    def __init__(self):
        self.tool, self.colour, self.width, self.mode = None, 0, 1, "area"
        self.calls = []

    def selected(self, view):
        self.calls.append(("selected", view.selection))
        return True

    def started(self, view):
        self.calls.append(("started",))

    def close(self):
        self.calls.append(("close",))

    def copy_again(self):
        self.calls.append(("copy_again",))


@unittest.skipUnless(getattr(capture_mac, "AppKit", None) is not None and hasattr(capture_mac, "FreezeView"),
                     "AppKit só no Mac")
class HudClickTests(unittest.TestCase):
    """HUD Nativo em AppKit: Capturar e Opções num FreezeView real com quadro fictício (cinza)."""

    def _view(self):
        AppKit = capture_mac.AppKit
        image = AppKit.NSImage.alloc().initWithSize_((400, 300))
        owner = _Owner()
        view = capture_mac.FreezeView.alloc().initWithFrame_image_owner_(((0, 0), (400, 300)), image, owner)
        return view, owner

    def test_capture_without_a_selection_takes_the_whole_display(self):
        view, owner = self._view()
        view.hudCapture_(None)
        self.assertEqual(view.selection, (0.0, 0.0, 400.0, 300.0))
        self.assertEqual(owner.calls[0], ("started",))
        self.assertEqual(owner.calls[1][0], "selected")

    def test_capture_with_a_selection_closes_like_ok(self):
        view, owner = self._view()
        view.selection = (10, 20, 100, 80)
        view.hudCapture_(None)
        self.assertEqual(owner.calls, [("copy_again",)])        # o OK, sem refazer a seleção
        self.assertEqual(view.selection, (10, 20, 100, 80))

    def test_options_menu_follows_the_selection(self):
        view, _owner = self._view()
        menu = view.options_menu()
        self.assertEqual([menu.itemAtIndex_(i).action() for i in range(menu.numberOfItems())],
                         ["barSave:", "barPin:", "barText:"])
        self.assertFalse(any(menu.itemAtIndex_(i).isEnabled() for i in range(3)))
        view.selection = (10, 20, 100, 80)
        menu = view.options_menu()
        self.assertTrue(all(menu.itemAtIndex_(i).isEnabled() for i in range(3)))
        self.assertIs(menu.itemAtIndex_(0).target(), view)

    def test_options_button_shows_the_chevron_trailing_in_the_title_colour(self):
        AppKit = capture_mac.AppKit
        _bar, buttons = capture_mac._make_hud_bar(AppKit.NSObject.alloc().init(), capture_mac._hud_specs())
        inner = buttons["hudOptions:"].button
        self.assertIsNotNone(inner.image())
        self.assertEqual(inner.imagePosition(), AppKit.NSImageTrailing)
        colour = inner.attributedTitle().attribute_atIndex_effectiveRange_(
            AppKit.NSForegroundColorAttributeName, 0, None)[0]
        self.assertEqual(inner.contentTintColor(), colour)
        self.assertIsNone(buttons["hudCapture:"].button.image())   # controle: Capturar só texto


class OcrTests(unittest.TestCase):
    def test_a_picked_language_is_read_alone(self):
        self.assertEqual(capture_mac.ocr_languages("es-ES"), (["es-ES"], False))

    def test_automatic_and_unknown_detect_among_all(self):
        for choice in ("auto", "xx-XX", None):
            languages, detect = capture_mac.ocr_languages(choice)
            self.assertEqual(languages, capture_mac.OCR_LANGUAGES)
            self.assertTrue(detect)
        capture_mac.ocr_languages("auto")[0].append("fr-FR")  # a copy: the module's list stays as it was
        self.assertEqual(capture_mac.OCR_LANGUAGES, ["pt-BR", "en-US", "es-ES"])

    def test_translate_menu_keeps_the_text_first_and_defaults_to_portuguese(self):
        codes = [code for code, _label in capture_mac.TRANSLATE_CHOICES]
        self.assertEqual(codes[0], "")
        self.assertIn(capture_mac.TRANSLATE_DEFAULT, codes)
        self.assertEqual(capture_mac.TRANSLATE_DEFAULT, "pt")
        self.assertTrue(all(label for _code, label in capture_mac.TRANSLATE_CHOICES))

    def test_the_translator_sits_beside_python_or_is_absent(self):
        exe = "/A/Beamer.app/Contents/MacOS/python"
        want = os.path.join("/A/Beamer.app/Contents/MacOS", "windowsos-traduz")
        self.assertEqual(capture_mac.translator_path(exe, exists=lambda p: p == want), want)
        self.assertIsNone(capture_mac.translator_path(exe, exists=lambda p: False))
        self.assertIsNone(capture_mac.translator_path("", exists=lambda p: True))

    def test_translator_replies(self):
        reply = capture_mac.translation_reply
        self.assertEqual(reply('{"status":"ok","source":"en","text":"Olá"}')["text"], "Olá")
        self.assertEqual(reply('{"status":"same","source":"pt","text":"Oi"}')["status"], "same")
        self.assertEqual(reply('{"status":"not-installed","source":"de"}')["status"], "not-installed")
        for bad in ("", "nada", "[1]", '{"status":"weird"}', '{"status":"ok"}', '{"status":"ok","text":3}'):
            self.assertEqual(reply(bad)["status"], "error", bad)

    def test_fit_scales_down_never_up(self):
        self.assertEqual(capture_mac.fit_size((1040, 260), (520, 520)), (520, 130))
        self.assertEqual(capture_mac.fit_size((260, 1040), (520, 520)), (130, 520))
        self.assertEqual(capture_mac.fit_size((100, 50), (520, 520)), (100, 50))
        self.assertEqual(capture_mac.fit_size((0, 50), (520, 520)), (0.0, 0.0))

    def test_layout_puts_image_left_text_right_row_below(self):
        content, image, text = capture_mac.ocr_layout((1040, 520), box=(520, 520), minimum=(200, 240),
                                                      text_width=360, row=48, margin=14)
        self.assertEqual(image, (14, 48, 520, 260))
        self.assertEqual(text, (14 * 2 + 520, 48, 360, 260))
        self.assertEqual(content, (14 * 3 + 520 + 360, 48 + 260 + 14))

    def test_a_thin_strip_still_leaves_room_for_the_text(self):
        _content, image, text = capture_mac.ocr_layout((600, 20), box=(520, 520), minimum=(200, 240),
                                                       text_width=360, row=48, margin=14)
        self.assertEqual(image[3], 240)
        self.assertEqual(text[3], 240)
        _content, image, _text = capture_mac.ocr_layout((30, 30), box=(520, 520), minimum=(200, 240),
                                                        text_width=360, row=48, margin=14)
        self.assertEqual(image[2:], (200, 240))


if __name__ == "__main__":
    unittest.main()
