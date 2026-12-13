"""Front 09 on the Mac: the answer to the PC's `windows_ask`, with fakes for SCK and AppKit.

Synthetic data: windows "Notas", "Planilha"."""

import unittest

from core import protocol
from core.tests.test_remote_windows import jpeg_of
from core.window_switcher import Window

import remote_windows_mac

WINDOWS = [Window(wid=21, pid=300, app="Notas", title="Notas"),
           Window(wid=22, pid=301, app="Planilha", title="Planilha")]


class FakeThumbnails:
    def __init__(self, granted=True):
        self.granted = granted
        self.asked = []

    def available(self):
        return self.granted

    def request(self, windows, on_ready):
        self.asked.append([w.wid for w in windows])
        for w in windows:
            on_ready(w.wid, ("image", w.wid))


def encode(image, scale, quality):
    return jpeg_of(max(1, int(1600 * scale)), max(1, int(900 * scale)))


def wire(message):
    return protocol.parse_message(protocol.dumps_message(message))


class Answer(unittest.TestCase):
    def make(self, granted=True, thumbnails=True):
        self.thumbs = FakeThumbnails(granted) if thumbnails else None
        return remote_windows_mac.MacWindowsAnswer(lambda: list(WINDOWS), self.thumbs,
                                                   preflight=lambda: granted, encode=encode,
                                                   size_of=lambda image: (1600.0, 900.0))

    def test_first_answer_lists_then_thumbnails_follow(self):
        answer = self.make()
        first = protocol.read_windows(wire(answer.answer(wire(protocol.windows_ask_msg(True)))))
        self.assertEqual([(w["id"], w["title"], w["app"]) for w in first["windows"]],
                         [(21, "Notas", "Notas"), (22, "Planilha", "Planilha")])
        self.assertEqual(first["thumbs"], "ok")
        self.assertTrue(all(w.get("thumb") is None for w in first["windows"]))
        self.assertEqual(self.thumbs.asked, [[21, 22]])
        second = protocol.read_windows(wire(answer.answer(wire(protocol.windows_ask_msg(True)))))
        thumbs = [w.get("thumb") for w in second["windows"]]
        self.assertTrue(all(t is not None and protocol.thumb_fits(t) for t in thumbs))

    def test_without_screen_recording_no_capture_and_denied(self):
        answer = self.make(granted=False)
        read = protocol.read_windows(wire(answer.answer(wire(protocol.windows_ask_msg(True)))))
        self.assertEqual(read["thumbs"], "denied")
        self.assertEqual(len(read["windows"]), 2)
        self.assertEqual(self.thumbs.asked, [])  # never captured, never asked for the permission

    def test_probe_without_thumbs_captures_nothing(self):
        answer = self.make()
        read = protocol.read_windows(wire(answer.answer(wire(protocol.windows_ask_msg(False)))))
        self.assertEqual(read["thumbs"], "off")
        self.assertEqual(self.thumbs.asked, [])

    def test_other_messages_get_no_answer(self):
        self.assertIsNone(self.make().answer(wire(protocol.lock_msg())))

    def test_fit_thumb_limits(self):
        fitted = remote_windows_mac.fit_thumb(lambda s, q: jpeg_of(int(3000 * s), int(2000 * s)), (3000, 2000))
        self.assertIsNotNone(fitted)
        self.assertTrue(protocol.thumb_fits(fitted))
        # Positive control: an encoder that never fits within the limit gives nothing.
        too_big = remote_windows_mac.fit_thumb(lambda s, q: jpeg_of(100, 100, pad=protocol.WINDOWS_THUMB_BYTES), (100, 100))
        self.assertIsNone(too_big)
        self.assertIsNone(remote_windows_mac.fit_thumb(lambda s, q: b"x", (0, 10)))


if __name__ == "__main__":
    unittest.main()
