"""No switch that does nothing in the native settings window.

Every Switch on every page is one of: an option the app backs with a setting (option_switches),
the share switch, or a fixed switch (on and greyed: the app always does it and has no setting).
Iteration 20 fixed "Share the clipboard"; this one the Windows sources and the capture options
(front 04 copies on Enter and always shows the Markup bar, with no setting for either).
"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from core import i18n  # noqa: E402


def free_switches(w) -> list:
    """Accessible names of the switches that are not backed by anything."""
    from nativo.widgets import Switch

    backed = set(map(id, getattr(w, "option_switches", {}).values()))
    backed |= set(map(id, w._share_switches()))
    fixed = getattr(w, "fixed_switches", {})
    backed |= {id(s) for s in fixed.values() if s.isChecked() and not s.isEnabled()}
    return [s.accessibleName() for s in w.findChildren(Switch) if id(s) not in backed]


class SemSwitchFalsoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n.install("en")

    def make(self):
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        i18n.install("en")
        link = LinkState(peers=[Peer("Meu Mac", "macOS", "right", True)], cursor_on="Meu Mac")
        w = NativeSettingsWindow(link, accent="#007aff", system_dark=lambda: False)
        w.show()
        self.app.processEvents()
        self.addCleanup(w.close)
        return w

    def test_every_switch_is_backed(self):
        w = self.make()
        for pid in w.pages:
            w.show_page(pid)
        self.assertEqual(free_switches(w), [])
        self.assertEqual(set(w.fixed_switches), {"windows", "captures", "markup"})

    def test_fixed_switch_click_changes_and_emits_nothing(self):
        w = self.make()
        got = []
        w.optionToggled.connect(lambda k, on: got.append(k))
        w.sharingToggled.connect(lambda on: got.append("share"))
        for name, sw in w.fixed_switches.items():
            w.show_page({"markup": "capture"}.get(name, "timeline"))
            sw.click()
            self.app.processEvents()
            self.assertTrue(sw.isChecked(), name)
            self.assertFalse(sw.isEnabled(), name)
        self.assertEqual(got, [])

    def test_capture_copy_row_shows_enter(self):
        from nativo.widgets import Keycaps

        w = self.make()
        page = w.pages["capture"]
        labels = [l.text() for l in page.findChildren(QLabel)]
        self.assertIn("Copy to the clipboard", labels)
        caps = [k.keys for k in page.findChildren(Keycaps)]
        self.assertIn(["Enter"], caps)

    def test_control_planted_switch_is_caught(self):
        """Positive control: a loose Switch(True) like the old ones is caught by the same ruler."""
        from nativo.widgets import Switch

        w = self.make()
        loose = Switch(True, "Plantado")
        loose.setParent(w.pages["capture"])
        self.assertEqual(free_switches(w), ["Plantado"])
        # and a fixed switch that is left enabled is not counted as backed
        w.fixed_switches["markup"].setEnabled(True)
        self.assertEqual(sorted(free_switches(w)), ["Plantado", "Show the markup bar"])


if __name__ == "__main__":
    unittest.main()
