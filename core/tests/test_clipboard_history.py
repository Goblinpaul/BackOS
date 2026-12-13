import threading
import unittest
from unittest import mock

from core import clipboard_history as ch


def png(n, size=10):
    return bytes([n]) * size


class HistoryTests(unittest.TestCase):
    def test_newest_first_and_pick(self):
        h = ch.ClipboardHistory()
        h.add_text("a")
        h.add_text("b")
        self.assertEqual([e.text for e in h.entries()], ["b", "a"])
        self.assertEqual(h.pick(1).text, "a")
        self.assertIsNone(h.pick(2))
        self.assertIsNone(h.pick(-1))

    def test_same_as_newest_does_not_duplicate(self):
        h = ch.ClipboardHistory()
        h.add_text("a")
        h.add_text("a")
        self.assertEqual(len(h), 1)

    def test_older_equal_moves_to_top_keeping_origin(self):
        h = ch.ClipboardHistory()
        h.add_text("a", "peer1")
        h.add_text("b")
        h.add_text("a", ch.LOCAL)
        self.assertEqual([e.text for e in h.entries()], ["a", "b"])
        self.assertEqual(h.pick(0).origin, "peer1")

    def test_image_dedupe_by_hash_and_fields(self):
        h = ch.ClipboardHistory()
        h.add_image(png(1))
        h.add_image(png(2))
        h.add_image(png(1))
        self.assertEqual(len(h), 2)
        e = h.pick(0)
        self.assertEqual((e.kind, e.data, e.size, len(e.sha256)), ("image", png(1), 10, 64))

    def test_text_and_image_with_same_bytes_are_distinct(self):
        h = ch.ClipboardHistory()
        h.add_text("xx")
        h.add_image(b"xx")
        self.assertEqual(len(h), 2)

    def test_empty_text_ignored(self):
        h = ch.ClipboardHistory()
        for t in ("", "   \n", None):
            self.assertFalse(h.add_text(t))
        self.assertFalse(h.add_image(b""))
        self.assertEqual(len(h), 0)

    def test_count_limit(self):
        h = ch.ClipboardHistory(max_entries=3)
        for i in range(5):
            h.add_text(str(i))
        self.assertEqual([e.text for e in h.entries()], ["4", "3", "2"])
        self.assertEqual(ch.ClipboardHistory()._max_entries, 25)

    def test_byte_limit_drops_oldest(self):
        h = ch.ClipboardHistory(max_bytes=25)
        h.add_image(png(1))
        h.add_image(png(2))
        h.add_image(png(3))
        self.assertEqual([e.data[0] for e in h.entries()], [3, 2])

    def test_single_entry_over_budget_refused(self):
        h = ch.ClipboardHistory(max_bytes=5)
        self.assertFalse(h.add_image(png(1)))
        self.assertEqual(len(h), 0)

    def test_disable_stops_and_forgets(self):
        h = ch.ClipboardHistory()
        h.add_text("a")
        h.enabled = False
        self.assertEqual(len(h), 0)
        self.assertFalse(h.add_text("b"))
        h.enabled = True
        self.assertTrue(h.add_text("b"))

    def test_clear(self):
        h = ch.ClipboardHistory()
        h.add_text("a")
        h.clear()
        self.assertEqual(h.entries(), [])

    def test_preview(self):
        h = ch.ClipboardHistory()
        h.add_text("linha um\n  linha   dois\n" + "x" * 100)
        p = h.pick(0).preview()
        self.assertNotIn("\n", p)
        self.assertLessEqual(len(p), 60)
        self.assertTrue(p.startswith("linha um linha dois"))
        h.add_image(png(1, 2048))
        self.assertIn("2 KB", h.pick(0).preview())

    def test_threads(self):
        h = ch.ClipboardHistory(max_entries=10)
        def work(k):
            for i in range(200):
                h.add_text("%d-%d" % (k, i % 20))
        ts = [threading.Thread(target=work, args=(k,)) for k in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertLessEqual(len(h), 10)
        self.assertEqual(len({e.text for e in h.entries()}), len(h))


class FakeModule:
    def __init__(self):
        self.contents = (None, None)
        self.written = []
        self.ok = True
        self.stamp = 1

    def get_contents(self, strict=False):
        return self.contents

    def read_contents(self):
        return self.contents

    def changed_contents(self):
        return self.contents

    def set_contents(self, text, png):
        self.written.append((text, png))
        return self.ok

    def change_stamp(self):
        return self.stamp


class ObservedTests(unittest.TestCase):
    def setUp(self):
        self.h = ch.ClipboardHistory()
        self.m = FakeModule()
        self.c = ch.ObservedClipboard(self.m, self.h)

    def test_peer_write_recorded_and_passed_through(self):
        self.assertTrue(self.c.set_contents("do par", png(7)))
        self.assertEqual(self.m.written, [("do par", png(7))])
        self.assertEqual([(e.kind, e.origin) for e in self.h.entries()], [("text", "peer"), ("image", "peer")])

    def test_failed_write_not_recorded(self):
        self.m.ok = False
        self.assertFalse(self.c.set_contents("x", None))
        self.assertEqual(len(self.h), 0)

    def test_local_reads_recorded(self):
        self.m.contents = ("copiei", None)
        self.assertEqual(self.c.read_contents(), ("copiei", None))
        self.assertEqual(self.c.get_contents(strict=True), ("copiei", None))
        self.assertEqual(self.c.changed_contents(), ("copiei", None))
        self.assertEqual([(e.text, e.origin) for e in self.h.entries()], [("copiei", "local")])

    def test_other_attributes_proxied(self):
        self.assertEqual(self.c.change_stamp(), 1)
        self.assertIsNone(getattr(self.c, "forget_sync", None))

    def test_observer_failure_never_breaks_clipboard(self):
        class Boom:
            def add_contents(self, *a):
                raise RuntimeError
        c = ch.ObservedClipboard(self.m, Boom())
        self.m.contents = ("a", None)
        self.assertEqual(c.read_contents(), ("a", None))
        self.assertTrue(c.set_contents("a", None))

    def test_none_result_passes(self):
        self.m.contents = None
        self.assertIsNone(self.c.changed_contents())


class SensitiveModule(FakeModule):
    def __init__(self):
        super().__init__()
        self.sensitive = False

    def last_read_sensitive(self):
        return self.sensitive


class SensitiveTests(unittest.TestCase):
    def setUp(self):
        self.h = ch.ClipboardHistory()
        self.m = SensitiveModule()
        self.c = ch.ObservedClipboard(self.m, self.h)

    def test_sensitive_read_is_skipped_but_returned(self):
        self.m.contents = ("senha", None)
        self.m.sensitive = True
        self.assertEqual(self.c.changed_contents(), ("senha", None))
        self.assertEqual(self.c.read_contents(), ("senha", None))
        self.assertEqual(len(self.h), 0)
        self.assertEqual(self.c.skipped_sensitive, 2)

    def test_not_sensitive_is_recorded(self):
        self.m.contents = ("ok", None)
        self.c.get_contents()
        self.assertEqual([e.text for e in self.h.entries()], ["ok"])
        self.assertEqual(self.c.skipped_sensitive, 0)

    def test_module_without_the_check_records(self):
        m = FakeModule()
        m.contents = ("ok", None)
        ch.ObservedClipboard(m, self.h).get_contents()
        self.assertEqual(len(self.h), 1)

    def test_failing_check_records(self):
        self.m.last_read_sensitive = mock.Mock(side_effect=RuntimeError)
        self.m.contents = ("ok", None)
        self.c.get_contents()
        self.assertEqual(len(self.h), 1)

    def test_disabled_history_records_nothing_and_off_forgets(self):
        self.m.contents = ("a", None)
        self.c.get_contents()
        self.h.enabled = False
        self.assertEqual(len(self.h), 0)
        self.c.get_contents()
        self.c.set_contents("b", None)
        self.assertEqual(len(self.h), 0)
        self.h.enabled = True
        self.c.get_contents()
        self.assertEqual(len(self.h), 1)


if __name__ == "__main__":
    unittest.main()


class MenuRowsTests(unittest.TestCase):
    def test_order_labels_and_index_match_pick(self):
        h = ch.ClipboardHistory()
        h.add_text("first")
        h.add_text("second  with\n  spaces")
        h.add_contents(None, png(1, 2048), "peer1")
        rows = ch.menu_rows(h.entries())
        self.assertEqual(rows, [(0, "[image 2 KB]"), (1, "second with spaces"), (2, "first")])
        for index, _label in rows:
            self.assertIs(h.pick(index), h.entries()[index])

    def test_long_text_is_cut_and_limit_applies(self):
        h = ch.ClipboardHistory()
        h.add_text("x" * 200)
        h.add_text("y")
        h.add_text("z")
        rows = ch.menu_rows(h.entries(), limit=2)
        self.assertEqual([i for i, _ in rows], [0, 1])
        long_label = ch.menu_rows([h.pick(2)])[0][1]
        self.assertEqual(len(long_label), ch.PREVIEW_CHARS)
        self.assertTrue(long_label.endswith("…"))

    def test_empty_and_zero_limit(self):
        self.assertEqual(ch.menu_rows([]), [])
        h = ch.ClipboardHistory()
        h.add_text("a")
        self.assertEqual(ch.menu_rows(h.entries(), limit=0), [])

    def test_sensitive_copy_never_reaches_rows(self):
        class Mod:
            @staticmethod
            def get_contents():
                return ("secret", None)

            @staticmethod
            def last_read_sensitive():
                return True
        h = ch.ClipboardHistory()
        ch.ObservedClipboard(Mod, h).get_contents()
        self.assertEqual(ch.menu_rows(h.entries()), [])
