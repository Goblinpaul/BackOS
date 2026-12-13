"""Print real da tela de Captura inteira (AppKit offscreen, sem TCC, sem capturar a tela).
Uso no Mac, de mac_app: PYTHONPATH=..:. python3 ../tools/print_captura_tela_mac.py <aqua|dark> <saida.png>
O FreezeView real recebe um quadro congelado FICTICIO desenhado aqui (mesa em degrade e duas janelas
inventadas, "Notas" e "Planilha", sem nada pessoal). Com BEAMER_NATIVO=1: HUD embaixo, selecao, etiqueta
LxA e a Marcacao 16 pt acima da selecao. Imprime frames medidos e cores."""
import os
import sys

os.environ["BEAMER_NATIVO"] = "1"
import AppKit  # noqa: E402

app = AppKit.NSApplication.sharedApplication()
name = AppKit.NSAppearanceNameAqua if sys.argv[1] == "aqua" else AppKit.NSAppearanceNameDarkAqua
app.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
from core.i18n import install  # noqa: E402
install("pt")
import capture_mac  # noqa: E402
import nativo_layout  # noqa: E402

W, H = 1440, 900
SEL = (380.0, 240.0, 560.0, 340.0)   # selecao em pontos da vista (origem embaixo)


def rgb(r, g, b, a=1.0):
    return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r / 255, g / 255, b / 255, a)


def text(s, x, y, size, colour, bold=False):
    font = AppKit.NSFont.boldSystemFontOfSize_(size) if bold else AppKit.NSFont.systemFontOfSize_(size)
    AppKit.NSString.stringWithString_(s).drawAtPoint_withAttributes_(
        (x, y), {AppKit.NSFontAttributeName: font, AppKit.NSForegroundColorAttributeName: colour})


def fake_window(x, y, w, h, title, body):
    AppKit.NSColor.colorWithCalibratedWhite_alpha_(0, 0.25).set()
    AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((x + 2, y - 6), (w, h)), 12, 12).fill()
    rgb(250, 250, 250).set()
    AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((x, y), (w, h)), 12, 12).fill()
    for i, c in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        rgb(*c).set()
        AppKit.NSBezierPath.bezierPathWithOvalInRect_(((x + 14 + i * 20, y + h - 22), (12, 12))).fill()
    text(title, x + 80, y + h - 25, 13, rgb(60, 60, 60), bold=True)
    body(x, y, w, h)


def notas(x, y, w, h):
    for i, line in enumerate(("Lista de compras", "• Café", "• Pão", "• Frutas", "Reunião às 15h")):
        text(line, x + 24, y + h - 70 - i * 26, 15, rgb(30, 30, 30), bold=(i == 0))


def planilha(x, y, w, h):
    rgb(253, 217, 97).set()                       # bloco plantado #fdd961 (o mesmo da tela Janelas)
    AppKit.NSBezierPath.fillRect_(((x + 20, y + 20), (w - 40, 60)))
    rgb(210, 210, 215).set()
    for r in range(6):
        AppKit.NSBezierPath.fillRect_(((x + 20, y + 100 + r * 28), (w - 40, 1)))
    for r, row in enumerate((("Mês", "Total"), ("Jan", "120"), ("Fev", "98"), ("Mar", "143"))):
        for c, cell in enumerate(row):
            text(cell, x + 28 + c * 140, y + h - 70 - r * 28, 13, rgb(40, 40, 40), bold=(r == 0))


frame = AppKit.NSImage.alloc().initWithSize_((W, H))
frame.lockFocus()
AppKit.NSGradient.alloc().initWithStartingColor_endingColor_(rgb(64, 110, 180), rgb(150, 110, 190)).drawInRect_angle_(
    ((0, 0), (W, H)), 90)
fake_window(160, 300, 520, 420, "Notas", notas)
fake_window(600, 180, 620, 460, "Planilha", planilha)
frame.unlockFocus()


class Owner:
    tool, colour, width, mode = None, 0, 1, "area"

    def selected(self, view):
        return True

    def started(self, view):
        pass


window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
    ((-4000, -4000), (W, H)), AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
window.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
view = capture_mac.FreezeView.alloc().initWithFrame_image_owner_(((0, 0), (W, H)), frame, Owner())
window.setContentView_(view)
view.show_mode_bar("area")
view.select(SEL)
window.orderBack_(None)
view.layoutSubtreeIfNeeded()
rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(sys.argv[2], True)
scale = rep.pixelsWide() / W


def px(x, y):  # pontos da vista (origem embaixo) -> pixel do rep (origem em cima)
    c = rep.colorAtX_y_(int(x * scale), int((H - y) * scale))
    c = c.colorUsingColorSpace_(AppKit.NSColorSpace.sRGBColorSpace())
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in (c.redComponent(), c.greenComponent(), c.blueComponent()))


def rect(v):
    f = v.frame()
    return (f.origin.x, f.origin.y, f.size.width, f.size.height)


hud, bar = rect(view.mode_bar), rect(view.result_bar)
sx, sy, sw, sh = SEL
print(sys.argv[1], "tela", W, H, "escala", scale, "aparencia", view.effectiveAppearance().name())
print("  hud", hud, "margens", hud[0], W - hud[0] - hud[2], "pe", hud[1])
print("  selecao", SEL)
print("  marcacao", bar, "centro x", bar[0] + bar[2] / 2, "vs selecao", sx + sw / 2,
      "folga acima da selecao", bar[1] - (sy + sh))
print("  marcacao esperada", nativo_layout.markup_bar_origin(SEL, bar[2:], (W, H), avoid=hud))
print("  pixel fora (escurecido)", px(40, 40), "dentro da selecao (bloco plantado)", px(sx + sw - 60, 250),
      "mesa sem escurecer em", px(sx + 20, sy + 6))
print("  borda da selecao", px(sx, sy + sh / 2), "acento", AppKit.NSColor.controlAccentColor()
      .colorUsingColorSpace_(AppKit.NSColorSpace.sRGBColorSpace()))
# etiqueta LxA: rente a borda direita da selecao, 8 abaixo (nativo_layout.size_label_origin); procura a
# pilula escura na faixa sob a selecao, da direita para a esquerda
row = sy - 8 - 6
right = None
for x in range(int(sx + sw) + 2, int(sx + sw) - 200, -1):
    if px(x, row) != px(sx + sw + 30, row):
        right = x
        break
print("  etiqueta LxA: borda direita medida", right, "vs selecao", sx + sw, "linha", row)
