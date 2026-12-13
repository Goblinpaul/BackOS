"""Bridge from the running WindowsApplication to the nativo settings window.

Off by default: the approved window replaces the classic one only with BEAMER_UI=nativo, until
the orchestrator flips the default after acceptance. The bridge reads what the app already knows
(`_peer_items`, `sender.crossing_paused`, the owner of the input, `_config`) and writes the
theme and language back through `_config` + `_persist()`, the one place the app saves settings.
Nothing here touches the links, the hooks or pairing.
"""

from __future__ import annotations

import os
import platform
from typing import Iterable, Optional

from .settings_window import LinkState, NativeSettingsWindow, Peer

ENV = "BEAMER_UI"


# BackOS: a UI nova e o padrao; BEAMER_UI=antigo (ou legado/old/0) volta a UI anterior.
OLD_UI = ("antigo", "legado", "old", "classic", "0", "off")


def wants_native(env: Optional[dict] = None) -> bool:
    return (env if env is not None else os.environ).get(ENV, "").strip().lower() not in OLD_UI


def link_state(this_name: str, items: Iterable, paused: bool, cursor_label: str = "") -> LinkState:
    """`items` = WindowsApplication._peer_items(): (entry, label, PeerState, where) per paired machine."""
    peers = []
    for entry, label, state, where in items:
        connected = getattr(state, "tone", "") == "signal"
        system = (where or "").split(" · ")[0]
        side = (entry or {}).get("side") or ""
        # connected: where it sits ("to the right of this PC"), else the link's own detail; the app
        # keeps no last-seen time, so an offline row says the link's word (Waiting, Dropped...)
        peers.append(Peer(label, system, "" if (side or not connected) else getattr(state, "detail", ""),
                          connected, "" if connected else getattr(state, "word", ""),
                          laptop=bool((entry or {}).get("laptop")), side=side if connected else ""))
    return LinkState(this_name=this_name, peers=peers, sharing=not paused, cursor_on=cursor_label or this_name)


def state_from_app(app, login=None) -> LinkState:
    """`login` = (on, locked) already known, so the 1 s tick never asks the logon task again."""
    cfg = getattr(app, "_config", None)
    name = (getattr(cfg, "name", "") or "") or platform.node()
    try:
        items = app._peer_items(list(getattr(app, "_peer_entries", []) or []))
    except Exception:  # a half-built app (no links yet) shows no machines rather than failing
        items = []
    sender = getattr(app, "sender", None)
    paused = bool(getattr(sender, "crossing_paused", False))
    labels = getattr(app, "_labels_by_id", {}) or {}
    owner = getattr(sender, "owner", None)
    s = link_state(name, items, paused, labels.get(owner, "") if owner is not None else "")
    s.options, s.locked = read_options(app, login)
    return s


# ------------------------------------------------------------------ switches backed by _config
def autostart_module(app):
    """The app's own autostart module (kvm_bridge_win.autostart_win), or None. Tests replace this."""
    import importlib

    try:
        return getattr(importlib.import_module(type(app).__module__), "autostart_win", None)
    except Exception:
        return None


def _login_state(app):
    """(on, locked): same rules as the classic At sign-in module, never raising."""
    auto = autostart_module(app)
    exe = auto.installed_exe() if auto is not None else None
    if exe is None:
        return False, True  # only the installed app can start at sign-in
    try:
        mode = auto.start_mode() if hasattr(auto, "start_mode") else (
            "windows" if auto.is_enabled() else "manual")
        can = auto.can_run_for_current_user()
    except OSError:
        return False, True
    on = mode != "manual"
    return on, not (can or on)


def read_options(app, login=None):
    """{key: value} of OPTION_KEYS from the app, and the keys it cannot change here."""
    cfg = getattr(app, "_config", None)
    if cfg is None:
        return {}, set(("edge", "ctrl_cmd", "files", "history", "clipboard", "tray", "login"))
    locked = {"clipboard"}  # the app always shares the clipboard: no setting to turn it off
    try:
        edge = "edge" in app._ways_in()
    except Exception:  # no crossing book yet
        edge, _ = True, locked.add("edge")
    login, login_locked = login if login is not None else _login_state(app)
    if login_locked:
        locked.add("login")
    if not getattr(app, "tray_available", True):
        locked.add("tray")
    return {"edge": edge,
            "ctrl_cmd": getattr(cfg, "modifier_style", "semantic") == "semantic",
            "files": getattr(cfg, "files", False) is True,
            "history": bool(getattr(cfg, "clipboard_history", True)),
            "clipboard": True,
            "tray": bool(getattr(cfg, "show_in_tray", True)),
            "login": login}, locked


def set_option(app, key: str, on: bool) -> None:
    """Write one switch through the app's own setter, the same one its classic page calls."""
    cfg = getattr(app, "_config", None)
    if cfg is None:
        return
    on = bool(on)
    if key == "edge":
        app._ways_changed("edge", on)
    elif key == "ctrl_cmd":
        value = "semantic" if on else "positional"
        if getattr(app, "modifier_note", None) is not None:
            app._set_modifier_style(value)
        else:  # the classic page was never built: the same three steps without its note
            cfg.modifier_style = value
            app._persist()
            app.sender.update_config(cfg)
    elif key == "files":
        app._set_files(on)
    elif key == "history":
        app._set_clipboard_history(on)  # the classic switch and the tray's "Keep clipboard history"
    elif key == "tray":
        app._set_show_in_tray(on)
    elif key == "login":
        auto = autostart_module(app)
        exe = auto.installed_exe() if auto is not None else None
        if exe is None:
            return
        try:
            if hasattr(auto, "set_mode"):
                auto.set_mode("windows" if on else "manual", exe)
            else:
                auto.set_enabled(on, exe)
        except OSError:  # Windows refused: the refresh puts the switch back
            pass


def _on_option(app, w, key: str, on: bool) -> None:
    set_option(app, key, on)
    fresh = state_from_app(app)
    if fresh.options != w.link.options or fresh.locked != w.link.locked:
        w.set_link(fresh)  # refused or adjusted by the app: show what it really holds


def refresh_live(app, w) -> bool:
    """Tick of the open window: rebuild only when the app's state differs from what it shows."""
    if not w.isVisible():
        return False
    shown = w.link
    fresh = state_from_app(app, login=(bool(shown.options.get("login", False)), "login" in shown.locked))
    if fresh == w.link:
        return False
    w.set_link(fresh)
    return True


LIVE_MS = 1000


def _tray_available() -> bool:
    from PySide6.QtWidgets import QSystemTrayIcon

    return QSystemTrayIcon.isSystemTrayAvailable()


def _install_close_rule(app, w) -> None:
    """Same rule as WindowsApplication.closeEvent: with no visible tray, closing the window quits."""
    from PySide6.QtCore import QEvent, QObject

    class _CloseRule(QObject):
        def eventFilter(self, _obj, ev):
            if ev.type() == QEvent.Type.Close and not getattr(app, "_closing", False):
                tray = getattr(app, "tray", None)
                shown = tray is not None and getattr(tray, "isVisible", lambda: False)()
                if not shown or not _tray_available():
                    app.quit()
            return False

    w._close_rule = _CloseRule(w)
    w.installEventFilter(w._close_rule)


def style_tray_menu(menu, cfg) -> None:
    """Approved look on the classic tray menu, keeping every item it has (profiles, clipboard
    history, transfers): the QSS cascades to its submenus. Theme = the saved appearance."""
    from . import style, tokens, tray_menu

    theme = getattr(cfg, "appearance", "system") or "system"
    p = tokens.palette(style.wants_dark(theme, style.system_dark()), style.system_accent())
    menu.setStyleSheet(tray_menu.menu_qss(p))


def set_sharing(app, on: bool) -> None:
    """The switch says "share"; the app keeps "paused". Flip only when they disagree."""
    sender = getattr(app, "sender", None)
    if sender is not None and bool(getattr(sender, "crossing_paused", False)) == bool(on):
        app.toggle_pause()


def ask_rename(w, current: str) -> Optional[str]:
    """Native rename dialog over `w`; the new name, or None when cancelled. Tests replace this."""
    from . import dialogs

    d = dialogs.rename(current, w.palette())
    d.setParent(w, d.windowFlags())
    return d.value() if d.exec() else None


def rename_this_pc(app, w) -> None:
    """Same save as the classic inline rename (_save_own_rename: settings file, stamp, name sync)."""
    cfg = getattr(app, "_config", None)
    text = ask_rename(w, (getattr(cfg, "name", "") or "") or platform.node())
    if text is None or not text.strip():
        return
    app._save_own_rename(text)


def open_pairing(app, nearby: bool) -> None:
    """Pairing still runs in the classic sheet (codes, nearby search, PIN): show it rather than
    re-implement the protocol UI. The nativo pairing sheet is a later step of this front."""
    app.showNormal()
    app.raise_()
    app.activateWindow()
    if nearby:
        app._start_nearby()
    else:
        app._open_pairing_sheet()


def _on_action(app, w, aid: str) -> None:
    if aid == "rename":
        rename_this_pc(app, w)
    elif aid in ("pair_code", "pair_nearby"):
        open_pairing(app, nearby=aid == "pair_nearby")
        return
    w.set_link(state_from_app(app))


def show_native(app) -> NativeSettingsWindow:
    """Open (or raise) the nativo window for `app`; theme and language persist in its config."""
    cfg = getattr(app, "_config", None)
    w = getattr(app, "_nativo_window", None)
    if w is None:
        w = NativeSettingsWindow(state_from_app(app), theme=getattr(cfg, "appearance", "system") or "system",
                                 language=getattr(cfg, "language", "auto") or "auto")

        def save(field, value):
            if cfg is not None and getattr(cfg, field, None) != value:
                setattr(cfg, field, value)
                app._persist()
            if field == "appearance" and getattr(app, "tray_menu", None) is not None:
                style_tray_menu(app.tray_menu, cfg)

        w.themeChanged.connect(lambda v: save("appearance", v))
        w.languageChanged.connect(lambda v: save("language", v))
        w.sharingToggled.connect(lambda on: set_sharing(app, on))
        w.action.connect(lambda aid: _on_action(app, w, aid))
        w.optionToggled.connect(lambda key, on: _on_option(app, w, key, on))
        w.geometryChanged.connect(lambda v: save("settings_window_geometry", v))
        w.place(getattr(cfg, "settings_window_geometry", "") or "")  # D-KEY-2: centered once, then remembered
        _install_close_rule(app, w)
        from PySide6.QtCore import QTimer

        w._live = QTimer(w)  # pause from the tray, a peer coming online: shown while open
        w._live.setInterval(LIVE_MS)
        w._live.timeout.connect(lambda: refresh_live(app, w))
        w._live.start()
        app._nativo_window = w
    else:
        w.set_link(state_from_app(app))  # reopened: pause, name and peers may have changed meanwhile
    w.showNormal()
    w.raise_()
    w.activateWindow()
    return w
