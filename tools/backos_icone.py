"""Identidade BackOS: gera icones, instalador e fundo de DMG a partir de UMA geometria.

Sem --png: desenha o simbolo com Pillow a partir da geometria abaixo (a mesma que gera os SVG
com --svg-out). Com --png <oficial.png>: recorta o simbolo (sem o texto de baixo) e amostra a paleta.

Recorte do --png: referencia de fundo = pixel (0,0) (ou alfa ~0). Linhas com algum pixel diferente
dele formam "faixas" de conteudo; a faixa mais alta (maior altura) e o simbolo e as de baixo sao
texto. Se so houver uma faixa, heuristica: corta o terco inferior (mantem 2/3 superiores do bbox).

Regenerar (a partir da raiz do repo):
  python tools/backos_icone.py --svg-out win_app/assets/backos
"""
import argparse
import json
import math
import shutil
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
except ImportError:  # pragma: no cover
    Image = None

RAIZ = Path(__file__).resolve().parents[1]
PALETA = {"accent": "#00E5FF", "bg": "#0D1117", "surface": "#161B22",
          "border": "#30363D", "text": "#F0F6FC", "text2": "#8B949E"}
FONTES = [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf",
          str(RAIZ / "win_app" / "assets" / "HankenGrotesk-Variable.ttf"),
          "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]

# ---------------- geometria (viewBox 1024) ----------------
SIZE = 1024
RADIUS = 224
BORDER_W = 6
BAR = (660, 250, 700, 730, 20)          # x0,y0,x1,y1,raio
BAR_SMALL = (650, 230, 710, 750, 30)    # versao grossa p/ 16-32 px
GLOW_STD = 22
CURSOR_ORIGIN, CURSOR_SCALE = (730, 640), 11.0
CURSOR_UNIT = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10, 19), (7, 12), (13, 12)]
ARROW = [(250, 815), (335, 760), (335, 790), (560, 790), (560, 840), (335, 840), (335, 870)]
TEXT_Y = 1175
CANVAS_H_TEXT = 1280
FONT_SIZE_TEXT = 150


def _arc(cx, cy, rx, ry, a0, a1, n=28):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _b_outer():
    p = [(250, 250), (430, 250)]
    p += _arc(430, 370, 120, 120, -90, 90)
    p += [(460, 490)]
    p += _arc(460, 610, 120, 120, -90, 90)
    p += [(250, 730)]
    return p


def _b_holes():
    top = [(330, 330), (430, 330)] + _arc(430, 390, 40, 60, -90, 90) + [(330, 450)]
    bot = [(330, 530), (460, 530)] + _arc(460, 590, 40, 60, -90, 90) + [(330, 650)]
    return [top, bot]


def cursor_pts():
    ox, oy = CURSOR_ORIGIN
    return [(ox + x * CURSOR_SCALE, oy + y * CURSOR_SCALE) for x, y in CURSOR_UNIT]


def _d(poly):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in poly) + " Z"


def make_svg(com_texto=False):
    c = PALETA
    h = CANVAS_H_TEXT if com_texto else SIZE
    b = BAR
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{h}" viewBox="0 0 {SIZE} {h}">',
         '<!-- gerado por tools/backos_icone.py (--svg-out); nao editar a mao -->',
         f'<defs><filter id="glow" x="-100%" y="-30%" width="300%" height="160%">'
         f'<feGaussianBlur stdDeviation="{GLOW_STD}"/></filter></defs>',
         f'<rect x="0" y="0" width="{SIZE}" height="{SIZE}" rx="{RADIUS}" fill="{c["border"]}"/>',
         f'<rect x="{BORDER_W}" y="{BORDER_W}" width="{SIZE - 2 * BORDER_W}" height="{SIZE - 2 * BORDER_W}" '
         f'rx="{RADIUS - BORDER_W}" fill="{c["bg"]}"/>',
         f'<path d="{_d(_b_outer())} {" ".join(_d(x) for x in _b_holes())}" fill="{c["text"]}" fill-rule="evenodd"/>',
         f'<rect x="{b[0]}" y="{b[1]}" width="{b[2] - b[0]}" height="{b[3] - b[1]}" rx="{b[4]}" '
         f'fill="{c["accent"]}" filter="url(#glow)"/>',
         f'<rect x="{b[0]}" y="{b[1]}" width="{b[2] - b[0]}" height="{b[3] - b[1]}" rx="{b[4]}" fill="{c["accent"]}"/>',
         f'<path d="{_d(ARROW)}" fill="{c["accent"]}"/>',
         f'<path d="{_d(cursor_pts())}" fill="{c["text"]}"/>']
    if com_texto:
        s.append(f'<text x="{SIZE // 2}" y="{TEXT_Y}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
                 f'font-weight="700" font-size="{FONT_SIZE_TEXT}" fill="{c["text"]}">BackOS</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


# ---------------- desenho Pillow ----------------
def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb2hex(c):
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in c[:3])


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def font(px):
    for f in FONTES:
        try:
            return ImageFont.truetype(f, int(px))
        except OSError:
            continue
    return ImageFont.load_default()


def render_symbol(size, pal=None, simple=False):
    """RGBA do simbolo em size x size (supersampling 4x)."""
    pal = pal or PALETA
    k = 4 * size / SIZE
    big = size * 4
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bw = 0 if simple else BORDER_W
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=RADIUS * k, fill=hex2rgb(pal["border"]))
    d.rounded_rectangle((bw * k, bw * k, big - 1 - bw * k, big - 1 - bw * k),
                        radius=(RADIUS - bw) * k, fill=hex2rgb(pal["bg"]))
    d.polygon(P(_b_outer()), fill=hex2rgb(pal["text"]))
    for hole in _b_holes():
        d.polygon(P(hole), fill=hex2rgb(pal["bg"]))
    bar = BAR_SMALL if simple else BAR
    box = [bar[0] * k, bar[1] * k, bar[2] * k, bar[3] * k]
    acc = hex2rgb(pal["accent"])
    if not simple:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(box, radius=bar[4] * k, fill=acc + (255,))
        glow = glow.filter(ImageFilter.GaussianBlur(GLOW_STD * k))
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=RADIUS * k, fill=255)
        glow.putalpha(ImageChops.multiply(glow.getchannel("A"), mask))
        img = Image.alpha_composite(img, glow)
        d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=bar[4] * k, fill=acc)
    if not simple:
        d.polygon(P(ARROW), fill=acc)
        d.polygon(P(cursor_pts()), fill=hex2rgb(pal["text"]))
    return img.resize((size, size), Image.LANCZOS)


# ---------------- caminho --png ----------------
def _fundo_ref(im):
    px = im.load()
    return px[0, 0]


def _diferente(p, ref, tol=24):
    if len(ref) == 4 and ref[3] < 10 and p[3] < 10:
        return False
    if len(p) == 4 and p[3] < 10:
        return False
    return sum(abs(p[i] - ref[i]) for i in range(3)) > tol


def crop_symbol(im):
    """Devolve (simbolo_quadrado_RGBA, info). Ver docstring do modulo para a regra."""
    im = im.convert("RGBA")
    ref = _fundo_ref(im)
    w, h = im.size
    px = im.load()
    linhas = [any(_diferente(px[x, y], ref) for x in range(w)) for y in range(h)]
    faixas, ini = [], None
    for y, v in enumerate(linhas + [False]):
        if v and ini is None:
            ini = y
        elif not v and ini is not None:
            faixas.append((ini, y))
            ini = None
    if not faixas:
        raise SystemExit("png sem conteudo distinguivel do fundo")
    if len(faixas) >= 2:
        y0, y1 = max(faixas, key=lambda f: f[1] - f[0])
        modo = "faixa"
    else:
        y0, y1 = faixas[0]
        y1 = y0 + int((y1 - y0) * 2 / 3)
        modo = "terco-inferior"
    xs = [x for x in range(w) if any(_diferente(px[x, y], ref) for y in range(y0, y1))]
    box = (xs[0], y0, xs[-1] + 1, y1)
    sym = im.crop(box)
    lado = max(sym.size)
    quad = Image.new("RGBA", (lado, lado), ref if ref[3] >= 10 else (0, 0, 0, 0))
    quad.paste(sym, ((lado - sym.width) // 2, (lado - sym.height) // 2))
    return quad, {"modo": modo, "faixas": faixas, "box": box}


def sample_palette(sym):
    im = sym.convert("RGB")
    im.thumbnail((128, 128))
    pix = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    lum = lambda p: 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]
    sat = lambda p: (max(p) - min(p)) / max(max(p), 1)
    escuros = [p for p in pix if lum(p) < 70]
    cont = {}
    for p in escuros:
        cont.setdefault(tuple(v // 8 for v in p), []).append(p)
    bgs = max(cont.values(), key=len) if cont else [(13, 17, 23)]
    bg = tuple(sum(p[i] for p in bgs) / len(bgs) for i in range(3))
    cand = [p for p in pix if sat(p) > 0.5 and max(p) > 120]
    acc = max(cand, key=lambda p: sat(p) * max(p)) if cand else hex2rgb(PALETA["accent"])
    top = sorted(pix, key=lum, reverse=True)[:max(1, len(pix) // 200)]
    txt = tuple(sum(p[i] for p in top) / len(top) for i in range(3))
    return {"accent": rgb2hex(acc), "bg": rgb2hex(bg), "surface": rgb2hex(mix(bg, txt, 0.05)),
            "border": rgb2hex(mix(bg, txt, 0.18)), "text": rgb2hex(txt), "text2": rgb2hex(mix(bg, txt, 0.55))}


# ---------------- saidas ----------------
class Mestre:
    def __init__(self, pal, sym_png=None):
        self.pal, self.sym_png, self._c = pal, sym_png, {}

    def get(self, size):
        if size not in self._c:
            if self.sym_png is not None:
                self._c[size] = self.sym_png.resize((size, size), Image.LANCZOS)
            else:
                self._c[size] = render_symbol(size, self.pal, simple=size <= 32)
        return self._c[size]


def gradiente(w, h, c0, c1):
    g = Image.new("RGB", (1, h))
    for y in range(h):
        g.putpixel((0, y), tuple(int(round(v)) for v in mix(c0, c1, y / max(h - 1, 1))))
    return g.resize((w, h))


def centered_text(d, cx, y, txt, f, fill):
    w = d.textlength(txt, font=f)
    d.text((cx - w / 2, y), txt, font=f, fill=fill)


def wizard(m, w, h, s):
    pal = m.pal
    img = gradiente(w, h, hex2rgb(pal["surface"]), hex2rgb(pal["bg"]))
    d = ImageDraw.Draw(img)
    lado = int(w * 0.70)
    sym = m.get(lado)
    img.paste(sym, ((w - lado) // 2, int(40 * s)), sym)
    ty = int(40 * s) + lado + int(18 * s)
    centered_text(d, w / 2, ty, "BackOS", font(26 * s), hex2rgb(pal["text"]))
    d.rectangle((w * 0.3, ty + 40 * s, w * 0.7, ty + 40 * s + max(2, 3 * s)), fill=hex2rgb(pal["accent"]))
    d.rectangle((0, 0, max(1, 3 * s) - 1, h), fill=hex2rgb(pal["accent"]))
    return img


def wizard_small(m, w, h):
    pal = m.pal
    img = Image.new("RGB", (w, h), hex2rgb(pal["bg"]))
    lado = min(w, h) - 6
    sym = m.get(lado)
    img.paste(sym, ((w - lado) // 2, (h - lado) // 2), sym)
    return img


def dmg_background(m, s):
    pal = m.pal
    w, h = 660 * s, 400 * s
    img = gradiente(w, h, hex2rgb(pal["surface"]), hex2rgb(pal["bg"]))
    d = ImageDraw.Draw(img)
    centered_text(d, w / 2, 22 * s, "BackOS", font(22 * s), hex2rgb(pal["text"]))
    acc = hex2rgb(pal["accent"])
    y = 200 * s
    x0, x1 = 250 * s, 410 * s
    d.rectangle((x0, y - 3 * s, x1 - 14 * s, y + 3 * s), fill=acc)
    d.polygon([(x1, y), (x1 - 24 * s, y - 16 * s), (x1 - 24 * s, y + 16 * s)], fill=acc)
    centered_text(d, w / 2, 350 * s, "Arraste o BackOS para Applications", font(13 * s), hex2rgb(pal["text2"]))
    return img


def save_bmp(img, path):
    img.convert("RGB").save(path, format="BMP")


ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
ICONSET = [(16, 1), (16, 2), (32, 1), (32, 2), (128, 1), (128, 2), (256, 1), (256, 2), (512, 1), (512, 2)]


def gerar(out, mac_out, m, fonte):
    out.mkdir(parents=True, exist_ok=True)
    mestre = m.get(1024)
    mestre.save(out / "icon-1024.png")
    imgs = [m.get(s) for s in ICO_SIZES]
    imgs[-1].save(out / "BackOS.ico", format="ICO", sizes=[(s, s) for s in ICO_SIZES],
                  append_images=imgs[:-1])
    iset = out / "BackOS.iconset"
    iset.mkdir(exist_ok=True)
    for base, esc in ICONSET:
        nome = f"icon_{base}x{base}" + ("@2x" if esc == 2 else "") + ".png"
        m.get(base * esc).save(iset / nome)
    mestre.save(out / "BackOS.icns", format="ICNS",
                append_images=[m.get(s) for s in (16, 32, 64, 128, 256, 512)])
    save_bmp(wizard(m, 164, 314, 1), out / "WizardImage-164x314.bmp")
    save_bmp(wizard(m, 328, 628, 2), out / "WizardImage-328x628.bmp")
    save_bmp(wizard_small(m, 55, 58), out / "WizardSmall-55x58.bmp")
    save_bmp(wizard_small(m, 110, 116), out / "WizardSmall-110x116.bmp")
    dmg_background(m, 1).save(out / "dmg-background-660x400.png")
    dmg_background(m, 2).save(out / "dmg-background-1320x800.png")
    paleta = dict(m.pal)
    paleta["fonte"] = fonte
    (out / "paleta.json").write_text(json.dumps(paleta, indent=2) + "\n", encoding="utf-8")
    if mac_out:
        mac_out.mkdir(parents=True, exist_ok=True)
        for n in ("icon-1024.png", "BackOS.icns", "dmg-background-660x400.png", "dmg-background-1320x800.png"):
            shutil.copy2(out / n, mac_out / n)
        dst = mac_out / "BackOS.iconset"
        dst.mkdir(exist_ok=True)
        for f in iset.iterdir():
            shutil.copy2(f, dst / f.name)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--png", type=Path, help="PNG oficial (simbolo + texto embaixo)")
    ap.add_argument("--out", type=Path, default=RAIZ / "win_app" / "assets" / "backos")
    ap.add_argument("--mac-out", type=Path, default=RAIZ / "mac_app" / "assets" / "backos")
    ap.add_argument("--no-mac", action="store_true", help="nao copia para --mac-out")
    ap.add_argument("--svg-out", type=Path, help="grava backos-simbolo.svg e backos-com-texto.svg aqui (e em --mac-out)")
    a = ap.parse_args(argv)
    if Image is None:
        sys.exit("Pillow necessario")
    if a.svg_out:
        for d in [a.svg_out] + ([] if a.no_mac else [a.mac_out]):
            d.mkdir(parents=True, exist_ok=True)
            (d / "backos-simbolo.svg").write_text(make_svg(False), encoding="utf-8")
            (d / "backos-com-texto.svg").write_text(make_svg(True), encoding="utf-8")
    if a.png:
        sym, info = crop_symbol(Image.open(a.png))
        pal = sample_palette(sym)
        m = Mestre(pal, sym.resize((1024, 1024), Image.LANCZOS))
        fonte = "png"
        print("recorte:", info)
    else:
        m, fonte = Mestre(dict(PALETA)), "svg"
    gerar(a.out, None if a.no_mac else a.mac_out, m, fonte)
    print("ok ->", a.out)


if __name__ == "__main__":
    main()
