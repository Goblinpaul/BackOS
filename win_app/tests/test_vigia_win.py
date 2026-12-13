"""The sign-in watcher, with fake mutexes, network, clock and process spawn."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import vigia_win


class Rig:
    def __init__(self, running=(False,), reachable=(False,), endpoints=(("mac.local", 24820),)):
        self.running = list(running)
        self.reachable = list(reachable)
        self.endpoints = list(endpoints)
        self.sleeps = []
        self.spawn = Mock()
        self.probed = []

    def app_running(self):
        return self.running.pop(0) if len(self.running) > 1 else self.running[0]

    def reach(self, host, port):
        self.probed.append((host, port))
        return self.reachable.pop(0) if len(self.reachable) > 1 else self.reachable[0]

    def watch(self, **extra):
        return vigia_win.watch(
            app_running=self.app_running, endpoints=lambda: self.endpoints, reachable=self.reach,
            spawn=self.spawn, sleep=self.sleeps.append, **{"mode_is_mac": lambda: True, **extra})


class WatchTests(unittest.TestCase):
    def test_ends_without_starting_a_second_app_when_the_app_is_running(self):
        rig = Rig(running=(True,))
        self.assertEqual(rig.watch(), "app-running")
        rig.spawn.assert_not_called()
        self.assertEqual(rig.probed, [])
        self.assertEqual(rig.sleeps, [])

    def test_waits_with_an_interval_that_backs_off_and_is_capped(self):
        rig = Rig(reachable=(False,))
        self.assertEqual(rig.watch(max_rounds=6), "rounds")
        self.assertEqual(rig.sleeps, [15.0, 22.5, 30.0, 30.0, 30.0, 30.0])
        rig.spawn.assert_not_called()

    def test_never_sleeps_less_than_the_first_interval(self):
        rig = Rig()
        rig.watch(max_rounds=4)
        self.assertGreaterEqual(min(rig.sleeps), 15.0)
        self.assertLessEqual(max(rig.sleeps), 30.0)

    def test_starts_the_app_once_the_mac_answers_and_ends(self):
        rig = Rig(reachable=(False, False, True))
        self.assertEqual(rig.watch(max_rounds=50), "started")
        rig.spawn.assert_called_once_with()
        self.assertEqual(len(rig.sleeps), 2)

    def test_the_app_started_by_hand_meanwhile_ends_the_wait_without_a_second_one(self):
        rig = Rig(running=(False, False, True))
        self.assertEqual(rig.watch(max_rounds=50), "app-running")
        rig.spawn.assert_not_called()

    def test_no_paired_mac_means_waiting_without_probing(self):
        rig = Rig(endpoints=())
        self.assertEqual(rig.watch(max_rounds=3), "rounds")
        self.assertEqual(rig.probed, [])
        rig.spawn.assert_not_called()


class ModeAndFailureTests(unittest.TestCase):
    def test_mode_changed_to_manual_ends_the_watch_without_starting_the_app(self):
        rig = Rig(reachable=(True,))
        modes = iter([True, False])
        self.assertEqual(rig.watch(max_rounds=50, mode_is_mac=lambda: next(modes)), "started")
        rig = Rig(reachable=(False, True))
        modes = iter([True, False])
        self.assertEqual(rig.watch(max_rounds=50, mode_is_mac=lambda: next(modes)), "mode-changed")
        rig.spawn.assert_not_called()
        self.assertEqual(len(rig.sleeps), 1)

    def test_a_failed_mode_read_keeps_the_watch_going(self):
        def broken():
            raise OSError("schtasks")
        rig = Rig(reachable=(False, True))
        self.assertEqual(rig.watch(max_rounds=50, mode_is_mac=broken), "started")

    def test_a_failing_round_is_logged_and_the_next_one_uses_the_normal_interval(self):
        rig = Rig(reachable=(True,))
        rig.spawn.side_effect = [OSError("popen"), None]
        with self.assertLogs("vigia", "ERROR"):
            self.assertEqual(rig.watch(max_rounds=50), "started")
        self.assertEqual(rig.sleeps, [15.0])
        self.assertEqual(rig.spawn.call_count, 2)


class RunTests(unittest.TestCase):
    def test_a_second_watcher_leaves_at_once(self):
        watch = Mock()
        with patch.object(vigia_win, "watch", watch):
            self.assertEqual(vigia_win.run(claim=lambda: None), 0)
        watch.assert_not_called()

    def test_the_lock_is_given_back_even_when_the_watch_fails(self):
        release = Mock()
        with patch.object(vigia_win, "_log_to_file"), patch.object(vigia_win, "watch", side_effect=RuntimeError("x")):
            self.assertEqual(vigia_win.run(claim=lambda: release), 1)
        release.assert_called_once_with()

    def test_the_lock_is_given_back_after_a_normal_end(self):
        release = Mock()
        with patch.object(vigia_win, "_log_to_file"), patch.object(vigia_win, "watch", return_value="started"):
            self.assertEqual(vigia_win.run(claim=lambda: release), 0)
        release.assert_called_once_with()


class MutexNameTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(vigia_win.app_mutex_name(), "Local\\WindowsOS.Receiver")
        self.assertEqual(vigia_win.vigia_mutex_name(), "Local\\WindowsOS.Vigia")
        self.assertNotEqual(vigia_win.app_mutex_name(), vigia_win.vigia_mutex_name())


class SpawnTests(unittest.TestCase):
    def test_the_app_is_started_hidden_detached_and_without_a_console(self):
        with patch.object(vigia_win.subprocess, "Popen") as popen, \
                patch.object(vigia_win.sys, "frozen", True, create=True), \
                patch.object(vigia_win.sys, "executable", r"C:\Synthetic\WindowsOS.exe"):
            vigia_win.spawn_app()
        command = popen.call_args.args[0]
        flags = popen.call_args.kwargs["creationflags"]
        self.assertEqual(command, [r"C:\Synthetic\WindowsOS.exe", "--hidden"])
        self.assertTrue(flags & vigia_win.DETACHED_PROCESS and flags & vigia_win.CREATE_NO_WINDOW)

    def test_the_child_does_not_inherit_the_onefile_extraction_folder(self):
        with patch.object(vigia_win.subprocess, "Popen") as popen,                 patch.object(vigia_win.sys, "frozen", True, create=True),                 patch.object(vigia_win.sys, "executable", r"C:\Synthetic\WindowsOS.exe"):
            vigia_win.spawn_app()
        self.assertEqual(popen.call_args.kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"], "1")


class EndpointTests(unittest.TestCase):
    def read(self, peers):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"peers": peers}), encoding="utf-8")
            return vigia_win.mac_endpoints(path)

    def test_only_paired_macs_with_an_address_count(self):
        peers = [
            {"platform": "macos", "host": "mac.local", "port": 24820},
            {"platform": "macos", "host": "", "port": 24820},
            {"platform": "linux", "host": "box.local", "port": 24820},
            {"platform": "mac", "host": "old.local", "port": 24820},
            {"platform": "windows", "host": "win.local", "port": 24820},
            {"platform": "ios", "host": "phone.local", "port": 24820},
            {"platform": "macos", "host": "bad.local", "port": 0},
            {"platform": "macos", "host": "bad2.local", "port": True},
            "junk",
        ]
        self.assertEqual(self.read(peers), [("mac.local", 24820)])

    def test_missing_or_broken_settings_are_no_macs(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(vigia_win.mac_endpoints(Path(folder) / "nope.json"), [])
            broken = Path(folder) / "settings.json"
            broken.write_text("{not json", encoding="utf-8")
            self.assertEqual(vigia_win.mac_endpoints(broken), [])
            broken.write_text('{"peers": 5}', encoding="utf-8")
            self.assertEqual(vigia_win.mac_endpoints(broken), [])


class ProbeTests(unittest.TestCase):
    def test_probe_connects_and_sends_nothing(self):
        connection = Mock()
        connection.__enter__ = Mock(return_value=connection)
        connection.__exit__ = Mock(return_value=False)
        with patch.object(vigia_win.socket, "create_connection", return_value=connection) as connect:
            self.assertTrue(vigia_win.probe("mac.local", 24820))
        connect.assert_called_once_with(("mac.local", 24820), timeout=vigia_win.PROBE_TIMEOUT)
        connection.sendall.assert_not_called()
        connection.send.assert_not_called()

    def test_probe_false_when_refused_or_unreachable(self):
        with patch.object(vigia_win.socket, "create_connection", side_effect=OSError):
            self.assertFalse(vigia_win.probe("mac.local", 24820))


MAC_ID = "AQEBAQEBAQEBAQEBAQEBAQ"      # base64 of sixteen 0x01 bytes, a machine id
OTHER_ID = "AgICAgICAgICAgICAgICAg"    # sixteen 0x02 bytes


def beacon(**fields):
    from core import pairing
    message = {"type": "beacon", "name": "Mac-Teste", "port": 24820, "pairing": 3, "platform": "macos"}
    message.update(fields)
    return pairing.encode(message)


class FakeSocket:
    """A UDP socket that hears what it is given, then times out as a real blocking read would."""

    def __init__(self, datagrams=(), clock=None, per_read=0.0):
        self.datagrams = list(datagrams)
        self.sent = []
        self.timeouts = []
        self.closed = False
        self.clock, self.per_read = clock, per_read

    def sendto(self, data, target):
        self.sent.append((data, target))

    def settimeout(self, value):
        self.timeouts.append(value)

    def recvfrom(self, size):
        if self.clock is not None:
            self.clock[0] += self.per_read
        if not self.datagrams:
            import socket
            if self.clock is not None and self.timeouts:
                self.clock[0] += self.timeouts[-1]  # a blocking read waits out its timeout
            raise socket.timeout("timed out")
        return self.datagrams.pop(0), ("192.0.2.77", 24821)

    def close(self):
        self.closed = True


def listener(sock, clock=None, sleeps=None, targets=((("192.0.2.255", 24821)),)):
    clock = clock if clock is not None else [0.0]
    if sock.clock is None:
        sock.clock = clock
    return vigia_win.BeaconListener(
        open_socket=lambda: sock, targets=lambda: list(targets),
        clock=lambda: clock[0], sleep=(sleeps if sleeps is not None else []).append)


PEERS = [{"id": MAC_ID, "name": "Mac-Teste"}]


class BeaconMatchTests(unittest.TestCase):
    def match(self, data, peers=PEERS):
        from core import pairing
        return vigia_win.beacon_matches(pairing.decode(data), peers)

    def test_by_id_even_when_the_name_differs(self):
        self.assertTrue(self.match(beacon(id=MAC_ID, name="Renamed Mac")))

    def test_a_stranger_id_with_the_same_name_is_ignored(self):
        self.assertFalse(self.match(beacon(id=OTHER_ID)))
        self.assertFalse(self.match(beacon(id=5)))

    def test_without_an_id_the_exact_name_and_platform_macos_decide(self):
        self.assertTrue(self.match(beacon()))
        self.assertFalse(self.match(beacon(name="Mac-Teste 2")))
        self.assertFalse(self.match(beacon(platform="windows")))
        self.assertFalse(self.match(beacon(platform=None)))

    def test_a_saved_mac_without_an_id_matches_by_name_even_when_the_beacon_has_one(self):
        legacy = [{"id": None, "name": "Mac-Teste"}]
        self.assertTrue(self.match(beacon(id=OTHER_ID), peers=legacy))
        self.assertFalse(self.match(beacon(id=OTHER_ID, name="Outro-Mac"), peers=legacy))
        self.assertFalse(self.match(beacon(id=OTHER_ID, platform="windows"), peers=legacy))
        # with an id on the saved Mac, the name alone is never enough
        self.assertFalse(self.match(beacon(id=OTHER_ID), peers=PEERS))

    def test_other_datagrams_and_no_peers_never_match(self):
        self.assertFalse(vigia_win.beacon_matches(None, PEERS))
        self.assertFalse(vigia_win.beacon_matches({"type": "find"}, PEERS))
        self.assertFalse(self.match(beacon(id=MAC_ID), peers=[]))
        self.assertFalse(self.match(beacon(), peers=[{"id": None, "name": None}]))


class MacPeersTests(unittest.TestCase):
    def test_reads_id_and_name_of_paired_macs_only(self):
        peers = [{"platform": "macos", "id": MAC_ID, "name": "Mac-Teste", "host": "192.0.2.10", "port": 24820},
                 {"platform": "macos", "id": "", "name": "Old Mac"},
                 {"platform": "windows", "id": OTHER_ID, "name": "PC"}, "junk"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"peers": peers}), encoding="utf-8")
            self.assertEqual(vigia_win.mac_peers(path), [{"id": MAC_ID, "name": "Mac-Teste"},
                                                         {"id": None, "name": "Old Mac"}])
            self.assertEqual(vigia_win.mac_peers(Path(folder) / "nope.json"), [])


class BeaconListenerTests(unittest.TestCase):
    def test_finds_the_mac_by_id_at_an_address_other_than_the_saved_one(self):
        # The beacon arrives from 192.0.2.77; the saved host (192.0.2.10) never enters the match.
        sock = FakeSocket([beacon(name="Other", id=OTHER_ID), beacon(id=MAC_ID)])
        self.assertIs(listener(sock).round(PEERS, 15.0), True)

    def test_finds_the_mac_by_name_when_the_beacon_has_no_id(self):
        self.assertIs(listener(FakeSocket([beacon()])).round(PEERS, 15.0), True)

    def test_ignores_a_stranger_id_with_the_same_name_until_the_time_runs_out(self):
        sock = FakeSocket([beacon(id=OTHER_ID)])
        self.assertIs(listener(sock).round(PEERS, 15.0), False)

    def test_sends_find_to_every_broadcast_target_and_blocks_with_a_timeout(self):
        from core import pairing
        sock = FakeSocket([])
        targets = [("255.255.255.255", 24821), ("192.0.2.255", 24821)]
        self.assertIs(listener(sock, targets=targets).round(PEERS, 15.0), False)
        self.assertEqual([target for _data, target in sock.sent], targets)
        self.assertTrue(all(pairing.decode(data)["type"] == "find" for data, _target in sock.sent))
        self.assertEqual(sock.timeouts, [15.0])

    def test_no_tight_loop_each_read_blocks_for_the_time_left(self):
        clock = [0.0]
        sleeps = []
        sock = FakeSocket([beacon(id=OTHER_ID)] * 3, clock=clock, per_read=4.0)
        self.assertIs(listener(sock, clock=clock, sleeps=sleeps).round(PEERS, 15.0), False)
        self.assertEqual(sock.timeouts, [15.0, 11.0, 7.0, 3.0])
        self.assertTrue(all(value > 0 for value in sock.timeouts))

    def test_a_flood_waits_out_the_round_instead_of_spinning(self):
        clock, sleeps = [0.0], []
        sock = FakeSocket([beacon(id=OTHER_ID)] * (vigia_win.BeaconListener.MAX_DATAGRAMS + 5))
        self.assertIs(listener(sock, clock=clock, sleeps=sleeps).round(PEERS, 15.0), False)
        self.assertEqual(sleeps, [15.0])

    def test_a_failed_bind_is_none_and_tried_again_next_round(self):
        calls = []

        def broken():
            calls.append(1)
            raise OSError("in use")
        spy = vigia_win.BeaconListener(open_socket=broken, targets=lambda: [], decode=lambda d: None, find=b"x")
        self.assertIsNone(spy.round(PEERS, 15.0))
        self.assertIsNone(spy.round(PEERS, 15.0))
        self.assertEqual(len(calls), 2)

    def test_a_broken_socket_is_closed_and_reported_as_none(self):
        class Broken(FakeSocket):
            def recvfrom(self, size):
                raise OSError("network down")
        sock = Broken()
        self.assertIsNone(listener(sock).round(PEERS, 15.0))
        self.assertTrue(sock.closed)

    def test_the_default_socket_is_the_pairing_one(self):
        from core import pairing
        with patch.object(pairing, "_udp_socket", return_value=FakeSocket([beacon(id=MAC_ID)])) as opened, \
                patch.object(pairing, "broadcast_targets", return_value=[("192.0.2.255", 24821)]):
            self.assertIs(vigia_win.BeaconListener().round(PEERS, 15.0), True)
        opened.assert_called_once_with(pairing.PAIRING_PORT)


class WatchByBeaconTests(unittest.TestCase):
    def rig(self, sock, reachable=(False,), peers=PEERS, endpoints=(("192.0.2.10", 24820),)):
        rig = Rig(reachable=reachable, endpoints=endpoints)
        rig.sock = sock
        rig.sleeps_listener = []
        rig.beacon = listener(sock, sleeps=rig.sleeps_listener)
        rig.peers = peers
        return rig

    def watch(self, rig, **extra):
        return rig.watch(beacon=rig.beacon, peers=lambda: rig.peers, **extra)

    def test_starts_the_app_when_the_beacon_names_the_mac_with_a_new_address(self):
        rig = self.rig(FakeSocket([beacon(id=MAC_ID)]))
        self.assertEqual(self.watch(rig, max_rounds=5), "started")
        rig.spawn.assert_called_once_with()
        self.assertEqual(rig.sleeps, [])

    def test_a_stranger_id_with_the_same_name_does_not_start_the_app(self):
        rig = self.rig(FakeSocket([beacon(id=OTHER_ID)]))
        self.assertEqual(self.watch(rig, max_rounds=2), "rounds")
        rig.spawn.assert_not_called()

    def test_the_listening_is_the_wait_and_it_follows_the_backoff(self):
        rig = self.rig(FakeSocket([]))
        self.watch(rig, max_rounds=3)
        # each round listens for the whole interval, in slices of at most 2 s (the app check)
        self.assertEqual(sum(rig.sock.timeouts), 15.0 + 22.5 + 30.0)
        self.assertLessEqual(max(rig.sock.timeouts), vigia_win.BeaconListener.SLICE)
        self.assertEqual(rig.sleeps, [])

    def test_the_app_opening_mid_round_frees_the_port_within_a_slice(self):
        # running: False at the round's start, then True at the 3rd slice check
        rig = self.rig(FakeSocket([]))
        rig.running = [False, False, False, True]
        self.assertEqual(self.watch(rig, max_rounds=3), "app-running")
        self.assertEqual(sum(rig.sock.timeouts), 3 * vigia_win.BeaconListener.SLICE)
        rig.spawn.assert_not_called()

    def test_without_stop_a_round_is_one_blocking_read(self):
        sock = FakeSocket([])
        self.assertIs(listener(sock).round(PEERS, 15.0), False)
        self.assertEqual(sock.timeouts, [15.0])

    def test_the_tcp_probe_is_only_a_second_check_every_few_rounds(self):
        rig = self.rig(FakeSocket([]))
        self.watch(rig, max_rounds=5, probe_every=4)
        self.assertEqual(len(rig.probed), 2)

    def test_the_tcp_probe_alone_can_still_start_the_app(self):
        rig = self.rig(FakeSocket([]), reachable=(True,))
        self.assertEqual(self.watch(rig, max_rounds=5), "started")
        self.assertEqual(rig.sock.sent, [])

    def test_a_failed_bind_falls_back_to_the_tcp_probe_and_sleeps(self):
        rig = Rig(reachable=(False, False, True))
        rig.beacon = vigia_win.BeaconListener(
            open_socket=Mock(side_effect=OSError("in use")), targets=lambda: [], decode=lambda d: None, find=b"x")
        self.assertEqual(rig.watch(beacon=rig.beacon, peers=lambda: PEERS, max_rounds=50), "started")
        self.assertEqual(len(rig.probed), 3)
        self.assertEqual(rig.sleeps, [15.0, 22.5])

    def test_no_paired_mac_means_no_socket_and_a_plain_sleep(self):
        opened = Mock()
        rig = Rig(endpoints=())
        rig.beacon = vigia_win.BeaconListener(open_socket=opened, targets=lambda: [], decode=lambda d: None, find=b"x")
        self.assertEqual(rig.watch(beacon=rig.beacon, peers=lambda: [], max_rounds=2), "rounds")
        opened.assert_not_called()
        self.assertEqual(rig.sleeps, [15.0, 22.5])

    def test_the_watcher_never_writes_the_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            text = json.dumps({"peers": [{"platform": "macos", "id": MAC_ID, "name": "Mac-Teste",
                                          "host": "192.0.2.10", "port": 24820}]})
            path.write_text(text, encoding="utf-8")
            before = path.stat().st_mtime_ns
            rig = self.rig(FakeSocket([beacon(id=MAC_ID)]))
            self.assertEqual(rig.watch(beacon=rig.beacon, peers=lambda: vigia_win.mac_peers(path)), "started")
            self.assertEqual((path.read_text(encoding="utf-8"), path.stat().st_mtime_ns), (text, before))

    def test_no_host_port_name_or_id_in_the_log(self):
        rig = self.rig(FakeSocket([beacon(id=MAC_ID)]))
        with self.assertLogs("vigia", "INFO") as logs:
            self.watch(rig, max_rounds=2)
        text = "\n".join(logs.output)
        for secret in (MAC_ID, "Mac-Teste", "192.0.2", "24820"):
            self.assertNotIn(secret, text)


class NoQtTests(unittest.TestCase):
    def test_importing_the_watcher_does_not_import_qt(self):
        import subprocess
        import sys
        code = "import sys, vigia_win; sys.exit(1 if any(m.startswith('PySide6') for m in sys.modules) else 0)"
        here = str(Path(__file__).resolve().parents[1])
        root = str(Path(__file__).resolve().parents[2])
        import os
        env = dict(os.environ, PYTHONPATH=here + os.pathsep + root, PYTHONDONTWRITEBYTECODE="1")
        self.assertEqual(subprocess.run([sys.executable, "-c", code], env=env).returncode, 0)


if __name__ == "__main__":
    unittest.main()
