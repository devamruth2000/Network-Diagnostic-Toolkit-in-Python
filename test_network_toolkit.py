"""Unit tests for the Network Diagnostic Toolkit."""

import os
import socket
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import network_toolkit as nt


class TestNetworkToolkit(unittest.TestCase):
    """Verify DNS lookup, ping, port validation/checks, and SQLite history."""

    def setUp(self) -> None:
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)

    def tearDown(self) -> None:
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_valid_domain_resolves(self) -> None:
        with patch("network_toolkit.socket.gethostbyname", return_value="93.184.216.34"):
            ok, message = nt.dns_lookup("example.com", db_path=self.db_path)
        self.assertTrue(ok)
        self.assertIn("93.184.216.34", message)

    def test_bad_domain_fails_gracefully(self) -> None:
        with patch(
            "network_toolkit.socket.gethostbyname",
            side_effect=socket.gaierror("Name or service not known"),
        ):
            ok, message = nt.dns_lookup("invalid.domain.test", db_path=self.db_path)
        self.assertFalse(ok)
        self.assertIn("DNS lookup failed", message)

    def test_invalid_port_is_rejected(self) -> None:
        for bad_port in (0, -1, 65536, True):
            with self.assertRaises(ValueError):
                nt.validate_port(bad_port)
        with self.assertRaises(ValueError):
            nt.parse_ports("80,abc")
        with self.assertRaises(ValueError):
            nt.check_ports("127.0.0.1", ports=[0], db_path=self.db_path)

    def test_port_check_open_and_closed(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.bind(("127.0.0.1", 0))
            server.listen(1)
            open_port = server.getsockname()[1]

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as unused:
                unused.bind(("127.0.0.1", 0))
                closed_port = unused.getsockname()[1]

            any_open, summary = nt.check_ports(
                "127.0.0.1",
                ports=[open_port, closed_port],
                timeout=0.5,
                db_path=self.db_path,
            )

        self.assertTrue(any_open)
        self.assertIn(f"{open_port}:OPEN", summary)
        self.assertIn(f"{closed_port}:CLOSED", summary)

    def test_ping_reports_up_and_down(self) -> None:
        up_proc = MagicMock(returncode=0)
        down_proc = MagicMock(returncode=1)

        with patch("network_toolkit.subprocess.run", return_value=up_proc):
            ok, msg = nt.ping_host("127.0.0.1", db_path=self.db_path)
        self.assertTrue(ok)
        self.assertIn("UP", msg)

        with patch("network_toolkit.subprocess.run", return_value=down_proc):
            ok, msg = nt.ping_host("192.0.2.1", db_path=self.db_path)
        self.assertFalse(ok)
        self.assertIn("DOWN", msg)

    def test_history_returns_last_rows(self) -> None:
        for i in range(12):
            nt.log_result(
                f"host-{i}",
                "DNS",
                f"result-{i}",
                db_path=self.db_path,
                timestamp=f"2026-01-01 00:00:{i:02d} UTC",
            )

        rows = nt.get_history(db_path=self.db_path, limit=10)
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[0][0], "host-11")
        self.assertEqual(rows[0][1], "DNS")
        self.assertEqual(rows[0][2], "result-11")
        self.assertEqual(rows[-1][0], "host-2")


if __name__ == "__main__":
    unittest.main()
