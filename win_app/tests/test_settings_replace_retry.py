"""WindowsOS: saving settings rides out a file held open for an instant (WinError 5 on the rename)."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app_config


class ReplaceRetryTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="wos-replace-"))
        self.source = self.folder / "new.tmp"
        self.target = self.folder / "settings.json"
        self.source.write_text("new", encoding="utf-8")
        self.target.write_text("old", encoding="utf-8")
        self.slept = []
        self.real_replace = os.replace

    def flaky(self, failures):
        calls = {"n": 0}

        def replace(source, target):
            calls["n"] += 1
            if calls["n"] <= failures:
                raise PermissionError(13, "Acesso negado")
            self.real_replace(source, target)
        return replace, calls

    @unittest.skipUnless(os.name == "nt", "the retry is Windows only")
    def test_a_brief_lock_is_ridden_out(self):
        replace, calls = self.flaky(2)
        with mock.patch("app_config.os.replace", side_effect=replace):
            app_config._replace_retrying(self.source, self.target, sleep=self.slept.append)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "new")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(self.slept, [0.02, 0.04])

    @unittest.skipUnless(os.name == "nt", "the retry is Windows only")
    def test_a_lock_that_stays_still_raises_and_keeps_the_old_file(self):
        replace, calls = self.flaky(99)
        with mock.patch("app_config.os.replace", side_effect=replace):
            with self.assertRaises(PermissionError):
                app_config._replace_retrying(self.source, self.target, sleep=self.slept.append)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "old")
        self.assertEqual(calls["n"], len(app_config._REPLACE_DELAYS) + 1)
        self.assertLess(sum(self.slept), 1.0)

    def test_other_errors_are_not_retried(self):
        with mock.patch("app_config.os.replace", side_effect=FileNotFoundError(2, "gone")) as replace:
            with self.assertRaises(FileNotFoundError):
                app_config._replace_retrying(self.source, self.target, sleep=self.slept.append)
        self.assertEqual(replace.call_count, 1)
        self.assertEqual(self.slept, [])

    def test_write_json_goes_through_the_retry(self):
        replace, calls = self.flaky(1 if os.name == "nt" else 0)
        path = self.folder / "written.json"
        with mock.patch("app_config.os.replace", side_effect=replace), \
                mock.patch("app_config.portable_runtime.enabled", return_value=False):
            app_config._write_json(path, {"edges": ["bottom"]})
        self.assertIn('"bottom"', path.read_text(encoding="utf-8"))
        self.assertEqual([p.name for p in self.folder.glob(".written.json.*.tmp")], [])


if __name__ == "__main__":
    unittest.main()
