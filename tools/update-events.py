#!/usr/bin/env python3
"""Add recent past BandsInTown events to the local archive without duplicate IDs."""

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


API_URL = "https://rest.bandsintown.com/artists/Derina%20Harvey%20Band/events"
APP_ID = "917334f106a4bda4f1e090a5092fcb03"
EVENTS_FILE = Path(__file__).resolve().parents[1] / "data" / "events.json"
VENUE_FIELDS = (
    "city", "country", "name", "postal_code", "region", "street_address"
)


def event_id(event):
    value = event.get("id")
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("Event ID must be a non-empty string or integer.")
    value = str(value).strip()
    if not value:
        raise ValueError("Event ID must not be empty.")
    return value


def event_datetime(event):
    value = event.get("datetime")
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Event datetime must be an ISO date and time.")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate_events(events):
    if not isinstance(events, list):
        raise ValueError("Events data must be an array.")
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Each event must be an object.")
        event_id(event)
        event_datetime(event)
        if not isinstance(event.get("venue"), dict):
            raise ValueError("Each event must contain a venue object.")
        for field in VENUE_FIELDS:
            value = event["venue"].get(field)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Venue {field} must be a string or null.")


def fetch_events(start, end):
    query = urlencode({
        "app_id": APP_ID,
        "date": f"{start.isoformat()},{end.isoformat()}",
    })
    with urlopen(f"{API_URL}?{query}", timeout=30) as response:
        events = json.load(response)
    validate_events(events)
    return events


def merge_events(existing, incoming, start, end):
    validate_events(existing)
    validate_events(incoming)
    known_ids = {event_id(event) for event in existing}
    merged = list(existing)
    added = 0
    for event in incoming:
        identifier = event_id(event)
        if identifier in known_ids or not start <= event_datetime(event).date() <= end:
            continue
        merged.append({
            "datetime": event["datetime"],
            "id": identifier,
            "venue": {
                field: event["venue"].get(field) or ""
                for field in VENUE_FIELDS
            },
        })
        known_ids.add(identifier)
        added += 1
    if added:
        merged.sort(
            key=lambda event: event_datetime(event).replace(tzinfo=None),
            reverse=True,
        )
    return merged, added


def write_events(path, events):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as output:
            temporary_path = Path(output.name)
            json.dump(events, output, indent=2, ensure_ascii=False)
            output.write("\n")
        temporary_path.chmod(path.stat().st_mode & 0o777)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def positive_days(value):
    days = int(value)
    if days < 1:
        raise argparse.ArgumentTypeError("Days must be a positive integer.")
    return days


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=positive_days, default=30)
    parser.add_argument(
        "--end-date", type=date.fromisoformat,
        help="Last date to request (YYYY-MM-DD); defaults to yesterday in UTC.",
    )
    parser.add_argument("--events-file", type=Path, default=EVENTS_FILE)
    args = parser.parse_args()
    try:
        today = datetime.now(timezone.utc).date()
        end = args.end_date or today - timedelta(days=1)
        if end >= today:
            raise ValueError("End date must be before today in UTC.")
        start = end - timedelta(days=args.days - 1)
        with args.events_file.open(encoding="utf-8") as source:
            existing = json.load(source)
        validate_events(existing)
        incoming = fetch_events(start, end)
        merged, added = merge_events(existing, incoming, start, end)
        if added:
            write_events(args.events_file, merged)
        print(
            f"Requested {start} through {end}; added {added} event(s). "
            f"Archive contains {len(merged)} events."
        )
        return 0
    except (OSError, URLError, ValueError, OverflowError) as error:
        print(f"Failed to update events: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
