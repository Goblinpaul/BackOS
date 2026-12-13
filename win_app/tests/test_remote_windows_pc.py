"""Front 09 on the PC: the Mac's `windows` answer reaches Janelas' provider (front 02's contract).

Synthetic data: "Meu Mac", "Notebook"; windows "Notas", "Planilha"."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core import protocol
from core.tests import pngs

import remote_windows_pc
import sender as sender_module

MAC = b"\x05" * 16
NOTEBOOK = b"\x06" * 16


def wire(message):
    return protocol.parse_message(protocol.dumps_message(message))


class FakeLinks:
    def __init__(self):
        self.up = set()

    def caps(self, peer):
        return frozenset({"text"}) if peer in self.up else frozenset()


class FakeServer:
    def caps_of(self, peer):
        return None


class FakeSender:
    def __init__(self):
        self.links = FakeLinks()


class FakeApp:
    def __init__(self):
        self.sent = []
        self.sender = FakeSender()
        self.server = FakeServer()
        self._peer_entries = [{"id": protocol.id_text(MAC), "name": "Meu Mac", "platform": "macos"},
                              {"id": protocol.id_text(NOTEBOOK), "name": "Notebook", "platform": "windows"}]
        self.remote_windows_hub = remote_windows_pc.make_hub(self)

    def _send_to(self, peer, message):
        self.sent.append((peer, message))
        return True

    @property
    def _remote_windows(self):  # the app's provider property (kvm_bridge_win._remote_windows)
        return remote_windows_pc.provider(self)


def qt_app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def spin(ms):
    from PySide6.QtCore import QElapsedTimer
    clock = QElapsedTimer()
    clock.start()
    while clock.elapsed() < ms:
        qt_app().processEvents()


def close_quietly(view):
    try:
        view.close()
    except RuntimeError:  # already freed (WA_DeleteOnClose)
        pass


class PcSide(unittest.TestCase):
    def test_mac_answer_becomes_mac_items(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, NOTEBOOK, True)
        remote_windows_pc.on_link(app, MAC, True)
        self.assertEqual(app.sent, [(MAC, protocol.windows_ask_msg(thumbs=False))])
        self.assertIsNone(remote_windows_pc.provider(app))
        answer = protocol.windows_msg([{"id": 3, "title": "Notas", "app": "Notas", "thumb": pngs.png(1, 1)},
                                       {"id": 4, "title": "Planilha", "app": "Planilha"}], "ok")
        remote_windows_pc.on_message(app, MAC, wire(answer))
        provider = remote_windows_pc.provider(app)
        self.assertEqual(provider.name, "Meu Mac")
        self.assertEqual([(w.id, w.origin) for w in provider.windows()], [("win:mac:3", "mac"), ("win:mac:4", "mac")])
        self.assertIsNone(provider.thumb(provider.windows()[1]))

    def test_link_down_only_when_no_link_is_left(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, MAC, True)
        remote_windows_pc.on_message(app, MAC, wire(protocol.windows_msg([{"id": 3, "title": "Notas", "app": "Notas"}])))
        app.sender.links.up.add(MAC)  # the other direction is still up
        remote_windows_pc.on_link(app, MAC, False)
        self.assertIsNotNone(remote_windows_pc.provider(app))
        app.sender.links.up.clear()
        remote_windows_pc.on_link(app, MAC, False)
        self.assertIsNone(remote_windows_pc.provider(app))

    def test_pc_does_not_answer_an_ask(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, MAC, True)
        app.sent.clear()
        remote_windows_pc.on_message(app, MAC, wire(protocol.windows_ask_msg(True)))
        self.assertEqual(app.sent, [])

    def test_decode_thumb(self):
        qt_app()
        image = remote_windows_pc.decode_thumb(pngs.png(1, 1))
        self.assertIsNotNone(image)
        self.assertEqual((image.width(), image.height()), (1, 1))
        self.assertIsNone(remote_windows_pc.decode_thumb(pngs.png(5000, 5000)))  # refused before decoding
        self.assertIsNone(remote_windows_pc.decode_thumb(b"\xff\xd8\xff\xd9"))

    def test_sender_routes_windows_to_its_callback(self):
        seen = []
        links = sender_module.LinkSender
        self.assertIsNotNone(links)
        fake = type("S", (), {})()
        fake.windows_callback = lambda peer, message: seen.append((peer, message["type"]))
        fake._call = lambda callback, *args: callback(*args)
        links.on_message(fake, MAC, wire(protocol.windows_msg([])))
        links.on_message(fake, MAC, wire({"type": "windows_unknown", "data": {}}))
        self.assertEqual(seen, [(MAC, "windows")])


class JanelasOpenAsks(unittest.TestCase):
    """Janelas opened: the Mac is asked with thumbnails at once and again while it is shown."""

    def setUp(self):
        qt_app()
        from PySide6.QtWidgets import QWidget
        self.app = FakeApp()
        remote_windows_pc.on_link(self.app, MAC, True)
        self.app.sent.clear()
        self.view = QWidget()
        self.view.show()

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()

    def asks(self):
        return [m for peer, m in self.app.sent if peer == MAC and m == protocol.windows_ask_msg(thumbs=True)]

    def test_ask_on_open_and_while_shown(self):
        timer = remote_windows_pc.watch(self.app, self.view, every_ms=10)
        self.assertIsNotNone(timer)
        self.assertEqual(len(self.asks()), 1)
        spin(80)
        self.assertGreater(len(self.asks()), 1)
        self.view.hide()
        self.app.sent.clear()
        spin(60)
        self.assertEqual(self.asks(), [])  # hidden: nothing more goes out

    def test_open_janelas_watches_once(self):
        opened = []
        opener = lambda app: (opened.append(app), self.view)[1]
        self.assertIs(remote_windows_pc.open_janelas(self.app, opener), self.view)
        first = self.view._remote_windows_timer
        remote_windows_pc.open_janelas(self.app, opener)  # raised again: same view, same timer
        self.assertIs(self.view._remote_windows_timer, first)
        self.assertEqual(len(opened), 2)
        self.assertEqual(len(self.asks()), 1)

    def test_nothing_asked_without_view_or_hub(self):
        self.assertIsNone(remote_windows_pc.open_janelas(self.app, lambda app: None))
        self.assertEqual(self.app.sent, [])
        self.app.remote_windows_hub = None
        self.assertIsNone(remote_windows_pc.watch(self.app, self.view))
        self.assertEqual(self.app.sent, [])

    def test_older_mac_only_this_pc_at_once(self):
        remote_windows_pc.watch(self.app, self.view, every_ms=10)
        spin(40)  # an older Mac drops every ask: no answer, no provider, nothing waits on it
        self.assertIsNone(remote_windows_pc.provider(self.app))


class JanelasRedrawsOnAnswer(unittest.TestCase):
    """Integration (10): an answer that arrives while Janelas is open redraws it (the hub's
    `changed` reaches timeline_app.refresh_remote on the GUI thread)."""

    def setUp(self):
        qt_app()
        from nativo import timeline_app
        self.ta = timeline_app
        self.model = timeline_app.load_model()
        self.assertIsNotNone(self.model)

    def open_view(self, app):
        app._config = None
        pc = [self.model.WindowItem("win:pc:1", "Planilha", "Planilha", "pc")]
        view = self.ta.open_timeline(app, model=self.model, windows=lambda: pc, thumbs=lambda _i: None,
                                     full_screen=False)
        self.addCleanup(close_quietly, view)
        return view

    def answer(self, app, title="Notas"):
        remote_windows_pc.on_message(app, MAC, wire(protocol.windows_msg(
            [{"id": 3, "title": title, "app": "Notas"}], "ok")))

    def ids(self, view):
        return [w.id for w in view.windows()]

    def test_answer_after_open_redraws(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, MAC, True)
        view = self.open_view(app)
        self.assertEqual(self.ids(view), ["win:pc:1"])
        self.assertFalse(view.remote_provider)
        self.answer(app)
        spin(30)
        self.assertEqual(sorted(self.ids(view)), ["win:mac:3", "win:pc:1"])
        self.assertTrue(view.remote_provider)
        self.assertEqual(view.remote_name, "Meu Mac")
        self.answer(app, "Roteiro")  # a later answer replaces the Mac's windows, never adds twice
        spin(30)
        self.assertEqual([w.title for w in view.windows() if w.origin == "mac"], ["Roteiro"])

    def test_chip_and_selection_survive(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, MAC, True)
        view = self.open_view(app)
        self.answer(app)
        spin(30)
        view.set_chip("windows")
        target = next(w for w in view.windows() if w.origin == "mac")
        view.state._sel = target
        self.answer(app)  # same window again
        spin(30)
        self.assertEqual(view.state.chip, "windows")
        self.assertEqual(view.state.selected, target)

    def test_answer_from_link_thread_runs_on_gui_thread(self):
        import threading
        seen = []
        app = FakeApp()
        poke = remote_windows_pc.gui_refresher(app, refresh=lambda a: seen.append(threading.current_thread()))
        worker = threading.Thread(target=poke)
        worker.start()
        worker.join()
        self.assertEqual(seen, [])  # not run on the link's thread
        spin(30)
        self.assertEqual(seen, [threading.main_thread()])

    def test_control_without_the_wiring_view_stays_stale(self):
        """Positive control: with the hub's `changed` a no-op (the wiring before this fix) the
        same answer leaves the open view as it was, so the tests above do bite."""
        app = FakeApp()
        app.remote_windows_hub = remote_windows_pc.remote_windows.RemoteWindowsHub(
            post=app._send_to, decode=remote_windows_pc.decode_thumb, changed=lambda: None)
        remote_windows_pc.on_link(app, MAC, True)
        view = self.open_view(app)
        self.answer(app)
        spin(30)
        self.assertEqual(self.ids(view), ["win:pc:1"])
        self.assertFalse(view.remote_provider)

    def test_closed_view_is_left_alone(self):
        app = FakeApp()
        remote_windows_pc.on_link(app, MAC, True)
        self.assertFalse(self.ta.refresh_remote(app))  # never opened
        view = self.open_view(app)
        view.close()
        spin(10)
        self.answer(app)
        spin(30)  # no error from a hidden or freed view
        self.assertFalse(self.ta.refresh_remote(app))


if __name__ == "__main__":
    unittest.main()
