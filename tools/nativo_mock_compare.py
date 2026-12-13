"""Compara por codigo o mockup win-*.png com a captura do app real (pc-*.png).

Nenhuma imagem entra no contexto: o script so imprime numeros.
Mede as bordas verticais fortes (perfil de arestas por coluna) e horizontais
(por linha), reduz o mockup para 1x e lista os x/y das arestas dos dois lados.

Uso: python tools/nativo_mock_compare.py <mock.png> <captura.png> [--json saida.json]
"""
from __future__ import annotations

import json
import sys

from PySide6.QtGui import QImage


def load(path: str) -> QImage:
    img = QImage(path)
    if img.isNull():
        raise SystemExit(f"nao abriu: {path}")
    return img.convertToFormat(QImage.Format.Format_RGB32)


def lum(img: QImage, x: int, y: int) -> float:
    c = img.pixel(x, y)
    return 0.299 * ((c >> 16) & 255) + 0.587 * ((c >> 8) & 255) + 0.114 * (c & 255)


def edge_profile(img: QImage, axis: str, step: int = 2, thr: float = 6.0):
    """Fracao de amostras com degrau de luminancia > thr em cada coluna (axis='x') ou linha."""
    w, h = img.width(), img.height()
    if axis == "x":
        n, m = w, h
        get = lambda i, j: lum(img, i, j)  # noqa: E731
    else:
        n, m = h, w
        get = lambda i, j: lum(img, j, i)  # noqa: E731
    prof = [0.0] * n
    samples = range(0, m, step)
    tot = len(samples)
    for i in range(1, n):
        hits = 0
        for j in samples:
            if abs(get(i, j) - get(i - 1, j)) > thr:
                hits += 1
        prof[i] = hits / tot
    return prof


def peaks(prof, scale: float, min_frac: float = 0.08, sep: int = 3):
    out = []
    for i, v in enumerate(prof):
        if v < min_frac:
            continue
        lo, hi = max(0, i - sep), min(len(prof), i + sep + 1)
        if v == max(prof[lo:hi]):
            out.append((round(i / scale, 1), round(v, 3)))
    return out


def main(argv):
    mock_p, cap_p = argv[1], argv[2]
    mock, cap = load(mock_p), load(cap_p)
    # escala do mockup: a captura e 1x; o mockup pode ser 2x
    scale = round(mock.width() / cap.width()) or 1
    res = {
        "mock": {"path": mock_p.split("\\")[-1], "w": mock.width(), "h": mock.height(), "scale": scale},
        "cap": {"path": cap_p.split("\\")[-1], "w": cap.width(), "h": cap.height()},
    }
    for name, img, sc in (("mock", mock, scale), ("cap", cap, 1)):
        step = 2 * sc
        res[name]["x_edges"] = peaks(edge_profile(img, "x", step), sc)
        res[name]["y_edges"] = peaks(edge_profile(img, "y", step), sc)
    if "--json" in argv:
        with open(argv[argv.index("--json") + 1], "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    for k in ("mock", "cap"):
        r = res[k]
        print(f"## {k} {r['path']} {r['w']}x{r['h']}" + (f" escala {r.get('scale')}" if k == "mock" else ""))
        print("  x:", [p[0] for p in r["x_edges"]][:40])
        print("  y:", [p[0] for p in r["y_edges"]][:40])


if __name__ == "__main__":
    main(sys.argv)
