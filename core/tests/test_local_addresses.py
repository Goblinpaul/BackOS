"""This machine's IPv4 addresses come from its interfaces; the hostname lookup is only a fallback.

A hostname that does not resolve blocked the lookup for 35 s on a CI Mac (14-12-2026), and the
pairing loop, which reads these addresses before its first beacon, announced nothing for that long.
"""

import socket
import unittest
from unittest import mock

from core import pairing


def _no_lookup(*_args, **_kwargs):
    raise AssertionError("the hostname was looked up although the interfaces were listed")


class LocalAddressesTests(unittest.TestCase):
    def test_listed_interfaces_skip_the_hostname_lookup(self):
        with mock.patch.object(pairing, "_interfaces", return_value=[("192.168.1.5", "255.255.255.0")]), \
                mock.patch.object(pairing.socket, "getaddrinfo", _no_lookup):
            self.assertEqual(pairing._local_ipv4_addresses(), ["192.168.1.5"])

    def test_no_listed_interfaces_falls_back_to_the_hostname(self):
        answer = [(socket.AF_INET, socket.SOCK_DGRAM, 0, "", ("10.0.0.9", 0)),
                  (socket.AF_INET, socket.SOCK_DGRAM, 0, "", ("127.0.0.1", 0))]
        with mock.patch.object(pairing, "_interfaces", return_value=[]), \
                mock.patch.object(pairing.socket, "getaddrinfo", return_value=answer):
            self.assertEqual(pairing._local_ipv4_addresses(), ["10.0.0.9"])

    def test_an_unresolvable_hostname_still_gives_an_empty_list(self):
        with mock.patch.object(pairing, "_interfaces", return_value=[]), \
                mock.patch.object(pairing.socket, "getaddrinfo", side_effect=socket.gaierror("no such name")):
            self.assertEqual(pairing._local_ipv4_addresses(), [])


if __name__ == "__main__":
    unittest.main()
