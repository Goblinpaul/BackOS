"""O linter de dados pessoais morde num caso plantado e deixa passar os valores de documentacao."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


BS = chr(92)
RAIZ = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("checar_dados_pessoais", RAIZ / "tools" / "checar_dados_pessoais.py")
linter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(linter)


def rodar(diretorio, arquivos, cfg):
    config = diretorio / "cfg.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    saida, erro = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
        codigo = linter.main(["--config", str(config), "--root", str(diretorio), "--arquivos", *arquivos])
    return codigo, saida.getvalue()


class ChecarDadosPessoaisTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.cfg = json.loads((RAIZ / "tools" / "dados_pessoais.json").read_text(encoding="utf-8"))
        self.cfg["tokens_proibidos_sha256"] = []

    def plantar(self, nome, texto):
        (self.dir / nome).parent.mkdir(parents=True, exist_ok=True)
        (self.dir / nome).write_text(texto, encoding="utf-8")
        return nome

    def test_controle_positivo_ip_email_e_caminho_falham(self):
        for texto, tipo in (("host = '192.168.77.9'\n", "ip-privado"),
                            ("host = '10.20.30.40'\n", "ip-privado"),
                            ("host = '100.101.102.103'\n", "ip-tailscale"),
                            ("contato: fulano@empresa-ficticia.test\n", "email"),
                            (f"p = r'C:{BS}Users{BS}fulano2{BS}Desktop'\n", "caminho-usuario"),
                            ("p = '/home/beltrano/x'\n", "caminho-usuario")):
            with self.subTest(tipo=tipo, texto=texto):
                nome = self.plantar("core/a.txt", texto)
                codigo, saida = rodar(self.dir, [nome], self.cfg)
                self.assertEqual(codigo, 1)
                self.assertIn(f"core/a.txt:1: {tipo}", saida)

    def test_saida_nao_mostra_o_valor(self):
        nome = self.plantar("core/a.txt", f"x = '192.168.77.9' fulano@empresa-ficticia.test C:{BS}Users{BS}beltrano{BS}x\n")
        _, saida = rodar(self.dir, [nome], self.cfg)
        for valor in ("77.9", "empresa-ficticia", "beltrano"):
            self.assertNotIn(valor, saida)

    def test_token_proibido_por_hash_e_pego(self):
        self.cfg["tokens_proibidos_sha256"] = [hashlib.sha256(b"zzquux-maq").hexdigest()]
        nome = self.plantar("core/a.txt", "ssh ZZQuux-Maq uptime\n")
        codigo, saida = rodar(self.dir, [nome], self.cfg)
        self.assertEqual(codigo, 1)
        self.assertIn("core/a.txt:1: token-proibido", saida)
        self.assertNotIn("quux", saida.lower())

    def test_valores_de_documentacao_passam(self):
        nome = self.plantar("core/a.txt", "\n".join([
            "a = '192.0.2.10'", "b = '198.51.100.7'", "c = '203.0.113.5'", "d = '127.0.0.1'",
            "e = '0.0.0.0'", "f = '255.255.255.255'", "g = 'alguem@example.com'",
            f"h = 'C:{BS}Users{BS}fulano{BS}x' ou '%USERPROFILE%' ou '/home/$USER'", "i = 'v10.0.19041.1'",
            "j = 'GetFileAttributesW@kernel32.dll' background@2x.png"]) + "\n")
        codigo, saida = rodar(self.dir, [nome], self.cfg)
        self.assertEqual((codigo, saida), (0, ""))

    def test_allowlist_de_caminho_e_de_linha(self):
        nome = self.plantar("core/a.txt", "x = '192.168.77.9'\n")
        self.cfg["caminhos_permitidos"] = [{"padrao": "core/a.txt", "motivo": "teste"}]
        self.assertEqual(rodar(self.dir, [nome], self.cfg)[0], 0)
        self.cfg["caminhos_permitidos"] = []
        self.cfg["linhas_permitidas"] = [{"arquivo": "core/a.txt", "linha": 1, "tipo": "ip-privado", "motivo": "teste"}]
        self.assertEqual(rodar(self.dir, [nome], self.cfg)[0], 0)

    def test_ip_privado_generico_fora_do_build_e_so_informativo(self):
        nome = self.plantar("core/tests/t.py", "x = '192.168.1.5'\ny = '100.64.0.7'\n")
        codigo, saida = rodar(self.dir, [nome], self.cfg)
        self.assertEqual((codigo, saida), (0, ""))
        achados = linter.varrer(self.dir, [nome], self.cfg)
        self.assertEqual({a["tipo"] for a in achados}, {"ip-privado-generico", "ip-tailscale-generico"})

    def test_sub_rede_real_por_hash_falha_fora_do_build(self):
        self.cfg["ips_reais_sha256"] = [hashlib.sha256(b"172.29.55").hexdigest()]
        nome = self.plantar("core/tests/t.py", "x = '172.29.55.9'\ny = '172.29.56.9'\n")
        codigo, saida = rodar(self.dir, [nome], self.cfg)
        self.assertEqual(codigo, 1)
        self.assertIn("core/tests/t.py:1: ip-privado", saida)
        self.assertNotIn("core/tests/t.py:2", saida)
        self.assertNotIn("172.29", saida)

    def test_nome_de_usuario_generico_por_hash8_passa(self):
        nome = self.plantar("core/tests/t.py", "p = '/home/siclano/x'\n")
        self.assertEqual(rodar(self.dir, [nome], self.cfg)[0], 1)
        self.cfg["usuarios_permitidos_hash8"] = [linter.h8("siclano")]
        self.assertEqual(rodar(self.dir, [nome], self.cfg)[0], 0)

    def test_repo_esta_limpo(self):
        # Sem erros no repo (os informativos "-generico" nao contam).
        cfg = json.loads((RAIZ / "tools" / "dados_pessoais.json").read_text(encoding="utf-8"))
        achados = linter.varrer(RAIZ, linter.listar_git(RAIZ), cfg)
        erros = [a for a in achados if a["tipo"] not in linter.INFORMATIVOS]
        self.assertEqual(erros, [])
        for achado in achados:
            self.assertNotRegex(achado["mascara"], r"\d+\.\d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
