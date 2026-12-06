"""Independent game-clock checks for the source-duration evidence generator."""

import unittest
import hashlib
from pathlib import Path
import tempfile
from unittest.mock import patch

from tempo_scout.duration_audit import audit_events, clock_seconds, fetch_pbp, period_seconds


def event(clock, length):
    return {"clock": clock, "event_length": str(length)}


class DurationAuditTests(unittest.TestCase):
    def test_offensive_rebound_preserves_full_duration(self):
        # UC Davis at Stanford, 2024-11-17, possession 7: miss, ORB, make.
        result = audit_events([event("18:07", 16), event("18:01", 6),
                               event("17:47", 14)], "18:23", 1)
        self.assertEqual(result["clock_elapsed_seconds"], 36)
        self.assertEqual(result["source_event_length_sum"], 36)
        self.assertEqual(result["clock_deltas"], [16, 6, 14])

    def test_free_throws_same_clock_do_not_add_time(self):
        result = audit_events([event("17:22", 3), event("17:22", 0),
                               event("17:22", 0), event("17:21", 1),
                               event("17:18", 3)], "17:25", 1)
        self.assertEqual(result["clock_elapsed_seconds"], 7)
        self.assertEqual(result["source_event_length_sum"], 7)
        self.assertEqual(result["same_clock_event_count"], 2)

    def test_halftime_resets_to_twenty_minutes(self):
        result = audit_events([event("19:42", 18)], None, 2)
        self.assertEqual(result["clock_elapsed_seconds"], 18)

    def test_overtime_resets_to_five_minutes(self):
        result = audit_events([event("04:44", 16)], None, 3)
        self.assertEqual(result["clock_elapsed_seconds"], 16)
        self.assertEqual(period_seconds(4), 300)

    def test_clock_correction_is_visible_not_silently_clipped(self):
        result = audit_events([event("18:10", -2)], "18:08", 1)
        self.assertEqual(result["reverse_clock_count"], 1)
        self.assertEqual(result["clock_elapsed_seconds"], -2)

    def test_missing_or_invalid_clock_rejected(self):
        for clock in ("", "17:60", "abc", None, "-1:20"):
            with self.subTest(clock=clock), self.assertRaises(ValueError):
                clock_seconds(clock)

    def test_offline_cache_required_and_integrity_checked(self):
        content = b"frozen-source"
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as directory, patch(
                "tempo_scout.duration_audit.PBP_CHECKSUMS", {2025: digest}):
            with self.assertRaises(FileNotFoundError):
                fetch_pbp(directory, offline=True)
            path = Path(directory) / "ncaa_mbb_pbp_2025.csv.gz"
            path.write_bytes(content)
            self.assertEqual(fetch_pbp(directory, offline=True), [path])
            path.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                fetch_pbp(directory, offline=True)


if __name__ == "__main__":
    unittest.main()
