"""Message contexts are reserved for timeline/capture; trc() falls back to the source text when a context is absent."""
import unittest

from core import i18n

NAMESPACES = ("timeline", "capture")


class ContextTests(unittest.TestCase):
    def test_trc_unknown_context_returns_source_in_every_language(self):
        for code in i18n.LANGUAGES:
            i18n.install(code)
            try:
                for ns in NAMESPACES:
                    self.assertEqual(i18n.trc(ns, "zz-absent"), "zz-absent")
            finally:
                i18n.install("en")

    def test_contexts_in_catalogues_are_known_or_empty(self):
        for path in i18n.locales_dir().glob("*.po"):
            for e in i18n.parse_po(path.read_text(encoding="utf-8")):
                ctx = e.get("msgctxt")
                if ctx:
                    self.assertIn(ctx.split(".")[0], NAMESPACES + SECTIONS + ("ui", "appearance", "list", "switch state", "ways alternatives", "ways list"), f"{path.name}: {ctx}")

    def test_section_and_filter_filled_in_every_language(self):
        """Janelas (ex-Linha do Tempo): every section/filter string translated, never the timeline wording."""
        for code in i18n.LANGUAGES:
            if code in ("auto", "en"):
                continue
            entries = i18n.parse_po((i18n.locales_dir() / f"{code}.po").read_text(encoding="utf-8"))
            bad = section_problems(entries, WINDOWS[code])
            self.assertEqual(bad, [], code)

    def test_section_check_bites(self):
        """Controle positivo: vazio, 'Linha do Tempo' e o nome errado são acusados."""
        planted = [{"msgctxt": "section", "msgid": "Windows", "msgstr": ["Linha do Tempo"]},
                   {"msgctxt": "filter", "msgid": "Open", "msgstr": [""]}]
        self.assertEqual(len(section_problems(planted, "Janelas")), 2)
        self.assertEqual(len(section_problems([{"msgctxt": "section", "msgid": "Windows", "msgstr": ["Windows"]}], "Окна")), 1)


SECTIONS = ("section", "filter")
WINDOWS = {"pt": "Janelas", "es": "Ventanas", "fr": "Fenêtres", "de": "Fenster", "it": "Finestre",
           "ja": "ウィンドウ", "zh": "窗口", "ko": "창", "ru": "Окна"}
TIMELINE_WORDS = ("Linha do Tempo", "Timeline", "Línea de tiempo", "Chronologie", "Zeitleiste", "Cronologia",
                  "Linea temporale", "タイムライン", "时间线", "타임라인", "Хронология", "Лента времени")


def section_problems(entries, windows):
    bad = []
    for e in entries:
        if e.get("msgctxt") not in SECTIONS or not e.get("msgid"):
            continue
        got = (e["msgstr"] or [""])[0]
        if not got.strip() or any(w in got for w in TIMELINE_WORDS):
            bad.append((e["msgid"], got))
        elif e["msgctxt"] == "section" and "Windows" in e["msgid"] and windows.casefold() not in got.casefold():
            bad.append((e["msgid"], got))
    return bad


if __name__ == "__main__":
    unittest.main()
