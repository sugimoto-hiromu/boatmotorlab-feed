import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import daily_update
import fetch_mbrace


class DailyUpdateTest(unittest.TestCase):
    @patch("daily_update.subprocess.run")
    def test_results_through_yesterday_lineups_through_today(self, run):
        with tempfile.TemporaryDirectory() as work:
            daily_update.update(work, work, 2, date(2026, 12, 19))
        fetch, build = run.call_args_list
        self.assertEqual(fetch.args[0][-5:], ["2026-12-17", "2026-12-19", work, "2026-12-19", "2026-12-18"])
        self.assertEqual(build.args[0][-2:], ["2026-12-17", "2026-12-18"])

    @patch("fetch_mbrace.fetch", return_value="cached")
    @patch("fetch_mbrace.recovery_days", return_value={})
    def test_no_current_results_or_future_program(self, recovery, fetch):
        with tempfile.TemporaryDirectory() as work, patch("sys.argv", [
                "fetch", "2026-12-31", "2027-01-01", work, "2027-01-01", "2026-12-31"]):
            fetch_mbrace.main()
        self.assertEqual([(k, d.isoformat()) for k, d, _ in (c.args for c in fetch.call_args_list)],
                         [("K", "2026-12-31"), ("B", "2026-12-31"), ("B", "2027-01-01")])

    def test_partial_archive_is_not_a_valid_cache(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "K261219.TXT"
            path.write_text("24KBGN\nデータは、この場の全レース終了後に登録されます。\n24KEND", encoding="cp932")
            with patch("fetch_mbrace.parse_k", return_value=[{}]):
                self.assertIn("not finalized", fetch_mbrace.input_error("K", path))
            path.write_bytes(b"")
            self.assertIn("no readable rows", fetch_mbrace.input_error("K", path))

    @patch("fetch_mbrace.parse_k", return_value=[{}])
    def test_only_confirmed_cancelled_venue_and_date_can_have_a_placeholder(self, parse):
        with tempfile.TemporaryDirectory() as work:
            original = "09KBGN\nデータは、この場の全レース終了後に登録されます。\n09KEND"
            path = Path(work) / "K260730.TXT"
            path.write_text(original, encoding="cp932")
            self.assertIsNone(fetch_mbrace.input_error("K", path))
            path.write_text(original + "\n" + original.replace("09", "10"), encoding="cp932")
            self.assertIn("10", fetch_mbrace.input_error("K", path))
            path = Path(work) / "K261218.TXT"
            path.write_text(original, encoding="cp932")
            self.assertIn("09", fetch_mbrace.input_error("K", path))

    @patch("daily_update.subprocess.run", side_effect=subprocess.CalledProcessError(1, "fetch"))
    def test_fetch_error_blocks_build(self, run):
        with tempfile.TemporaryDirectory() as work, self.assertRaises(subprocess.CalledProcessError):
            daily_update.update(work, work, 2, date(2026, 12, 19))
        self.assertEqual(run.call_count, 1)
