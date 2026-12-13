"""Print real do HUD de Captura (AppKit offscreen, sem TCC, sem capturar a tela).
Uso no Mac, de mac_app: PYTHONPATH=..:. python3 ../tools/print_hud_captura_mac.py <nativo 0|1> <aqua|dark> <saida.png>
Fundo cinza fixo no lugar da tela escurecida (nenhum pixel pessoal). Imprime frames medidos e cores.
Nativo 1: o HUD do mockup (fecha, 4 modos, Opcoes, Capturar) numa faixa de 1440 de largura, centrado e
34 pt acima do pe (capture_mac.hud_origin). Nativo 0: a barra de sempre, isolada."""
import os
import sys

os.environ["BEAMER_NATIVO"] = sys.argv[1]
import AppKit  # noqa: E402

app = AppKit.NSApplication.sharedApplication()
name = AppKit.NSAppearanceNameAqua if sys.argv[2] == "aqua" else AppKit.NSAppearanceNameDarkAqua
app.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
from core.i18n import install  # noqa: E402
install("pt")
import capture_mac  # noqa: E402

nativo = sys.argv[1] == "1"
target = AppKit.NSObject.alloc().init()
if nativo:
    bar, buttons = capture_mac._make_hud_bar(target, capture_mac._hud_specs())
else:
    bar, buttons = capture_mac._make_bar(target, capture_mac._mode_specs())
size = bar.frame().size
host_w, host_h = (1440, 140) if nativo else (size.width + 40, size.height + 40)
window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
    ((-4000, -4000), (host_w, host_h)), AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
window.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
host = window.contentView()
host.setWantsLayer_(True)
host.layer().setBackgroundColor_(AppKit.NSColor.colorWithCalibratedWhite_alpha_(0.35, 1).CGColor())
origin = capture_mac.hud_origin((size.width, size.height), (host_w, host_h)) if nativo else (20, 20)
bar.setFrameOrigin_(origin)
host.addSubview_(bar)
for mode, action in capture_mac._MODE_ACTIONS.items():
    capture_mac.mark_button(buttons[action], mode == "area")
window.orderBack_(None)
host.layoutSubtreeIfNeeded()
rep = host.bitmapImageRepForCachingDisplayInRect_(host.bounds())
host.cacheDisplayInRect_toBitmapImageRep_(host.bounds(), rep)
rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(sys.argv[3], True)
scale = rep.pixelsWide() / host.bounds().size.width


def px(x, y):  # pontos da janela (origem embaixo) -> pixel do rep (origem em cima)
    c = rep.colorAtX_y_(int(x * scale), int((host.bounds().size.height - y) * scale))
    c = c.colorUsingColorSpace_(AppKit.NSColorSpace.sRGBColorSpace())
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in (c.redComponent(), c.greenComponent(), c.blueComponent()))


ox, oy = origin
print(sys.argv[2], "nativo", sys.argv[1], "host", host_w, host_h, "bar", (ox, oy, size.width, size.height),
      "margens", ox, host_w - ox - size.width, "raio", bar.layer().cornerRadius(),
      "aparencia", bar.effectiveAppearance().name())
for action in (capture_mac.HUD_ACTIONS if nativo else
               ("modeArea:", "modeWindow:", "modeScreen:", "modeText:", "barClose:")):
    view = buttons[action]
    f = view.frame()
    title = view.button.title() if hasattr(view, "button") else ""
    print(" ", action, (f.origin.x, f.origin.y, f.size.width, f.size.height), title)
area = buttons["modeArea:"].frame()
print("  fundo", px(ox + 3, oy + size.height / 2),
      "area marcada", px(ox + area.origin.x + 4, oy + area.origin.y + 4),
      "janela (nao marcada)", px(ox + buttons["modeWindow:"].frame().origin.x + 4, oy + area.origin.y + 4))
if nativo:
    cap = buttons["hudCapture:"].frame()
    print("  capturar centro", px(ox + cap.origin.x + 6, oy + cap.origin.y + cap.size.height / 2))
