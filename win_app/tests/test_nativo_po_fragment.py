"""Catalogue fragments of the native PC UI for the languages front 05 owns (de/es/fr/ja/ko/ru/zh).

locales/frente02-nativo/<code>.po holds only win_app/nativo strings; tools/nativo_po_fragment.py
merges it into front 05's locales/<code>.po at integration. These tests hold the fragments to the
template (every key is a native one), to the owner's section name (22/11 09:20) and to the msgid's
placeholders, and prove merge fills only empty entries and leaves every other block untouched.
"""
import gettext
import importlib.util
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # at the END: the root theme.py (Mac, AppKit) must not shadow win_app/theme.py
    sys.path.append(str(ROOT))
from core.i18n import _mo_bytes, parse_po  # noqa: E402

spec = importlib.util.spec_from_file_location("nativo_po_fragment", ROOT / "tools" / "nativo_po_fragment.py")
frag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frag)

FRAG_DIR = ROOT / "locales" / "frente02-nativo"
CODES = ("de", "es", "fr", "ja", "ko", "ru", "zh")
# The owner's table (note 22/11 09:20): the section once called Timeline.
SECTION = {"de": "Fenster", "es": "Ventanas", "fr": "Fenêtres", "ja": "ウィンドウ",
           "zh": "窗口", "ko": "창", "ru": "Окна"}
FRONT05 = ROOT.parent / "beamer-redesign-05-i18n" / "locales"
PLACEHOLDER = re.compile(r"\{[^{}]*\}|%[sd]")


def entries(code):
    return [e for e in frag.read(FRAG_DIR / f"{code}.po") if e["msgid"]]


def translations(path):
    return gettext.GNUTranslations(io.BytesIO(_mo_bytes(parse_po(Path(path).read_text(encoding="utf-8")))))


class FragmentTests(unittest.TestCase):
    def test_every_fragment_is_complete_and_native(self):
        native = {frag.key(e) for e in frag.native_entries()}
        for code in CODES:
            with self.subTest(code=code):
                got = entries(code)
                self.assertGreater(len(got), 50)
                self.assertEqual([], [e["msgid"] for e in got if frag.key(e) not in native])
                self.assertEqual([], [e["msgid"] for e in got if not frag.translated(e)])

    def test_placeholders_survive(self):
        for code in CODES:
            for e in entries(code):
                with self.subTest(code=code, msgid=e["msgid"]):
                    for s in e["msgstr"]:
                        self.assertEqual(sorted(PLACEHOLDER.findall(e["msgid"])), sorted(PLACEHOLDER.findall(s)))

    def test_section_name_is_the_owners_and_never_the_os(self):
        for code in CODES:
            with self.subTest(code=code):
                by_key = {frag.key(e): e["msgstr"][0] for e in entries(code)}
                self.assertEqual(SECTION[code], by_key[("section", "Windows")])
                self.assertNotIn("Windows", by_key[("section", "Windows")])
                self.assertNotIn("Timeline", " ".join(by_key.values()))

    def test_check_bites_on_an_untranslated_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.po"
            path.write_text('msgid ""\nmsgstr ""\n\nmsgid "Back"\nmsgstr ""\n', encoding="utf-8")
            self.assertEqual(1, frag.check(str(path)))
            path.write_text('msgid ""\nmsgstr ""\n\nmsgid "Back"\nmsgstr "Zurück"\n', encoding="utf-8")
            self.assertEqual(0, frag.check(str(path)))


class MergeTests(unittest.TestCase):
    TARGET = ('msgid ""\nmsgstr ""\n"Language: de\\n"\n\n'
              '#: core/x.py\nmsgid "Light"\nmsgstr ""\n\n'
              '#: core/x.py\nmsgid "Back"\nmsgstr "Schon da"\n\n'
              '#: core/y.py\n#, python-brace-format\nmsgid "Keep {n} me"\nmsgstr "Bleib {n}"\n')
    FRAGMENT = ('msgid ""\nmsgstr ""\n\n'
                'msgid "Light"\nmsgstr "Hell"\n\n'
                'msgid "Back"\nmsgstr "Zurück"\n\n'
                'msgctxt "section"\nmsgid "Windows"\nmsgstr "Fenster"\n\n'
                'msgid "Empty"\nmsgstr ""\n')

    def test_fills_empty_keeps_translated_appends_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, fragment = Path(tmp) / "de.po", Path(tmp) / "f.po"
            target.write_text(self.TARGET, encoding="utf-8", newline="\n")
            fragment.write_text(self.FRAGMENT, encoding="utf-8", newline="\n")
            frag.merge(str(fragment), str(target))
            out = target.read_text(encoding="utf-8")
            t = translations(target)
            self.assertEqual("Hell", t.gettext("Light"))
            self.assertEqual("Schon da", t.gettext("Back"))  # a translation already there wins
            self.assertEqual("Fenster", t.pgettext("section", "Windows"))
            self.assertNotIn('"Empty"', out)  # untranslated fragment entries are not carried
            self.assertIn('#: core/y.py\n#, python-brace-format\nmsgid "Keep {n} me"\nmsgstr "Bleib {n}"', out)
            self.assertTrue(out.startswith('msgid ""\nmsgstr ""\n"Language: de\\n"\n\n#: core/x.py\nmsgid "Light"\nmsgstr "Hell"'))
            frag.merge(str(fragment), str(target))  # idempotent
            self.assertEqual(out, target.read_text(encoding="utf-8"))

    @unittest.skipUnless(FRONT05.is_dir(), "front 05's worktree missing")
    def test_merged_into_front05_catalogues(self):
        with tempfile.TemporaryDirectory() as tmp:
            for code in CODES:
                with self.subTest(code=code):
                    target = Path(tmp) / f"{code}.po"
                    shutil.copyfile(FRONT05 / f"{code}.po", target)
                    before = target.read_text(encoding="utf-8")
                    frag.merge(str(FRAG_DIR / f"{code}.po"), str(target))
                    t = translations(target)
                    self.assertEqual(SECTION[code], t.pgettext("section", "Windows"))
                    new = {frag.key(e): e["msgstr"] for e in parse_po(target.read_text(encoding="utf-8"))}
                    # Every native string has a translation ("Name" may read "Name": it is filled).
                    missing = [e["msgid"] for e in frag.native_entries()
                               if not all(new.get(frag.key(e)) or [""])]
                    self.assertEqual([], missing)
                    # Front 05's own translations are not changed.
                    old = {frag.key(e): e["msgstr"] for e in parse_po(before) if frag.translated(e)}
                    self.assertEqual([], [k for k, v in old.items() if new.get(k) != v])


if __name__ == "__main__":
    unittest.main()
