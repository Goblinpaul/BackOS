import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import pilha_mac

MAC_DIR = str(Path(__file__).resolve().parents[1])
# Filho: dois locks cruzados -> deadlock; a thread principal fica viva e dorme.
DEADLOCK = r"""
import sys, threading, time
sys.path.insert(0, sys.argv[1])
import pilha_mac
a, b = threading.Lock(), threading.Lock()
go = threading.Barrier(2)
def um():
    with a:
        go.wait(); time.sleep(0.2)
        with b: pass
def dois():
    with b:
        go.wait(); time.sleep(0.2)
        with a: pass
threading.Thread(target=um, name="trava-um", daemon=True).start()
threading.Thread(target=dois, name="trava-dois", daemon=True).start()
if sys.argv[2] == "usr1":
    assert pilha_mac.install(sys.argv[3])
else:  # vigia: liga sem sinal (vale tambem no Windows), bate uma vez e para de bater
    pilha_mac._pilha_file = open(sys.argv[3] + "/v.txt", "a")
    pilha_mac._vigia_s, pilha_mac._ativo = 0.5, True
    pilha_mac.bater()
print("pronto", flush=True)
time.sleep(30)
"""


class ArquivoELeitura(unittest.TestCase):
    def test_nome_do_arquivo_leva_a_data(self):
        t = time.strptime("2026-11-17", "%Y-%m-%d")
        self.assertEqual(pilha_mac.arquivo_do_dia("/x", t).name, "pilha-2026-11-17.txt")

    def test_vigia_vem_do_ambiente_ou_do_arquivo_e_o_padrao_e_desligado(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(pilha_mac._ler_vigia(d, {}))
            self.assertEqual(pilha_mac._ler_vigia(d, {"BEAMER_PILHA_VIGIA": "20"}), 20.0)
            self.assertIsNone(pilha_mac._ler_vigia(d, {"BEAMER_PILHA_VIGIA": "lixo"}))
            self.assertIsNone(pilha_mac._ler_vigia(d, {"BEAMER_PILHA_VIGIA": "-3"}))
            (Path(d) / "pilha-vigia").write_text("45\n")
            self.assertEqual(pilha_mac._ler_vigia(d, {}), 45.0)

    def test_sem_sigusr1_desliga_limpo(self):
        with tempfile.TemporaryDirectory() as d:
            if hasattr(signal, "SIGUSR1"):
                self.skipTest("so vale onde nao ha SIGUSR1")
            self.assertFalse(pilha_mac.install(d))
            self.assertEqual(list(Path(d).iterdir()), [])
        self.assertFalse(pilha_mac.iniciar_vigia(lambda *a: None))

    def test_falha_de_instalacao_so_loga(self):
        import logging
        with tempfile.TemporaryDirectory() as d:
            ocupado = Path(d) / "arquivo"
            ocupado.write_text("x")  # diretorio impossivel: e um arquivo
            sig = getattr(signal, "SIGUSR1", signal.SIGINT)
            log = logging.getLogger("teste-pilha")
            log.disabled = True
            try:
                self.assertFalse(pilha_mac.install(ocupado / "sub", log, sig=sig))
            finally:
                pilha_mac.desligar()


class ComProcesso(unittest.TestCase):
    def _filho(self, modo, d):
        p = subprocess.Popen([sys.executable, "-c", DEADLOCK, MAC_DIR, modo, d],
                             stdout=subprocess.PIPE, text=True)
        self.assertEqual(p.stdout.readline().strip(), "pronto")
        time.sleep(0.6)  # as duas threads ja travaram
        return p

    @unittest.skipUnless(hasattr(signal, "SIGUSR1"), "SIGUSR1 so existe no Mac/Linux")
    def test_usr1_despeja_as_duas_threads_travadas(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._filho("usr1", d)
            try:
                p.send_signal(signal.SIGUSR1)
                arq = next(Path(d).glob("pilha-*.txt"))
                for _ in range(50):
                    texto = arq.read_text()
                    # "Thread 0x" for each thread; Python 3.14 writes the main one as "Current thread 0x".
                    if texto.lower().count("thread 0x") >= 3:
                        break
                    time.sleep(0.1)
                self.assertGreaterEqual(texto.lower().count("thread 0x"), 3)  # principal + 2
                self.assertEqual(texto.count("in um"), 1)
                self.assertEqual(texto.count("in dois"), 1)
                self.assertIsNone(p.poll())  # chain=False: o processo segue vivo
            finally:
                p.kill(); p.wait()

    def test_vigia_despeja_sozinho_uma_vez_quando_a_principal_para(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._filho("vigia", d)
            try:
                time.sleep(1.5)  # passou do limite (0.5 s) e de mais: ainda assim uma vez so
                p.kill(); p.wait()
                texto = (Path(d) / "v.txt").read_text()
                self.assertEqual(texto.count("in um"), 1)
                self.assertEqual(texto.count("in dois"), 1)
            finally:
                p.kill(); p.wait()


if __name__ == "__main__":
    unittest.main()
