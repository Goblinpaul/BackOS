"""Pixel check on the saved window PNGs (independent of widget geometry).

Usage: python tools/nativo_align_pixels.py <capturas_dir>
For each pc-<page>-<theme>.png: scan the row y=26 (toolbar middle) and the first card row for the
first/last pixel that differs from the window background, right of the 232 px sidebar.
Prints capsule x, card x and right margin relative to the content area (x - 232)."""

import glob
import os
import sys

from PySide6.QtGui import QGuiApplication, QImage


def edges(img, y, bg, x0=233):
    xs = [x for x in range(x0, img.width()) if _diff(img.pixelColor(x, y), bg) > 6]
    return (xs[0], xs[-1]) if xs else (None, None)


def _diff(a, b):
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue()))


def main(d):
    QGuiApplication.instance() or QGuiApplication([])
    for path in sorted(glob.glob(os.path.join(d, "pc-*.png"))):
        img = QImage(path)
        bg = img.pixelColor(img.width() - 3, img.height() - 3)
        cap_l, _ = edges(img, 26, bg)
        # first card: first y below the toolbar where a long run of non-bg pixels exists
        card = None
        for y in range(60, 200):
            l, r = edges(img, y, bg)
            if l is not None and r - l > 400:
                card = (y + 6, *edges(img, y + 6, bg))
                break
        cx = card[1] - 232 if card else None
        rm = img.width() - 1 - card[2] if card else None
        print(f"{os.path.basename(path)}: capsula_x={cap_l - 232 if cap_l else None} cartao_x={cx} margem_dir={rm}")


if __name__ == "__main__":
    main(sys.argv[1])
