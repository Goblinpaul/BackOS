"""Where the compact settings window opens (SPEC-NATIVO "Janela compacta", D-KEY-2).

Pure Python, no Qt. A screen is (x, y, w, h, dpr) of its available area. The saved value is the
normal frame "x,y,w,h,dpr" (never maximized, minimized or full screen).
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from . import tokens

Rect = Tuple[int, int, int, int]
Screen = Tuple[int, int, int, int, float]


def encode(x: int, y: int, w: int, h: int, dpr: float) -> str:
    return "%d,%d,%d,%d,%g" % (x, y, w, h, dpr)


def decode(s: str) -> Optional[Tuple[int, int, int, int, float]]:
    try:
        parts = [p.strip() for p in (s or "").split(",")]
        if len(parts) != 5:
            return None
        x, y, w, h = (int(float(v)) for v in parts[:4])
        dpr = float(parts[4])
    except (TypeError, ValueError):
        return None
    if w <= 0 or h <= 0 or dpr <= 0:
        return None
    return x, y, w, h, dpr


def _fit(w: int, h: int, scr: Screen) -> Tuple[int, int]:
    mw, mh = tokens.WINDOW_MIN
    return max(mw, min(w, scr[2])), max(mh, min(h, scr[3]))


def _center(w: int, h: int, scr: Screen) -> Rect:
    w, h = _fit(w, h, scr)
    return scr[0] + (scr[2] - w) // 2, scr[1] + (scr[3] - h) // 2, w, h


def _screen_at(px: int, py: int, screens: Sequence[Screen]) -> Optional[Screen]:
    for s in screens:
        if s[0] <= px < s[0] + s[2] and s[1] <= py < s[1] + s[3]:
            return s
    return None


def place(saved: str, screens: Sequence[Screen], cursor_screen: Screen) -> Rect:
    """First open: default size centered on the cursor's screen. Later: the saved frame, kept inside
    the available area of the screen holding its center. If that screen is gone or its DPI changed,
    centered again on the cursor's screen with the saved size, limited to the area."""
    d = decode(saved)
    if d is None:
        return _center(*tokens.WINDOW_DEFAULT, cursor_screen)
    x, y, w, h, dpr = d
    scr = _screen_at(x + w // 2, y + h // 2, screens)
    if scr is None or abs(scr[4] - dpr) > 1e-3:
        return _center(w, h, cursor_screen)
    w, h = _fit(w, h, scr)
    x = max(scr[0], min(x, scr[0] + scr[2] - w))
    y = max(scr[1], min(y, scr[1] + scr[3] - h))
    return x, y, w, h


def sidebar_width(window_w: int) -> int:
    if window_w < tokens.SIDEBAR_RAIL_BELOW:
        return tokens.SIDEBAR_RAIL
    if window_w < tokens.SIDEBAR_WIDE_FROM:
        return tokens.SIDEBAR_W_MID
    return tokens.SIDEBAR_W
