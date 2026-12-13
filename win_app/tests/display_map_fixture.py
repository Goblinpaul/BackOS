"""Display fixtures shared by the matrix runner and cache-specific tests."""

from unittest.mock import patch

import kvm_bridge_win
from core import return_edge


refresh_own_displays = kvm_bridge_win.WindowsApplication._refresh_own_displays

ONE_DISPLAY = {"0": return_edge.Rect(0, 0, 1920, 1080)}


def display_fields(window):
    return {"display": "0"} if window._own_displays() else {}


def pin_one_display():
    """Keep the PC's real monitors out of a crossing module: one synthetic 1920x1080 display.

    Without it _refresh_own_displays reads EnumDisplayMonitors, so a second monitor on the test PC
    (one at x=-1920 here, 16/11) moves zones to display "1" and re-scales target_span/thirds.
    run_display_map.py already pins its own map (empty or windows); then this leaves it alone.
    Returns the undo for tearDownModule."""
    cls = kvm_bridge_win.WindowsApplication
    if cls._refresh_own_displays is not refresh_own_displays:
        return lambda: None

    def refresh(window):
        window._own_display_map = dict(ONE_DISPLAY)

    patcher = patch.object(cls, "_refresh_own_displays", refresh)
    patcher.start()
    return patcher.stop
