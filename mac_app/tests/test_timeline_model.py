import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import timeline_model as tm
from core.timeline_model import CaptureItem, WindowItem

NOW = datetime(2026, 11, 22, 0, 10)


def cap(i, when, origin="pc", kind="print", ocr=""):
    return CaptureItem(i, f"/c/{i}.png", kind, when, origin, ocr)


WINS = [
    WindowItem("w1", "Relatório final", "Pages", "mac"),
    WindowItem("w2", "Terminal", "Windows Terminal", "pc"),
]


class LaneTests(unittest.TestCase):
    def test_lanes_by_date_with_midnight_and_old(self):
        caps = [
            cap("a", datetime(2026, 11, 22, 0, 5)),      # today, just after midnight
            cap("b", datetime(2026, 11, 21, 23, 59)),    # yesterday, a minute earlier
            cap("c", datetime(2026, 11, 21, 8, 0)),
            cap("d", datetime(2026, 11, 1, 12, 30)),     # old
        ]
        lanes = tm.build_lanes(WINS, caps, NOW)
        self.assertEqual([l.key for l in lanes], ["now", "today", "yesterday", "2026-11-01"])
        self.assertEqual(lanes[0].label_key, "timeline.lane.now")
        self.assertEqual([i.id for i in lanes[0].items], ["w1", "w2"])
        self.assertEqual([i.id for i in lanes[2].items], ["b", "c"])  # newest first
        self.assertEqual(lanes[1].items[0].time_label, "00:05")

    def test_no_windows_no_now_lane(self):
        lanes = tm.build_lanes([], [cap("a", NOW)], NOW)
        self.assertEqual([l.key for l in lanes], ["today"])


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.caps = [
            cap("a", datetime(2026, 11, 22, 0, 5), "pc", ocr="Fatura de Maio"),
            cap("b", datetime(2026, 11, 21, 9, 0), "mac", "recorte", "outro texto"),
        ]
        self.lanes = tm.build_lanes(WINS, self.caps, NOW)

    def ids(self, lanes):
        return [i.id for l in lanes for i in l.items]

    def test_chips(self):
        f = lambda c: self.ids(tm.apply_filter(self.lanes, c, ""))
        self.assertEqual(f("all"), ["w1", "w2", "a", "b"])
        self.assertEqual(f("windows"), ["w1", "w2"])
        self.assertEqual(f("captures"), ["a", "b"])
        self.assertEqual(f("pc"), ["w2", "a"])
        self.assertEqual(f("mac"), ["w1", "b"])

    def test_empty_lanes_dropped(self):
        keys = [l.key for l in tm.apply_filter(self.lanes, "windows", "")]
        self.assertEqual(keys, ["now"])

    def test_search_accent_case_insensitive(self):
        self.assertEqual(self.ids(tm.apply_filter(self.lanes, "all", "RELATORIO")), ["w1"])
        self.assertEqual(self.ids(tm.apply_filter(self.lanes, "all", "pages")), ["w1"])
        self.assertEqual(self.ids(tm.apply_filter(self.lanes, "all", "fátura")), ["a"])

    def test_search_positive_control_removes_unmatched(self):
        everything = self.ids(tm.apply_filter(self.lanes, "all", ""))
        filtered = self.ids(tm.apply_filter(self.lanes, "all", "terminal"))
        self.assertEqual(len(everything), 4)
        self.assertEqual(filtered, ["w2"])
        self.assertNotIn("w1", filtered)
        self.assertEqual(self.ids(tm.apply_filter(self.lanes, "all", "zzz-nada")), [])

    def test_search_needs_every_word_in_any_order(self):
        # The finding of 5813ea3: "novembro fatura" missed "Fatura de novembro".
        caps = [cap("n", datetime(2026, 11, 22, 0, 1), ocr="Fatura de Novembro, crédito"),
                cap("m", datetime(2026, 11, 22, 0, 2), ocr="Fatura de maio")]
        lanes = tm.build_lanes(WINS, caps, NOW)
        f = lambda q, chip="all": self.ids(tm.apply_filter(lanes, chip, q))
        self.assertEqual(f("novembro fatura"), ["n"])
        self.assertEqual(f("  NOVEMBRO   fátura "), ["n"])  # case, accents, spaces
        self.assertEqual(f("credito NOVEMBRO"), ["n"])  # accent on the text side
        self.assertEqual(f("fatura"), ["m", "n"])  # newest first
        self.assertEqual(f("novembro maio"), [])  # all words, not any
        self.assertEqual(f("final relatorio"), ["w1"])
        self.assertEqual(f("terminal windows", "pc"), ["w2"])  # chip and search together
        self.assertEqual(f("terminal windows", "mac"), [])

    def test_ocr_not_matched_on_windows_and_vice_versa(self):
        self.assertEqual(self.ids(tm.apply_filter(self.lanes, "all", "outro texto")), ["b"])


def grid_state(cols=3):
    wins = [WindowItem(f"w{i}", f"W{i}", "App", "pc") for i in range(4)]  # 4 -> rows 3+1
    caps = [cap(f"t{i}", datetime(2026, 11, 22, 0, 9 - i)) for i in range(2)]
    caps += [cap(f"y{i}", datetime(2026, 11, 21, 12, 10 - i)) for i in range(5)]
    return tm.TimelineState(tm.build_lanes(wins, caps, NOW), cols)


class NavTests(unittest.TestCase):
    def test_opens_on_first_item(self):
        self.assertEqual(grid_state().selected.id, "w0")

    def test_opens_on_first_existing_when_now_empty(self):
        st = tm.TimelineState(tm.build_lanes([], [cap("a", NOW)], NOW), 3)
        self.assertEqual(st.selected.id, "a")

    def test_empty(self):
        st = tm.TimelineState([], 3)
        self.assertIsNone(st.selected)
        self.assertIsNone(st.handle_key("enter"))
        st.handle_key("tab")
        self.assertIsNone(st.selected)

    def test_tab_crosses_lanes_and_stops_at_ends(self):
        st = grid_state()
        st.handle_key("left")
        self.assertEqual(st.selected.id, "w0")  # no wrap at start
        for _ in range(4):
            st.handle_key("tab")
        self.assertEqual(st.selected.id, "t0")
        st.handle_key("right")
        self.assertEqual(st.selected.id, "t1")
        st.handle_key("tab", shift=True)
        st.handle_key("left")
        self.assertEqual(st.selected.id, "w3")
        for _ in range(20):
            st.handle_key("tab")
        self.assertEqual(st.selected.id, "y4")  # no wrap at end

    def test_down_up_between_lanes(self):
        st = grid_state(3)
        st.handle_key("right")  # w1, col 1
        st.handle_key("down")
        self.assertEqual(st.selected.id, "w3")  # row 1 has a single cell: clamp
        st.handle_key("down")
        self.assertEqual(st.selected.id, "t0")  # first row of next lane, col 0
        st.handle_key("up")
        self.assertEqual(st.selected.id, "w3")  # last row of NOW, col 0
        st.handle_key("up")
        self.assertEqual(st.selected.id, "w0")
        st.handle_key("up")
        self.assertEqual(st.selected.id, "w0")  # no wrap

    def test_down_keeps_column_or_last_cell(self):
        st = grid_state(3)
        for _ in range(2):
            st.handle_key("right")  # w2, col 2
        st.handle_key("down")
        self.assertEqual(st.selected.id, "w3")
        st.handle_key("up")
        self.assertEqual(st.selected.id, "w0")
        # col 2 from the last row of a lane into a 2-cell lane clamps to its last cell
        st2 = tm.TimelineState(tm.build_lanes(
            [WindowItem("a", "a", "x", "pc"), WindowItem("b", "b", "x", "pc"),
             WindowItem("c", "c", "x", "pc")],
            [cap("t0", NOW), cap("t1", NOW)], NOW), 3)
        st2.handle_key("right"); st2.handle_key("right")
        st2.handle_key("down")
        self.assertEqual(st2.selected.id, "t1")
        st2.handle_key("up")
        self.assertEqual(st2.selected.id, "b")  # t1 is col 1

    def test_columns_change(self):
        st = grid_state(3)
        st.set_columns(2)
        st.handle_key("down")
        self.assertEqual(st.selected.id, "w2")
        st.set_columns(1)
        st.handle_key("down")
        self.assertEqual(st.selected.id, "w3")


class ActionTests(unittest.TestCase):
    def test_window_actions(self):
        st = grid_state()
        self.assertEqual(st.handle_key("enter"), "focus_window")
        self.assertIsNone(st.handle_key("c", command=True))
        self.assertIsNone(st.handle_key("delete"))
        self.assertIsNone(st.handle_key("backspace"))
        self.assertIsNone(st.quick_action("copy"))
        self.assertEqual(st.handle_key("escape"), "close")

    def test_capture_actions(self):
        st = grid_state()
        for _ in range(4):
            st.handle_key("tab")
        self.assertIsInstance(st.selected, CaptureItem)
        self.assertEqual(st.handle_key("enter"), "open_editor")
        self.assertEqual(st.handle_key("c", command=True), "copy")
        self.assertIsNone(st.handle_key("c"))
        self.assertEqual(st.handle_key("delete"), "retire")
        self.assertEqual(st.handle_key("backspace"), "retire")
        for a in ("annotate", "copy", "pin", "reveal"):
            self.assertEqual(st.quick_action(a), a)
        self.assertIsNone(st.quick_action("bogus"))


class RefilterTests(unittest.TestCase):
    def test_selection_survives_when_visible(self):
        st = grid_state()
        for _ in range(5):
            st.handle_key("tab")
        sel = st.selected
        self.assertEqual(sel.id, "t1")
        st.refilter("captures", "")
        self.assertEqual(st.selected, sel)
        st.refilter("pc", "")
        self.assertEqual(st.selected, sel)

    def test_selection_moves_to_first_visible_otherwise(self):
        st = grid_state()
        st.refilter("captures", "")
        st.refilter("windows", "")
        self.assertEqual(st.selected.id, "w0")
        st.refilter("all", "w2")
        self.assertEqual(st.selected.id, "w2")
        st.refilter("all", "")
        self.assertEqual(st.selected.id, "w2")

    def test_empty_result_none_then_recovers(self):
        st = grid_state()
        st.refilter("all", "nothing matches this")
        self.assertIsNone(st.selected)
        st.refilter("all", "")
        self.assertEqual(st.selected.id, "w0")


class IndexTests(unittest.TestCase):
    def test_load_skips_malformed(self):
        text = json.dumps({"items": [
            {"id": "1", "path": "/c/1.png", "kind": "print",
             "taken_at": "2026-11-22T10:00:00", "origin": "pc", "ocr_text": "oi"},
            {"id": "2", "path": "/c/2.png", "kind": "ocr", "taken_at": "ontem"},
            {"id": "3", "kind": "print", "taken_at": "2026-11-22T10:00:00"},
            {"id": "4", "path": "/c/4.png", "kind": "video", "taken_at": "2026-11-22T10:00:00"},
            "lixo", None, 7,
            {"id": "5", "path": "/c/5.png", "kind": "recorte",
             "taken_at": "2026-11-21T09:30:00", "origin": "mac"},
        ]})
        items = tm.load_capture_index(text)
        self.assertEqual([i.id for i in items], ["1", "5"])
        self.assertEqual(items[0].ocr_text, "oi")
        self.assertEqual(items[1].origin, "mac")

    def test_load_bad_json_and_shapes(self):
        for bad in ("", "{not json", "[]", '{"items": 3}', '{"x": 1}', "null"):
            self.assertEqual(tm.load_capture_index(bad), [])


if __name__ == "__main__":
    unittest.main()
