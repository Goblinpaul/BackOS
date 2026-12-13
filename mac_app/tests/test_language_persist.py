"""The Mac config keeps any of the ten languages (it used to fall back to auto for all but en/it)."""
import unittest

import config
from core import i18n


BASE = {"host": "h", "port": 1, "auth_token": "t"}


class LanguagePersistTests(unittest.TestCase):
    def test_every_language_and_auto_survive_parse(self):
        for code in ("auto", *i18n.LANGUAGES):
            self.assertEqual(config.parse_config({**BASE, "language": code}).language, code)

    def test_unknown_language_falls_back_to_auto(self):
        self.assertEqual(config.parse_config({**BASE, "language": "xx"}).language, "auto")


if __name__ == "__main__":
    unittest.main()
