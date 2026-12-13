"""backos_icone: geometria, SVG, paleta e recorte do --png numa pasta temporaria."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

RAIZ = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("backos_icone", RAIZ / "tools" / "backos_icone.py")
bi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bi)


@unittest.skipIf(Image is None, "Pillow ausente")
class BackosIcone(unittest.TestCase):
    def test_svg_tem_simbolo_e_texto_so_na_versao_com_texto(self):
        self.assertNotIn("<text", bi.make_svg(False))
        self.assertIn("BackOS</text>", bi.make_svg(True))

    def test_simbolo_tem_fundo_e_ciano(self):
        im = bi.render_symbol(256).convert("RGB")
        self.assertEqual(im.getpixel((30, 128)), (13, 17, 23))
        self.assertEqual(im.getpixel((170, 125)), (0, 229, 255))

    def test_recorte_exclui_texto_e_paleta(self):
        with tempfile.TemporaryDirectory() as t:
            f = Image.new("RGB", (320, 400), (255, 255, 255))
            f.paste(bi.render_symbol(280).convert("RGB"), (20, 10))
            ImageDraw.Draw(f).text((110, 330), "BackOS", font=bi.font(40), fill=(20, 20, 20))
            sym, info = bi.crop_symbol(f)
            self.assertEqual(info["modo"], "faixa")
            self.assertLessEqual(info["box"][3], 292)
            pal = bi.sample_palette(sym)
            self.assertEqual(pal["bg"], "#0D1117")
            self.assertGreater(int(pal["accent"][5:], 16), 200)
            bi.main(["--out", str(Path(t) / "o"), "--no-mac"])
            self.assertEqual(Image.open(Path(t) / "o" / "WizardSmall-55x58.bmp").size, (55, 58))
            self.assertEqual(Image.open(Path(t) / "o" / "BackOS.ico").size, (256, 256))


if __name__ == "__main__":
    unittest.main()
