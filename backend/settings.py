
"""
UrbanHeatAI - Application Settings
===================================

Centralized, validated runtime configuration for the backend.

Configuration sources:
1. Environment variables
2. Optional .env file
3. Safe application defaults

This module contains configuration only.
It does not perform API calls, database operations, or business logic.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central application configuration.

    Environment variables are case-insensitive and can override the
    defaults defined here.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ========================================================================
    # APPLICATION
    # ========================================================================

    app_name: str = "UrbanHeatAI"

    app_version: str = "1.0.0"

    environment: str = "development"

    debug: bool = False

    # ========================================================================
    # SERVER
    # ========================================================================

    api_host: str = "127.0.0.1"

    api_port: int = 8000

    # ========================================================================
    # HTTP CLIENT
    # ========================================================================

    http_timeout: float = Field(
        default=20.0,
        gt=0,
        le=120,
    )

    http_connect_timeout: float = Field(
        default=10.0,
        gt=0,
        le=60,
    )

    http_max_connections: int = Field(
        default=50,
        ge=1,
        le=500,
    )

    http_max_keepalive_connections: int = Field(
        default=20,
        ge=1,
        le=200,
    )

    # ========================================================================
    # RETRY
    # ========================================================================

    max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
    )

    retry_backoff_factor: float = Field(
        default=0.5,
        ge=0,
        le=30,
    )

    # ========================================================================
    # CACHE
    # ========================================================================

    cache_enabled: bool = True

    cache_ttl: int = Field(
        default=120,
        ge=0,
        le=86400,
    )

    cache_max_entries: int = Field(
        default=1000,
        ge=10,
        le=100000,
    )

    # ========================================================================
    # EXTERNAL API BASE URLS
    # ========================================================================

    weather_api_base_url: str = (
        "https://api.open-meteo.com"
    )

    air_quality_api_base_url: str = (
        "https://air-quality-api.open-meteo.com"
    )

    openstreetmap_nominatim_base_url: str = (
        "https://nominatim.openstreetmap.org"
    )

    # ========================================================================
    # SPATIAL CONFIGURATION
    # ========================================================================

    default_radius_km: float = Field(
        default=20.0,
        gt=0,
        le=50,
    )

    max_radius_km: float = Field(
        default=50.0,
        gt=0,
        le=100,
    )

    spatial_grid_resolution_km: float = Field(
        default=1.0,
        gt=0,
        le=10,
    )

    # ========================================================================
    # FORECAST CONFIGURATION
    # ========================================================================

    default_forecast_hours: int = Field(
        default=24,
        ge=1,
        le=168,
    )

    max_forecast_hours: int = Field(
        default=168,
        ge=1,
        le=168,
    )

    # ========================================================================
    # LOCATION / COORDINATE PRECISION
    # ========================================================================

    coordinate_decimal_places: int = Field(
        default=5,
        ge=2,
        le=8,
    )

    # ========================================================================
    # API REQUEST BEHAVIOR
    # ========================================================================

    api_user_agent: str = (
        "UrbanHeatAI/1.0 "
        "(India-wide Urban Micro-Climate Intelligence Platform)"
    )

    # ========================================================================
    # VALIDATORS
    # ========================================================================

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        """Validate and normalize the application environment."""

        normalized = value.strip().lower()

        allowed = {
            "development",
            "testing",
            "staging",
            "production",
        }

        if normalized not in allowed:
            raise ValueError(
                "environment must be one of: "
                "development, testing, staging, production"
            )

        return normalized

    @field_validator("weather_api_base_url", "air_quality_api_base_url")
    @classmethod
    def validate_api_url(cls, value: str) -> str:
        """Validate external API base URLs."""

        normalized = value.strip().rstrip("/")

        if not normalized.startswith(("http://", "https://")):
            raise ValueError(
                "API base URL must start with http:// or https://"
            )

        return normalized

    @field_validator("api_host")
    @classmethod
    def validate_api_host(cls, value: str) -> str:
        """Validate the configured server host."""

        normalized = value.strip()

        if not normalized:
            raise ValueError("api_host cannot be empty")

        return normalized

    @field_validator("max_radius_km")
    @classmethod
    def validate_max_radius(
        cls,
        value: float,
    ) -> float:
        """Ensure the maximum radius is meaningful."""

        if value <= 0:
            raise ValueError("max_radius_km must be greater than zero")

        return value

    @field_validator("max_forecast_hours")
    @classmethod
    def validate_max_forecast_hours(
        cls,
        value: int,
    ) -> int:
        """Ensure forecast horizon is positive."""

        if value < 1:
            raise ValueError(
                "max_forecast_hours must be at least 1"
            )

        return value


# ============================================================================
# SETTINGS SINGLETON
# ============================================================================


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the application-wide Settings instance.

    lru_cache ensures that configuration is loaded once per process
    instead of creating a new Settings object for every request.
    """

    return Settings()


__all__ = [
    "Settings",
    "get_settings",
]