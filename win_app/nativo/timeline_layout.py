"""Geometry of the full-screen Janelas (Alt+Tab) in the Windows 11 Task View look, pure Python.

Pedido 23/11 14:27 (mockups win11-final/janelas-*.png, design-nativo/win11/build.py): title and
subtitle centered at the top, window thumbnails 300x178 with the app icon + name ABOVE each one,
rows centered (3 then 2, as Task View), captures on an Acrylic strip at the bottom. Rects are
(x, y, w, h) in px at 1x of a 1440x900 screen; bigger screens scale everything up together.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

Rect = Tuple[int, int, int, int]

BASE = (1440, 900)              # the mockup's screen
WIN_W, WIN_H = 300, 178         # every window thumbnail
COLS = 3
GAP_X, GAP_Y = 28, 22
LABEL_GAP, LABEL_H = 8, 20      # icon + app name above the thumbnail, 8 px over it
TOP_PAD = 36                    # title from the screen top
TITLE_FONT, TITLE_H = 28, 36    # "Janelas", Segoe UI Variable Display Semibold
SUB_GAP, SUB_H = 4, 20          # "3 neste PC, 2 no Meu Mac"
GRID_GAP = 28                   # subtitle -> first row of labels
BAR_H = 32                      # search pill (while typing), in place of the subtitle
TITLE_GAP = 10
HDR_ABOVE, HDR_H, HDR_BELOW = 0, SUB_H, GRID_GAP
CAP_W, CAP_H, CAP_COLS, CAP_GAP = 180, 108, 6, 8
PANEL_PAD = 16
PANEL_PAD_TOP = 14
PANEL_TITLE_H, PANEL_TITLE_GAP = 20, 10
PANEL_BOTTOM = 28
PANEL_W = 1180
PANEL_RADIUS = 8
HINTS_H, HINTS_BOTTOM = 0, 0    # Task View has no hint bar


def grid_width(cols: int = COLS) -> int:
    return cols * WIN_W + (cols - 1) * GAP_X


@dataclass
class TimelineGeometry:
    screen: Tuple[int, int]
    grid_x: int
    header: Rect                                  # the subtitle line (centered on the screen)
    windows: List[Rect] = field(default_factory=list)
    labels: List[Rect] = field(default_factory=list)   # icon + name above each thumbnail
    panel: Rect = (0, 0, 0, 0)
    panel_title: Rect = (0, 0, 0, 0)
    captures: List[Rect] = field(default_factory=list)
    columns: int = COLS
    scale: float = 1.0
    title: Rect = (0, 0, 0, 0)


def centered(screen_w: int, width: int) -> int:
    """Left x of a bar of `width` centered on the screen (translateX(-50%), 0 px tolerance)."""
    return (screen_w - width) // 2


def scale_for(screen_w: int, screen_h: int) -> float:
    """1.0 up to the mockup's 1440x900; larger screens grow everything (Task View does)."""
    return max(1.0, min(screen_w / BASE[0], screen_h / BASE[1]))


def layout(screen_w: int, screen_h: int, n_windows: int, n_captures: int) -> TimelineGeometry:
    s = scale_for(screen_w, screen_h)
    S = lambda v: int(round(v * s))  # noqa: E731
    ww, wh, gx_, gy_ = S(WIN_W), S(WIN_H), S(GAP_X), S(GAP_Y)
    cols = COLS
    while cols > 1 and cols * ww + (cols - 1) * gx_ + 2 * S(24) > screen_w:  # small screens: fewer columns
        cols -= 1
    gw = cols * ww + (cols - 1) * gx_
    gx = centered(screen_w, gw)
    ty = S(TOP_PAD)
    title = (0, ty, screen_w, S(TITLE_H))
    hy = ty + S(TITLE_H) + S(SUB_GAP)
    g = TimelineGeometry((screen_w, screen_h), gx, (0, hy, screen_w, S(SUB_H)), columns=cols, scale=s,
                         title=title)
    y0 = hy + S(SUB_H) + S(GRID_GAP)
    lab_h, lab_gap = S(LABEL_H), S(LABEL_GAP)
    step_y = lab_h + lab_gap + wh + gy_
    rows = [list(range(i, min(i + cols, n_windows))) for i in range(0, n_windows, cols)]
    for r, idx in enumerate(rows):
        row_w = len(idx) * ww + (len(idx) - 1) * gx_
        x0 = centered(screen_w, row_w)  # each row centered, as Task View
        for c, _i in enumerate(idx):
            x, y = x0 + c * (ww + gx_), y0 + r * step_y
            g.labels.append((x, y, ww, lab_h))
            g.windows.append((x, y + lab_h + lab_gap, ww, wh))
    cw, ch, cg, pad = S(CAP_W), S(CAP_H), S(CAP_GAP), S(PANEL_PAD)
    caps_w = CAP_COLS * cw + (CAP_COLS - 1) * cg
    pw = min(screen_w - 2 * S(24), max(S(PANEL_W), caps_w + 2 * pad))
    ph = S(PANEL_PAD_TOP) + S(PANEL_TITLE_H) + S(PANEL_TITLE_GAP) + ch + pad
    px = centered(screen_w, pw)
    py = screen_h - S(PANEL_BOTTOM) - ph
    g.panel = (px, py, pw, ph)
    g.panel_title = (px + pad, py + S(PANEL_PAD_TOP), pw - 2 * pad, S(PANEL_TITLE_H))
    cy = py + S(PANEL_PAD_TOP) + S(PANEL_TITLE_H) + S(PANEL_TITLE_GAP)
    fit = max(1, min(CAP_COLS, (pw - 2 * pad + cg) // (cw + cg)))
    for i in range(min(n_captures, fit)):
        g.captures.append((px + pad + i * (cw + cg), cy, cw, ch))
    return g
