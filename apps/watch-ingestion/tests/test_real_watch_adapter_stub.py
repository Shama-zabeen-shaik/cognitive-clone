import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from real_watch_adapter_stub import (  # noqa: E402
    REAL_ACCESS_NOT_CONFIGURED_MESSAGE,
    RealWatchAdapter,
    RealWatchAdapterNotConfigured,
)


class RealWatchAdapterStubTests(unittest.TestCase):
    def test_connect_raises_not_configured(self):
        adapter = RealWatchAdapter()
        with self.assertRaises(RealWatchAdapterNotConfigured):
            adapter.connect()

    def test_read_samples_raises_not_configured(self):
        adapter = RealWatchAdapter()
        with self.assertRaises(RealWatchAdapterNotConfigured):
            list(adapter.read_samples())

    def test_error_message_matches_required_wording(self):
        self.assertEqual(
            REAL_ACCESS_NOT_CONFIGURED_MESSAGE,
            "Real WRD6100 access is not configured until verified tooling is available.",
        )

    def test_never_reports_connected(self):
        adapter = RealWatchAdapter()
        self.assertFalse(adapter.is_connected)
        try:
            adapter.connect()
        except RealWatchAdapterNotConfigured:
            pass
        self.assertFalse(adapter.is_connected)


if __name__ == "__main__":
    unittest.main()
