"""Pedido 23/11 19:54: o switch do Nativo é desenhado por nós. Ligado = azul do sistema mesmo com a
janela inativa (o NSSwitch fica cinza), desligado = cinza; anima; VoiceOver (checkbox/switch, valor, AXPress);
clique e teclado mandam a ação. A parte pura roda em qualquer lugar; a parte AppKit só no Mac, offscreen."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import glass_tokens_mac as G  # noqa: E402
import nativo_layout as L  # noqa: E402

try:
    import AppKit  # noqa: F401
    import nativo_mac
    HAVE_APPKIT = nativo_mac.AppKit is not None
except Exception:  # noqa: BLE001 - PC/box: sem AppKit
    HAVE_APPKIT = False

PURPLE = (0.69, 0.32, 0.87, 1.0)


class SwitchPureTest(unittest.TestCase):
    def test_knob_slides_inside_the_track(self):
        w, h = L.SWITCH_SIZE
        track, off = L.switch_geometry(w, h, 0)
        _, on = L.switch_geometry(w, h, 1)
        self.assertEqual(track, (0.0, 0.0, w, h))
        self.assertEqual(off[0], L.SWITCH_KNOB_INSET)
        self.assertAlmostEqual(on[0] + on[2], w - L.SWITCH_KNOB_INSET)
        self.assertEqual(off[2], h - 2 * L.SWITCH_KNOB_INSET)
        self.assertEqual(L.switch_geometry(w, h, 7)[1], on)      # limitado a 0..1

    def test_animation_eases_out_and_ends_exactly(self):
        self.assertEqual(L.switch_progress(0, 1, 0), 0)
        self.assertEqual(L.switch_progress(0, 1, 1), 1)
        self.assertEqual(L.switch_progress(0, 1, 2), 1)
        self.assertGreater(L.switch_progress(0, 1, 0.5), 0.5)     # ease-out: passa da metade antes
        self.assertEqual(L.switch_progress(1, 0, 1), 0)
        self.assertLess(L.SWITCH_ANIM, 0.3)

    def test_on_is_system_blue_off_is_grey(self):
        for theme in ("light", "dark"):
            on = L.switch_track_color(None, theme, 1)
            self.assertEqual(on, G.SYSTEM_BLUE[theme])
            hue, sat = G.hue_saturation(on)
            self.assertTrue(200 <= hue <= 230 and sat > 0.5, (theme, on))
            off = L.switch_track_color(None, theme, 0)
            self.assertEqual(off, L.SWITCH_OFF[theme])
            self.assertEqual(off[0], off[1])
            self.assertEqual(off[1], off[2])                      # cinza neutro
        self.assertEqual(L.switch_track_color(PURPLE, "dark", 1), G.SYSTEM_BLUE["dark"])   # roxo cai no azul
        self.assertAlmostEqual(L.switch_track_color(None, "dark", 1, enabled=False)[3], L.SWITCH_DISABLED_ALPHA)


if HAVE_APPKIT:
    class SwitchTestTarget(AppKit.NSObject):
        """Alvo da ação (uma classe ObjC só por processo: o PyObjC não aceita redefinir)."""
        calls = []

        def fire_(self, sender):
            SwitchTestTarget.calls.append(sender.state())


@unittest.skipUnless(HAVE_APPKIT, "AppKit só no Mac")
class SwitchAppKitTest(unittest.TestCase):
    """Offscreen: a janela NUNCA é a chave aqui, que é justamente o caso em que o NSSwitch fica cinza."""

    @classmethod
    def setUpClass(cls):
        AppKit.NSApplication.sharedApplication()

    def setUp(self):
        self.window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((100000, 100000), (120, 60)), AppKit.NSWindowStyleMaskTitled, AppKit.NSBackingStoreBuffered, False)
        self.calls = SwitchTestTarget.calls = []
        self.target = SwitchTestTarget.alloc().init()

    def tearDown(self):
        self.window.orderOut_(None)

    def make(self, on, theme="dark"):
        name = AppKit.NSAppearanceNameDarkAqua if theme == "dark" else AppKit.NSAppearanceNameAqua
        self.window.setAppearance_(AppKit.NSAppearance.appearanceNamed_(name))
        sw = nativo_mac.mini_switch(on, self.target, "fire:", label="Compartilhar teclado e mouse")
        sw.setFrameOrigin_((40, 20))
        self.window.contentView().addSubview_(sw)
        return sw

    def pixel(self, view, x, y):
        rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
        view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
        rep = rep.bitmapImageRepByConvertingToColorSpace_renderingIntent_(
            AppKit.NSColorSpace.sRGBColorSpace(), AppKit.NSColorRenderingIntentDefault) or rep
        sx = rep.pixelsWide() / view.bounds().size.width
        c = rep.colorAtX_y_(int(x * sx), int(y * sx))
        return c.redComponent(), c.greenComponent(), c.blueComponent(), c.alphaComponent()

    def test_blue_when_on_even_in_an_inactive_window(self):
        for theme in ("dark", "light"):
            sw = self.make(True, theme)
            self.assertFalse(self.window.isKeyWindow())
            r, g, b, a = self.pixel(sw, 8, 9)        # trilho à esquerda do botão (ligado)
            self.assertGreater(b - r, 0.4, (theme, r, g, b))
            sw.removeFromSuperview()
            sw = self.make(False, theme)
            r, g, b, a = self.pixel(sw, 25, 9)       # trilho à direita do botão (desligado)
            self.assertLess(abs(b - r), 0.05, (theme, r, g, b))
            sw.removeFromSuperview()

    def test_click_keyboard_and_voiceover_toggle_and_fire(self):
        sw = self.make(False)
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOff)
        sw.mouseDown_(None)
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOn)
        sw.performClick_(None)
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOff)
        space = AppKit.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
            AppKit.NSEventTypeKeyDown, (0, 0), 0, 0, self.window.windowNumber(), None, " ", " ", False, 49)
        sw.keyDown_(space)
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOn)
        self.assertTrue(sw.accessibilityPerformPress())
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOff)
        self.assertEqual(self.calls, [1, 0, 1, 0])
        self.assertTrue(sw.acceptsFirstResponder())

    def test_accessibility_is_a_switch(self):
        sw = self.make(True)
        self.assertTrue(sw.isAccessibilityElement())
        self.assertEqual(sw.accessibilityRole(), AppKit.NSAccessibilityCheckBoxRole)
        self.assertEqual(sw.accessibilitySubrole(), "AXSwitch")
        self.assertEqual(sw.accessibilityValue(), 1)
        self.assertEqual(sw.accessibilityLabel(), "Compartilhar teclado e mouse")
        self.assertTrue(sw.accessibilityRoleDescription())

    def test_disabled_ignores_input_and_animation_settles(self):
        sw = self.make(True)
        sw.setEnabled_(False)
        sw.mouseDown_(None)
        self.assertFalse(sw.accessibilityPerformPress())
        self.assertEqual(sw.state(), AppKit.NSControlStateValueOn)
        self.assertEqual(self.calls, [])
        self.assertFalse(sw.acceptsFirstResponder())
        sw.setEnabled_(True)
        sw.mouseDown_(None)                      # anima até 0
        from Foundation import NSDate, NSRunLoop
        NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(L.SWITCH_ANIM + 0.2))
        self.assertEqual(sw.progress(), 0.0)


if __name__ == "__main__":
    unittest.main()
