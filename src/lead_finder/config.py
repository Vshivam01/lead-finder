"""Environment configuration loading and validation."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    """Runtime configuration derived from environment variables.

    Attributes:
        google_places_api_key: API key for the Google Places API (New).
    """

    google_places_api_key: str


def load_config() -> Config:
    """Load configuration from environment, including a local ``.env`` file.

    Returns:
        A populated :class:`Config` instance.

    Raises:
        ConfigError: If ``GOOGLE_PLACES_API_KEY`` is missing or blank.
    """
    load_dotenv()
    api_key = os.getenv("GOOGLE_PLACES_API_KEY", "").strip()
    if not api_key:
        raise ConfigError(
            "GOOGLE_PLACES_API_KEY is not set. Copy .env.example to .env and fill it in."
        )
    return Config(google_places_api_key=api_key)
