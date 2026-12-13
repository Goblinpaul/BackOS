"""Redesign 07 (auto-conexao): what this Mac announces about its screens and its sleep, followed at once.

The crossing already follows the screens on the status tick (windows_input.sync). Here the same
`crossing_displays_changed` also runs the moment AppKit posts
NSApplicationDidChangeScreenParametersNotification (a screen plugged in or out, a new resolution or
scale, another main screen or order), and a link that is waiting to dial again is woken at once when
NSWorkspace posts NSWorkspaceDidWakeNotification. Neither asks macOS for any permission.

Main thread, once, at start-up, like keyboard_layout.watch(). The centres are parameters so the
tests (which run on the PC, without AppKit) give fakes."""

import logging

LOGGER = logging.getLogger("Beamer")

SCREENS_CHANGED = "NSApplicationDidChangeScreenParametersNotification"
DID_WAKE = "NSWorkspaceDidWakeNotification"

try:
    import Foundation
except ImportError:  # pragma: no cover - off macOS
    Foundation = None


def _call(callback, what):
    if callback is None:
        return
    try:
        callback()
    except Exception:
        LOGGER.exception("following %s failed", what)


class _PlainObserver:
    """Off macOS (the tests): the same two selectors, as plain methods."""

    def __init__(self, on_screens, on_wake):
        self.on_screens, self.on_wake = on_screens, on_wake

    def screensChanged_(self, _note):
        _call(self.on_screens, "screens")

    def didWake_(self, _note):
        _call(self.on_wake, "wake")


if Foundation is not None:
    class _ScreenWatchObserver(Foundation.NSObject):
        def screensChanged_(self, _note):
            _call(getattr(self, "on_screens", None), "screens")

        def didWake_(self, _note):
            _call(getattr(self, "on_wake", None), "wake")
else:  # pragma: no cover - off macOS
    _ScreenWatchObserver = None


def _observer(on_screens, on_wake):
    if _ScreenWatchObserver is None:
        return _PlainObserver(on_screens, on_wake)
    observer = _ScreenWatchObserver.alloc().init()
    observer.on_screens, observer.on_wake = on_screens, on_wake
    return observer


def _default_centres():
    import AppKit
    return (AppKit.NSNotificationCenter.defaultCenter(),
            AppKit.NSWorkspace.sharedWorkspace().notificationCenter())


def watch(on_screens, on_wake=None, *, centre=None, workspace_centre=None):
    """Registers the observer and returns it; the caller keeps it alive. None when there is no
    AppKit and no centre was given."""
    if centre is None and workspace_centre is None:
        if Foundation is None:  # pragma: no cover - off macOS
            return None
        centre, workspace_centre = _default_centres()
    observer = _observer(on_screens, on_wake)
    if centre is not None:
        centre.addObserver_selector_name_object_(observer, "screensChanged:", SCREENS_CHANGED, None)
    if workspace_centre is not None and on_wake is not None:
        workspace_centre.addObserver_selector_name_object_(observer, "didWake:", DID_WAKE, None)
    return observer
