import contextlib
from datetime import date, datetime, timezone
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse


spec = importlib.util.spec_from_file_location(
    "update_events", Path(__file__).with_name("update-events.py")
)
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)
NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


def event(identifier="1", when="2026-12-06T19:30:00"):
    return {
        "id": identifier,
        "datetime": when,
        "venue": {field: "Test" for field in updater.VENUE_FIELDS},
    }


class UpdateEventsTests(unittest.TestCase):
    def setUp(self):
        self.start = date(2026, 11, 30)
        self.end = date(2026, 12, 12)

    def test_deduplicates_existing_and_response_ids(self):
        existing = [event("1")]
        incoming = [event(1), event("2"), event(2)]
        merged, added = updater.merge_events(
            existing, incoming, self.start, self.end
        )
        self.assertEqual(added, 1)
        self.assertEqual([item["id"] for item in merged], ["1", "2"])
        self.assertEqual(existing, [event("1")])
        self.assertEqual(
            updater.merge_events(merged, incoming, self.start, self.end),
            (merged, 0),
        )

    def test_inclusive_window_excludes_today_future_and_old_events(self):
        incoming = [
            event("start", "2026-11-30T00:00:00"),
            event("end", "2026-12-12T23:59:59"),
            event("old", "2026-11-29T23:59:59"),
            event("today", "2026-12-13T00:00:00"),
            event("future", "2026-12-14T12:00:00"),
        ]
        merged, added = updater.merge_events(
            [], incoming, self.start, self.end
        )
        self.assertEqual(added, 2)
        self.assertEqual([item["id"] for item in merged], ["end", "start"])

    def test_projects_archive_schema_and_preserves_history(self):
        historical = event("old", "2016-01-01T12:00:00")
        incoming = event("new")
        incoming["artist"] = {"name": "Not archived"}
        incoming["venue"] = {"name": "Horizon Stage", "city": None}
        merged, added = updater.merge_events(
            [historical], [incoming], self.start, self.end
        )
        self.assertEqual(added, 1)
        self.assertEqual(set(merged[0]), {"id", "datetime", "venue"})
        self.assertEqual(set(merged[0]["venue"]), set(updater.VENUE_FIELDS))
        self.assertEqual(merged[0]["venue"]["city"], "")
        self.assertEqual(merged[1], historical)

    def test_rejects_malformed_data(self):
        bad_events = [
            {"error": "API error"}, [None], [event("")], [event(True)],
            [event(when="invalid")], [event(when="2026-12-06")],
            [{**event(), "venue": None}],
            [{**event(), "venue": {"name": 42}}],
        ]
        for data in bad_events:
            with self.subTest(data=data), self.assertRaises(ValueError):
                updater.merge_events([], data, self.start, self.end)

    def test_fetch_uses_encoded_date_range_and_timeout(self):
        response = io.StringIO(json.dumps([event()]))
        with patch.object(updater, "urlopen", return_value=response) as request:
            self.assertEqual(
                updater.fetch_events(self.start, self.end), [event()]
            )
        args, kwargs = request.call_args
        self.assertEqual(
            parse_qs(urlparse(args[0]).query),
            {"app_id": [updater.APP_ID], "date": ["2026-11-30,2026-12-12"]},
        )
        self.assertEqual(kwargs, {"timeout": 30})

    def run_main(self, path, *arguments):
        with patch("sys.argv", [
            "update-events.py", "--events-file", str(path), *arguments
        ]), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()), \
                patch.object(updater, "datetime", wraps=datetime) as clock:
            clock.now.return_value = NOW
            return updater.main()

    def test_main_writes_additions_and_noop_does_not_rewrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text(json.dumps([event("old", "2016-01-01T12:00:00")]))
            with patch.object(updater, "fetch_events", return_value=[event()]):
                self.assertEqual(self.run_main(path), 0)
                archived = json.loads(path.read_text())
                self.assertEqual(len(archived), 2)
                self.assertEqual(archived[0]["id"], "1")
                with patch.object(updater, "write_events") as write:
                    self.assertEqual(self.run_main(path), 0)
                    write.assert_not_called()

    def test_main_failures_leave_archive_unchanged(self):
        failures = [
            URLError("Network unavailable"),
            HTTPError(updater.API_URL, 429, "Too many requests", {}, None),
            ValueError("Invalid API response"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            original = json.dumps([event()])
            path.write_text(original)
            for failure in failures:
                with self.subTest(failure=failure), patch.object(
                    updater, "fetch_events", side_effect=failure
                ):
                    self.assertEqual(self.run_main(path), 1)
                    self.assertEqual(path.read_text(), original)

    def test_invalid_archive_fails_before_api_request(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            for original in ["not json", '{"error": "not an array"}']:
                path.write_text(original)
                with patch.object(updater, "fetch_events") as fetch:
                    self.assertEqual(self.run_main(path), 1)
                    fetch.assert_not_called()
                    self.assertEqual(path.read_text(), original)

    def test_atomic_write_failure_cleans_up_and_preserves_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text("[]")
            with patch.object(updater.os, "replace", side_effect=OSError("Failed")):
                with self.assertRaises(OSError):
                    updater.write_events(path, [event()])
            self.assertEqual(path.read_text(), "[]")
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_main_defaults_to_thirty_days_ending_yesterday_utc(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text("[]")
            today = NOW.date()
            with patch.object(updater, "fetch_events", return_value=[]) as fetch:
                self.assertEqual(self.run_main(path), 0)
            fetch.assert_called_once_with(
                today - updater.timedelta(days=30),
                today - updater.timedelta(days=1),
            )

    def test_rejects_today_and_future_end_dates_before_request(self):
        today = NOW.date()
        with patch.object(updater, "fetch_events") as fetch:
            for end in [today, today + updater.timedelta(days=1)]:
                self.assertEqual(
                    self.run_main(Path("unused.json"), "--end-date", str(end)), 1
                )
            fetch.assert_not_called()

    def test_positive_lookback_required(self):
        self.assertEqual(updater.positive_days("30"), 30)
        for value in ["0", "-1"]:
            with self.assertRaises(updater.argparse.ArgumentTypeError):
                updater.positive_days(value)


if __name__ == "__main__":
    unittest.main()
