"""Unit tests for the filters module."""

from __future__ import annotations

from typing import Any

import pytest

from lead_finder.filters import (
    BUSINESS_STATUS_CLOSED_PERMANENTLY,
    BUSINESS_STATUS_CLOSED_TEMPORARILY,
    BUSINESS_STATUS_OPERATIONAL,
    apply_filters,
    has_no_website,
    is_not_permanently_closed,
    meets_rating_threshold,
    meets_review_threshold,
)


def make_place(
    *,
    website: str | None = None,
    status: str | None = BUSINESS_STATUS_OPERATIONAL,
    reviews: int = 50,
    rating: float | None = 4.5,
    place_id: str = "abc",
    name: str = "Test Co",
) -> dict[str, Any]:
    place: dict[str, Any] = {
        "id": place_id,
        "displayName": {"text": name},
        "userRatingCount": reviews,
        "rating": rating,
    }
    if website is not None:
        place["websiteUri"] = website
    if status is not None:
        place["businessStatus"] = status
    return place


class TestHasNoWebsite:
    def test_missing_field_passes(self):
        assert has_no_website(make_place(website=None)) is True

    def test_empty_string_passes(self):
        assert has_no_website(make_place(website="")) is True

    def test_whitespace_only_passes(self):
        assert has_no_website(make_place(website="   ")) is True

    def test_real_url_rejected(self):
        assert has_no_website(make_place(website="https://example.com")) is False


class TestClosedStatus:
    def test_operational_passes(self):
        assert is_not_permanently_closed(make_place(status=BUSINESS_STATUS_OPERATIONAL)) is True

    def test_temporarily_closed_passes(self):
        assert is_not_permanently_closed(make_place(status=BUSINESS_STATUS_CLOSED_TEMPORARILY)) is True

    def test_missing_status_passes(self):
        assert is_not_permanently_closed(make_place(status=None)) is True

    def test_permanently_closed_rejected(self):
        assert is_not_permanently_closed(make_place(status=BUSINESS_STATUS_CLOSED_PERMANENTLY)) is False


class TestReviewThreshold:
    def test_above_threshold(self):
        assert meets_review_threshold(make_place(reviews=10), minimum=5) is True

    def test_exactly_at_threshold(self):
        assert meets_review_threshold(make_place(reviews=5), minimum=5) is True

    def test_below_threshold(self):
        assert meets_review_threshold(make_place(reviews=4), minimum=5) is False

    def test_zero_reviews(self):
        assert meets_review_threshold(make_place(reviews=0), minimum=5) is False

    def test_missing_field_treated_as_zero(self):
        assert meets_review_threshold({}, minimum=5) is False


class TestRatingThreshold:
    def test_above(self):
        assert meets_rating_threshold(make_place(rating=4.0), minimum=3.0) is True

    def test_exactly_at(self):
        assert meets_rating_threshold(make_place(rating=3.0), minimum=3.0) is True

    def test_below(self):
        assert meets_rating_threshold(make_place(rating=2.9), minimum=3.0) is False

    def test_missing_rejected(self):
        assert meets_rating_threshold(make_place(rating=None), minimum=3.0) is False


class TestApplyFilters:
    def test_single_qualifying_lead_kept(self):
        places = [make_place()]
        kept, stats = apply_filters(places)
        assert len(kept) == 1
        assert stats.kept == 1
        assert stats.total_filtered == 0

    def test_website_excluded(self):
        kept, stats = apply_filters([make_place(website="https://x.com")])
        assert kept == []
        assert stats.has_website == 1

    def test_permanently_closed_excluded(self):
        kept, stats = apply_filters(
            [make_place(status=BUSINESS_STATUS_CLOSED_PERMANENTLY)]
        )
        assert kept == []
        assert stats.permanently_closed == 1

    def test_too_few_reviews_excluded(self):
        kept, stats = apply_filters([make_place(reviews=2)], min_reviews=5)
        assert kept == []
        assert stats.too_few_reviews == 1

    def test_low_rating_excluded(self):
        kept, stats = apply_filters([make_place(rating=2.0)], min_rating=3.0)
        assert kept == []
        assert stats.low_rating == 1

    def test_short_circuit_primary_reason(self):
        # A place that fails multiple filters is counted under the FIRST failing reason.
        # Website check runs first, so website-having-and-closed counts as has_website only.
        place = make_place(
            website="https://x.com",
            status=BUSINESS_STATUS_CLOSED_PERMANENTLY,
        )
        kept, stats = apply_filters([place])
        assert kept == []
        assert stats.has_website == 1
        assert stats.permanently_closed == 0

    def test_mixed_batch(self):
        places = [
            make_place(place_id="keep1"),
            make_place(place_id="keep2", reviews=100),
            make_place(place_id="drop1", website="https://x.com"),
            make_place(place_id="drop2", reviews=1),
            make_place(place_id="drop3", rating=1.0),
            make_place(place_id="drop4", status=BUSINESS_STATUS_CLOSED_PERMANENTLY),
        ]
        kept, stats = apply_filters(places, min_reviews=5, min_rating=3.0)
        kept_ids = {p["id"] for p in kept}
        assert kept_ids == {"keep1", "keep2"}
        assert stats.kept == 2
        assert stats.has_website == 1
        assert stats.too_few_reviews == 1
        assert stats.low_rating == 1
        assert stats.permanently_closed == 1
        assert stats.total_filtered == 4
