"""Fundo do conteúdo Nativo, medido no pixel do desenho real (AppKit, offscreen, sem TCC).

Iter 29: o bitmap do cacheDisplayInRect sai no perfil do monitor; lido direto por colorAtX_y_, um
#1c1c1c plantado volta #232323 e o fundo #1e1e1e volta #252525 (a "divergência" da iter 28 era isso).
Convertido para sRGB, como os mockups, o pixel é a cor pedida. Só roda no Mac, com BEAMER_NATIVO=1.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nativo_mac

try:
    import AppKit  # noqa: F401
    import Quartz
except ImportError:  # PC
    AppKit = None


def _hex(colour):
    return tuple(int(round(v * 255)) for v in (colour.redComponent(), colour.greenComponent(), colour.blueComponent()))


@unittest.skipUnless(AppKit is not None and nativo_mac.enabled(), "AppKit e BEAMER_NATIVO=1 (só no Mac)")
class FundoDoConteudo(unittest.TestCase):
    PROBE = (0x1C, 0x1C, 0x1C)

    def _shot(self, theme):
        from Foundation import NSDate, NSRunLoop
        import tests.test_window_geometry as tg
        control = tg.offscreen_control_window()
        win = control.window
        control._apply_appearance(theme)
        win.setFrame_display_(((100000, 100000), (900, 640)), False)
        control._select_page("overview")
        control.refresh()
        NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.2))
        view = win.contentView()
        view.layoutSubtreeIfNeeded()
        probe = AppKit.NSView.alloc().initWithFrame_(((300, 300), (10, 10)))
        probe.setWantsLayer_(True)
        probe.layer().setBackgroundColor_(Quartz.CGColorCreateSRGB(*(c / 255.0 for c in self.PROBE), 1.0))
        view.addSubview_(probe)
        rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
        view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
        srgb = AppKit.NSColorSpace.sRGBColorSpace()
        conv = rep.bitmapImageRepByConvertingToColorSpace_renderingIntent_(srgb, AppKit.NSColorRenderingIntentDefault)
        appearance = win.appearance() or win.effectiveAppearance()
        previous = AppKit.NSAppearance.currentAppearance()
        AppKit.NSAppearance.setCurrentAppearance_(appearance)
        try:
            want = _hex(AppKit.NSColor.textBackgroundColor().colorUsingColorSpace_(srgb))
        finally:
            AppKit.NSAppearance.setCurrentAppearance_(previous)
        scale = conv.pixelsWide() / 900.0
        at = lambda r, x, y: _hex(r.colorAtX_y_(int(x * scale), int(y * scale)))
        return want, conv, rep, at

    def _close(self, got, want):
        self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(got, want)), f"{got} != {want}")

    def test_dark_and_light_content_is_the_system_content_colour_in_srgb(self):
        for theme in ("dark", "light"):
            with self.subTest(theme=theme):
                want, conv, _rep, at = self._shot(theme)
                # Controle positivo: o #1c1c1c plantado volta exato no bitmap sRGB.
                self._close(at(conv, 305, 640 - 305), self.PROBE)
                for point in ((880, 600), (450, 20)):
                    self._close(at(conv, *point), want)
                if theme == "dark":
                    self.assertLessEqual(max(want), 0x22)  # escuro de fato (#1e1e1e no macOS 27)

    def test_reading_the_monitor_profile_directly_is_what_drifted(self):
        # A régua morde: no bitmap em perfil do monitor, colorAtX_y_ não devolve o #1c1c1c plantado
        # (se o monitor do Mac for sRGB puro, não há desvio a provar e o teste se cala).
        _want, _conv, rep, at = self._shot("dark")
        name = str(rep.colorSpace().localizedName()) if rep.colorSpace() else ""
        if "sRGB" in name:
            self.skipTest(f"bitmap já em sRGB ({name})")
        # Perfil que leva o #1c1c1c nele mesmo (o monitor virtual do runner da CI) também não desvia.
        planted = AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(*(v / 255 for v in self.PROBE), 1.0)
        mapped = planted.colorUsingColorSpace_(rep.colorSpace()) if rep.colorSpace() else None
        if mapped is not None and _hex(mapped) == self.PROBE:
            self.skipTest(f"perfil {name!r} leva o #1c1c1c nele mesmo: não há desvio a provar")
        self.assertNotEqual(at(rep, 305, 640 - 305), self.PROBE)


if __name__ == "__main__":
    unittest.main()
