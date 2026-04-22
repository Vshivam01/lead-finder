"""Thin wrapper around the Google Places API (New) Text Search endpoint."""

from __future__ import annotations

import logging
import time
from typing import Any, Iterator

import requests
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

DEFAULT_FIELD_MASK = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.nationalPhoneNumber",
        "places.websiteUri",
        "places.googleMapsUri",
        "places.rating",
        "places.userRatingCount",
        "places.businessStatus",
        "places.regularOpeningHours.weekdayDescriptions",
        "nextPageToken",
    ]
)


class PlacesAPIError(RuntimeError):
    """Raised when the Places API returns an unrecoverable error."""


class RateLimitError(PlacesAPIError):
    """Raised when the Places API returns HTTP 429 — eligible for retry."""


class PlacesClient:
    """Minimal client for the Google Places API (New) Text Search endpoint.

    The client automatically paginates through results (up to ``max_pages``)
    and retries transient failures with exponential backoff.
    """

    def __init__(
        self,
        api_key: str,
        *,
        field_mask: str = DEFAULT_FIELD_MASK,
        page_delay_seconds: float = 2.0,
        timeout_seconds: float = 30.0,
    ) -> None:
        """Initialize a Places client.

        Args:
            api_key: Google Cloud API key with Places API (New) enabled.
            field_mask: Comma-separated field mask sent to the API.
            page_delay_seconds: Delay between pagination requests; Google
                recommends a short wait before using ``nextPageToken``.
            timeout_seconds: Per-request HTTP timeout.
        """
        self._api_key = api_key
        self._field_mask = field_mask
        self._page_delay = page_delay_seconds
        self._timeout = timeout_seconds
        self._session = requests.Session()

    def search_text(
        self,
        query: str,
        *,
        max_pages: int = 3,
    ) -> list[dict[str, Any]]:
        """Run a Text Search query and return all places across paginated responses.

        Args:
            query: Free-text query, e.g. ``"plumber in Winnipeg, Manitoba"``.
            max_pages: Maximum number of result pages to fetch (~20 per page).

        Returns:
            A list of raw place dictionaries as returned by the API. Empty
            list on unrecoverable errors (already logged).
        """
        results: list[dict[str, Any]] = []
        for page in self._paginate(query, max_pages=max_pages):
            results.extend(page.get("places", []) or [])
        return results

    def _paginate(
        self, query: str, *, max_pages: int
    ) -> Iterator[dict[str, Any]]:
        page_token: str | None = None
        for page_idx in range(max_pages):
            try:
                data = self._request_page(query, page_token)
            except PlacesAPIError as exc:
                logger.error("Places API failed for %r (page %d): %s", query, page_idx, exc)
                return
            yield data
            page_token = data.get("nextPageToken")
            if not page_token:
                return
            time.sleep(self._page_delay)

    @retry(
        reraise=True,
        retry=retry_if_exception_type((RateLimitError, requests.ConnectionError, requests.Timeout)),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(5),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    def _request_page(
        self, query: str, page_token: str | None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"textQuery": query}
        if page_token:
            body["pageToken"] = page_token
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self._api_key,
            "X-Goog-FieldMask": self._field_mask,
        }
        logger.debug("POST %s body=%s", PLACES_TEXT_SEARCH_URL, body)
        resp = self._session.post(
            PLACES_TEXT_SEARCH_URL,
            json=body,
            headers=headers,
            timeout=self._timeout,
        )
        if resp.status_code == 429:
            raise RateLimitError("Places API rate limit hit (HTTP 429)")
        if resp.status_code >= 500:
            # Treat 5xx as transient: tenacity will retry via ConnectionError-like path.
            raise RateLimitError(f"Places API server error (HTTP {resp.status_code})")
        if not resp.ok:
            raise PlacesAPIError(
                f"Places API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )
        return resp.json()
