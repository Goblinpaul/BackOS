"""Tray menu in the approved Mac look (same menu as the popups of the settings window).

One QSS for every menu of the nativo UI (`menu_qss`), so the tray, the language popup and the
context menus never drift apart. Labels reuse the msgids the current tray already ships in the
catalogue of core.i18n (no second translation). Wiring into kvm_bridge_win is the integration
step: this module only builds the menu from a list of handlers, it starts nothing.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QWidget

from core.i18n import N_, tr

from . import backdrop, style, texts, tokens


def menu_qss(p: dict, acrylic: bool = False) -> str:
    """`acrylic`: the menu sits on DWM Acrylic (backdrop.acrylic, opt-in) — fill = the window token
    at ACRYLIC_ALPHA and radius = the DWM ROUND clip. Otherwise the approved solid menu."""
    f = style.init_fonts()["text"]
    bg = backdrop.rgba(p['win'], backdrop.ACRYLIC_ALPHA) if acrylic else p['menu']
    radius = backdrop.MENU_RADIUS_ACRYLIC  # Win11 flyout: radius 8 (23/11 14:27)
    return f"""
    QMenu {{ background: {bg}; border: 1px solid {p['glassb']}; border-radius: {radius}px; padding: 4px;
        color: {p['t1']}; font-family: "{f}"; font-size: 14px; }}
    QMenu::item {{ height: 28px; padding: 0 12px 0 30px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {p['sel']}; color: {p['t1']}; }}
    QMenu::item:disabled {{ color: {p['t3']}; }}
    QMenu::separator {{ height: 1px; background: {p['sep']}; margin: 5px 10px; }}
    """


# (id, msgid, checkable); None = separator. Order follows the current tray of kvm_bridge_win.
TRAY_ITEMS = (
    ("status", "", False),
    None,
    ("redirect", N_("Send input across"), False),
    ("pause", N_("Pause crossing"), True),
    None,
    ("send", N_("This PC drives machines"), True),
    ("drive", N_("Machines drive this PC"), True),
    None,
    ("timeline", "Windows…", False),  # trc("section"): texts.windows_menu()
    ("settings", N_("Settings…"), False),
    None,
    ("about", N_("About BackOS"), False),
    ("quit", N_("Quit BackOS"), False),
)


def build_tray_menu(p: dict, handlers: Optional[Dict[str, Callable[[], None]]] = None, status: str = "",
                    checked: Optional[Dict[str, bool]] = None, parent: Optional[QWidget] = None) -> QMenu:
    """QMenu for the tray. `p` = tokens.palette(dark, accent); `handlers` maps item id -> callable."""
    handlers = handlers or {}
    checked = checked or {}
    m = QMenu(parent)
    m.setObjectName("trayMenu")
    m.setStyleSheet(menu_qss(p, backdrop.acrylic(m, p.get("material", "glass"))))
    m.actions_by_id = {}
    for item in TRAY_ITEMS:
        if item is None:
            m.addSeparator()
            continue
        iid, msgid, checkable = item
        a = QAction(status if iid == "status" else texts.windows_menu() if iid == "timeline" else tr(msgid), m)
        if iid == "status":
            a.setEnabled(False)
        a.setCheckable(checkable)
        if checkable:
            a.setChecked(bool(checked.get(iid)))
        fn = handlers.get(iid)
        if fn is not None:
            a.triggered.connect(lambda _c=False, f=fn: f())
        m.addAction(a)
        m.actions_by_id[iid] = a
    return m


def tray_palette(dark: bool, accent: Optional[str] = None) -> dict:
    return tokens.palette(dark, accent)
