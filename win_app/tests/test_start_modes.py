"""The three sign-in modes, against a stateful fake of schtasks. Nothing touches the real system."""

import contextlib
import subprocess
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

import admin_mode
import autostart_win

NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
EXE = r"C:\Users\alex\AppData\Local\WindowsOS\WindowsOS.exe"
USER = r"STUDIO-PC\alex"
NAME = autostart_win.task_name(USER)


def setUpModule():
    for patcher in (
        patch.object(admin_mode, "enabled", return_value=False),
        patch.object(autostart_win, "can_run_for_current_user", return_value=True),
        patch.object(autostart_win.portable_runtime, "enabled", return_value=False),
    ):
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


class StatefulSchtasks:
    """Keeps task XML by name. /create stores it, /change /disable flips Settings/Enabled."""

    def __init__(self):
        self.tasks = {}
        self.calls = []

    def verbs(self):
        return [call[1] for call in self.calls]

    def __call__(self, args):
        self.calls.append(list(args))
        verb = args[1]
        name = args[args.index("/tn") + 1] if "/tn" in args else None
        ok = subprocess.CompletedProcess(args, 0, "", "")
        if verb == "/create":
            with open(args[args.index("/xml") + 1], encoding="utf-16") as handle:
                self.tasks[name] = handle.read().replace('encoding="UTF-16"', "")
            return ok
        if verb == "/delete":
            self.tasks.pop(name, None)
            return ok
        if verb == "/change":
            root = ET.fromstring(self.tasks[name])
            root.find("t:Settings/t:Enabled", NS).text = "false" if "/disable" in args else "true"
            self.tasks[name] = ET.tostring(root, encoding="unicode")
            return ok
        if verb == "/query":
            if name not in self.tasks:
                return subprocess.CompletedProcess(args, 1, "", "not found")
            return subprocess.CompletedProcess(args, 0, self.tasks[name], "")
        raise AssertionError(args)

    def arguments(self):
        return ET.fromstring(self.tasks[NAME]).findtext("t:Actions/t:Exec/t:Arguments", "", NS)

    def enabled(self):
        return ET.fromstring(self.tasks[NAME]).findtext("t:Settings/t:Enabled", "", NS)


def put(fake, mode):
    autostart_win.set_mode(mode, EXE, USER, fake)


class ModeReadTests(unittest.TestCase):
    def test_no_task_is_manual_and_the_default_to_return_to_is_mac(self):
        fake = StatefulSchtasks()
        self.assertEqual(autostart_win.start_mode(fake, USER), "manual")
        self.assertEqual(autostart_win.remembered_mode(fake, USER), "mac")

    def test_the_mode_is_read_from_the_task_arguments(self):
        fake = StatefulSchtasks()
        for mode, arguments in (("windows", "--hidden"), ("mac", "--vigia")):
            put(fake, mode)
            self.assertEqual(fake.arguments(), arguments)
            self.assertEqual(autostart_win.start_mode(fake, USER), mode)

    def test_unknown_arguments_count_as_windows_mode(self):
        fake = StatefulSchtasks()
        fake.tasks[NAME] = autostart_win.task_xml(EXE, USER, "--hidden --config x")
        self.assertEqual(autostart_win.start_mode(fake, USER), "windows")

    def test_portable_is_always_manual_and_cannot_change(self):
        fake = StatefulSchtasks()
        with patch.object(autostart_win.portable_runtime, "enabled", return_value=True):
            self.assertEqual(autostart_win.start_mode(fake, USER), "manual")
            with self.assertRaises(OSError):
                autostart_win.set_mode("mac", EXE, USER, fake)
        self.assertEqual(fake.calls, [])

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            autostart_win.set_mode("sometimes", EXE, USER, StatefulSchtasks())


class SwitchingTests(unittest.TestCase):
    def test_every_direction_ends_in_the_requested_mode(self):
        modes = ("windows", "mac", "manual")
        for first in modes:
            for second in modes:
                with self.subTest(first=first, second=second):
                    fake = StatefulSchtasks()
                    put(fake, first)
                    put(fake, second)
                    self.assertEqual(autostart_win.start_mode(fake, USER), second)

    def test_repeating_a_mode_does_not_create_again(self):
        for mode in ("windows", "mac"):
            with self.subTest(mode=mode):
                fake = StatefulSchtasks()
                put(fake, mode)
                before = fake.verbs().count("/create")
                put(fake, mode)
                put(fake, mode)
                self.assertEqual(fake.verbs().count("/create"), before)
        fake = StatefulSchtasks()
        put(fake, "mac")
        put(fake, "manual")
        put(fake, "manual")
        self.assertEqual(fake.verbs().count("/change"), 1)

    def test_manual_without_a_task_changes_nothing(self):
        fake = StatefulSchtasks()
        put(fake, "manual")
        self.assertNotIn("/create", fake.verbs())
        self.assertNotIn("/change", fake.verbs())
        self.assertNotIn("/delete", fake.verbs())

    def test_manual_disables_and_never_deletes(self):
        for before in ("windows", "mac"):
            with self.subTest(before=before):
                fake = StatefulSchtasks()
                put(fake, before)
                put(fake, "manual")
                self.assertNotIn("/delete", fake.verbs())
                self.assertIn(["schtasks", "/change", "/tn", NAME, "/disable"], fake.calls)
                self.assertIn(NAME, fake.tasks)
                self.assertEqual(fake.enabled(), "false")

    def test_the_disabled_task_remembers_the_mode_to_return_to(self):
        for before in ("windows", "mac"):
            with self.subTest(before=before):
                fake = StatefulSchtasks()
                put(fake, before)
                put(fake, "manual")
                self.assertEqual(autostart_win.remembered_mode(fake, USER), before)
                self.assertEqual(autostart_win.restore_mode(EXE, USER, fake), before)
                self.assertEqual(autostart_win.start_mode(fake, USER), before)
                self.assertEqual(fake.enabled(), "true")

    def test_leaving_manual_for_the_other_mode_rewrites_the_arguments(self):
        fake = StatefulSchtasks()
        put(fake, "windows")
        put(fake, "manual")
        put(fake, "mac")
        self.assertEqual(fake.arguments(), "--vigia")
        self.assertEqual(fake.enabled(), "true")

    def test_a_refused_disable_is_raised(self):
        fake = StatefulSchtasks()
        put(fake, "mac")
        real = fake.__call__

        def refuse(args):
            if args[1] == "/change":
                return subprocess.CompletedProcess(args, 1, "", "ERROR: Access is denied.")
            return real(args)

        with self.assertRaisesRegex(OSError, "Access is denied"):
            autostart_win.set_mode("manual", EXE, USER, refuse)

    def test_a_different_account_cannot_turn_a_mode_on(self):
        fake = StatefulSchtasks()
        with patch.object(autostart_win, "can_run_for_current_user", return_value=False):
            with self.assertRaisesRegex(OSError, "signed-in account"):
                autostart_win.set_mode("mac", EXE, USER, fake)
        self.assertNotIn("/create", fake.verbs())

    def test_administrator_mode_keeps_its_run_level_in_both_modes(self):
        fake = StatefulSchtasks()
        with patch.object(admin_mode, "enabled", return_value=True), \
                patch.object(admin_mode, "_is_elevated", return_value=True):
            put(fake, "mac")
            level = ET.fromstring(fake.tasks[NAME]).findtext("t:Principals/t:Principal/t:RunLevel", "", NS)
            self.assertEqual(level, "HighestAvailable")
            self.assertEqual(autostart_win.start_mode(fake, USER), "mac")

    def test_unelevated_administrator_mode_hands_the_change_to_the_helper(self):
        fake = StatefulSchtasks()
        with patch.object(admin_mode, "enabled", return_value=True), \
                patch.object(admin_mode, "_is_elevated", return_value=False), \
                patch.object(admin_mode, "change_startup") as helper:
            autostart_win.set_mode("mac", EXE, USER, fake)
            helper.assert_called_with("mac")
            autostart_win.set_mode("windows", EXE, USER, fake)
            helper.assert_called_with(True)
        self.assertNotIn("/create", fake.verbs())
        put_fake = StatefulSchtasks()
        put_fake.tasks[NAME] = autostart_win.task_xml(EXE, USER, "--vigia", run_level="HighestAvailable")
        with patch.object(admin_mode, "enabled", return_value=True), \
                patch.object(admin_mode, "_is_elevated", return_value=False), \
                patch.object(admin_mode, "change_startup") as helper:
            autostart_win.set_mode("manual", EXE, USER, put_fake)
            helper.assert_called_with("manual")

    def test_the_old_off_still_deletes_for_the_uninstaller(self):
        fake = StatefulSchtasks()
        put(fake, "mac")
        autostart_win.set_enabled(False, EXE, USER, fake)
        self.assertNotIn(NAME, fake.tasks)


class ForeignLegacyTaskTests(unittest.TestCase):
    def test_no_mode_change_deletes_or_disables_the_legacy_beamer_task(self):
        other = autostart_win.task_xml(r"C:\Program Files\Beamer\Beamer.exe", r"OTHER\bob").replace('encoding="UTF-16"', "")
        modes = ("windows", "mac", "manual")
        for first in modes:
            for second in modes:
                with self.subTest(first=first, second=second):
                    fake = StatefulSchtasks()
                    fake.tasks["Beamer"] = other
                    put(fake, first)
                    put(fake, second)
                    autostart_win.restore_mode(EXE, USER, fake)
                    autostart_win.setup_mode(EXE, USER, fake)
                    self.assertIn("Beamer", fake.tasks)
                    for call in fake.calls:
                        if "/tn" in call and call[call.index("/tn") + 1] == "Beamer":
                            self.assertEqual(call[1], "/query")


class SetupTests(unittest.TestCase):
    def test_a_fresh_pc_starts_in_mac_mode(self):
        fake = StatefulSchtasks()
        self.assertEqual(autostart_win.setup_mode(EXE, USER, fake), "mac")
        self.assertEqual(fake.arguments(), "--vigia")

    def test_an_enabled_task_keeps_its_mode(self):
        fake = StatefulSchtasks()
        put(fake, "windows")
        self.assertEqual(autostart_win.setup_mode(EXE, USER, fake), "windows")
        self.assertEqual(fake.arguments(), "--hidden")

    def test_a_disabled_task_returns_to_the_mode_it_had(self):
        fake = StatefulSchtasks()
        put(fake, "windows")
        put(fake, "manual")
        self.assertEqual(autostart_win.setup_mode(EXE, USER, fake), "windows")
        self.assertEqual(fake.enabled(), "true")

    def test_setup_twice_creates_once(self):
        fake = StatefulSchtasks()
        autostart_win.setup_mode(EXE, USER, fake)
        autostart_win.setup_mode(EXE, USER, fake)
        self.assertEqual(fake.verbs().count("/create"), 1)


class HelperArgumentTests(unittest.TestCase):
    def test_the_elevated_helper_accepts_the_new_words_only_for_startup(self):
        for word in ("mac", "manual", "on", "off"):
            with self.subTest(word=word), patch.object(admin_mode, "unavailable_reason", side_effect=RuntimeError("stop")):
                self.assertEqual(admin_mode.run_helper(["--set-admin-startup", word]), 1)  # got past validation
        for word in ("mac", "manual"):
            self.assertEqual(admin_mode.run_helper(["--set-admin-mode", word]), 1)


class ElevatedStartupLegacyTests(unittest.TestCase):
    """The elevated startup change disables the old `Beamer` task; it never deletes it."""

    def helper(self, word, fake):
        real_enabled, real_mode = autostart_win.set_enabled, autostart_win.set_mode
        real_disable = getattr(autostart_win, "disable_legacy_task", None)
        patches = [
            patch.object(admin_mode, "unavailable_reason", return_value=""),
            patch.object(admin_mode, "_token_information", return_value=True),
            patch.object(autostart_win, "installed_exe", return_value=EXE),
            patch.object(autostart_win, "current_user", return_value=USER),
            patch.object(autostart_win, "migrate_legacy_task"),
            patch.object(autostart_win, "preferred_run_level", return_value="LeastPrivilege"),
            patch.object(autostart_win, "set_enabled",
                         side_effect=lambda *a, **k: real_enabled(*a, **({} if len(a) > 3 else {"run": fake}), **k)),
            patch.object(autostart_win, "set_mode", side_effect=lambda *a, **k: real_mode(*a, run=fake, **k)),
        ]
        if real_disable:
            patches.append(patch.object(autostart_win, "disable_legacy_task", side_effect=lambda: real_disable(fake)))
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            return admin_mode.run_helper(["--set-admin-startup", word])

    def test_no_word_deletes_the_legacy_task_and_it_ends_disabled(self):
        for word in ("on", "off", "mac", "manual"):
            with self.subTest(word=word):
                fake = StatefulSchtasks()
                fake.tasks["Beamer"] = autostart_win.task_xml(EXE, USER)
                self.assertEqual(self.helper(word, fake), 0)
                self.assertIn("Beamer", fake.tasks)
                self.assertNotIn(["schtasks", "/delete", "/tn", "Beamer", "/f"], fake.calls)
                root = ET.fromstring(fake.tasks["Beamer"])
                self.assertEqual(root.findtext("t:Settings/t:Enabled", "", NS), "false")

    def test_the_modes_still_work_beside_the_disabled_legacy_task(self):
        for word, arguments in (("on", "--hidden"), ("mac", "--vigia")):
            with self.subTest(word=word):
                fake = StatefulSchtasks()
                fake.tasks["Beamer"] = autostart_win.task_xml(EXE, USER)
                self.assertEqual(self.helper(word, fake), 0)
                if word == "mac":
                    self.assertEqual(fake.arguments(), arguments)
                self.assertIn(NAME, fake.tasks)


if __name__ == "__main__":
    unittest.main()
