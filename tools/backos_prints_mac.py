"""Prints offscreen do BackOS no Mac (Nativo): Visão Geral (janela padrão, L.WINDOW_DEFAULT = 960x640) e Janelas (⌥Tab, 1440x900),
nos temas escuro e claro, em pt-BR. Dados sintéticos (tests/test_window_geometry.offscreen_control_window);
nada do app instalado nem da config real é lido ou gravado. Desenho por cacheDisplayInRect, convertido
para sRGB como os mockups.

Uso (no Mac, em mac_app/):  PYTHONPATH=$PWD:$PWD/..:$PWD/tests BEAMER_NATIVO=1 \
    .venv/bin/python ../tools/backos_prints_mac.py <pasta> [--thumbs DIR]
--thumbs: as imagens dos mockups (design-nativo/win11/img: th-*.jpg nas miniaturas, wall-b.jpg no fundo
do Janelas), no lugar do cartão "sem permissão de Gravação de Tela" que sai sem miniatura.
"""
import os
import sys
from datetime import datetime
from pathlib import Path


def _png(view, path):
    import AppKit
    rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
    view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
    srgb = AppKit.NSColorSpace.sRGBColorSpace()
    rep = rep.bitmapImageRepByConvertingToColorSpace_renderingIntent_(srgb, AppKit.NSColorRenderingIntentDefault) or rep
    rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {}).writeToFile_atomically_(str(path), True)
    print("saved", path)


def _settle(seconds=0.3):
    from Foundation import NSDate, NSRunLoop
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


def _walk(view):
    yield view
    for sub in view.subviews():
        yield from _walk(sub)


def _as_key_window(cls):
    """Offscreen a janela nunca é a chave. Para o print, a classe da janela responde que é a chave/principal
    (os botões e a seleção saem como na tela). O switch do Nativo (NativoSwitch, 23/11 19:54) já é azul
    ligado com a janela inativa; o estado real sai impresso no log."""
    import objc
    yes = lambda self: True  # noqa: E731
    objc.classAddMethods(cls, [objc.selector(yes, selector=name, signature=b"Z@:")
                               for name in (b"isKeyWindow", b"isMainWindow")])


def main(out: str, thumbs_dir=None) -> int:
    os.environ.setdefault("BEAMER_NATIVO", "1")
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    from core import i18n
    i18n.install("pt")
    import AppKit
    import tests.test_window_geometry as tg
    import timeline_mac as T
    from core import timeline_model as tm

    import kvm_bridge_app
    import nativo_layout as L
    _as_key_window(kvm_bridge_app.SettingsWindow)
    for theme in ("dark", "light"):
        control = tg.offscreen_control_window()
        win = control.window
        control._apply_appearance(theme)
        win.setFrame_display_(((100000, 100000), L.WINDOW_DEFAULT), False)
        control._select_page("overview")
        control.refresh()
        _settle()
        view = win.contentView()
        view.layoutSubtreeIfNeeded()
        _settle(0.1)
        _png(view, out_dir / f"mac-overview-{theme}.png")
        switches = [v.state() for v in _walk(view) if (isinstance(v, AppKit.NSSwitch) or type(v).__name__ == "NativoSwitch") and not v.isHiddenOrHasHiddenAncestor()]
        print(theme, "switches (1 = ligado):", switches)
        brand = getattr(control, "toolbar_brand", None)
        if brand is not None and not brand.view.isHidden():
            r = brand.view.convertRect_toView_(brand.view.bounds(), None)
            t = control.toolbar_title.convertRect_toView_(control.toolbar_title.bounds(), None)
            tw = control.toolbar_title.fittingSize().width
            print(theme, "marca x %.0f-%.0f, centro %.1f de %.0f; titulo termina em %.0f; folga %.0f" % (
                r.origin.x, r.origin.x + r.size.width, r.origin.x + r.size.width / 2, win.frame().size.width,
                t.origin.x + tw, r.origin.x - (t.origin.x + tw)))
        print(theme, "rodape da mensagem visivel:", not control.message_label.bar.isHidden())
        win.orderOut_(None)

        now = datetime(2026, 11, 23, 15, 0)
        wins = [tm.WindowItem("w1", "Notas de design", "Notas", "mac"), tm.WindowItem("w2", "Visão Geral", "Ajustes do Sistema", "mac"),
                tm.WindowItem("w3", "backos — editor", "Código", "mac"),
                tm.WindowItem("p1", "Relatório.xlsx", "Excel", "pc"), tm.WindowItem("p2", "Navegador", "Edge", "pc")]
        caps = [tm.CaptureItem(f"c{i}", f"/c/{i}.png", "print", datetime(2026, 11, 23, 14, 10 * i), "mac") for i in range(4)]
        pics = {}
        if thumbs_dir:
            names = {"w1": "th-notes.jpg", "w2": "th-ajustes-mac.jpg", "w3": "th-code.jpg", "p1": "th-sheet.jpg",
                     "p2": "th-browser.jpg", "c0": "th-design.jpg", "c1": "th-ajustes-win.jpg", "c2": "wall-b.jpg",
                     "c3": "th-notes.jpg"}
            for key, n in names.items():
                img = AppKit.NSImage.alloc().initWithContentsOfFile_(str(Path(thumbs_dir) / n))
                if img is not None:
                    pics[key] = img
        thumb = lambda item: pics.get(getattr(item, "id", None) or getattr(item, "wid", None))  # noqa: E731
        ov = T.TimelineOverlay((1440, 900), wins, caps, thumb, i18n.tr, i18n.trc,
                               lambda _i: None, lambda: None, now=now, peer_name="Meu PC")
        name = AppKit.NSAppearanceNameDarkAqua if theme == "dark" else AppKit.NSAppearanceNameAqua
        ov.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
        holder = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((100000, 100000), (1440, 900)), AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
        holder.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
        holder.setContentView_(ov.view)
        wall = thumbs_dir and AppKit.NSImage.alloc().initWithContentsOfFile_(str(Path(thumbs_dir) / "wall-b.jpg"))
        if wall:  # a mesa por trás do vidro (offscreen o NSVisualEffectView não tem o que borrar)
            back = AppKit.NSImageView.alloc().initWithFrame_(ov.view.bounds())
            back.setImage_(wall)
            back.setImageScaling_(AppKit.NSImageScaleAxesIndependently)
            ov.view.addSubview_positioned_relativeTo_(back, AppKit.NSWindowBelow, None)
        ov.view.layoutSubtreeIfNeeded()
        _settle()
        _png(ov.view, out_dir / f"mac-janelas-{theme}.png")
        holder.orderOut_(None)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    thumbs = args[args.index("--thumbs") + 1] if "--thumbs" in args else None
    sys.exit(main(args[0] if args and not args[0].startswith("--") else "prints-mac", thumbs))
