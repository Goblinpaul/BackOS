"""Rodada 22/11 13:45, itens 1 e 2: as linhas de computador da Visão Geral em pt.

(1) O print real mostrava "macOS · to the right of this PC" e "Windows 11 · last seen at 22:10":
o lado e a hora agora são dados (Peer.side, Peer.seen_at) e a janela compõe a frase pelo catálogo.
(2) O estado da máquina fora de alcance segue o mockup: "Fora da rede" (antes "Desconectado").
Controle positivo: em en a mesma régua acha o inglês.
"""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from core import i18n  # noqa: E402

ENGLISH = ("to the right of this PC", "last seen at", "Disconnected", "Off the network")


class PeerRowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n.install("en")

    def labels(self, lang):
        from nativo.settings_window import LinkState, NativeSettingsWindow, Peer

        i18n.install(lang)
        link = LinkState(this_name="Meu PC", cursor_on="Meu Mac", peers=[
            Peer("Meu Mac", "macOS", connected=True, side="right"),
            Peer("Notebook", "Windows 11", seen_at="22:10", laptop=True)])
        w = NativeSettingsWindow(link, accent="#007aff", system_dark=lambda: False)
        w.resize(900, 640)
        w.show_page("overview")
        self.app.processEvents()
        self.addCleanup(w.close)
        return " | ".join(lab.text() for lab in w.pages["overview"].findChildren(QLabel) if lab.text())

    def test_pt_rows_match_mockup(self):
        text = self.labels("pt")
        for want in ("macOS · à direita deste PC", "Windows 11 · visto pela última vez às 22:10",
                     "Conectado", "Fora da rede"):
            self.assertIn(want, text)
        self.assertEqual([], [t for t in ENGLISH if t in text])

    def test_positive_control_en_has_the_english(self):
        text = self.labels("en")
        for want in ("to the right of this PC", "last seen at 22:10", "Off the network"):
            self.assertIn(want, text)

    def test_every_language_translates_both(self):
        from nativo.settings_window import Peer, peer_line, peer_status

        for lang in ("pt", "es", "fr", "de", "it", "ja", "zh", "ko", "ru"):
            i18n.install(lang)
            self.assertNotIn("to the right", peer_line(Peer("M", "macOS", connected=True, side="right")), lang)
            self.assertNotIn("last seen", peer_line(Peer("N", "Windows 11", seen_at="22:10")), lang)
            self.assertNotEqual("Off the network", peer_status(Peer("N", "x")), lang)

    def test_bridge_passes_side_of_connected_peer(self):
        from types import SimpleNamespace as NS

        from nativo.app_bridge import link_state

        on = NS(tone="signal", detail="Connected to Meu Mac.", word="Linked")
        off = NS(tone="fault", detail="...", word="Dropped")
        s = link_state("Meu PC", [({"side": "right"}, "Meu Mac", on, "macOS · 10.0.0.2"),
                                  ({"side": "left", "laptop": True}, "Notebook", off, "Windows 11")], False)
        self.assertEqual(("right", ""), (s.peers[0].side, s.peers[0].where))
        self.assertEqual(("", "Dropped"), (s.peers[1].side, s.peers[1].seen))   # offline: no side
        # control: a connected peer without a side keeps the link's own detail
        s = link_state("Meu PC", [({}, "Meu Mac", on, "macOS")], False)
        self.assertEqual("Connected to Meu Mac.", s.peers[0].where)


if __name__ == "__main__":
    unittest.main()
