"""Bridge app -> nativo window, with a fake app (no links, no network)."""

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core import i18n  # noqa: E402


class _State(SimpleNamespace):
    pass


class FakeApp:
    def __init__(self, paused=False, owner=None):
        self._config = SimpleNamespace(name="Office PC", appearance="dark", language="auto")
        self._peer_entries = [{"token": "a"}, {"token": "b", "laptop": True}]
        self.sender = SimpleNamespace(crossing_paused=paused, owner=owner)
        self._labels_by_id = {7: "Mac Studio"}
        self.saved = 0
        self.tray, self.quits = None, 0

    def quit(self):
        self.quits += 1

    def _peer_items(self, peers):
        return [(peers[0], "Mac Studio", _State(tone="signal", word="Linked", detail="Connected to Mac Studio."),
                 "macOS · 10.0.0.2 · port 1"),
                (peers[1], "Travel Laptop", _State(tone="amber", word="Waiting", detail="..."), "Windows")]

    def _persist(self):
        self.saved += 1
        return True


class AppBridgeTest(unittest.TestCase):
    def setUp(self):
        QApplication.instance() or QApplication([])
        from nativo import app_bridge
        self.b = app_bridge

    def tearDown(self):
        i18n.install(i18n.AUTOMATIC)

    def test_on_by_default(self):
        # BackOS: a UI nova e o padrao; so BEAMER_UI=antigo (e sinonimos) volta a anterior.
        self.assertTrue(self.b.wants_native({}))
        self.assertTrue(self.b.wants_native({"BEAMER_UI": " Nativo "}))
        self.assertFalse(self.b.wants_native({"BEAMER_UI": "antigo"}))
        self.assertFalse(self.b.wants_native({"BEAMER_UI": " Antigo "}))
        self.assertFalse(self.b.wants_native({"BEAMER_UI": "classic"}))

    def test_state_from_the_app(self):
        s = self.b.state_from_app(FakeApp(paused=True, owner=7))
        self.assertEqual(s.this_name, "Office PC")
        self.assertFalse(s.sharing)
        self.assertEqual(s.cursor_on, "Mac Studio")
        self.assertEqual(s.linked_to, "Mac Studio")
        mac, nb = s.peers
        self.assertEqual((mac.system, mac.connected), ("macOS", True))  # address never reaches the window
        self.assertNotIn("10.0.0.2", mac.system + mac.where + mac.seen)
        self.assertEqual((nb.connected, nb.seen, nb.laptop), (False, "Waiting", True))
        self.assertEqual(self.b.state_from_app(FakeApp()).cursor_on, "Office PC")

    def test_theme_and_language_persist_and_window_is_reused(self):
        app = FakeApp()
        w = self.b.show_native(app)
        self.assertEqual(w.theme, "dark")
        w.set_theme("light")
        self.assertEqual((app._config.appearance, app.saved), ("light", 1))
        w.set_theme("light")  # same value: no second save
        self.assertEqual(app.saved, 1)
        w.set_language("pt")
        self.assertEqual((app._config.language, app.saved), ("pt", 2))
        self.assertIs(self.b.show_native(app), w)
        w.close()

    def test_close_quits_only_without_a_visible_tray(self):
        real = self.b._tray_available
        try:
            self.b._tray_available = lambda: True
            for tray, quits in ((None, 1), (SimpleNamespace(isVisible=lambda: False), 1),
                                (SimpleNamespace(isVisible=lambda: True), 0)):
                app = FakeApp()
                app.tray, app.quits = tray, 0
                app.quit = lambda a=app: setattr(a, "quits", a.quits + 1)
                w = self.b.show_native(app)
                w.close()
                self.assertEqual(app.quits, quits, tray)
                self.assertFalse(w.isVisible())
            self.b._tray_available = lambda: False  # tray icon visible but no tray on this desktop
            app = FakeApp()
            app.tray, app.quits = SimpleNamespace(isVisible=lambda: True), 0
            app.quit = lambda a=app: setattr(a, "quits", a.quits + 1)
            self.b.show_native(app).close()
            self.assertEqual(app.quits, 1)
            app._closing = True  # the app itself is closing: no second quit
            self.b.show_native(app).close()
            self.assertEqual(app.quits, 1)
        finally:
            self.b._tray_available = real

    def test_share_switches_drive_the_real_pause(self):
        app = FakeApp(paused=False)
        app.toggles = 0

        def toggle():
            app.toggles += 1
            app.sender.crossing_paused = not app.sender.crossing_paused

        app.toggle_pause = toggle
        w = self.b.show_native(app)
        self.assertTrue(w.share_switch.isChecked())
        w.share_switch.click()  # off = pause
        self.assertEqual((app.toggles, app.sender.crossing_paused), (1, True))
        self.assertFalse(w.crossing_share_switch.isChecked())  # the other page follows
        w.crossing_share_switch.click()  # on again from the Crossing page
        self.assertEqual((app.toggles, app.sender.crossing_paused), (2, False))
        self.assertTrue(w.share_switch.isChecked())
        self.b.set_sharing(app, True)  # already sharing: no flip
        self.assertEqual(app.toggles, 2)
        app.sender.crossing_paused = True  # paused from the tray while hidden
        self.assertIs(self.b.show_native(app), w)
        self.assertFalse(w.share_switch.isChecked())
        w.close()

    def test_rename_saves_through_the_app_and_refreshes(self):
        app = FakeApp()
        app.saved_names = []

        def save(text):
            app.saved_names.append(text)
            app._config.name = text.strip()

        app._save_own_rename = save
        real = self.b.ask_rename
        try:
            answers = iter([None, "   ", "Desk PC"])
            self.b.ask_rename = lambda w, current: next(answers)
            w = self.b.show_native(app)
            for _ in range(3):
                w.buttons["rename"].click()
            self.assertEqual(app.saved_names, ["Desk PC"])  # cancel and blank save nothing
            self.assertEqual(w.link.this_name, "Desk PC")
            self.assertEqual(w.current, "overview")
            w.close()
        finally:
            self.b.ask_rename = real

    def test_pair_buttons_open_the_pairing_sheet(self):
        app = FakeApp()
        calls = []
        for name in ("showNormal", "raise_", "activateWindow", "_open_pairing_sheet", "_start_nearby"):
            setattr(app, name, lambda n=name: calls.append(n))
        w = self.b.show_native(app)
        w.buttons["pair_code"].click()
        self.assertEqual(calls[-1], "_open_pairing_sheet")
        self.assertNotIn("_start_nearby", calls)
        w.buttons["pair_nearby"].click()
        self.assertEqual(calls[-1], "_start_nearby")
        self.assertEqual(calls.count("showNormal"), 2)
        w.close()

    def test_tray_menu_keeps_its_items_and_follows_the_theme(self):
        from PySide6.QtWidgets import QMenu
        from nativo import tokens

        app = FakeApp()
        app._config.appearance = "dark"
        menu = QMenu()
        menu.addAction("Pause crossing")
        sub = menu.addMenu("Profile")
        app.tray_menu = menu
        self.b.style_tray_menu(menu, app._config)
        dark = tokens.palette(True, None)["menu"]
        self.assertIn(dark, menu.styleSheet())
        self.assertEqual(len(menu.actions()), 2)  # nothing dropped
        self.assertIs(sub.parent(), menu)  # the QSS reaches the submenu through the parent
        w = self.b.show_native(app)
        w.set_theme("light")
        self.assertIn(tokens.palette(False, None)["menu"], menu.styleSheet())
        self.assertNotIn(dark, menu.styleSheet())
        w.close()

    def _wired_app(self):
        app = FakeApp()
        app._config.modifier_style, app._config.files, app._config.show_in_tray = "semantic", False, True
        app.tray_available = True
        app.calls, app.ways = [], {"edge", "shortcut"}
        app._ways_in = lambda: set(app.ways)

        def ways_changed(way, on):
            app.calls.append(("ways", way, on))
            (app.ways.add if on else app.ways.discard)(way)

        def set_files(on):
            app.calls.append(("files", on))
            app._config.files = on

        def set_tray(on):
            app.calls.append(("tray", on))
            app._config.show_in_tray = on

        def set_history(on):
            app.calls.append(("history", on))
            app._config.clipboard_history = on

        app._config.clipboard_history = True
        app._ways_changed, app._set_files, app._set_show_in_tray = ways_changed, set_files, set_tray
        app._set_clipboard_history = set_history
        app.sender.update_config = lambda cfg: app.calls.append(("update_config", cfg.modifier_style))
        return app

    def _fake_autostart(self, exe="C:/x/WindowsOS.exe", mode="manual", refuse=False):
        auto = SimpleNamespace(mode=mode, sets=[])
        auto.installed_exe = lambda: exe
        auto.start_mode = lambda: auto.mode
        auto.can_run_for_current_user = lambda: True

        def set_mode(m, _exe):
            auto.sets.append(m)
            if refuse:
                raise OSError("denied")
            auto.mode = m

        auto.set_mode = set_mode
        return auto

    def test_option_switches_write_the_real_settings(self):
        app = self._wired_app()
        auto = self._fake_autostart()
        real = self.b.autostart_module
        try:
            self.b.autostart_module = lambda _a: auto
            w = self.b.show_native(app)
            sw = w.option_switches
            self.assertEqual({k: s.isChecked() for k, s in sw.items()},
                             {"edge": True, "ctrl_cmd": True, "files": False, "history": True, "clipboard": True,
                              "tray": True, "login": False})
            # only clipboard sharing is greyed: the app has no off for it
            self.assertEqual({k for k, s in sw.items() if not s.isEnabled()}, {"clipboard"})
            w.option_switches["history"].click()
            self.assertEqual((app.calls[-1], app._config.clipboard_history), (("history", False), False))
            w.option_switches["clipboard"].click()  # greyed: a click does nothing and writes nothing
            self.assertTrue(w.option_switches["clipboard"].isChecked())
            self.assertEqual(app.calls[-1], ("history", False))
            w.option_switches["edge"].click()
            self.assertEqual(app.calls[-1], ("ways", "edge", False))
            w.option_switches["ctrl_cmd"].click()
            self.assertEqual((app._config.modifier_style, app.calls[-1]), ("positional", ("update_config", "positional")))
            w.option_switches["files"].click()
            self.assertIs(app._config.files, True)
            w.option_switches["tray"].click()
            self.assertIs(app._config.show_in_tray, False)
            w.option_switches["login"].click()
            self.assertEqual((auto.sets, auto.mode), (["windows"], "windows"))
            self.assertGreaterEqual(app.saved, 1)  # ctrl_cmd saved through _persist
            self.assertEqual(w.link.options, {"edge": False, "ctrl_cmd": False, "files": True, "history": False,
                                              "clipboard": True, "tray": False, "login": True})
            w.close()
        finally:
            self.b.autostart_module = real

    def test_refused_or_unavailable_options(self):
        app = self._wired_app()
        app.tray_available = False
        real = self.b.autostart_module
        try:
            self.b.autostart_module = lambda _a: self._fake_autostart(exe=None)  # not the installed app
            w = self.b.show_native(app)
            self.assertFalse(w.option_switches["login"].isEnabled())
            self.assertFalse(w.option_switches["tray"].isEnabled())
            w.close()
            app2 = self._wired_app()
            auto = self._fake_autostart(refuse=True)
            self.b.autostart_module = lambda _a: auto
            w2 = self.b.show_native(app2)
            w2.option_switches["login"].click()  # Windows refuses: the switch goes back off
            self.assertEqual(auto.sets, ["windows"])
            self.assertFalse(w2.option_switches["login"].isChecked())
            self.assertFalse(w2.link.options["login"])
            w2.close()
        finally:
            self.b.autostart_module = real

    def test_live_tick_rebuilds_only_on_change(self):
        app = self._wired_app()
        auto = self._fake_autostart()
        asked = []
        auto.start_mode = lambda: asked.append(1) or auto.mode
        real = self.b.autostart_module
        try:
            self.b.autostart_module = lambda _a: auto
            w = self.b.show_native(app)
            self.assertTrue(w._live.isActive())
            n = len(asked)
            self.assertFalse(self.b.refresh_live(app, w))  # nothing changed
            app.sender.crossing_paused = True  # paused from the tray while the window is open
            app._config.files = True
            app._config.clipboard_history = False  # turned off in the tray's Clipboard menu
            self.assertTrue(self.b.refresh_live(app, w))
            self.assertFalse(w.share_switch.isChecked())
            self.assertTrue(w.option_switches["files"].isChecked())
            self.assertFalse(w.option_switches["history"].isChecked())
            self.assertEqual(len(asked), n)  # the tick never asks the logon task
            w.hide()
            app._config.files = False
            self.assertFalse(self.b.refresh_live(app, w))  # hidden: no work
            w.close()
        finally:
            self.b.autostart_module = real

    def test_broken_app_shows_no_machines(self):
        app = FakeApp()
        app._peer_items = lambda peers: (_ for _ in ()).throw(RuntimeError("links not up"))
        self.assertEqual(self.b.state_from_app(app).peers, [])


if __name__ == "__main__":
    unittest.main()
