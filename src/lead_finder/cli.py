"""Command-line entry point for the lead finder."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from tqdm import tqdm

from lead_finder.config import ConfigError, load_config
from lead_finder.exporter import place_to_row, write_csv
from lead_finder.filters import FilterStats, apply_filters
from lead_finder.places_client import PlacesClient

logger = logging.getLogger("lead_finder")

DEFAULT_CITIES: list[str] = [
    "Winnipeg",
    "Brandon",
    "Steinbach",
    "Winkler",
    "Portage la Prairie",
    "Thompson",
]
DEFAULT_REGION = "Manitoba"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lead-finder",
        description=(
            "Find local businesses without a website via the Google Places API (New). "
            "Outputs a qualified lead list as CSV."
        ),
    )
    parser.add_argument(
        "--category",
        required=True,
        help='Business category to search, e.g. "plumber" or "bakery".',
    )
    parser.add_argument(
        "--cities",
        default=",".join(DEFAULT_CITIES),
        help=(
            "Comma-separated list of cities to search. "
            f"Default: all 6 major Manitoba cities ({', '.join(DEFAULT_CITIES)})."
        ),
    )
    parser.add_argument(
        "--region",
        default=DEFAULT_REGION,
        help=f"Province/region appended to each city query (default: {DEFAULT_REGION}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max number of leads to keep after filtering (top by total_reviews).",
    )
    parser.add_argument(
        "--min-reviews",
        type=int,
        default=5,
        help="Minimum userRatingCount to keep a lead (default: 5).",
    )
    parser.add_argument(
        "--min-rating",
        type=float,
        default=3.0,
        help="Minimum rating to keep a lead (default: 3.0).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help="Max paginated result pages per city (default: 3, ~60 results).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("leads.csv"),
        help="Output CSV path (default: leads.csv).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pull and filter leads, but do not write the CSV.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase log verbosity (-v for INFO, -vv for DEBUG).",
    )
    return parser


def _configure_logging(verbosity: int) -> None:
    level = logging.WARNING
    if verbosity == 1:
        level = logging.INFO
    elif verbosity >= 2:
        level = logging.DEBUG
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _dedupe_by_place_id(
    places_with_city: list[tuple[dict[str, Any], str]],
) -> list[tuple[dict[str, Any], str]]:
    seen: set[str] = set()
    unique: list[tuple[dict[str, Any], str]] = []
    for place, city in places_with_city:
        pid = place.get("id")
        if not pid or pid in seen:
            continue
        seen.add(pid)
        unique.append((place, city))
    return unique


def _print_summary(
    total_fetched: int,
    after_dedupe: int,
    stats: FilterStats,
    written: int,
    output: Path,
    dry_run: bool,
) -> None:
    print()
    print("=" * 50)
    print("Summary")
    print("=" * 50)
    print(f"  Total places fetched     : {total_fetched}")
    print(f"  Unique after dedupe      : {after_dedupe}")
    print(f"  Filtered out (has website): {stats.has_website}")
    print(f"  Filtered out (closed)    : {stats.permanently_closed}")
    print(f"  Filtered out (<min reviews): {stats.too_few_reviews}")
    print(f"  Filtered out (<min rating): {stats.low_rating}")
    print(f"  Kept                     : {stats.kept}")
    if dry_run:
        print(f"  Dry run — CSV not written. Would write {written} rows to {output}.")
    else:
        print(f"  Written to CSV           : {written} rows -> {output}")
    print("=" * 50)


def main(argv: list[str] | None = None) -> int:
    """Run the lead-finder CLI.

    Args:
        argv: Optional argument vector (defaults to :data:`sys.argv`).

    Returns:
        Process exit code.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    try:
        config = load_config()
    except ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    cities = [c.strip() for c in args.cities.split(",") if c.strip()]
    if not cities:
        print("ERROR: --cities must list at least one city.", file=sys.stderr)
        return 2

    client = PlacesClient(api_key=config.google_places_api_key)

    logger.info("Searching %r across %d cities", args.category, len(cities))
    all_places: list[tuple[dict[str, Any], str]] = []
    for city in tqdm(cities, desc="Cities", unit="city"):
        query = f"{args.category} in {city}, {args.region}"
        try:
            results = client.search_text(query, max_pages=args.max_pages)
        except Exception as exc:  # noqa: BLE001 — never crash on a single city failure
            logger.error("Search failed for %s: %s", city, exc)
            continue
        logger.info("  %s: %d raw results", city, len(results))
        for place in results:
            all_places.append((place, city))

    unique = _dedupe_by_place_id(all_places)
    raw_places = [p for p, _ in unique]
    kept, stats = apply_filters(
        raw_places,
        min_reviews=args.min_reviews,
        min_rating=args.min_rating,
    )

    # Re-attach city (lost when we split off for filtering) via place_id lookup.
    city_by_id = {p.get("id"): c for p, c in unique}
    kept.sort(
        key=lambda p: int(p.get("userRatingCount") or 0),
        reverse=True,
    )
    if args.limit is not None:
        kept = kept[: args.limit]

    rows = [
        place_to_row(p, category=args.category, city=city_by_id.get(p.get("id"), ""))
        for p in kept
    ]

    written = 0
    if args.dry_run:
        written = len(rows)
    else:
        written = write_csv(rows, args.output)

    _print_summary(
        total_fetched=len(all_places),
        after_dedupe=len(unique),
        stats=stats,
        written=written,
        output=args.output,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
