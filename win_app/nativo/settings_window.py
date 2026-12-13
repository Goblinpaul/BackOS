"""Settings window in the Windows 11 Settings look (pedido 23/11 14:27, mockups win11-final/*.png):
integrated title bar (BackOS icon + name, "Find a setting" search, min/max/close), Mica backdrop,
NavigationView with colored Fluent glyphs and the accent pill, 28 px page title, one Fluent card
per row.

Sizes: 1000x720 by default, NavigationView 280 (240 from 720 to 899, 56 px icon rail below 720),
minimum 560x400, content scrolls instead of shrinking. Remembers its normal frame. Theme
(System/Light/Dark) and language (Automatic + the catalogue languages of core.i18n) apply live,
without restart. The Mac keeps the System Settings look (mac_app/nativo_mac.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
                               QAbstractButton)

from core import i18n
from core.i18n import N_, tr

from . import backdrop, frame, geometry, style, texts, tokens
from .tray_menu import menu_qss
from .widgets import (BrandMark, Button, CaptionButton, Foot, Glyph, Group, Keycaps, PopupButton, Row, SearchField,
                      SidebarItem, Switch, Themed, label, muted, section, status, themed_children)


@dataclass
class Peer:
    name: str
    system: str
    where: str = ""
    connected: bool = False
    seen: str = ""
    laptop: bool = False
    side: str = ""     # "right"/"left"/"top"/"bottom": the row says it in the UI language
    seen_at: str = ""  # "22:10": the row says "last seen at 22:10" in the UI language


# same catalogue entries as the classic diagram (pages_win.SIDE_WORDS): no second translation
SIDE_WORDS = {"right": N_("to the right of this PC"), "left": N_("to the left of this PC"),
              "top": N_("above this PC"), "bottom": N_("below this PC")}


def peer_line(peer: "Peer") -> str:
    """'macOS · à direita deste PC' / 'Windows 11 · visto pela última vez às 22:10', translated."""
    if peer.side in SIDE_WORDS:
        place = tr(SIDE_WORDS[peer.side])
    elif peer.seen_at:
        place = tr("last seen at {time}").format(time=peer.seen_at)
    else:
        place = peer.where or peer.seen
    return " · ".join(x for x in (peer.system, place) if x)


def peer_status(peer: "Peer") -> str:
    """Mockup words: Connected / Off the network (pt Conectado / Fora da rede)."""
    return tr("Connected") if peer.connected else tr("Off the network")


@dataclass
class LinkState:
    this_name: str = "Office PC"
    peers: List[Peer] = field(default_factory=list)
    sharing: bool = True
    cursor_on: str = ""
    # Switches backed by a real setting of the app, by key (OPTION_KEYS); a key not given shows on.
    options: Dict[str, bool] = field(default_factory=dict)
    # Keys the app cannot change here (e.g. start at sign-in outside the installed app): greyed.
    locked: set = field(default_factory=set)

    @property
    def linked_to(self) -> Optional[str]:
        return next((p.name for p in self.peers if p.connected), None)


# Switches the app backs with a setting (app_bridge.OPTIONS). "clipboard" has no off in the app
# (sharing is always on): it shows on and greyed, never a switch that does nothing. The others on
# Things the app always does with no setting at all (Windows sources, the Markup bar) are
# _fixed_switch: on and greyed too. Every Switch on a page is one of the two, or the share switch.
OPTION_KEYS = ("edge", "ctrl_cmd", "files", "history", "clipboard", "tray", "login")

PAGE_TITLES = {pid: lab for pid, lab, *_ in (x for x in tokens.SIDEBAR if x)}


class TitleBar(Themed, QWidget):
    """48 px integrated caption: the BackOS icon (16) + name CENTERED on the bar (pedido 23/11 14:50,
    "a barra de cima ta sem a logo e centraliza o nome do app"), min / max / close at the right. A
    spacer as wide as the three buttons on the left keeps the name on the window's center. Empty
    parts, the icon and the name drag the window (frame.py)."""

    def __init__(self, window: "NativeSettingsWindow"):
        super().__init__()
        self.setObjectName("titlebar")
        self.setFixedHeight(tokens.TITLEBAR_H)
        self.win = window
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.lead = QWidget()  # balances the caption buttons so the name sits on the true center
        self.lead.setFixedWidth(3 * tokens.CAPTION_W)
        self.lead.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self.lead)
        lay.addStretch(1)
        self.icon = BrandMark(tokens.TITLE_ICON, 3)
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(8)
        self.name = label("BackOS", tokens.FONT_SMALL)
        lay.addWidget(self.name, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addStretch(1)
        self.min = CaptionButton("minimize", tr("Minimize"))
        self.max = CaptionButton("maximize", tr("Maximize"))
        self.close_btn = CaptionButton("close", tr("Close"))
        self.min.clicked.connect(window.showMinimized)
        self.max.clicked.connect(window.toggle_maximized)
        self.close_btn.clicked.connect(window.close)
        for b in (self.min, self.max, self.close_btn):
            lay.addWidget(b)
        self.caption_buttons = (self.min, self.max, self.close_btn)

    def set_palette(self, p):
        super().set_palette(p)
        for b in self.caption_buttons:
            b.set_palette(p)

    def is_caption(self, x: float, y: float) -> bool:
        """Empty title bar (or its icon / name) at window point (x, y): drags the window."""
        from PySide6.QtCore import QPoint

        if y >= self.height() or y < 0:
            return False
        child = self.childAt(self.mapFrom(self.win, QPoint(int(x), int(y))))
        return child is None or child in (self.icon, self.name, self.lead)


def stylesheet(p: dict, mica: bool = False) -> str:
    """`mica`: the window lets the system backdrop through (backdrop.py); otherwise it paints the
    solid Win11 fallback. Everything else is transparent over it, the cards paint themselves."""
    f = style.init_fonts()["text"]
    root = "transparent" if mica else p['win']
    return f"""
    QWidget#nativoRoot {{ background: {root}; }}
    QWidget#titlebar, QWidget#body {{ background: transparent; }}
    QWidget#sidebar {{ background: transparent; border-right: 1px solid {p['sep']}; }}
    QWidget#main, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QLabel {{ color: {p['t1']}; background: transparent; font-family: "{f}"; }}
    QLabel[role="t2"] {{ color: {p['t2']}; }}
    QLabel[role="t3"] {{ color: {p['t3']}; }}
    QLineEdit#search {{ background: {p['field']}; border: 1px solid {p['field_b']}; border-radius: 4px;
        padding: 0 8px 0 12px; color: {p['t1']}; selection-background-color: {p['accent']};
        font-family: "{f}"; font-size: {tokens.FONT_SIZE}px; }}
    QLineEdit#search:focus {{ border-bottom: 2px solid {p['accent']}; }}
    {menu_qss(p)}
    QScrollBar:vertical {{ width: 8px; background: transparent; }}
    QScrollBar::handle:vertical {{ background: {p['t3']}; border-radius: 3px; min-height: 30px; margin: 0 2px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    """


class NativeSettingsWindow(QWidget):
    themeChanged = Signal(str)
    languageChanged = Signal(str)
    openTimeline = Signal()
    sharingToggled = Signal(bool)  # "Share keyboard and mouse" (Overview and Crossing): on = not paused
    action = Signal(str)  # "rename", "pair_code", "pair_nearby": the app runs its own flow
    optionToggled = Signal(str, bool)  # one of OPTION_KEYS, by the user only
    geometryChanged = Signal(str)  # normal frame "x,y,w,h,dpr", debounced 500 ms and on close

    def __init__(self, link: Optional[LinkState] = None, theme: str = "system", language: str = i18n.AUTOMATIC,
                 accent: Optional[str] = None, system_dark: Optional[Callable[[], bool]] = None,
                 material: Optional[str] = None):
        super().__init__()
        self.setObjectName("nativoRoot")
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setWindowTitle("BackOS")
        self.setMinimumSize(*tokens.WINDOW_MIN)
        self.rail = None
        self._geo_last = ""
        self._geo_timer = QTimer(self)
        self._geo_timer.setSingleShot(True)
        self._geo_timer.setInterval(tokens.GEOMETRY_DEBOUNCE_MS)
        self._geo_timer.timeout.connect(self._emit_geometry)
        self.resize(*tokens.WINDOW_DEFAULT)
        self.link = link or LinkState()
        self.theme = theme
        self.language = language
        self._accent = accent if accent is not None else style.system_accent()
        # Settings' own tones of that accent (only for the system's accent, not a given one)
        self._accent_palette = style.accent_palette() if accent is None else None
        self._system_dark = system_dark or style.system_dark
        # glass / solid (transparency effects off) / hc (high contrast, system colors); tests set it
        self.material = material or style.material_mode()
        self._hc = style.system_hc_colors() if self.material == "hc" else None
        self.mica = backdrop.wanted(self.material)  # glass, Win11 22H2+, BEAMER_MICA=0 turns it off
        self.mica_applied = False
        self.custom_frame = frame.wanted()  # integrated title bar on the real Windows platform
        if self.custom_frame:
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        if self.mica:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._frame_installed = False
        self.history: List[str] = []
        self.future: List[str] = []
        self.current = "overview"
        self.items: Dict[str, SidebarItem] = {}
        self.pages: Dict[str, QWidget] = {}
        style.init_fonts()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.titlebar = TitleBar(self)
        outer.addWidget(self.titlebar)
        body = QWidget()
        body.setObjectName("body")
        outer.addWidget(body, 1)
        root = QHBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(tokens.SIDEBAR_W)
        root.addWidget(self.sidebar)
        main = QWidget()
        main.setObjectName("main")
        for w in (self.sidebar, main, body, self.titlebar):  # their own QSS background
            w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        root.addWidget(main, 1)
        mlay = QVBoxLayout(main)
        mlay.setContentsMargins(0, 0, 0, 0)
        mlay.setSpacing(0)
        self.title = label("", tokens.PAGE_TITLE, "semibold")
        self.title.setFont(style.font(tokens.PAGE_TITLE, "semibold", display=True))
        self.title.setFixedHeight(tokens.PAGE_TITLE_TOP + tokens.PAGE_TITLE_LINE + tokens.PAGE_TITLE_BOTTOM)
        self.title.setContentsMargins(tokens.CONTENT_PAD_H, tokens.PAGE_TITLE_TOP, tokens.CONTENT_PAD_H,
                                      tokens.PAGE_TITLE_BOTTOM)
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        mlay.addWidget(self.title)
        self.stack = QStackedWidget()
        mlay.addWidget(self.stack, 1)

        QShortcut(QKeySequence("Alt+Left"), self, activated=self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, activated=self.go_forward)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.search.setFocus())
        QShortcut(QKeySequence("Ctrl+E"), self, activated=lambda: self.search.setFocus())

        self.rebuild()
        self.apply_theme()
        style.watch_system(self.apply_theme)

    # -------------------------------------------------------------- theme and language
    @property
    def dark(self) -> bool:
        return style.wants_dark(self.theme, self._system_dark())

    def palette(self) -> dict:
        return tokens.palette(self.dark, self._accent, self.material, self._hc, self._accent_palette)

    def apply_theme(self) -> None:
        p = self.palette()
        self.p = p
        self.setStyleSheet(stylesheet(p, self.mica))
        for w in themed_children(self):
            w.set_palette(p)
        if self.custom_frame or self.mica:
            backdrop.set_dark(int(self.winId()), p["dark"])
        else:
            style.apply_caption(self, p)

    def set_theme(self, choice: str) -> None:
        if choice not in tokens.THEMES:
            return
        self.theme = choice
        self.apply_theme()
        if "appearance" in self.pages:
            self._rebuild_page("appearance")
        self.themeChanged.emit(choice)

    def set_language(self, choice: str) -> None:
        self.language = choice
        i18n.install(choice)
        self.rebuild()
        self.apply_theme()
        self.languageChanged.emit(choice)

    def language_options(self):
        auto_code = i18n.resolve(i18n.AUTOMATIC)
        auto = tr("Automatic") + " — " + i18n.LANGUAGES.get(auto_code, auto_code)
        opts = [(i18n.AUTOMATIC, auto), (None, "")]
        opts += [(code, name) for code, name in i18n.LANGUAGES.items()]
        return opts

    # -------------------------------------------------------------- structure
    def rebuild(self) -> None:
        cur = self.current
        lay = self.sidebar.layout()
        if lay is None:
            lay = QVBoxLayout(self.sidebar)
        _clear(lay)
        lay.setContentsMargins(tokens.SIDEBAR_PAD, tokens.SIDEBAR_TOP, tokens.SIDEBAR_PAD, 8)
        lay.setSpacing(2)
        lay.addWidget(self._account())
        # Win11 Settings: "Localizar uma configuração" heads the NavigationView, under the profile
        # (moved out of the title bar so the app name can sit on its center, pedido 23/11 14:50)
        self.search = SearchField(tr("Find a setting"))
        self.search.textChanged.connect(self.filter_sidebar)
        lay.addWidget(self.search)
        lay.addSpacing(tokens.SEARCH_GAP)
        self.items = {}
        for it in tokens.SIDEBAR:
            if it is None:
                if tokens.SIDEBAR_GROUP_GAP:
                    lay.addSpacing(tokens.SIDEBAR_GROUP_GAP)
                continue
            pid, text, glyph, color = it
            item = SidebarItem(pid, texts.label(pid, text), glyph, color)
            item.clicked.connect(lambda _c=False, x=pid: self.show_page(x))
            self.items[pid] = item
            lay.addWidget(item)
        lay.addStretch(1)
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.pages = {}
        for pid in PAGE_TITLES:
            self.pages[pid] = self._wrap(self._build(pid))
            self.stack.addWidget(self.pages[pid])
        self.show_page(cur, record=False)
        self.rail = None  # fresh search/items: apply rail or full sidebar again
        self._apply_sidebar_width()

    def _rebuild_page(self, pid: str) -> None:
        old = self.pages[pid]
        idx = self.stack.indexOf(old)
        new = self._wrap(self._build(pid))
        self.stack.insertWidget(idx, new)
        self.stack.removeWidget(old)
        old.deleteLater()
        self.pages[pid] = new
        if self.current == pid:
            self.stack.setCurrentWidget(new)
        p = self.palette()
        for w in themed_children(new):
            w.set_palette(p)

    def _account(self) -> QWidget:
        """Profile head of the NavigationView: the BackOS icon (48), this PC's name and the link."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 10, 8, 16)
        lay.setSpacing(12)
        self.app_icon = BrandMark(tokens.APP_ICON, 10)
        lay.addWidget(self.app_icon)
        self.account_text = QWidget()
        col = QVBoxLayout(self.account_text)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addStretch(1)
        # a long device name or "Ligado ao …" ends in "…" (tooltip = whole)
        col.addWidget(label(self.link.this_name, weight="semibold", elide=True))
        peer = self.link.linked_to
        col.addWidget(status(tr("Linked to {name}").format(name=peer) if peer else tr("Not linked"),
                             "green" if peer else "mute", elide=True, size=tokens.FONT_SMALL))
        col.addStretch(1)
        lay.addWidget(self.account_text, 1)
        self.account = w
        return w

    # -------------------------------------------------------------- compact window
    def _apply_sidebar_width(self) -> None:
        sw = geometry.sidebar_width(self.width())
        rail = sw == tokens.SIDEBAR_RAIL
        if self.sidebar.width() != sw:
            self.sidebar.setFixedWidth(sw)
        if rail == self.rail:
            return
        self.rail = rail
        self.search.setVisible(not rail)
        self.account_text.setVisible(not rail)
        self.app_icon.setFixedSize(*(((32, 32)) if rail else (tokens.APP_ICON, tokens.APP_ICON)))
        al = self.account.layout()
        pad = (sw - 2 * tokens.SIDEBAR_PAD - self.app_icon.width()) // 2 if rail else 8
        m = al.contentsMargins()
        al.setContentsMargins(pad, m.top(), 0 if rail else 8, m.bottom())
        for item in self.items.values():
            item.set_rail(rail)

    def showEvent(self, e):
        super().showEvent(e)
        self._drop_search_focus()
        QTimer.singleShot(0, self._drop_search_focus)
        hwnd = int(self.winId())
        if self.custom_frame and not self._frame_installed:
            self._frame_installed = frame.install(self)
            backdrop.round_corners(hwnd)  # Win11 rounded corners on the frameless window
        if self.mica and not self.mica_applied:
            backdrop.set_dark(hwnd, self.dark)
            self.mica_applied = backdrop.apply(hwnd, backdrop.DWMSBT_MAINWINDOW)
            if not self.mica_applied:  # no Mica after all (older build): the solid fallback
                self.mica = False
                self.apply_theme()

    def nativeEvent(self, event_type, message):
        if self.custom_frame and self._frame_installed:
            try:
                r = frame.handle(self, message, self.titlebar.is_caption)
            except Exception:  # never let a hit-test bug take the window down
                r = None
            if r is not None:
                return True, r
        return super().nativeEvent(event_type, message)

    def _drop_search_focus(self) -> None:
        """Settings opens with nothing focused, not with the caret in the search box."""
        if not getattr(self, "_opened", False) and self.focusWidget() is self.search and not self.search.text():
            self.setFocus(Qt.FocusReason.OtherFocusReason)

    def toggle_maximized(self) -> None:
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def changeEvent(self, e):
        super().changeEvent(e)
        from PySide6.QtCore import QEvent

        if e.type() == QEvent.Type.WindowStateChange:
            self.titlebar.max.maximized = self.isMaximized()
            self.titlebar.max.update()
        elif e.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow() and not getattr(self, "_opened", False):
                self._drop_search_focus()
                QTimer.singleShot(0, self._drop_search_focus)
                QTimer.singleShot(300, lambda: setattr(self, "_opened", True))
            for b in self.titlebar.caption_buttons:
                b.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._apply_sidebar_width()
        self._geo_timer.start()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._geo_timer.start()

    def closeEvent(self, e):
        self._emit_geometry()
        super().closeEvent(e)

    def normal_frame(self) -> Optional[str]:
        """'x,y,w,h,dpr' of the normal frame, None while maximized, minimized or full screen."""
        st = self.windowState()
        if st & (Qt.WindowState.WindowMaximized | Qt.WindowState.WindowMinimized | Qt.WindowState.WindowFullScreen):
            return None
        g = self.geometry()
        scr = self.screen()
        dpr = scr.devicePixelRatio() if scr is not None else 1.0
        return geometry.encode(g.x(), g.y(), g.width(), g.height(), dpr)

    def _emit_geometry(self) -> None:
        s = self.normal_frame()
        if s and self.isVisible() and s != self._geo_last:
            self._geo_last = s
            self.geometryChanged.emit(s)

    def place(self, saved: str = "") -> None:
        """Open centered the first time; afterwards the saved normal frame, kept on a live screen."""
        from PySide6.QtGui import QCursor, QGuiApplication

        screens = []
        for s in QGuiApplication.screens():
            a = s.availableGeometry()
            screens.append((a.x(), a.y(), a.width(), a.height(), s.devicePixelRatio()))
        cur = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if cur is None:
            return
        a = cur.availableGeometry()
        x, y, w, h = geometry.place(saved, screens, (a.x(), a.y(), a.width(), a.height(), cur.devicePixelRatio()))
        self.setGeometry(x, y, w, h)
        self._geo_last = geometry.encode(x, y, w, h, cur.devicePixelRatio()) if not saved else saved

    def _wrap(self, content: QWidget) -> QWidget:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content.setObjectName("page")
        sc.setWidget(content)
        bar = sc.verticalScrollBar()

        def keep_margin(*_a):
            # the 8 px bar sits in the 24 px gutter, so cards keep 24/24 from the window while scrolling
            lay = content.layout()
            if lay is None:
                return
            m = lay.contentsMargins()
            right = tokens.CONTENT_PAD_H - (bar.sizeHint().width() if bar.maximum() > 0 else 0)
            if m.right() != right:
                lay.setContentsMargins(m.left(), m.top(), right, m.bottom())

        bar.rangeChanged.connect(keep_margin)
        keep_margin()
        return sc

    def filter_sidebar(self, text: str) -> None:
        from .search import matches  # all words, any order, no accents/case

        for pid, item in self.items.items():
            item.setVisible(matches(text, item.label.text(), pid))

    # -------------------------------------------------------------- navigation
    def show_page(self, pid: str, record: bool = True) -> None:
        if pid not in self.pages:
            pid = "overview"
        if record and pid != self.current:
            self.history.append(self.current)
            self.future.clear()
        self.current = pid
        self.stack.setCurrentWidget(self.pages[pid])
        self.title.setText(texts.label(pid, PAGE_TITLES[pid]))
        for k, item in self.items.items():
            item.setChecked(k == pid)
            item.update()

    def go_back(self) -> None:
        if self.history:
            self.future.append(self.current)
            self.show_page(self.history.pop(), record=False)

    def go_forward(self) -> None:
        if self.future:
            self.history.append(self.current)
            self.show_page(self.future.pop(), record=False)

    # -------------------------------------------------------------- actions
    def _share_switch(self) -> Switch:
        sw = Switch(self.link.sharing, tr("Share keyboard and mouse"))
        sw.clicked.connect(self._sharing_clicked)  # clicked = the user only, never setChecked
        return sw

    def _sharing_clicked(self, on: bool) -> None:
        self.link.sharing = bool(on)
        for sw in self._share_switches():
            if sw.isChecked() != self.link.sharing:
                sw.setChecked(self.link.sharing)
        self.sharingToggled.emit(self.link.sharing)

    def _share_switches(self) -> List[Switch]:
        out = []
        for name in ("share_switch", "crossing_share_switch"):
            sw = getattr(self, name, None)
            try:
                if sw is not None and sw.isWidgetType():
                    out.append(sw)
            except RuntimeError:  # deleted by a rebuild
                pass
        return out

    def _option_switch(self, key: str, text: str) -> Switch:
        """A switch for one of OPTION_KEYS: shows the app's value, emits optionToggled on a click."""
        sw = Switch(bool(self.link.options.get(key, True)), text)
        sw.setEnabled(key not in self.link.locked)
        sw.clicked.connect(lambda on, k=key: self._option_clicked(k, on))
        if not hasattr(self, "option_switches"):
            self.option_switches = {}
        self.option_switches[key] = sw
        return sw

    def _fixed_switch(self, name: str, text: str) -> Switch:
        """On and greyed: something the app always does and has no setting for (no switch that does
        nothing). A click changes nothing and emits nothing."""
        sw = Switch(True, text)
        sw.setEnabled(False)
        if not hasattr(self, "fixed_switches"):
            self.fixed_switches = {}
        self.fixed_switches[name] = sw
        return sw

    def _option_clicked(self, key: str, on: bool) -> None:
        self.link.options[key] = bool(on)
        self.optionToggled.emit(key, bool(on))

    def _action_button(self, text: str, aid: str, variant: str = "secondary") -> Button:
        b = Button(text, variant=variant)
        b.clicked.connect(lambda _c=False, a=aid: self.action.emit(a))
        return b

    def set_link(self, link: LinkState) -> None:
        """New state from the app (pause, rename, peers): rebuild the pages, keep the page and history."""
        self.link = link
        self.rebuild()
        self.apply_theme()

    # -------------------------------------------------------------- pages
    def _build(self, pid: str) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(tokens.CONTENT_PAD_H, tokens.CONTENT_PAD_TOP, tokens.CONTENT_PAD_H, 24)
        lay.setSpacing(tokens.GROUP_GAP)
        getattr(self, "_page_" + pid)(lay)
        lay.addStretch(1)
        return page

    def _page_overview(self, lay) -> None:
        hero = Group()
        top = Row("BackOS", tr("Use one keyboard, mouse and clipboard between this PC and your Macs. "
                                 "Move the pointer to the edge of the screen to go to the other computer."),
                  leading=BrandMark(48, 8), top=True)
        top.title.setFont(style.font(18, "semibold"))
        top.layout().setContentsMargins(tokens.ROW_PAD_H, 16, tokens.ROW_PAD_H, 16)
        top.layout().setSpacing(16)
        top.layout().itemAt(1).layout().setSpacing(6)
        top.setMinimumHeight(16 + 48 + 16)
        hero.add(top)
        self.share_switch = self._share_switch()
        hero.add(Row(tr("Share keyboard and mouse"), trailing=[self.share_switch]))
        lay.addWidget(hero)
        lay.addWidget(section(tr("Computers")))
        g = Group()
        for peer in self.link.peers or [Peer(tr("No computer paired yet"), "")]:
            where = peer_line(peer)
            icon = Glyph("laptop" if peer.laptop else "pc", 20, 24, role="t1")
            trail = [status(peer_status(peer), "green" if peer.connected else "mute")] if peer.system else []
            g.add(Row(peer.name, where, trailing=trail, leading=icon,
                      on_click=(lambda: self.show_page("connection")) if peer.system else None))
        self.buttons = {"pair_code": self._action_button(tr("Enter Code…"), "pair_code"),
                        "pair_nearby": self._action_button(tr("Pair Nearby…"), "pair_nearby", "primary"),
                        "rename": self._action_button(tr("Rename…"), "rename")}
        # Win11: the actions under the list stand on the page, right-aligned with the cards
        self.pair_foot = g.add(Foot([self.buttons["pair_code"], self.buttons["pair_nearby"]]))
        lay.addWidget(g)
        lay.addWidget(section(tr("This PC")))
        g = Group()
        g.add(Row(tr("Name"), trailing=[muted(self.link.this_name), self.buttons["rename"]]))
        if self.link.cursor_on:
            where = QWidget()
            wl = QHBoxLayout(where)
            wl.setContentsMargins(0, 0, 0, 0)
            wl.setSpacing(6)
            wl.addWidget(Glyph("pc", 14, 16, role="t2"))
            wl.addWidget(muted(tr("On {name}").format(name=self.link.cursor_on)))
            g.add(Row(tr("Pointer now"), trailing=[where]))
        g.add(Row(texts.windows_section(), tr("Open windows and recent captures, from both computers"),
                  trailing=[Keycaps(["Alt", "Tab"])], on_click=self.openTimeline.emit))
        lay.addWidget(g)

    def _page_timeline(self, lay) -> None:
        g = Group()
        g.add(Row(tr("Shortcut"), tr("Open windows and recent captures in one grid"),
                  trailing=[Keycaps(["Alt", "Tab"])]))
        open_btn = Button(texts.show_windows())
        open_btn.clicked.connect(self.openTimeline.emit)
        g.add(Row(tr("Try it now"), trailing=[open_btn]))
        lay.addWidget(g)
        lay.addWidget(section(tr("Keyboard")))
        g = Group()
        for keys, what in ((["←", "→", "↑", "↓"], tr("Move the selection")), (["Tab"], tr("Next item")),
                           (["Enter"], tr("Focus the window or open the capture")),
                           (["Space"], tr("Quick Look")), (["Ctrl", "C"], tr("Copy the capture")),
                           (["Del"], tr("Move the capture to _desligado")), (["Esc"], tr("Close"))):
            g.add(Row(what, trailing=[Keycaps(keys)]))
        lay.addWidget(g)
        lay.addWidget(section(tr("Sources")))
        g = Group()
        # The grid always lists both (the Open/Captures filter narrows it): on and greyed.
        g.add(Row(tr("Windows on this PC"), trailing=[self._fixed_switch("windows", tr("Windows on this PC"))]))
        g.add(Row(tr("Captures"), trailing=[self._fixed_switch("captures", tr("Captures"))]))
        g.add(Row(tr("Windows on the Mac"),
                  tr("Shown only when the Mac shares its window list. Thumbnails need its permission."),
                  trailing=[muted(tr("Not available"))]))
        lay.addWidget(g)

    def _page_capture(self, lay) -> None:
        g = Group()
        g.add(Row(tr("Capture"), tr("Full screen, window, selection or text, then mark up"),
                  trailing=[Keycaps(["Ctrl", "Shift", "5"])]))
        g.add(Row(tr("Annotation color"), trailing=[muted(tr("Red"))]))
        lay.addWidget(g)
        lay.addWidget(section(tr("After capturing")))
        g = Group()
        # The capture of front 04 copies on Enter (not by itself) and always shows the Markup bar.
        g.add(Row(tr("Copy to the clipboard"), trailing=[Keycaps(["Enter"])]))
        g.add(Row(tr("Show the markup bar"), trailing=[self._fixed_switch("markup", tr("Show the markup bar"))]))
        lay.addWidget(g)

    def _page_crossing(self, lay) -> None:
        g = Group()
        self.crossing_share_switch = self._share_switch()
        g.add(Row(tr("Share keyboard and mouse"), trailing=[self.crossing_share_switch]))
        g.add(Row(tr("Cross at the screen edge"), tr("Push the pointer past the edge to go to the other computer"),
                  trailing=[self._option_switch("edge", tr("Cross at the screen edge"))]))
        lay.addWidget(g)

    def _page_keyboard(self, lay) -> None:
        g = Group()
        g.add(Row(tr("Ctrl and Cmd"), tr("On the Mac, Ctrl from this PC works as Command"),
                  trailing=[self._option_switch("ctrl_cmd", tr("Ctrl and Cmd"))]))
        g.add(Row(tr("Lock both computers"), trailing=[Keycaps(["Win", "L"])]))
        lay.addWidget(g)

    def _page_clipboard(self, lay) -> None:
        g = Group()
        g.add(Row(tr("Share the clipboard"), trailing=[self._option_switch("clipboard", tr("Share the clipboard"))]))
        g.add(Row(tr("Keep clipboard history"),
                  trailing=[self._option_switch("history", tr("Keep clipboard history"))]))
        g.add(Row(tr("Files"), tr("Copy files on one computer and paste on the other"),
                  trailing=[self._option_switch("files", tr("Files"))]))
        lay.addWidget(g)

    def _page_appearance(self, lay) -> None:
        g = Group()
        thumbs = QWidget()
        tl = QHBoxLayout(thumbs)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(16)
        self.theme_thumbs = {}
        for choice, text in (("system", N_("System")), ("light", N_("Light")), ("dark", N_("Dark"))):
            t = ThemeThumb(choice, tr(text), choice == self.theme)
            t.clicked.connect(lambda _c=False, c=choice: self.set_theme(c))
            self.theme_thumbs[choice] = t
            tl.addWidget(t)
        r = Row(tr("Appearance"), tr("BackOS follows the Windows mode in “System”."), trailing=[thumbs],
                height=tokens.ROW_TALL_H)
        g.add(r)
        g.add(Row(tr("Accent color"), trailing=[muted(tr("From Windows (Personalization > Colors)"))],
                  on_click=open_colors_settings))
        lay.addWidget(g)
        lay.addWidget(section(tr("Language")))
        g = Group()
        self.lang_popup = PopupButton(self.language_options(), self.language, tr("App language"))
        self.lang_popup.changed.connect(self.set_language)
        g.add(Row(tr("App language"), tr("Changes right away, without restarting."), trailing=[self.lang_popup]))
        g.add(Row(tr("Date and time format"), trailing=[muted(tr("Same as the system"))]))
        lay.addWidget(g)
        lay.addWidget(section(tr("Notification area")))
        g = Group()
        g.add(Row(tr("Show icon in the notification area"),
                  trailing=[self._option_switch("tray", tr("Show icon in the notification area"))]))
        g.add(Row(tr("Open at sign-in"), trailing=[self._option_switch("login", tr("Open at sign-in"))]))
        lay.addWidget(g)

    def _page_connection(self, lay) -> None:
        g = Group()
        peer = self.link.linked_to
        g.add(Row(tr("Status"), trailing=[status(tr("Connected") if peer else tr("Not linked"),
                                                 "green" if peer else "t3")]))
        g.add(Row(tr("Encryption"), tr("End to end between the paired computers"), trailing=[muted(tr("On"))]))
        lay.addWidget(g)


class ThemeThumb(Themed, QAbstractButton):
    """80x56 preview of System/Light/Dark (Win11 Personalization thumbnails), accent ring when chosen."""

    def __init__(self, kind: str, text: str, on: bool):
        super().__init__()
        self.kind, self.on = kind, on
        self.setText(text)
        self.setFixedSize(86, 84)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(text)

    def paintEvent(self, _e):
        if not self.p:
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath

        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(3, 3, 80, 56)
        path = QPainterPath()
        path.addRoundedRect(box, 4, 4)
        qp.save()
        qp.setClipPath(path)
        light_bg, dark_bg = QLinearGradient(box.topLeft(), box.bottomRight()), QLinearGradient(box.topLeft(), box.bottomRight())
        light_bg.setColorAt(0, QColor("#8ec5fc")); light_bg.setColorAt(1, QColor("#e0c3fc"))
        dark_bg.setColorAt(0, QColor("#141e30")); dark_bg.setColorAt(1, QColor("#243b55"))
        win = QRectF(box.left() + 12, box.top() + 10, box.width() - 22, box.height() - 10)
        halves = {"light": [(box, light_bg, "#ffffff")], "dark": [(box, dark_bg, "#2a2a2c")],
                  "system": [(QRectF(box.left(), box.top(), box.width() / 2, box.height()), light_bg, "#ffffff"),
                             (QRectF(box.center().x(), box.top(), box.width() / 2, box.height()), dark_bg, "#2a2a2c")]}
        for clip, bg, w in halves[self.kind]:
            qp.save()
            qp.setClipRect(clip, Qt.ClipOperation.IntersectClip)
            qp.fillRect(box, bg)
            qp.setPen(Qt.PenStyle.NoPen)
            qp.setBrush(QColor(w))
            qp.drawRoundedRect(win, 4, 4)
            qp.restore()
        qp.restore()
        if self.on:
            qp.setBrush(Qt.BrushStyle.NoBrush)
            pen = style.qcolor(self.p["accent"])
            from PySide6.QtGui import QPen
            qp.setPen(QPen(pen, 2))
            qp.drawRoundedRect(box.adjusted(-2, -2, 2, 2), 6, 6)
        else:
            qp.setPen(style.qcolor(self.p["card_b"]))
            qp.drawRoundedRect(box.adjusted(.5, .5, -.5, -.5), 4, 4)
        f = style.font(tokens.FONT_SMALL, "semibold" if self.on else "normal")
        qp.setFont(f)
        qp.setPen(style.qcolor(self.p["t1"] if self.on else self.p["t2"]))
        qp.drawText(QRectF(0, 66, self.width(), 16), Qt.AlignmentFlag.AlignCenter, self.text())


def open_colors_settings() -> None:
    """Settings > Personalization > Colors, where Windows keeps the accent this window follows."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    QDesktopServices.openUrl(QUrl("ms-settings:colors"))


def _clear(layout) -> None:
    while layout.count():
        it = layout.takeAt(0)
        if it.widget() is not None:
            it.widget().deleteLater()
        elif it.layout() is not None:
            _clear(it.layout())
