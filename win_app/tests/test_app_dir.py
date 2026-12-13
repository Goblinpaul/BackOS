import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app_config
import app_dir

SECRET_FREE_SETTINGS = b'{"machine_id": "fake-id", "peers": [{"name": "Mac", "token": "fake"}]}'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AppDirTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.local = Path(self._tmp.name)
        self.old = self.local / "Beamer"
        self.new = self.local / app_dir.APP_DIR_NAME
        patcher = mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.local)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_old(self):
        self.old.mkdir()
        (self.old / "settings.json").write_bytes(SECRET_FREE_SETTINGS)
        (self.old / "Beamer.log").write_text("old log")

    def test_default_path_is_the_new_folder(self):
        self.assertEqual(app_config.default_config_path(), self.new / "settings.json")

    def test_copies_and_leaves_the_original_identical(self):
        self.make_old()
        before = digest(self.old / "settings.json")
        mtime = (self.old / "settings.json").stat().st_mtime_ns
        self.assertEqual(app_dir.migrate_legacy_settings(self.new / "settings.json"), "copied")
        self.assertEqual(digest(self.new / "settings.json"), before)
        self.assertEqual(digest(self.old / "settings.json"), before)
        self.assertEqual((self.old / "settings.json").stat().st_mtime_ns, mtime)
        self.assertTrue((self.old / "Beamer.log").exists())
        self.assertEqual(sorted(p.name for p in self.new.iterdir()), ["settings.json"])  # no logs, no temp

    def test_already_migrated_is_not_copied_again(self):
        self.make_old()
        self.new.mkdir()
        (self.new / "settings.json").write_bytes(b'{"changed": true}')
        self.assertEqual(app_dir.migrate_legacy_settings(self.new / "settings.json"), "already-there")
        self.assertEqual((self.new / "settings.json").read_bytes(), b'{"changed": true}')

    def test_second_run_is_idempotent(self):
        self.make_old()
        target = self.new / "settings.json"
        self.assertEqual(app_dir.migrate_legacy_settings(target), "copied")
        target.write_bytes(b'{"edited": 1}')
        self.assertEqual(app_dir.migrate_legacy_settings(target), "already-there")
        self.assertEqual(target.read_bytes(), b'{"edited": 1}')

    def test_no_old_folder_starts_clean(self):
        self.assertEqual(app_dir.migrate_legacy_settings(self.new / "settings.json"), "no-legacy")
        self.assertFalse((self.new / "settings.json").exists())

    def test_failure_midway_leaves_no_partial_settings(self):
        self.make_old()
        before = digest(self.old / "settings.json")

        def broken_copy(source, destination):
            Path(destination).write_bytes(b'{"machine_id": "par')
            raise OSError("disk full")

        with mock.patch("app_dir.shutil.copyfile", broken_copy):
            outcome = app_dir.migrate_legacy_settings(self.new / "settings.json")
        self.assertTrue(outcome.startswith("failed"))
        self.assertFalse((self.new / "settings.json").exists())
        self.assertEqual(list(self.new.iterdir()), [])
        self.assertEqual(digest(self.old / "settings.json"), before)
        # and the next start succeeds
        self.assertEqual(app_dir.migrate_legacy_settings(self.new / "settings.json"), "copied")

    def test_short_copy_is_caught_by_verification(self):
        self.make_old()

        def short_copy(source, destination):
            Path(destination).write_bytes(b"{")

        with mock.patch("app_dir.shutil.copyfile", short_copy):
            outcome = app_dir.migrate_legacy_settings(self.new / "settings.json")
        self.assertTrue(outcome.startswith("failed"))
        self.assertFalse((self.new / "settings.json").exists())


if __name__ == "__main__":
    unittest.main()
