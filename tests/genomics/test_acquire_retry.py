"""NCBI sometimes closes the connection without a reply; the download retries before failing."""
from http.client import RemoteDisconnected
from urllib.error import HTTPError
import unittest
from unittest import mock

from genomics import acquire_public_demo as acquire


class RetryTest(unittest.TestCase):
    def test_retries_dropped_connection_then_succeeds(self):
        waits = []
        calls = [RemoteDisconnected("Remote end closed connection without response"), "ok"]

        def fake(url, timeout):
            item = calls.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        with mock.patch.object(acquire, "urlopen", fake):
            self.assertEqual(acquire.open_url("https://ftp.ncbi.nlm.nih.gov/x", sleep=waits.append), "ok")
        self.assertEqual(waits, [15])

    def test_gives_up_after_all_waits(self):
        waits = []
        with mock.patch.object(acquire, "urlopen", side_effect=RemoteDisconnected("closed")):
            with self.assertRaises(RemoteDisconnected):
                acquire.open_url("https://ftp.ncbi.nlm.nih.gov/x", sleep=waits.append)
        self.assertEqual(waits, list(acquire.RETRY_WAITS))

    def test_http_status_errors_are_not_retried(self):
        error = HTTPError("https://ftp.ncbi.nlm.nih.gov/x", 404, "Not Found", {}, None)
        with mock.patch.object(acquire, "urlopen", side_effect=error):
            with self.assertRaises(HTTPError):
                acquire.open_url("https://ftp.ncbi.nlm.nih.gov/x", sleep=lambda s: self.fail("retried"))


if __name__ == "__main__":
    unittest.main()
