"""Unit tests for the exporter module."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from lead_finder.exporter import CSV_COLUMNS, place_to_row, write_csv


SAMPLE_PLACE: dict[str, Any] = {
    "id": "ChIJabc123",
    "displayName": {"text": "Prairie Plumbing"},
    "formattedAddress": "123 Main St, Winnipeg, MB",
    "nationalPhoneNumber": "(204) 555-0100",
    "googleMapsUri": "https://maps.google.com/?cid=42",
    "rating": 4.7,
    "userRatingCount": 128,
    "businessStatus": "OPERATIONAL",
    "regularOpeningHours": {
        "weekdayDescriptions": [
            "Monday: 8:00 AM – 5:00 PM",
            "Tuesday: 8:00 AM – 5:00 PM",
            "Wednesday: 8:00 AM – 5:00 PM",
            "Thursday: 8:00 AM – 5:00 PM",
            "Friday: 8:00 AM – 5:00 PM",
            "Saturday: Closed",
            "Sunday: Closed",
        ]
    },
}


class TestPlaceToRow:
    def test_all_fields_mapped(self):
        row = place_to_row(SAMPLE_PLACE, category="plumber", city="Winnipeg")
        assert row["business_name"] == "Prairie Plumbing"
        assert row["category"] == "plumber"
        assert row["city"] == "Winnipeg"
        assert row["address"] == "123 Main St, Winnipeg, MB"
        assert row["phone"] == "(204) 555-0100"
        assert row["google_maps_url"] == "https://maps.google.com/?cid=42"
        assert row["rating"] == 4.7
        assert row["total_reviews"] == 128
        assert row["place_id"] == "ChIJabc123"
        assert row["status"] == "not_called"
        assert row["notes"] == ""

    def test_missing_optional_fields(self):
        sparse = {"id": "x", "displayName": {"text": "Sparse Co"}}
        row = place_to_row(sparse, category="bakery", city="Brandon")
        assert row["business_name"] == "Sparse Co"
        assert row["phone"] == ""
        assert row["address"] == ""
        assert row["rating"] == ""
        assert row["total_reviews"] == 0
        assert row["hours_today"] == ""

    def test_hours_today_uses_current_weekday(self):
        row = place_to_row(SAMPLE_PLACE, category="plumber", city="Winnipeg")
        expected = SAMPLE_PLACE["regularOpeningHours"]["weekdayDescriptions"][
            datetime.now().weekday()
        ]
        assert row["hours_today"] == expected

    def test_hours_today_empty_when_list_wrong_length(self):
        place = dict(SAMPLE_PLACE)
        place["regularOpeningHours"] = {"weekdayDescriptions": ["Monday: 9-5"]}
        row = place_to_row(place, category="plumber", city="Winnipeg")
        assert row["hours_today"] == ""


class TestWriteCsv:
    def test_writes_header_and_rows(self, tmp_path: Path):
        rows = [
            place_to_row(SAMPLE_PLACE, category="plumber", city="Winnipeg"),
        ]
        output = tmp_path / "out.csv"
        count = write_csv(rows, output)

        assert count == 1
        with output.open(encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            assert reader.fieldnames == CSV_COLUMNS
            records = list(reader)
        assert len(records) == 1
        assert records[0]["business_name"] == "Prairie Plumbing"
        assert records[0]["status"] == "not_called"

    def test_overwrites_existing_file(self, tmp_path: Path):
        output = tmp_path / "out.csv"
        output.write_text("stale,data\n1,2\n", encoding="utf-8")
        count = write_csv(
            [place_to_row(SAMPLE_PLACE, category="plumber", city="Winnipeg")],
            output,
        )
        assert count == 1
        contents = output.read_text(encoding="utf-8")
        assert "stale,data" not in contents
        assert "Prairie Plumbing" in contents

    def test_creates_parent_dirs(self, tmp_path: Path):
        output = tmp_path / "nested" / "dir" / "out.csv"
        count = write_csv(
            [place_to_row(SAMPLE_PLACE, category="plumber", city="Winnipeg")],
            output,
        )
        assert count == 1
        assert output.exists()

    def test_empty_rows_writes_header_only(self, tmp_path: Path):
        output = tmp_path / "out.csv"
        count = write_csv([], output)
        assert count == 0
        lines = output.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1  # header only
        assert lines[0].split(",")[0] == "business_name"
