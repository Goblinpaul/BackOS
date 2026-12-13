"""Alert and prompt dialogs in the approved look (About, save failed, passphrase, rename).

Same parts as the settings window: 36 px app tile, 13 px text, t2 message, 28 px field, 24 px
buttons right aligned with 8 px between them, 24 px padding (grid of 8). Windows keeps its own
caption. Enter = primary button, Esc = cancel (or the only button). `result_id` holds the button id.
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from core.i18n import N_, tr

from . import backdrop, style, tokens
from .tray_menu import menu_qss
from .widgets import BrandMark, Button, Tile, _label

PAD = 24
GAP = 8
WIDTH = 400
ICON = 36
FIELD_H = 32  # Win11 TextBox (23/11 14:27)

# (id, msgid, primary)
OK = (("ok", N_("OK"), True),)
OK_CANCEL = (("cancel", N_("Cancel"), False), ("ok", N_("OK"), True))


def dialog_qss(p: dict, acrylic: bool = False) -> str:
    """`acrylic`: the dialog sits on DWM Acrylic (backdrop.acrylic, opt-in); its fill is the window
    token at ACRYLIC_ALPHA. The field and the buttons keep their own opaque fills."""
    f = style.init_fonts()["text"]
    bg = backdrop.rgba(p['win'], backdrop.ACRYLIC_ALPHA) if acrylic else p['win']
    return f"""
    QDialog#nativoDialog {{ background: {bg}; }}
    QLabel {{ color: {p['t1']}; background: transparent; font-family: "{f}"; }}
    QLabel[role="t2"] {{ color: {p['t2']}; }}
    QLineEdit#dialogField {{ background: {p['field']}; border: 1px solid {p['field_b']}; border-radius: 4px; padding: 0 10px;
        color: {p['t1']}; selection-background-color: {p['accent']}; font-family: "{f}"; font-size: 14px; }}
    {menu_qss(p)}
    """


class NativeAlert(QDialog):
    def __init__(self, title: str, message: str = "", buttons: Sequence[Tuple[str, str, bool]] = OK,
                 p: Optional[dict] = None, glyph: str = "info", color: str = "#0891b2",
                 field: Optional[str] = None, password: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("nativoDialog")
        self.setWindowTitle(title)
        self.result_id: Optional[str] = None
        self.p = p or tokens.palette(style.system_dark(), style.system_accent(), style.material_mode())
        self.acrylic = backdrop.acrylic(self, self.p.get("material", "glass"))  # opt-in (BEAMER_MICA=1)
        self.setStyleSheet(dialog_qss(self.p, self.acrylic))
        self.setFixedWidth(WIDTH)

        root = QVBoxLayout(self)
        root.setContentsMargins(PAD, PAD, PAD, PAD)
        root.setSpacing(16)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)
        # glyph "brand" = the BackOS symbol (About); the other alerts keep a glyph tile.
        self.icon = (BrandMark(ICON, 9) if glyph == "brand"
                     else Tile(glyph, color, size=ICON, radius=9, glyph_size=20))
        self.icon.set_palette(self.p)
        top.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(4)
        self.title = _label(title, tokens.FONT_SIZE, "semibold")
        self.title.setWordWrap(True)
        text.addWidget(self.title)
        self.message: Optional[QLabel] = None
        if message:
            self.message = _label(message, tokens.FONT_SMALL + 1, role="t2")
            self.message.setWordWrap(True)
            self.message.setTextFormat(Qt.TextFormat.PlainText)
            text.addWidget(self.message)
        top.addLayout(text, 1)
        root.addLayout(top)

        self.field: Optional[QLineEdit] = None
        if field is not None:
            self.field = QLineEdit(field)
            self.field.setObjectName("dialogField")
            self.field.setFixedHeight(FIELD_H)
            if password:
                self.field.setEchoMode(QLineEdit.EchoMode.Password)
            self.field.setAccessibleName(title)
            root.addWidget(self.field)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(GAP)
        row.addStretch(1)
        self.buttons = {}
        self._cancel_id = buttons[0][0] if len(buttons) > 1 else buttons[-1][0]
        for bid, msgid, primary in buttons:
            b = Button(tr(msgid), primary=primary)
            b.set_palette(self.p)
            # bound method, not a lambda holding `self`: MEDIDO 22/11, the lambda made a cycle, so
            # the dialog died inside gc.collect() and the process segfaulted (rc 139, 4 dialogs).
            b.setProperty("bid", bid)
            b.clicked.connect(self._on_button)
            row.addWidget(b)
            self.buttons[bid] = b
            if primary:
                self._primary_id = bid
        if not hasattr(self, "_primary_id"):
            self._primary_id = buttons[-1][0]
        root.addLayout(row)
        if self.field is not None:
            self.field.setFocus()

    def paintEvent(self, e):
        # A translucent top-level never paints its QSS fill (MEDIDO 22/11: grab alpha 0), so the
        # Acrylic tint is filled here; the solid look keeps the QSS background.
        if self.acrylic:
            from PySide6.QtGui import QColor, QPainter

            tint = QColor(self.p["win"])
            tint.setAlphaF(backdrop.ACRYLIC_ALPHA)
            qp = QPainter(self)
            qp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            qp.fillRect(self.rect(), tint)
            qp.end()
        super().paintEvent(e)

    def value(self) -> str:
        return self.field.text() if self.field is not None else ""

    def _on_button(self, _checked: bool = False) -> None:
        self._finish(self.sender().property("bid"))

    def _finish(self, bid: str) -> None:
        self.result_id = bid
        (self.accept if bid == self._primary_id else self.reject)()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._finish(self._primary_id)
        elif e.key() == Qt.Key.Key_Escape:
            self._finish(self._cancel_id)
        else:
            super().keyPressEvent(e)


def about(version: str, p: Optional[dict] = None, portable: bool = False) -> NativeAlert:
    msg = tr("One keyboard and mouse for all your Macs and PCs.")
    if portable:
        msg += "\n\n" + tr("Portable — settings and pairing keys stay in this folder, protected by your passphrase. "
                           "Administrator apps cannot be controlled.")
    return NativeAlert(tr("BackOS {version}").format(version=version), msg, OK, p, glyph="brand")


def save_failed(detail: str, p: Optional[dict] = None) -> NativeAlert:
    return NativeAlert(tr("Save failed"), detail, OK, p, glyph="info", color=(p or {}).get("orange", "#ff9500"))


def passphrase(title: str, prompt: str, p: Optional[dict] = None) -> NativeAlert:
    return NativeAlert(title, prompt, OK_CANCEL, p, glyph="connection", color="#8e8e93", field="", password=True)


def rename(current: str, p: Optional[dict] = None) -> NativeAlert:
    return NativeAlert(tr("Rename"), "", OK_CANCEL, p, glyph="pc", color="#0891b2", field=current)
