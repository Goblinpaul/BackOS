"""The clipboard `sensivel` flag: wire shape, an older peer without the field, and history on receive."""

import unittest
from unittest import mock

from core import clipboard_history as ch
from core import protocol


class FakeModule:
    def __init__(self):
        self.written = []
        self.ok = True

    def set_contents(self, text, png, *, sensivel=False):
        self.written.append((text, png, sensivel))
        return self.ok


class OldPeerModule:
    """A platform module from before `sensivel` existed: two positional args only."""

    def __init__(self):
        self.written = []
        self.ok = True

    def set_contents(self, text, png):
        self.written.append((text, png))
        return self.ok


class ProtocolTests(unittest.TestCase):
    def test_plain_message_omits_the_field(self):
        self.assertEqual(protocol.clipboard_msg("hi"), {"type": "clipboard", "data": {"text": "hi"}})
        self.assertEqual(protocol.clipboard_msg("hi", sensivel=False), {"type": "clipboard", "data": {"text": "hi"}})

    def test_sensitive_message_includes_true_only(self):
        self.assertEqual(
            protocol.clipboard_msg("segredo", sensivel=True),
            {"type": "clipboard", "data": {"text": "segredo", "sensivel": True}},
        )

    def test_read_of_an_older_peer_has_no_flag(self):
        read = protocol.read_clipboard({"type": "clipboard", "data": {"text": "hi"}})
        self.assertEqual(read["text"], "hi")
        self.assertNotIn("sensivel", read)

    def test_read_keeps_a_literal_true(self):
        read = protocol.read_clipboard(protocol.clipboard_msg("segredo", sensivel=True))
        self.assertEqual(read, {"text": "segredo", "image": None, "sensivel": True})

    def test_non_true_values_are_ignored_and_the_payload_still_arrives(self):
        for value in (False, "yes", 1, None, {"x": 1}):
            with self.subTest(value=value):
                read = protocol.read_clipboard({"type": "clipboard", "data": {"text": "hi", "sensivel": value}})
                self.assertEqual(read["text"], "hi")
                self.assertNotIn("sensivel", read)

    def test_unknown_keys_are_still_ignored(self):
        read = protocol.read_clipboard({"type": "clipboard", "data": {"text": "hi", "z": 1, "sensivel": True}})
        self.assertEqual(read, {"text": "hi", "image": None, "sensivel": True})

    def test_capability_name_fits_the_handshake(self):
        self.assertEqual(protocol.CLIPBOARD_SENSITIVE_CAP, "clipboard_sensitive")
        self.assertLessEqual(len(protocol.CLIPBOARD_SENSITIVE_CAP), 32)
        self.assertTrue(protocol.CLIPBOARD_SENSITIVE_CAP.isascii())


class HistoryReceiveTests(unittest.TestCase):
    def test_sensitive_peer_write_is_skipped_and_the_module_gets_the_flag(self):
        history = ch.ClipboardHistory()
        module = FakeModule()
        observed = ch.ObservedClipboard(module, history, peer_origin="mac")
        read = protocol.read_clipboard(protocol.clipboard_msg("segredo", sensivel=True))
        self.assertTrue(observed.set_contents(read["text"], read["image"], sensivel=read.get("sensivel") is True))
        self.assertEqual(module.written, [("segredo", None, True)])
        self.assertEqual(len(history), 0)
        self.assertEqual(observed.skipped_sensitive, 1)

    def test_plain_peer_write_is_recorded(self):
        history = ch.ClipboardHistory()
        module = FakeModule()
        observed = ch.ObservedClipboard(module, history, peer_origin="mac")
        read = protocol.read_clipboard({"type": "clipboard", "data": {"text": "oi"}})
        self.assertTrue(observed.set_contents(read["text"], read["image"], sensivel=read.get("sensivel") is True))
        self.assertEqual(module.written, [("oi", None, False)])
        self.assertEqual([(e.text, e.origin) for e in history.entries()], [("oi", "mac")])
        self.assertEqual(observed.skipped_sensitive, 0)

    def test_old_module_without_the_kwarg_still_skips_history_when_marked(self):
        history = ch.ClipboardHistory()
        module = OldPeerModule()
        observed = ch.ObservedClipboard(module, history)
        self.assertTrue(observed.set_contents("segredo", None, sensivel=True))
        self.assertEqual(module.written, [("segredo", None)])
        self.assertEqual(len(history), 0)
        self.assertEqual(observed.skipped_sensitive, 1)

    def test_mac_to_pc_and_pc_to_mac_use_the_same_flag(self):
        # Both directions share one field; a receiver only needs that flag to skip history.
        for origin, text in (("mac", "do-mac"), ("pc", "do-pc")):
            with self.subTest(origin=origin):
                history = ch.ClipboardHistory()
                module = FakeModule()
                observed = ch.ObservedClipboard(module, history, peer_origin=origin)
                msg = protocol.clipboard_msg(text, sensivel=True)
                read = protocol.read_clipboard(msg)
                observed.set_contents(read["text"], read["image"], sensivel=read.get("sensivel") is True)
                self.assertEqual(len(history), 0)
                self.assertEqual(module.written[-1], (text, None, True))


class SenderMarkTests(unittest.TestCase):
    def test_last_read_sensitive_becomes_the_wire_flag(self):
        class Reader:
            def last_read_sensitive(self):
                return True
        clipboard = Reader()
        sensivel = clipboard.last_read_sensitive() is True
        self.assertIn("sensivel", protocol.clipboard_msg("x", sensivel=sensivel)["data"])

    def test_a_failing_check_is_sent_as_plain(self):
        class Reader:
            def last_read_sensitive(self):
                raise RuntimeError("provider")
        clipboard = Reader()
        sensivel = False
        check = getattr(clipboard, "last_read_sensitive", None)
        if callable(check):
            try:
                sensivel = check() is True
            except Exception:
                sensivel = False
        self.assertNotIn("sensivel", protocol.clipboard_msg("x", sensivel=sensivel)["data"])


class WriteContentsTests(unittest.TestCase):
    def test_two_arg_module_does_not_receive_the_flag(self):
        class Old:
            def set_contents(self, text, png):
                self.seen = (text, png)
                return True
        module = Old()
        self.assertTrue(ch.write_contents(module, "x", None, sensivel=True))
        self.assertEqual(module.seen, ("x", None))

    def test_keyword_module_receives_the_flag(self):
        class New:
            def set_contents(self, text, png, *, sensivel=False):
                self.seen = (text, png, sensivel)
                return True
        module = New()
        self.assertTrue(ch.write_contents(module, "x", None, sensivel=True))
        self.assertEqual(module.seen, ("x", None, True))

    def test_args_only_mock_side_effect_is_not_given_the_flag(self):
        calls = []
        def write(*args):
            calls.append(args)
            return True
        module = mock.Mock()
        module.set_contents.side_effect = write
        self.assertTrue(ch.write_contents(module, "x", None, sensivel=True))
        self.assertEqual(calls, [("x", None)])




if __name__ == "__main__":
    unittest.main()
