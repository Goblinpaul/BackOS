import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("migrar", Path(__file__).parents[2] / "tools" / "migrar_nome_windowsos.py")
migrar = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migrar)


class FakeRun:
    def __init__(self, data):
        self.data = dict(data)

    def items(self):
        return dict(self.data)

    def set(self, name, value):
        self.data[name] = value

    def delete(self, name):
        del self.data[name]


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


class MigrarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.old = self.root / "Beamer"
        self.old.mkdir()
        (self.old / "settings.json").write_text('{"a": 1}')
        (self.old / "Beamer.log").write_text("log")
        (self.old / "Beamer.lock").write_text("x")
        self.exe = str(self.old / "Beamer.exe")

    def run_main(self, *extra, run=None):
        out = io.StringIO()
        migrar.main(["--plataforma", "windows", "--localappdata", str(self.root), *extra], run_key=run, stream=out)
        return out.getvalue()

    def test_dry_run_writes_nothing(self):
        run = FakeRun({"Beamer": f'"{self.exe}" --hidden'})
        before = snapshot(self.root)
        text = self.run_main("--exe-antigo", self.exe, run=run)
        self.assertEqual(before, snapshot(self.root))
        self.assertEqual(run.data, {"Beamer": f'"{self.exe}" --hidden'})
        self.assertIn("DRY-RUN", text)
        self.assertIn("New-NetFirewallRule", text)

    def test_apply_copies_keeps_old_and_is_idempotent(self):
        run = FakeRun({"Beamer": f'"{self.exe}" --hidden', "Outro": "C:/x.exe"})
        backup = self.root / "bk"
        args = ("--aplicar", "--exe-antigo", self.exe, "--backup-dir", str(backup))
        self.run_main(*args, run=run)
        new = self.root / "WindowsOS"
        self.assertEqual((new / "settings.json").read_text(), '{"a": 1}')
        self.assertTrue((new / "Beamer.log").exists())
        self.assertFalse((new / "Beamer.lock").exists())
        self.assertTrue((self.old / "settings.json").exists())
        self.assertNotIn("Beamer", run.data)
        self.assertIn('WindowsOS.exe" --hidden', run.data["WindowsOS"])
        self.assertEqual(run.data["Outro"], "C:/x.exe")
        saved = json.loads((backup / "autostart-antigo.json").read_text())
        self.assertIn("Beamer.exe", saved[0]["valor"])
        (new / "settings.json").write_text("mudou")
        after = snapshot(self.root)
        data = dict(run.data)
        self.run_main(*args, run=run)
        self.assertEqual(after, snapshot(self.root))
        self.assertEqual(data, run.data)

    def test_autostart_untouched_without_old_exe(self):
        run = FakeRun({"Beamer": f'"{self.exe}"'})
        text = self.run_main("--aplicar", run=run)
        self.assertEqual(run.data, {"Beamer": f'"{self.exe}"'})
        self.assertIn("PULADO", text)

    def test_mac_plan_lists_tcc_as_text(self):
        out = io.StringIO()
        migrar.main(["--plataforma", "mac", "--home", str(self.root)], stream=out)
        self.assertIn("tccutil reset ScreenCapture", out.getvalue())
        self.assertFalse((self.root / "Library").exists())

    def test_mac_apply_copies(self):
        support = self.root / "Library" / "Application Support" / "Beamer"
        support.mkdir(parents=True)
        (support / "settings.json").write_text("m")
        migrar.main(["--plataforma", "mac", "--home", str(self.root), "--aplicar"], stream=io.StringIO())
        self.assertEqual((self.root / "Library" / "Application Support" / "WindowsOS" / "settings.json").read_text(), "m")
        self.assertTrue((support / "settings.json").exists())


if __name__ == "__main__":
    unittest.main()
