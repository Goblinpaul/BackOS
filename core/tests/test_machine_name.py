"""Pedido 23/11 20:17: o Mac voltou de um reinício com hostname = IP do DHCP ("192.0.2.89") e o app
mostrava "192" como nome. machine_name() só usa o hostname quando ele é um nome; se for IP (v4/v6) ou
vazio, usa o nome do sistema: no Mac LocalHostName e depois ComputerName (scutil), no Windows COMPUTERNAME."""

import re
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace

from core import pairing

ROOT = Path(__file__).resolve().parents[2]


def scutil(answers, calls=None):
    """`run` falso: answers = {chave: saída} (None = falha / código ≠ 0; exceção = levanta)."""
    def run(cmd, **kwargs):
        if calls is not None:
            calls.append(cmd)
        assert cmd[:2] == ["/usr/sbin/scutil", "--get"], cmd
        assert kwargs.get("timeout"), "scutil sem timeout"
        value = answers.get(cmd[2])
        if isinstance(value, BaseException):
            raise value
        if value is None:
            return SimpleNamespace(returncode=1, stdout="", stderr="not set")
        return SimpleNamespace(returncode=0, stdout=value + "\n", stderr="")
    return run


class MachineNameTest(unittest.TestCase):
    MAC = {"LocalHostName": "Studio-Mac", "ComputerName": "Mac do Estúdio"}

    def name(self, host, platform="darwin", answers=None, environ=None, calls=None):
        return pairing.machine_name(host, platform=platform, run=scutil(self.MAC if answers is None else answers, calls),
                                    environ={} if environ is None else environ)

    def test_a_real_hostname_is_shortened_and_the_system_is_not_asked(self):
        calls = []
        self.assertEqual(self.name("Studio-Mac.local", calls=calls), "Studio-Mac")
        self.assertEqual(self.name("DeskPC", platform="win32"), "DeskPC")
        self.assertEqual(calls, [])

    def test_ipv4_hostname_uses_local_host_name_on_the_mac(self):
        for host in ("192.0.2.89", "203.0.113.7", " 192.0.2.89 "):
            self.assertEqual(self.name(host), "Studio-Mac", host)
            self.assertNotEqual(self.name(host), "192")

    def test_ipv6_hostname_too(self):
        for host in ("fe80::1c2b:3aff:fe4d:5e6f", "fe80::1%en0", "[2001:db8::1]", "::1"):
            self.assertEqual(self.name(host), "Studio-Mac", host)

    def test_empty_hostname_too(self):
        for host in ("", "  "):
            self.assertEqual(self.name(host), "Studio-Mac")

    def test_computer_name_when_local_host_name_is_missing_or_fails(self):
        self.assertEqual(self.name("198.51.100.2", answers={"ComputerName": "Mac do Estúdio"}), "Mac do Estúdio")
        self.assertEqual(self.name("198.51.100.2", answers={"LocalHostName": OSError("no scutil"),
                                                           "ComputerName": "Studio"}), "Studio")
        self.assertEqual(self.name("198.51.100.2", answers={"LocalHostName": subprocess.TimeoutExpired("scutil", 2),
                                                           "ComputerName": "Studio"}), "Studio")
        self.assertEqual(self.name("198.51.100.2", answers={"LocalHostName": "198.51.100.2", "ComputerName": "Studio"}),
                         "Studio")

    def test_nothing_known_falls_back(self):
        self.assertEqual(self.name("198.51.100.2", answers={}), "This machine")
        self.assertEqual(pairing.machine_name("", platform="darwin", run=scutil({}), environ={}, fallback=""), "")

    def test_windows_uses_computername(self):
        self.assertEqual(self.name("203.0.113.4", platform="win32", environ={"COMPUTERNAME": "DESKPC"}), "DESKPC")
        self.assertEqual(self.name("", platform="win32", environ={"COMPUTERNAME": " PC-SALA "}), "PC-SALA")
        self.assertEqual(self.name("fe80::1", platform="win32", environ={}), "This machine")
        calls = []
        self.name("203.0.113.4", platform="win32", environ={"COMPUTERNAME": "X"}, calls=calls)
        self.assertEqual(calls, [])                                  # scutil só no Mac

    def test_other_platforms_fall_back(self):
        self.assertEqual(self.name("203.0.113.4", platform="linux", environ={"COMPUTERNAME": "X"}), "This machine")

    def test_is_ip_address(self):
        for text in ("192.0.2.89", "::1", "fe80::1%en0", "[2001:db8::1]"):
            self.assertTrue(pairing._is_ip_address(text), text)
        for text in ("Studio-Mac", "192", "host.local", "", "1.2.3"):
            self.assertFalse(pairing._is_ip_address(text), text)


class MacUsesMachineNameTest(unittest.TestCase):
    """Todo lugar do Mac que mostrava o próprio nome passa por pairing.machine_name()."""

    def test_no_raw_hostname_split_left_in_mac_app(self):
        raw = re.compile(r"(socket\.gethostname|platform\.node)\(\)\.split\(")
        found = [f"{p.name}:{n}" for p in (ROOT / "mac_app").glob("*.py")
                 for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if raw.search(line)]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
