import socket
import unittest
from unittest import mock

from core.tests import responder_harness


class FreePortTests(unittest.TestCase):
    def test_a_port_taken_on_the_loopback_alone_is_not_free(self):
        # Windows lets 0.0.0.0 bind a port another program holds on 127.0.0.1, and a connection to
        # 127.0.0.1 then reaches that program instead of the test's own responder.
        free = responder_harness.free_port()
        with socket.socket() as other:
            other.bind(("127.0.0.1", 0))
            other.listen()
            taken = other.getsockname()[1]
            with mock.patch.object(responder_harness.random, "randrange", side_effect=[taken, free]):
                self.assertEqual(responder_harness.free_port(), free)


if __name__ == "__main__":
    unittest.main()
