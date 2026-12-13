"""The official Beamer shares ports 24820/24821: detect it and warn; never touch it."""

import os
from pathlib import Path
import sys
import unittest
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

import official_beamer
import kvm_bridge_win as kvm

EXE = r'C:\Users\x\AppData\Local\Beamer\Beamer.exe'


class FakeKernel32:
    """Records every call; a mutex is "held" only if its name is in `mutexes`."""

    def __init__(self, mutexes=()):
        self.mutexes = set(mutexes)
        self.calls = []

    def OpenMutexW(self, access, inherit, name):
        self.calls.append(('OpenMutexW', name))
        return 7 if name in self.mutexes else 0

    def CloseHandle(self, handle):
        self.calls.append(('CloseHandle', handle))

    def __getattr__(self, name):
        raise AssertionError('unexpected kernel32 call: ' + name)


class DetectionTests(unittest.TestCase):
    def test_mutex_present_is_detected(self):
        k = FakeKernel32({'Local\\Beamer.Receiver'})
        self.assertTrue(official_beamer.official_beamer_running(
            k, lambda: 0, image_paths=lambda: [], exe_path=EXE))
        self.assertIn(('CloseHandle', 7), k.calls)

    def test_access_denied_counts_as_present(self):
        self.assertTrue(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 5, image_paths=lambda: [], exe_path=EXE))

    def test_process_path_without_mutex_is_detected(self):
        self.assertTrue(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 2, image_paths=lambda: [r'C:\other\a.exe', EXE.lower()], exe_path=EXE))

    def test_other_beamer_exe_elsewhere_is_not_the_official(self):
        self.assertFalse(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 2, image_paths=lambda: [r'C:\dev\win_app\dist\Beamer.exe'], exe_path=EXE))

    def test_this_app_swapped_into_the_official_path_is_not_the_official(self):
        # Onefile build: two processes at the official path, both this app.
        self.assertFalse(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 2, image_paths=lambda: [EXE, EXE], exe_path=EXE, own_exe=EXE.upper()))

    def test_swapped_in_place_still_sees_the_official_mutex(self):
        self.assertTrue(official_beamer.official_beamer_running(
            FakeKernel32({'Local\\Beamer.Receiver'}), lambda: 0, image_paths=lambda: [EXE],
            exe_path=EXE, own_exe=EXE))

    def test_running_elsewhere_still_sees_the_official_path(self):
        self.assertTrue(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 2, image_paths=lambda: [EXE], exe_path=EXE,
            own_exe=r'C:\dev\win_app\dist\Beamer.exe'))

    def test_frozen_exe_is_taken_from_sys_executable(self):
        with mock.patch.object(sys, 'frozen', True, create=True), mock.patch.object(sys, 'executable', EXE):
            self.assertFalse(official_beamer.official_beamer_running(
                FakeKernel32(), lambda: 2, image_paths=lambda: [EXE], exe_path=EXE))

    def test_our_own_mutex_is_not_the_official(self):
        k = FakeKernel32({'Local\\WindowsOS.Receiver'})
        self.assertFalse(official_beamer.official_beamer_running(
            k, lambda: 2, image_paths=lambda: [], exe_path=EXE))

    def test_errors_mean_not_detected(self):
        def boom():
            raise OSError('no')
        self.assertFalse(official_beamer.official_beamer_running(
            FakeKernel32(), lambda: 2, image_paths=boom, exe_path=EXE))

    def test_only_reads_never_terminates(self):
        k = FakeKernel32({'Local\\Beamer.Receiver'})
        official_beamer.official_beamer_running(k, lambda: 0, image_paths=lambda: [EXE], exe_path=EXE)
        self.assertEqual({c[0] for c in k.calls}, {'OpenMutexW', 'CloseHandle'})
        source = Path(official_beamer.__file__).read_text(encoding='utf-8')
        for word in ('TerminateProcess', 'taskkill', 'ExitWindows', 'PostMessage', 'subprocess', 'unlink', 'rmtree'):
            self.assertNotIn(word, source)


class WarningTests(unittest.TestCase):
    def setUp(self):
        self.app = mock.Mock()
        self.app._closing = False
        self.warn = lambda detect: kvm._warn_official_beamer(self.app, detect)

    def test_official_present_warns_in_log_and_ui(self):
        with mock.patch.object(sys, 'platform', 'win32'), self.assertLogs(kvm.LOGGER, 'WARNING') as logs:
            self.assertTrue(self.warn(lambda: True))
        self.assertIn('official Beamer', logs.output[0])
        self.assertIn('24820', logs.output[0])
        self.app._on_alert.assert_called_once()
        self.assertIn('24820', self.app._on_alert.call_args[0][1])

    def test_warning_names_the_configured_ports(self):
        self.app._settings_port = 25000
        with mock.patch.object(sys, 'platform', 'win32'), self.assertLogs(kvm.LOGGER, 'WARNING') as logs:
            self.assertTrue(self.warn(lambda: True))
        text = self.app._on_alert.call_args[0][1]
        self.assertIn('25000', text)
        self.assertNotIn('24820', text)
        self.assertIn(str(kvm.protocol.PAIRING_PORT), text)
        self.assertIn('25000', logs.output[0])
        self.assertNotIn('24820', logs.output[0])

    def test_official_absent_stays_quiet(self):
        with mock.patch.object(sys, 'platform', 'win32'):
            self.assertFalse(self.warn(lambda: False))
        self.app._on_alert.assert_not_called()

    def test_detector_failure_stays_quiet(self):
        def boom():
            raise OSError('x')
        with mock.patch.object(sys, 'platform', 'win32'):
            self.assertFalse(self.warn(boom))
        self.app._on_alert.assert_not_called()

    def test_start_calls_the_check(self):
        source = Path(kvm.__file__).read_text(encoding='utf-8')
        body = source.split('    def start(self) -> None:\n', 1)[1].split('\n    def ', 1)[0]
        self.assertIn('_warn_official_beamer(self)', body)


if __name__ == '__main__':
    unittest.main()
