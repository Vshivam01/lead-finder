"""CSV export of qualified leads."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

CSV_COLUMNS: list[str] = [
    "business_name",
    "category",
    "city",
    "address",
    "phone",
    "google_maps_url",
    "rating",
    "total_reviews",
    "hours_today",
    "place_id",
    "status",
    "notes",
]

DEFAULT_STATUS = "not_called"
DEFAULT_NOTES = ""


def _hours_for_today(place: dict[str, Any]) -> str:
    """Return the business's opening hours line for today, or empty string."""
    hours = place.get("regularOpeningHours") or {}
    descriptions = hours.get("weekdayDescriptions") or []
    # Google returns descriptions indexed Monday=0 .. Sunday=6, matching datetime.weekday().
    if len(descriptions) != 7:
        return ""
    return descriptions[datetime.now().weekday()]


def place_to_row(
    place: dict[str, Any],
    *,
    category: str,
    city: str,
) -> dict[str, Any]:
    """Convert a raw Places API record into a CSV row dictionary.

    Args:
        place: Raw place dictionary from the Places API.
        category: The category the user searched for (e.g. ``"plumber"``).
        city: The city the search was scoped to.

    Returns:
        A dictionary whose keys match :data:`CSV_COLUMNS`.
    """
    display_name = (place.get("displayName") or {}).get("text", "")
    return {
        "business_name": display_name,
        "category": category,
        "city": city,
        "address": place.get("formattedAddress", ""),
        "phone": place.get("nationalPhoneNumber", ""),
        "google_maps_url": place.get("googleMapsUri", ""),
        "rating": place.get("rating", ""),
        "total_reviews": place.get("userRatingCount", 0) or 0,
        "hours_today": _hours_for_today(place),
        "place_id": place.get("id", ""),
        "status": DEFAULT_STATUS,
        "notes": DEFAULT_NOTES,
    }


def write_csv(rows: Iterable[dict[str, Any]], output_path: Path) -> int:
    """Write rows to a CSV file, overwriting any existing file.

    Args:
        rows: Iterable of row dicts whose keys match :data:`CSV_COLUMNS`.
        output_path: Destination CSV path.

    Returns:
        The number of data rows written (excluding the header).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
            count += 1
    return count
