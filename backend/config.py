
"""
UrbanHeatAI - Application Configuration
========================================

Provides a clean, immutable-style configuration view on top of the
validated Settings object.

Responsibilities:
- Central configuration access
- Derived configuration values
- Environment-aware behavior
- Safe API endpoint construction
- Configuration validation

No network calls or business logic belong here.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urljoin

from constants import (
    DEFAULT_CACHE_MAX_ENTRIES,
    DEFAULT_CACHE_TTL_SECONDS,
    DEFAULT_FORECAST_HOURS,
    DEFAULT_HTTP_CONNECT_TIMEOUT_SECONDS,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_RADIUS_KM,
    DEFAULT_RETRY_BACKOFF_SECONDS,
    MAX_FORECAST_HOURS,
    MAX_RADIUS_KM,
    MAX_GRID_RESOLUTION_KM,
    MIN_GRID_RESOLUTION_KM,
)
from settings import Settings, get_settings


@dataclass(frozen=True, slots=True)
class AppConfig:
    """
    Normalized application configuration.

    The object is immutable so runtime services cannot accidentally
    modify global configuration.
    """

    app_name: str
    app_version: str
    environment: str
    debug: bool

    api_host: str
    api_port: int

    http_timeout: float
    http_connect_timeout: float
    http_max_connections: int
    http_max_keepalive_connections: int

    max_retries: int
    retry_backoff_factor: float

    cache_enabled: bool
    cache_ttl: int
    cache_max_entries: int

    weather_api_base_url: str
    air_quality_api_base_url: str

    default_radius_km: float
    max_radius_km: float
    spatial_grid_resolution_km: float

    default_forecast_hours: int
    max_forecast_hours: int

    coordinate_decimal_places: int
    api_user_agent: str

    @property
    def is_development(self) -> bool:
        """Whether the application is running in development."""

        return self.environment == "development"

    @property
    def is_testing(self) -> bool:
        """Whether the application is running in testing."""

        return self.environment == "testing"

    @property
    def is_staging(self) -> bool:
        """Whether the application is running in staging."""

        return self.environment == "staging"

    @property
    def is_production(self) -> bool:
        """Whether the application is running in production."""

        return self.environment == "production"

    @property
    def weather_forecast_url(self) -> str:
        """Return the Open-Meteo weather forecast endpoint."""

        return build_url(
            self.weather_api_base_url,
            "/v1/forecast",
        )

    @property
    def air_quality_url(self) -> str:
        """Return the Open-Meteo air-quality endpoint."""

        return build_url(
            self.air_quality_api_base_url,
            "/v1/air-quality",
        )


def build_url(base_url: str, path: str) -> str:
    """
    Safely join an API base URL with an endpoint path.

    Example:
        build_url(
            "https://api.open-meteo.com",
            "/v1/forecast",
        )
        -> https://api.open-meteo.com/v1/forecast
    """

    normalized_base = base_url.strip().rstrip("/") + "/"
    normalized_path = path.strip().lstrip("/")

    return urljoin(normalized_base, normalized_path)


def _validate_config(config: AppConfig) -> None:
    """
    Validate cross-field configuration relationships.

    Individual fields are already validated by Settings.
    This function validates relationships between fields.
    """

    if config.default_radius_km > config.max_radius_km:
        raise ValueError(
            "default_radius_km cannot exceed max_radius_km."
        )

    if config.default_forecast_hours > config.max_forecast_hours:
        raise ValueError(
            "default_forecast_hours cannot exceed max_forecast_hours."
        )

    if config.http_connect_timeout > config.http_timeout:
        raise ValueError(
            "http_connect_timeout cannot exceed http_timeout."
        )

    if config.max_radius_km <= 0:
        raise ValueError(
            "max_radius_km must be greater than zero."
        )

    if not (
        MIN_GRID_RESOLUTION_KM
        <= config.spatial_grid_resolution_km
        <= MAX_GRID_RESOLUTION_KM
    ):
        raise ValueError(
            "spatial_grid_resolution_km is outside the supported range."
        )

    if config.max_forecast_hours > MAX_FORECAST_HOURS:
        raise ValueError(
            "max_forecast_hours exceeds the platform limit."
        )

    if config.max_radius_km > MAX_RADIUS_KM:
        raise ValueError(
            "max_radius_km exceeds the platform limit."
        )

    if config.spatial_grid_resolution_km < MIN_GRID_RESOLUTION_KM:
        raise ValueError(
            "spatial_grid_resolution_km is below the platform limit."
        )

    if config.max_retries < 0:
        raise ValueError(
            "max_retries cannot be negative."
        )

    if config.cache_ttl < 0:
        raise ValueError(
            "cache_ttl cannot be negative."
        )

    if config.cache_max_entries < 1:
        raise ValueError(
            "cache_max_entries must be positive."
        )


def _build_config(settings: Settings) -> AppConfig:
    """
    Convert validated Settings into the application's immutable config.
    """

    config = AppConfig(
        app_name=settings.app_name,
        app_version=settings.app_version,
        environment=settings.environment,
        debug=settings.debug,

        api_host=settings.api_host,
        api_port=settings.api_port,

        http_timeout=settings.http_timeout,
        http_connect_timeout=settings.http_connect_timeout,
        http_max_connections=settings.http_max_connections,
        http_max_keepalive_connections=(
            settings.http_max_keepalive_connections
        ),

        max_retries=settings.max_retries,
        retry_backoff_factor=settings.retry_backoff_factor,

        cache_enabled=settings.cache_enabled,
        cache_ttl=settings.cache_ttl,
        cache_max_entries=settings.cache_max_entries,

        weather_api_base_url=settings.weather_api_base_url,
        air_quality_api_base_url=settings.air_quality_api_base_url,

        default_radius_km=settings.default_radius_km,
        max_radius_km=settings.max_radius_km,
        spatial_grid_resolution_km=settings.spatial_grid_resolution_km,

        default_forecast_hours=settings.default_forecast_hours,
        max_forecast_hours=settings.max_forecast_hours,

        coordinate_decimal_places=settings.coordinate_decimal_places,
        api_user_agent=settings.api_user_agent,
    )

    _validate_config(config)

    return config


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """
    Return the process-wide application configuration.

    Settings are loaded once and converted into one immutable AppConfig.
    """

    return _build_config(get_settings())


# ============================================================================
# SAFE DEFAULT REFERENCE VALUES
# ============================================================================

# These exports are useful for documentation/tests and provide explicit
# platform defaults without duplicating magic numbers elsewhere.

PLATFORM_DEFAULTS = {
    "cache_ttl": DEFAULT_CACHE_TTL_SECONDS,
    "cache_max_entries": DEFAULT_CACHE_MAX_ENTRIES,
    "forecast_hours": DEFAULT_FORECAST_HOURS,
    "http_timeout": DEFAULT_HTTP_TIMEOUT_SECONDS,
    "http_connect_timeout": DEFAULT_HTTP_CONNECT_TIMEOUT_SECONDS,
    "max_retries": DEFAULT_MAX_RETRIES,
    "retry_backoff": DEFAULT_RETRY_BACKOFF_SECONDS,
    "radius_km": DEFAULT_RADIUS_KM,
}


__all__ = [
    "AppConfig",
    "PLATFORM_DEFAULTS",
    "build_url",
    "get_config",
]