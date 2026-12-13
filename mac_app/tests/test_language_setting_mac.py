import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import config as config_module
from core import i18n

RAW = {"host": "", "port": 51820, "auth_token": ""}


class LanguageSettingTests(unittest.TestCase):
    def test_every_catalog_language_survives_the_load(self):
        for code in ("auto", *i18n.LANGUAGES):
            self.assertEqual(config_module.parse_config({**RAW, "language": code}).language, code)

    def test_unknown_language_falls_back_to_auto(self):
        for bad in ("xx", "", None, 3):
            self.assertEqual(config_module.parse_config({**RAW, "language": bad}).language, "auto")


if __name__ == "__main__":
    unittest.main()
