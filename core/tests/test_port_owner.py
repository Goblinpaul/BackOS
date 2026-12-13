"""Which program holds a port: table parsing, lookups with fakes, and the bind messages that use it."""

import logging
import os
import socket
import struct
import subprocess
import sys
import unittest
from unittest import mock

from core import pairing, port_owner, receiver
from core.i18n import tr
from core.port_owner import PortOwner
from core.receiver import ServerState
from core.tests.responder_harness import B, Machine, entry, wait_for
from core.tests.test_pairing_v3 import Book

LOCAL = r"C:\Users\x\AppData\Local"
OFFICIAL = LOCAL + r"\Beamer\Beamer.exe"


def tcp_table(rows):
    """MIB_TCPTABLE_OWNER_PID bytes: (port, pid) listeners."""
    data = struct.pack("<I", len(rows))
    for port, pid in rows:
        data += struct.pack("<6I", 2, 0, socket.htons(port), 0, 0, pid)
    return data


def udp_table(rows):
    data = struct.pack("<I", len(rows))
    for port, pid in rows:
        data += struct.pack("<3I", 0, socket.htons(port), pid)
    return data


def tcp6_table(rows):
    """MIB_TCP6TABLE_OWNER_PID bytes: (port, pid) listeners, 56-byte rows."""
    data = struct.pack("<I", len(rows))
    for port, pid in rows:
        data += struct.pack("<16sII16sIIII", bytes(1) * 16, 0, socket.htons(port), bytes(1) * 16, 0, 0, 2, pid)
    return data


def udp6_table(rows):
    data = struct.pack("<I", len(rows))
    for port, pid in rows:
        data += struct.pack("<16sIII", bytes(1) * 16, 0, socket.htons(port), pid)
    return data


class ParseTests(unittest.TestCase):
    def test_ipv6_rows(self):
        self.assertEqual(port_owner.parse_pids(tcp6_table([(80, 4), (24820, 111)]), "tcp6", 24820), [111])
        self.assertEqual(port_owner.parse_pids(udp6_table([(24821, 333), (53, 5)]), "udp6", 24821), [333])

    def test_tcp_rows(self):
        table = tcp_table([(80, 4), (24820, 111), (24821, 222)])
        self.assertEqual(port_owner.parse_pids(table, "tcp", 24820), [111])
        self.assertEqual(port_owner.parse_pids(table, "tcp", 9), [])

    def test_udp_rows(self):
        self.assertEqual(port_owner.parse_pids(udp_table([(24821, 333), (53, 5)]), "udp", 24821), [333])

    def test_a_row_beyond_the_buffer_is_an_error_not_a_guess(self):
        with self.assertRaises(struct.error):
            port_owner.parse_pids(struct.pack("<I", 2) + b"\0" * 24, "tcp", 1)

    def test_lsof_output(self):
        owner = port_owner.parse_lsof("p4242\ncBeamer\nf9\n")
        self.assertEqual((owner.pid, owner.name), (4242, "Beamer"))
        self.assertIsNone(port_owner.parse_lsof(""))
        self.assertIsNone(port_owner.parse_lsof("garbage\n"))


class FindOwnerTests(unittest.TestCase):
    def test_windows_tcp_owner_with_path(self):
        owner = port_owner.find_owner(
            24820, "tcp", platform="win32",
            windows_table=lambda proto: tcp_table([(24820, 77)]),
            process_path=lambda pid: OFFICIAL if pid == 77 else None)
        self.assertEqual((owner.pid, owner.name, owner.path), (77, "Beamer.exe", OFFICIAL))
        self.assertEqual(owner.label(), "Beamer.exe (PID 77)")

    def test_windows_udp_owner(self):
        owner = port_owner.find_owner(24821, "udp", platform="win32",
                                      windows_table=lambda proto: udp_table([(24821, 9)]) if proto == "udp" else b"",
                                      process_path=lambda pid: r"C:\p\other.exe")
        self.assertEqual(owner.name, "other.exe")

    def test_windows_listener_on_ipv6_only_is_found(self):
        tables = {"tcp": tcp_table([]), "tcp6": tcp6_table([(24820, 88)]), "udp": udp_table([]),
                  "udp6": udp6_table([(24821, 99)])}
        for protocol, port, pid in (("tcp", 24820, 88), ("udp", 24821, 99)):
            owner = port_owner.find_owner(port, protocol, platform="win32", windows_table=tables.get,
                                          process_path=lambda p: r"C:\p\six.exe")
            self.assertEqual((owner.pid, owner.name), (pid, "six.exe"))

    def test_ipv4_owner_wins_and_ipv6_failure_is_ignored(self):
        def table(proto):
            if proto == "tcp6":
                raise OSError
            return tcp_table([(24820, 5)])
        owner = port_owner.find_owner(24820, "tcp", platform="win32", windows_table=table, process_path=lambda p: None)
        self.assertEqual(owner.pid, 5)

    @unittest.skipUnless(sys.platform == "win32", "reads the Windows kernel tables")
    def test_real_ipv6_wildcard_listener_finds_this_process(self):
        if not socket.has_ipv6:
            self.skipTest("IPv6 unavailable")
        try:
            sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            self.addCleanup(sock.close)
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind(("::", 0))
            sock.listen(1)
        except OSError:
            self.skipTest("IPv6 unavailable")
        owner = port_owner.find_owner(sock.getsockname()[1], "tcp")
        self.assertIsNotNone(owner)
        self.assertEqual(owner.pid, os.getpid())

    def test_path_unreadable_leaves_only_the_pid(self):
        def denied(pid):
            raise PermissionError
        owner = port_owner.find_owner(24820, "tcp", platform="win32",
                                      windows_table=lambda proto: tcp_table([(24820, 5)]), process_path=denied)
        self.assertEqual((owner.pid, owner.name), (5, ""))
        self.assertEqual(owner.label(), "PID 5")

    def test_nobody_listening_is_none(self):
        self.assertIsNone(port_owner.find_owner(24820, "tcp", platform="win32",
                                                windows_table=lambda proto: tcp_table([(1, 1)]),
                                                process_path=lambda pid: None))

    def test_table_failure_is_none(self):
        def boom(proto):
            raise OSError
        self.assertIsNone(port_owner.find_owner(1, "tcp", platform="win32", windows_table=boom))
        self.assertIsNone(port_owner.find_owner(1, "tcp", platform="win32", windows_table=lambda p: None))
        self.assertIsNone(port_owner.find_owner(1, "tcp", platform="win32", windows_table=lambda p: b"\x01"))

    def test_mac_uses_lsof_with_the_listen_filter(self):
        seen = []
        owner = port_owner.find_owner(24820, "tcp", platform="darwin",
                                      lsof=lambda args: seen.append(args) or "p12\ncBeamer\n")
        self.assertEqual((owner.pid, owner.name), (12, "Beamer"))
        self.assertEqual(seen[0], ["-nP", "-iTCP:24820", "-sTCP:LISTEN", "-Fpc"])

    def test_mac_lsof_missing_or_slow_is_none(self):
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired("lsof", 1)):
            def lsof(args, failure=failure):
                raise failure
            self.assertIsNone(port_owner.find_owner(1, "tcp", platform="darwin", lsof=lsof))

    def test_unknown_platform_or_protocol_is_none(self):
        self.assertIsNone(port_owner.find_owner(1, "tcp", platform="linux"))
        self.assertIsNone(port_owner.find_owner(1, "sctp", platform="win32"))

    def test_official_beamer_is_recognised_by_its_install_path(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": LOCAL}):
            self.assertTrue(PortOwner(1, "Beamer.exe", OFFICIAL.lower()).is_official_beamer())
            self.assertFalse(PortOwner(1, "Beamer.exe", r"C:\dev\win_app\dist\Beamer.exe").is_official_beamer())
            self.assertFalse(PortOwner(1, "", None).is_official_beamer())

    def test_this_app_swapped_into_the_official_path_is_not_the_official(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": LOCAL}):
            owner = PortOwner(1, "Beamer.exe", OFFICIAL)
            self.assertFalse(owner.is_official_beamer(own_exe=OFFICIAL.upper()))
            self.assertTrue(owner.is_official_beamer(own_exe=r"C:\dev\win_app\dist\Beamer.exe"))
            with mock.patch.object(port_owner.sys, "frozen", True, create=True), \
                    mock.patch.object(port_owner.sys, "executable", OFFICIAL):
                self.assertFalse(owner.is_official_beamer())


class LiveTableTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows tables")
    def test_this_process_is_found_as_the_owner_of_its_own_listener(self):
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.addCleanup(holder.close)
        holder.bind(("0.0.0.0", 0))
        holder.listen(1)
        owner = port_owner.find_owner(holder.getsockname()[1], "tcp")
        self.assertIsNotNone(owner)
        self.assertEqual(owner.pid, os.getpid())
        self.assertTrue(owner.name.lower().startswith("python"), owner)


class BindMessageTests(unittest.TestCase):
    def hold(self):
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        holder.bind(("0.0.0.0", 0))
        holder.listen(1)
        self.addCleanup(holder.close)
        return holder.getsockname()[1]

    def error_for(self, owner):
        port = self.hold()
        machine = Machine([entry(B, "Bee")])
        self.addCleanup(machine.stop)
        with mock.patch.object(receiver, "BIND_RETRY_SECONDS", 0.05), \
                mock.patch.object(receiver.port_owner, "find_owner", return_value=owner), \
                self.assertLogs(receiver.LOGGER, "ERROR") as logs:
            machine.responder.start(port)
            self.assertTrue(wait_for(lambda: any(s == ServerState.ERROR for s, _ in machine.statuses), 3.0),
                            machine.statuses)
        return port, next(d for s, d in machine.statuses if s == ServerState.ERROR), logs.output[0]

    def test_other_program_is_named(self):
        port, text, log = self.error_for(PortOwner(321, "mouse.exe", r"C:\x\mouse.exe"))
        self.assertIn("mouse.exe (PID 321)", text)
        self.assertIn(f"port {port}", text)
        self.assertIn("Connection page", text)
        self.assertIn("mouse.exe (PID 321)", log)

    def test_official_beamer_is_told_to_close(self):
        owner = PortOwner(8, "Beamer.exe", OFFICIAL)
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": LOCAL}):
            port, text, log = self.error_for(owner)
        self.assertIn("official Beamer", text)
        self.assertIn("Quit", text)
        self.assertIn(f"port {port}", text)

    def test_unknown_owner_keeps_the_generic_text(self):
        port, text, log = self.error_for(None)
        self.assertEqual(text, tr("Another program is using port {port} — change the port on the Connection page").format(port=port))
        self.assertNotIn("PID", log)


quiet = logging.getLogger("port-owner-tests")
quiet.handlers = [logging.NullHandler()]
quiet.propagate = False


class PairingListenerTests(unittest.TestCase):
    def service_on(self, port):
        book = Book()
        service = pairing.PairingService(
            "Loop PC", bytes(range(101, 117)), "windows", lambda: 24820, book.peers, book.store,
            logger=quiet, bind_port=0, tcp_port=port, announce_to=("127.0.0.1", 0))
        self.addCleanup(service.stop)
        return service

    def hold(self):
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        holder.bind(("0.0.0.0", 0))
        holder.listen(1)
        self.addCleanup(holder.close)
        return holder.getsockname()[1]

    def test_failed_listener_names_the_program(self):
        port = self.hold()
        service = self.service_on(port)
        with mock.patch.object(pairing.port_owner, "find_owner", return_value=PortOwner(5, "x.exe", r"C:\x.exe")):
            service._open_listener()
        self.assertIn("x.exe (PID 5)", service.tcp_error)
        self.assertIn(str(port), service.tcp_error)

    def test_failed_listener_with_official_beamer(self):
        port = self.hold()
        service = self.service_on(port)
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": LOCAL}), \
                mock.patch.object(pairing.port_owner, "find_owner", return_value=PortOwner(5, "Beamer.exe", OFFICIAL)):
            service._open_listener()
        self.assertIn("official Beamer", service.tcp_error)

    def test_unknown_owner_keeps_the_system_error_text(self):
        port = self.hold()
        service = self.service_on(port)
        with mock.patch.object(pairing.port_owner, "find_owner", return_value=None):
            service._open_listener()
        self.assertTrue(service.tcp_error)
        self.assertNotIn("PID", service.tcp_error)


if __name__ == "__main__":
    unittest.main()
