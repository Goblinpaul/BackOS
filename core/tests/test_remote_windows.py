"""Janelas across the link (front 09): `windows_ask` / `windows` and the PC's provider.

Synthetic data only: machines "Meu PC", "Meu Mac", "Notebook"; windows "Notas", "Planilha"."""

import base64
import struct
import unittest
import zlib

from core import protocol, remote_windows
from core.tests import pngs
from core.window_switcher import Window

MAC = b"\x01" * 16
NOTEBOOK = b"\x02" * 16


def png_of(width, height, pad=0):
    """A PNG whose header says width x height; `pad` bytes of a private chunk make it bigger."""
    extra = (pngs.chunk(b"prVt", b"\x00" * pad),) if pad else ()
    return pngs.png(width, height, *extra)


def jpeg_of(width, height, pad=0):
    """The markers a JPEG reader looks at: SOI, an APP0 of `pad` bytes, SOF0 with the size, EOI."""
    app0 = b"\xff\xe0" + struct.pack(">H", 2 + pad) + b"\x00" * pad
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def wire(message):
    """What the other end parses: the message through the real encoder and parser."""
    return protocol.parse_message(protocol.dumps_message(message))


class Encoding(unittest.TestCase):
    def test_round_trip_with_thumbnails(self):
        thumb = png_of(160, 90)
        sent = protocol.windows_msg([
            {"id": 11, "title": "Notas", "app": "Notas", "thumb": thumb},
            {"id": 12, "title": "Planilha", "app": "Planilha", "thumb": jpeg_of(160, 90)},
        ], "ok")
        read = protocol.read_windows(wire(sent))
        self.assertEqual([(w["id"], w["title"], w["app"]) for w in read["windows"]],
                         [(11, "Notas", "Notas"), (12, "Planilha", "Planilha")])
        self.assertEqual(read["windows"][0]["thumb"], thumb)
        self.assertIsNotNone(read["windows"][1]["thumb"])
        self.assertEqual(read["thumbs"], "ok")

    def test_ask_round_trip(self):
        self.assertEqual(protocol.read_windows_ask(wire(protocol.windows_ask_msg(True))), {"thumbs": True})
        self.assertEqual(protocol.read_windows_ask(wire(protocol.windows_ask_msg(False))), {"thumbs": False})
        self.assertIsNone(protocol.read_windows_ask(wire({"type": "windows_ask", "data": {"thumbs": "yes"}})))
        self.assertIsNone(protocol.read_windows_ask(wire(protocol.windows_msg([]))))

    def test_denied_sends_no_thumbnail(self):
        sent = protocol.windows_msg([{"id": 1, "title": "Notas", "app": "Notas", "thumb": png_of(10, 10)}], "denied")
        read = protocol.read_windows(wire(sent))
        self.assertIsNone(read["windows"][0]["thumb"])
        self.assertEqual(read["thumbs"], "denied")
        self.assertNotIn("thumb", sent["data"]["windows"][0])

    def test_titles_are_cleaned_and_cut(self):
        sent = protocol.windows_msg([{"id": 1, "title": "Notas\x00\n\t" + "x" * 1000, "app": "A" * 200}], "off")
        window = sent["data"]["windows"][0]
        self.assertEqual(len(window["title"]), protocol.WINDOWS_TITLE_CHARS)
        self.assertTrue(window["title"].startswith("Notas x"))
        self.assertEqual(len(window["app"]), protocol.WINDOWS_APP_CHARS)

    def test_count_is_capped_and_ids_unique(self):
        many = [{"id": n % 100, "title": "Notas", "app": "Notas"} for n in range(300)]
        sent = protocol.windows_msg(many)
        ids = [w["id"] for w in sent["data"]["windows"]]
        self.assertEqual(len(ids), protocol.WINDOWS_MAX)
        self.assertEqual(len(set(ids)), len(ids))

    def test_message_stays_under_the_limit(self):
        big = png_of(480, 300, pad=protocol.WINDOWS_THUMB_BYTES - 200)
        self.assertTrue(protocol.thumb_fits(big))
        # Titles alone near the limit (256 three-byte characters each): windows go first, no
        # thumbnail fits, and the message stays under the limit.
        widest = protocol.windows_msg([{"id": n, "title": "☃" * 400, "app": "☃" * 100, "thumb": big}
                                       for n in range(protocol.WINDOWS_MAX)], "ok")
        self.assertLessEqual(len(protocol.dumps_message(widest)), protocol.WINDOWS_MESSAGE_BYTES)
        self.assertTrue(all("thumb" not in w for w in widest["data"]["windows"]))
        sent = protocol.windows_msg([{"id": n, "title": "Planilha %d" % n, "app": "Planilha", "thumb": big}
                                     for n in range(protocol.WINDOWS_MAX)], "ok")
        size = len(protocol.dumps_message(sent))
        self.assertLessEqual(size, protocol.WINDOWS_MESSAGE_BYTES)
        self.assertEqual(len(sent["data"]["windows"]), protocol.WINDOWS_MAX)
        self.assertLess(protocol.WINDOWS_MESSAGE_BYTES, protocol.SMALL_MESSAGE_BYTES)
        with_thumb = [w for w in sent["data"]["windows"] if "thumb" in w]
        self.assertGreater(len(with_thumb), 0)
        self.assertLess(len(with_thumb), len(sent["data"]["windows"]))
        # The first ones keep their thumbnail: they go in order.
        self.assertIn("thumb", sent["data"]["windows"][0])

    def test_thumb_limits(self):
        self.assertTrue(protocol.thumb_fits(png_of(480, 480)))
        self.assertFalse(protocol.thumb_fits(png_of(481, 10)))
        self.assertTrue(protocol.thumb_fits(jpeg_of(320, 180)))
        self.assertFalse(protocol.thumb_fits(jpeg_of(65535, 65535)))  # a few bytes claiming 4 G pixels
        self.assertFalse(protocol.thumb_fits(png_of(10, 10, pad=protocol.WINDOWS_THUMB_BYTES)))
        self.assertFalse(protocol.thumb_fits(b"GIF89a" + b"\x00" * 20))
        self.assertFalse(protocol.thumb_fits(b""))
        self.assertFalse(protocol.thumb_fits(None))
        self.assertFalse(protocol.thumb_fits(b"\xff\xd8\xff\xd9"))

    def test_bad_thumb_drops_only_the_thumb(self):
        sent = {"type": "windows", "data": {"thumbs": "ok", "windows": [
            {"id": 1, "title": "Notas", "app": "Notas", "thumb": "@@not base64@@"},
            {"id": 2, "title": "Planilha", "app": "Planilha",
             "thumb": base64.b64encode(png_of(5000, 5000)).decode()}]}}
        read = protocol.read_windows(wire(sent))
        self.assertEqual([w["thumb"] for w in read["windows"]], [None, None])

    def test_malformed_answers_are_refused(self):
        good = {"id": 1, "title": "Notas", "app": "Notas"}
        bad = [
            {"type": "windows", "data": {"windows": "Notas"}},
            {"type": "windows", "data": {"windows": [dict(good, id="1")]}},
            {"type": "windows", "data": {"windows": [dict(good, id=-1)]}},
            {"type": "windows", "data": {"windows": [dict(good, id=2**32)]}},
            {"type": "windows", "data": {"windows": [good, good]}},
            {"type": "windows", "data": {"windows": [dict(good, title=None)]}},
            {"type": "windows", "data": {"windows": [dict(good, title="x" * 257)]}},
            {"type": "windows", "data": {"windows": [good], "thumbs": "maybe"}},
            {"type": "windows", "data": {"windows": [good] * 0 + [dict(good, id=n) for n in range(65)]}},
            {"type": "windows", "data": {"windows": [True]}},
            {"type": "windows"},
        ]
        for message in bad:
            with self.subTest(message=str(message)[:80]):
                self.assertIsNone(protocol.read_windows(wire(message)))
        repeated = protocol.parse_message(b'{"type":"windows","type":"windows","data":{"windows":[]}}')
        self.assertIsNone(protocol.read_windows(repeated))
        self.assertIsNotNone(protocol.read_windows(wire({"type": "windows", "data": {"windows": [good]}})))


class Posted:
    def __init__(self):
        self.sent = []

    def __call__(self, peer, message):
        self.sent.append((peer, message))
        return True


class Hub(unittest.TestCase):
    def setUp(self):
        self.posted = Posted()
        self.changes = []
        self.hub = remote_windows.RemoteWindowsHub(self.posted, decode=lambda data: ("img", len(data)),
                                                   changed=lambda: self.changes.append(1))

    def answer(self, peer=MAC, thumbs="ok", windows=None):
        windows = windows if windows is not None else [
            {"id": 7, "title": "Notas", "app": "Notas", "thumb": png_of(160, 90)},
            {"id": 8, "title": "Planilha", "app": "Planilha"}]
        return self.hub.on_message(peer, wire(protocol.windows_msg(windows, thumbs)))

    def test_probe_on_link_up_only_for_a_mac(self):
        self.hub.link(NOTEBOOK, True, "Notebook", "windows")
        self.assertEqual(self.posted.sent, [])
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.assertEqual(self.posted.sent, [(MAC, protocol.windows_ask_msg(thumbs=False))])
        self.assertEqual(self.hub.ask(), 1)
        self.assertEqual(self.posted.sent[-1], (MAC, protocol.windows_ask_msg(thumbs=True)))

    def test_no_provider_until_an_answer(self):
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.assertIsNone(self.hub.provider())  # an older Mac never answers: Janelas shows this PC only
        self.assertTrue(self.answer())
        provider = self.hub.provider()
        self.assertEqual(provider.name, "Meu Mac")
        items = provider.windows()
        self.assertEqual([(i.id, i.title, i.app, i.origin) for i in items],
                         [("win:mac:7", "Notas", "Notas", "mac"), ("win:mac:8", "Planilha", "Planilha", "mac")])
        self.assertEqual(provider.thumb(items[0])[0], "img")
        self.assertIsNone(provider.thumb(items[1]))
        self.assertEqual(self.changes, [1])

    def test_answers_from_unlinked_or_malformed_are_ignored(self):
        self.assertFalse(self.answer())  # nobody linked
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.assertFalse(self.hub.on_message(MAC, wire({"type": "windows", "data": {"windows": [1]}})))
        self.assertIsNone(self.hub.provider())
        self.assertEqual(self.changes, [])

    def test_link_down_forgets(self):
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.answer()
        self.hub.link(MAC, False)
        self.assertIsNone(self.hub.provider())
        self.assertEqual(self.hub.ask(), 0)

    def test_probe_answer_keeps_thumbnails(self):
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.answer(thumbs="ok")
        self.answer(thumbs="off", windows=[{"id": 7, "title": "Notas", "app": "Notas"}])
        provider = self.hub.provider()
        self.assertIsNotNone(provider.thumb(provider.windows()[0]))
        self.assertEqual(provider.thumbs_state, "ok")

    def test_denied_is_reported(self):
        self.hub.link(MAC, True, "Meu Mac", "macos")
        self.answer(thumbs="denied")
        provider = self.hub.provider()
        self.assertEqual(provider.thumbs_state, "denied")
        self.assertIsNone(provider.thumb(provider.windows()[0]))


class MacAnswer(unittest.TestCase):
    WINDOWS = [Window(wid=7, pid=100, app="Notas", title="Notas"), Window(wid=8, pid=101, app="Planilha", title="Planilha")]

    def test_answer_with_thumbnails(self):
        reply = remote_windows.answer(wire(protocol.windows_ask_msg(True)), lambda: self.WINDOWS,
                                      lambda w: png_of(100, 60), lambda: "ok")
        read = protocol.read_windows(wire(reply))
        self.assertEqual([w["title"] for w in read["windows"]], ["Notas", "Planilha"])
        self.assertTrue(all(w["thumb"] for w in read["windows"]))

    def test_probe_and_denied_carry_no_thumbnail(self):
        asked = []
        for ask, state in ((protocol.windows_ask_msg(False), "ok"), (protocol.windows_ask_msg(True), "denied")):
            reply = remote_windows.answer(wire(ask), lambda: self.WINDOWS, lambda w: asked.append(w) or png_of(4, 4),
                                          lambda: state)
            self.assertTrue(all(w["thumb"] is None for w in protocol.read_windows(wire(reply))["windows"]))
        self.assertEqual(asked, [])  # nothing is captured when no thumbnail may go

    def test_not_an_ask(self):
        for message in (protocol.lock_msg(), protocol.windows_msg([]), {"type": "windows_ask", "data": []}):
            self.assertIsNone(remote_windows.answer(wire(message), lambda: self.WINDOWS, lambda w: None, lambda: "ok"))

    def test_failing_list_answers_empty(self):
        def broken():
            raise OSError("window server")
        with self.assertLogs("Beamer", "ERROR"):
            reply = remote_windows.answer(wire(protocol.windows_ask_msg(True)), broken, lambda w: None, lambda: "ok")
        self.assertEqual(protocol.read_windows(wire(reply))["windows"], [])


if __name__ == "__main__":
    unittest.main()
