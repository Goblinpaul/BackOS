"""The capture history and the Timeline provider, with synthetic PNG bytes in a temporary folder."""

import datetime
import json
import os
import tempfile
import unittest

from core import capture_history as ch

PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic"
THUMB = b"\x89PNG\r\n\x1a\n" + b"thumb"


class Clock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now


class CaptureHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.temp.name, "Capturas", "WindowsOS")
        self.clock = Clock(datetime.datetime(2026, 11, 22, 9, 30, 15, 123456))
        self.history = ch.CaptureHistory(self.root, machine="PC", clock=self.clock)

    def tearDown(self):
        self.temp.cleanup()

    def test_default_root_follows_the_spec(self):
        root = ch.default_root(home=os.path.join("H"))
        self.assertEqual(root, os.path.join("H", "Pictures", "Capturas", "WindowsOS"))

    def test_add_files_png_by_day_and_indexes_it(self):
        entry = self.history.add(PNG, "area", 640, 400, title="Editor", thumb=THUMB)
        self.assertEqual(entry["id"], "2026-11-22_09-30-15_123")
        path = self.history.path_of(entry["id"])
        self.assertEqual(path, os.path.join(self.root, "2026-11-22", entry["id"] + ".png"))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), PNG)
        self.assertTrue(self.history.thumb_of(entry["id"]).endswith(".thumb.png"))
        with open(os.path.join(self.root, ch.INDEX_NAME), encoding="utf-8") as f:
            index = json.load(f)
        self.assertEqual(index["schema"], ch.SCHEMA)
        self.assertEqual([c["id"] for c in index["captures"]], [entry["id"]])

    def test_index_survives_a_new_instance(self):
        entry = self.history.add(PNG, "screen", 1920, 1080, text="ola mundo")
        again = ch.CaptureHistory(self.root, clock=self.clock)
        self.assertEqual(again.entries()[0]["text"], "ola mundo")
        self.assertEqual(again.entries()[0]["id"], entry["id"])

    def test_same_millisecond_gets_a_suffix(self):
        first = self.history.add(PNG, "area", 1, 1)["id"]
        second = self.history.add(PNG, "area", 1, 1)["id"]
        self.assertEqual(second, first + "-2")
        self.assertTrue(os.path.exists(self.history.path_of(second)))

    def test_rejects_unknown_kind_and_non_png(self):
        with self.assertRaises(ValueError):
            self.history.add(PNG, "video", 1, 1)
        with self.assertRaises(ValueError):
            self.history.add(b"GIF89a", "area", 1, 1)
        with self.assertRaises(ValueError):
            ch.CaptureHistory(self.root, machine="LINUX")

    def test_disable_moves_never_deletes_and_restore_brings_back(self):
        capture = self.history.add(PNG, "window", 10, 10, thumb=THUMB)["id"]
        moved = self.history.disable(capture)
        self.assertEqual(moved, os.path.join(self.root, ch.DISABLED_DIR, "2026-11-22", capture + ".png"))
        with open(moved, "rb") as f:
            self.assertEqual(f.read(), PNG)
        self.assertFalse(os.path.exists(os.path.join(self.root, "2026-11-22", capture + ".png")))
        note = os.path.join(self.root, ch.DISABLED_DIR, "2026-11-22", capture + ".json")
        with open(note, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["religar"]["id"], capture)
        self.assertEqual(self.history.entries(), [])
        with self.assertRaises(KeyError):
            self.history.path_of(capture)
        self.history.restore(capture)
        self.assertEqual([e["id"] for e in self.history.entries()], [capture])
        self.assertTrue(os.path.exists(self.history.path_of(capture)))
        self.assertIsNotNone(self.history.thumb_of(capture))
        with self.assertRaises(ValueError):  # already back: nothing standing is overwritten
            self.history.restore(capture)
        with self.assertRaises(ValueError):
            self.history.restore("../../fora")

    def test_broken_index_is_moved_aside_and_rebuilt_from_disk(self):
        capture = self.history.add(PNG, "area", 5, 5, text="segredo nao")["id"]
        with open(self.history.index_path, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        again = ch.CaptureHistory(self.root, clock=self.clock)
        self.assertEqual([e["id"] for e in again.entries()], [capture])
        self.assertTrue(os.path.exists(self.history.index_path + ".corrompido"))

    def test_a_second_instance_sees_new_captures_and_does_not_erase_them(self):
        timeline = ch.CaptureHistory(self.root, clock=self.clock)
        first = self.history.add(PNG, "area", 5, 5)["id"]
        self.assertEqual([e["id"] for e in timeline.entries()], [first])
        second = self.history.add(PNG, "screen", 5, 5)["id"]
        timeline.set_pinned(first, True)  # written from the Timeline's instance
        self.assertEqual(sorted(e["id"] for e in self.history.entries()), sorted([first, second]))
        self.assertTrue([e for e in self.history.entries() if e["id"] == first][0]["pinned"])

    def test_index_items_missing_fields_are_normalised_not_a_crash(self):
        capture = self.history.add(PNG, "area", 5, 5)["id"]
        with open(self.history.index_path, "w", encoding="utf-8") as f:
            json.dump({"schema": 1, "captures": [{"id": capture, "kind": "video", "width": "x"}]}, f)
        again = ch.CaptureHistory(self.root, clock=self.clock)
        item = again.timeline_items(today=datetime.date(2026, 11, 22))[0]
        self.assertEqual((item["kind"], item["width"], item["title"], item["has_text"], item["pinned"]),
                         ("area", 0, "", False, False))
        self.assertEqual(again.search("nada"), [])

    def test_unreadable_index_is_raised_and_left_in_place(self):
        self.history.add(PNG, "area", 5, 5, text="lido")
        again = ch.CaptureHistory(self.root, clock=self.clock)
        real_open = open

        def locked(path, *args, **kwargs):
            if os.path.abspath(str(path)) == again.index_path:
                raise PermissionError("held by another process")
            return real_open(path, *args, **kwargs)

        import builtins
        builtins.open = locked
        try:
            with self.assertRaises(OSError):
                again.entries()
        finally:
            builtins.open = real_open
        self.assertFalse(os.path.exists(again.index_path + ".corrompido"))
        self.assertEqual(again.entries()[0]["text"], "lido")  # read again once free

    def test_search_folds_case_and_needs_every_word(self):
        self.history.add(PNG, "text", 1, 1, title="Terminal", text="Erro de CONEXÃO na porta")
        self.clock.now += datetime.timedelta(seconds=1)
        self.history.add(PNG, "area", 1, 1, title="Navegador", text="conexão ok")
        self.assertEqual(len(self.history.search("conexão")), 2)
        self.assertEqual([e["title"] for e in self.history.search("erro conexão")], ["Terminal"])
        self.assertEqual(self.history.search("nada disso"), [])

    def test_timeline_items_bands_and_safe_metadata(self):
        self.clock.now = datetime.datetime(2026, 11, 20, 8, 0, 0)
        self.history.add(PNG, "area", 1, 1)
        self.clock.now = datetime.datetime(2026, 11, 21, 23, 59, 0)
        self.history.add(PNG, "screen", 1, 1)
        self.clock.now = datetime.datetime(2026, 11, 22, 7, 5, 0)
        self.history.add(PNG, "text", 1, 1, text="x" * 500)
        self.history.set_pinned(self.history.entries()[0]["id"], True)
        items = self.history.timeline_items(today=datetime.date(2026, 11, 22))
        self.assertEqual([i["band"] for i in items], ["today", "yesterday", "2026-11-20"])
        self.assertEqual(items[0]["time"], "07:05")
        self.assertTrue(items[0]["pinned"] and items[0]["has_text"])
        self.assertLessEqual(len(items[0]["text_preview"]), ch.PREVIEW_CHARS)
        for item in items:
            self.assertNotIn(self.temp.name, json.dumps(item))
            self.assertEqual(item["source"], "capture")
        self.assertEqual(len(self.history.timeline_items(limit=2)), 2)

    def test_timeline_items_limit_counts_before_adding(self):
        # Aceite 12bc86d: limit=0 devolvia 1 item (o append vinha antes do teste do limite).
        self.clock.now = datetime.datetime(2026, 11, 21, 10, 0, 0)
        self.history.add(PNG, "area", 1, 1, title="PC antiga", text="texto pc")
        self.clock.now = datetime.datetime(2026, 11, 22, 9, 0, 0)
        self.history.add(PNG, "screen", 1, 1, title="Mac nova", text="texto mac", machine="MAC")
        self.clock.now = datetime.datetime(2026, 11, 22, 11, 0, 0)
        self.history.add(PNG, "text", 1, 1, title="PC mais nova", text="texto novo")
        today = datetime.date(2026, 11, 22)
        full = self.history.timeline_items(today=today)
        self.assertEqual([i["title"] for i in full], ["PC mais nova", "Mac nova", "PC antiga"])
        self.assertEqual([i["machine"] for i in full], ["PC", "MAC", "PC"])
        self.assertEqual(self.history.timeline_items(today=today, limit=0), [])
        self.assertEqual(self.history.timeline_items(today=today, limit=-1), [])
        self.assertEqual(self.history.timeline_items(today=today, limit=1), full[:1])
        self.assertEqual(self.history.timeline_items(today=today, limit=2), full[:2])
        self.assertEqual(self.history.timeline_items(today=today, limit=99), full)
        self.assertEqual(self.history.timeline_items(today=today, limit=None), full)
        self.assertEqual(self.history.timeline_items(today=today, query="texto", limit=0), [])
        self.assertEqual([i["title"] for i in self.history.timeline_items(today=today, query="texto", limit=1)],
                         ["PC mais nova"])
        self.assertEqual(full[1]["text_preview"], "texto mac")

    def test_replace_png_keeps_the_entry(self):
        capture = self.history.add(PNG, "area", 1, 1)["id"]
        self.history.replace_png(capture, PNG + b"anotado", 2, 3)
        with open(self.history.path_of(capture), "rb") as f:
            self.assertTrue(f.read().endswith(b"anotado"))
        self.assertEqual((self.history.entries()[0]["width"], self.history.entries()[0]["height"]), (2, 3))

    def test_day_bucket(self):
        today = datetime.date(2026, 1, 1)
        self.assertEqual(ch.day_bucket(datetime.datetime(2025, 12, 31, 23), today), "yesterday")
        self.assertEqual(ch.day_bucket(datetime.datetime(2025, 12, 30), today), "2025-12-30")


if __name__ == "__main__":
    unittest.main()
