"""Visible names that need a gettext context (SPEC-NATIVO "Nome da seção: Janelas", 22/11 09:20).

The section opened with Alt+Tab is called "Windows" (pt Janelas). Without a context that msgid
would be the operating system's name, so it is always trc("section", ...). Ids, classes and
the timeline_* modules keep their names: only the visible text changed.
"""

from __future__ import annotations

from core.i18n import tr, trc


def windows_section() -> str:
    # Translators: name of the section with the open windows and the captures (Alt+Tab), not the OS.
    return trc("section", "Windows")


def windows_menu() -> str:
    # Translators: tray menu entry that opens the Windows section (Alt+Tab), not the OS.
    return trc("section", "Windows…")


def show_windows() -> str:
    # Translators: button that opens the Windows section (Alt+Tab), not the OS.
    return trc("section", "Show Windows")


def open_filter() -> str:
    # Translators: filter chip in the Windows section: only the open windows ("All · Open · Captures").
    return trc("filter", "Open")


# Sidebar page names (and page titles) are nouns: context "section" keeps "Capture" (the section)
# apart from "Capture" (the verb on a button) and "Windows" apart from the OS.
CONTEXT_LABELS = {
    "overview": lambda: trc("section", "Overview"),
    "timeline": windows_section,
    "capture": lambda: trc("section", "Capture"),
    "crossing": lambda: trc("section", "Crossing"),
    "keyboard": lambda: trc("section", "Keyboard"),
    "clipboard": lambda: trc("section", "Clipboard"),
    "appearance": lambda: trc("section", "Appearance and Language"),
    "connection": lambda: trc("section", "Connection"),
}


def label(pid: str, msgid: str) -> str:
    """The visible name of a sidebar page or tray item: contextual when it needs one, tr() otherwise."""
    fn = CONTEXT_LABELS.get(pid)
    return fn() if fn else tr(msgid)
