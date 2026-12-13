"""Regressao: nenhum dado pessoal ou de ambiente hardcoded volta ao repo (veja tools/checar_dados_pessoais.py)."""
import contextlib
import io
from pathlib import Path
import runpy
import unittest


RAIZ = Path(__file__).resolve().parents[2]


class SemDadosPessoaisTests(unittest.TestCase):
    def test_o_linter_sai_com_zero_no_repo(self):
        linter = runpy.run_path(str(RAIZ / "tools" / "checar_dados_pessoais.py"))
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            codigo = linter["main"](["--root", str(RAIZ)])
        # A saida traz so arquivo:linha, tipo e mascara, nunca o valor.
        self.assertEqual(codigo, 0, saida.getvalue())


if __name__ == "__main__":
    unittest.main()
