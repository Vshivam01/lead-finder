"""Pure predicates and composite filtering for raw Place records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Business status values returned by the Places API (New).
BUSINESS_STATUS_OPERATIONAL = "OPERATIONAL"
BUSINESS_STATUS_CLOSED_TEMPORARILY = "CLOSED_TEMPORARILY"
BUSINESS_STATUS_CLOSED_PERMANENTLY = "CLOSED_PERMANENTLY"


@dataclass
class FilterStats:
    """Counts of places removed by each filter reason.

    Attributes:
        has_website: Removed because a website was listed.
        permanently_closed: Removed because ``businessStatus`` was CLOSED_PERMANENTLY.
        too_few_reviews: Removed because ``userRatingCount`` was below threshold.
        low_rating: Removed because ``rating`` was below threshold.
        kept: Number of places retained after filtering.
    """

    has_website: int = 0
    permanently_closed: int = 0
    too_few_reviews: int = 0
    low_rating: int = 0
    kept: int = 0
    reasons: list[tuple[str, str]] = field(default_factory=list)

    @property
    def total_filtered(self) -> int:
        """Total number of places removed across all reasons."""
        return (
            self.has_website
            + self.permanently_closed
            + self.too_few_reviews
            + self.low_rating
        )


def has_no_website(place: dict[str, Any]) -> bool:
    """Return True if the place has no website URI.

    Args:
        place: Raw place dictionary from the Places API.

    Returns:
        True when ``websiteUri`` is missing, empty, or whitespace only.
    """
    uri = place.get("websiteUri") or ""
    return not uri.strip()


def is_not_permanently_closed(place: dict[str, Any]) -> bool:
    """Return True if the business is not permanently closed.

    Temporarily closed and operational businesses both pass; only
    ``CLOSED_PERMANENTLY`` is rejected. A missing status also passes
    (the API omits the field for some listings).
    """
    status = place.get("businessStatus")
    return status != BUSINESS_STATUS_CLOSED_PERMANENTLY


def meets_review_threshold(place: dict[str, Any], *, minimum: int = 5) -> bool:
    """Return True if the place has at least ``minimum`` user ratings."""
    return int(place.get("userRatingCount") or 0) >= minimum


def meets_rating_threshold(place: dict[str, Any], *, minimum: float = 3.0) -> bool:
    """Return True if the place has rating >= ``minimum``.

    Note:
        A place with fewer than ``minimum`` reviews will typically fail the
        review-count filter first; places without a rating are rejected here
        as a conservative default.
    """
    rating = place.get("rating")
    if rating is None:
        return False
    return float(rating) >= minimum


def apply_filters(
    places: list[dict[str, Any]],
    *,
    min_reviews: int = 5,
    min_rating: float = 3.0,
) -> tuple[list[dict[str, Any]], FilterStats]:
    """Apply all lead-qualification filters to a list of places.

    Filters are applied in this order, short-circuiting on first failure
    so stats reflect the *primary* reason a place was excluded:

    1. Has a website  -> rejected
    2. Permanently closed  -> rejected
    3. Fewer than ``min_reviews`` reviews  -> rejected (dead listings)
    4. Rating below ``min_rating``  -> rejected

    Args:
        places: Raw place dictionaries from the Places API.
        min_reviews: Minimum ``userRatingCount`` to keep.
        min_rating: Minimum ``rating`` to keep.

    Returns:
        Tuple of ``(kept_places, stats)``.
    """
    stats = FilterStats()
    kept: list[dict[str, Any]] = []
    for place in places:
        if not has_no_website(place):
            stats.has_website += 1
            continue
        if not is_not_permanently_closed(place):
            stats.permanently_closed += 1
            continue
        if not meets_review_threshold(place, minimum=min_reviews):
            stats.too_few_reviews += 1
            continue
        if not meets_rating_threshold(place, minimum=min_rating):
            stats.low_rating += 1
            continue
        kept.append(place)
    stats.kept = len(kept)
    return kept, stats
