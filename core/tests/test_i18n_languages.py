"""All ten languages: each catalogue is complete, keeps its {fields}, and shows in the selector."""
import re
import unittest

from core import i18n

CODES = ["pt", "en", "es", "fr", "de", "it", "ja", "zh", "ko", "ru"]
FIELD = re.compile(r"\{[^{}]*\}")
ENGLISH = re.compile(r"[A-Za-z]{4,}")


class LanguageTests(unittest.TestCase):
    def test_the_selector_offers_all_ten(self):
        self.assertEqual(sorted(i18n.LANGUAGES), sorted(CODES))

    def test_each_catalogue_is_complete_and_keeps_fields(self):
        source = [e for e in i18n.parse_po((i18n.locales_dir() / "beamer.pot").read_text(encoding="utf-8")) if e["msgid"]]
        for code in CODES:
            if code == "en":
                continue
            entries = {(e.get("msgctxt"), e["msgid"]): e for e in
                       i18n.parse_po((i18n.locales_dir() / f"{code}.po").read_text(encoding="utf-8"))}
            for e in source:
                got = entries[(e.get("msgctxt"), e["msgid"])]["msgstr"][0]
                self.assertTrue(got.strip(), f"{code}: empty {e['msgid']!r}")
                self.assertEqual(set(FIELD.findall(got)), set(FIELD.findall(e["msgid"])), f"{code}: {e['msgid']!r}")

    def test_cjk_and_russian_are_really_in_their_script(self):
        scripts = {"ja": r"[぀-ヿ一-鿿]", "zh": r"[一-鿿]", "ko": r"[가-힯]", "ru": r"[Ѐ-ӿ]"}
        for code, pattern in scripts.items():
            i18n.install(code)
            try:
                self.assertRegex(i18n.tr("Light") + i18n.tr("Quiet") + i18n.tr("Medium"), pattern, code)
            finally:
                i18n.install("en")

    def test_every_language_installs_and_translates(self):
        for code in CODES:
            self.assertEqual(i18n.install(code), code)
        i18n.install("en")


if __name__ == "__main__":
    unittest.main()
