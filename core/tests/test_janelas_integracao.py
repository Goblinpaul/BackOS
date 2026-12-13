"""Integracao 22/11: Janelas (modelo comum em core.timeline_model) le o historico de capturas da frente 04.
Dados sinteticos em pasta temporaria; controle positivo: entrada com tipo desconhecido fica de fora."""
import datetime
import os
import sys
import tempfile
import unittest

from core import capture_history, timeline_model

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class JanelasHistoricoTest(unittest.TestCase):
    def test_captures_from_history_maps_kind_machine_and_time(self):
        with tempfile.TemporaryDirectory() as root:
            clock = lambda: datetime.datetime(2026, 11, 22, 14, 32, 5, 123000)
            h = capture_history.CaptureHistory(root, machine="PC", clock=clock)
            e = h.add(PNG, "area", 620, 380, title="Recorte", text="ola")
            items = timeline_model.captures_from_history(h)
            self.assertEqual(len(items), 1)
            it = items[0]
            self.assertEqual((it.id, it.kind, it.origin), (e["id"], "recorte", "pc"))
            self.assertEqual(it.taken_at, datetime.datetime(2026, 11, 22, 14, 32, 5, 123000))
            self.assertTrue(os.path.isfile(it.path))
            # controle positivo: tipo ou maquina desconhecidos saem, nao viram palpite
            class Fake:
                def entries(self):
                    good = dict(e)
                    return [dict(good, kind="video"), dict(good, machine="TV"), good]

                def path_of(self, c):
                    return h.path_of(c)
            self.assertEqual([i.id for i in timeline_model.captures_from_history(Fake())], [e["id"]])

    def test_mac_uses_the_core_module_and_keeps_no_copy(self):
        mac = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "mac_app"))
        self.assertFalse(os.path.exists(os.path.join(mac, "timeline_model.py")))
        with open(os.path.join(mac, "timeline_mac.py"), encoding="utf-8") as fh:
            self.assertIn("from core import timeline_model as tm", fh.read())


if __name__ == "__main__":
    unittest.main()
