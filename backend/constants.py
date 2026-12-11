"""
UrbanHeatAI - Central Constants
================================

This module contains stable enums, thresholds, limits, and shared
constants used throughout the backend.

Design principles:
- Single source of truth
- No API/network/database logic
- Strong typing through enums
- Explicit domain boundaries
- India-wide geographic support
- API-driven architecture
"""

from __future__ import annotations

from enum import StrEnum


# ============================================================================
# APPLICATION DOMAIN
# ============================================================================


class DataSource(StrEnum):
    """Supported external data sources."""

    OPEN_METEO = "open_meteo"


class APIProvider(StrEnum):
    """External API providers used by the platform."""

    OPEN_METEO_WEATHER = "open_meteo_weather"
    OPEN_METEO_AIR_QUALITY = "open_meteo_air_quality"


class APIService(StrEnum):
    """Logical services exposed by external providers."""

    WEATHER = "weather"
    AIR_QUALITY = "air_quality"
    GEOCODING = "geocoding"


# ============================================================================
# HTTP
# ============================================================================


class HTTPMethod(StrEnum):
    """Supported HTTP methods for outbound API requests."""

    GET = "GET"
    POST = "POST"


# HTTP status codes for which retrying can be useful.
#
# 408  -> Request Timeout
# 425  -> Too Early
# 429  -> Too Many Requests
# 500  -> Internal Server Error
# 502  -> Bad Gateway
# 503  -> Service Unavailable
# 504  -> Gateway Timeout
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset(
    {
        408,
        425,
        429,
        500,
        502,
        503,
        504,
    }
)


# ============================================================================
# HEALTH / SYSTEM STATES
# ============================================================================


class HealthState(StrEnum):
    """Health status values returned by system/API health checks."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class CacheStatus(StrEnum):
    """Cache lookup status."""

    HIT = "hit"
    MISS = "miss"
    EXPIRED = "expired"
    DISABLED = "disabled"


# ============================================================================
# HEAT INTELLIGENCE
# ============================================================================


class HeatLevel(StrEnum):
    """Human-readable heat-zone classification."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    EXTREME = "extreme"


class RiskLevel(StrEnum):
    """General environmental risk classification."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    EXTREME = "extreme"


# ============================================================================
# WEATHER VARIABLES
# ============================================================================


class WeatherVariable(StrEnum):
    """Weather variables consumed from weather APIs."""

    TEMPERATURE = "temperature_2m"
    RELATIVE_HUMIDITY = "relative_humidity_2m"
    APPARENT_TEMPERATURE = "apparent_temperature"
    DEW_POINT = "dew_point_2m"

    WIND_SPEED = "wind_speed_10m"
    WIND_DIRECTION = "wind_direction_10m"
    WIND_GUSTS = "wind_gusts_10m"

    PRECIPITATION = "precipitation"
    RAIN = "rain"
    SHOWERS = "showers"
    SNOWFALL = "snowfall"
    SNOW_DEPTH = "snow_depth"

    PRECIPITATION_PROBABILITY = "precipitation_probability"

    SHORTWAVE_RADIATION = "shortwave_radiation"
    DIRECT_RADIATION = "direct_radiation"
    DIFFUSE_RADIATION = "diffuse_radiation"

    UV_INDEX = "uv_index"


# ============================================================================
# AIR QUALITY VARIABLES
# ============================================================================


class AirQualityVariable(StrEnum):
    """Air-quality variables consumed from air-quality APIs."""

    PM2_5 = "pm2_5"
    PM10 = "pm10"

    CARBON_MONOXIDE = "carbon_monoxide"
    NITROGEN_DIOXIDE = "nitrogen_dioxide"
    OZONE = "ozone"

    EUROPEAN_AQI = "european_aqi"
    US_AQI = "us_aqi"


# ============================================================================
# INDIA GEOGRAPHIC BOUNDARIES
# ============================================================================

# Approximate mainland + island bounding box.
#
# These are validation boundaries, not political boundary polygons.
# Exact administrative/geospatial validation will be handled by the
# location/spatial services later.

INDIA_MIN_LATITUDE: float = 6.0
INDIA_MAX_LATITUDE: float = 37.5

INDIA_MIN_LONGITUDE: float = 68.0
INDIA_MAX_LONGITUDE: float = 97.5


# ============================================================================
# SPATIAL CONFIGURATION
# ============================================================================


DEFAULT_RADIUS_KM: float = 20.0
MIN_RADIUS_KM: float = 1.0
MAX_RADIUS_KM: float = 50.0

DEFAULT_GRID_RESOLUTION_KM: float = 1.0

MIN_GRID_RESOLUTION_KM: float = 0.5
MAX_GRID_RESOLUTION_KM: float = 5.0


# Maximum number of spatial points the backend should process in one
# hyperlocal operation by default.
#
# This protects the API from accidental huge spatial requests.
MAX_SPATIAL_POINTS: int = 2500


# ============================================================================
# HEAT THRESHOLDS
# ============================================================================

# These thresholds represent ambient air-temperature bands used by the
# initial heat-zone engine.
#
# IMPORTANT:
# These are NOT medical heat-stress thresholds.
# Actual thermal/health risk will later consider humidity, apparent
# temperature, radiation, wind and air quality.

HEAT_LOW_MAX_C: float = 32.0
HEAT_MODERATE_MAX_C: float = 35.0
HEAT_HIGH_MAX_C: float = 38.0


# ============================================================================
# HEAT INDEX / THERMAL COMFORT
# ============================================================================


# Temperature below which the heat-index calculation is generally
# unnecessary for our initial rule engine.
HEAT_INDEX_MIN_TEMP_C: float = 27.0

# Relative humidity boundaries used by validation.
MIN_RELATIVE_HUMIDITY: float = 0.0
MAX_RELATIVE_HUMIDITY: float = 100.0


# ============================================================================
# WIND
# ============================================================================


MIN_WIND_SPEED_KMH: float = 0.0
MAX_REASONABLE_WIND_SPEED_KMH: float = 250.0


# ============================================================================
# PRECIPITATION
# ============================================================================


MIN_PRECIPITATION_MM: float = 0.0
MAX_REASONABLE_HOURLY_PRECIPITATION_MM: float = 500.0


# ============================================================================
# AIR QUALITY VALIDATION
# ============================================================================


MIN_PM_VALUE: float = 0.0

# Extremely high defensive upper bound.
# Actual risk classification will be handled separately.
MAX_REASONABLE_PM_VALUE: float = 2000.0


# ============================================================================
# API / FORECAST LIMITS
# ============================================================================


DEFAULT_FORECAST_HOURS: int = 24

MIN_FORECAST_HOURS: int = 1
MAX_FORECAST_HOURS: int = 168


# ============================================================================
# CACHE
# ============================================================================


DEFAULT_CACHE_TTL_SECONDS: int = 120
DEFAULT_CACHE_MAX_ENTRIES: int = 1000


# ============================================================================
# API TIMEOUTS
# ============================================================================


DEFAULT_HTTP_TIMEOUT_SECONDS: float = 20.0
DEFAULT_HTTP_CONNECT_TIMEOUT_SECONDS: float = 10.0


# ============================================================================
# RETRY
# ============================================================================


DEFAULT_MAX_RETRIES: int = 3
DEFAULT_RETRY_BACKOFF_SECONDS: float = 0.5


# ============================================================================
# SPATIAL PRECISION
# ============================================================================


# Coordinates are normalized before cache-key generation and spatial
# comparison.
COORDINATE_DECIMAL_PLACES: int = 5


# ============================================================================
# VALIDATION HELPERS
# ============================================================================


def is_valid_latitude(latitude: float) -> bool:
    """Return True when latitude is within the global valid range."""

    return -90.0 <= latitude <= 90.0


def is_valid_longitude(longitude: float) -> bool:
    """Return True when longitude is within the global valid range."""

    return -180.0 <= longitude <= 180.0


def is_within_india_bounds(latitude: float, longitude: float) -> bool:
    """
    Return True when coordinates fall inside the broad India bounding box.

    This is intentionally a bounding-box check only. It does not determine
    whether a point is actually inside India's exact political boundary.
    """

    return (
        INDIA_MIN_LATITUDE <= latitude <= INDIA_MAX_LATITUDE
        and INDIA_MIN_LONGITUDE <= longitude <= INDIA_MAX_LONGITUDE
    )


# ============================================================================
# MODULE EXPORTS
# ============================================================================


__all__ = [
    "DataSource",
    "APIProvider",
    "APIService",
    "HTTPMethod",
    "HealthState",
    "CacheStatus",
    "HeatLevel",
    "RiskLevel",
    "WeatherVariable",
    "AirQualityVariable",
    "RETRYABLE_STATUS_CODES",
    "INDIA_MIN_LATITUDE",
    "INDIA_MAX_LATITUDE",
    "INDIA_MIN_LONGITUDE",
    "INDIA_MAX_LONGITUDE",
    "DEFAULT_RADIUS_KM",
    "MIN_RADIUS_KM",
    "MAX_RADIUS_KM",
    "DEFAULT_GRID_RESOLUTION_KM",
    "MIN_GRID_RESOLUTION_KM",
    "MAX_GRID_RESOLUTION_KM",
    "MAX_SPATIAL_POINTS",
    "HEAT_LOW_MAX_C",
    "HEAT_MODERATE_MAX_C",
    "HEAT_HIGH_MAX_C",
    "HEAT_INDEX_MIN_TEMP_C",
    "MIN_RELATIVE_HUMIDITY",
    "MAX_RELATIVE_HUMIDITY",
    "MIN_WIND_SPEED_KMH",
    "MAX_REASONABLE_WIND_SPEED_KMH",
    "MIN_PRECIPITATION_MM",
    "MAX_REASONABLE_HOURLY_PRECIPITATION_MM",
    "MIN_PM_VALUE",
    "MAX_REASONABLE_PM_VALUE",
    "DEFAULT_FORECAST_HOURS",
    "MIN_FORECAST_HOURS",
    "MAX_FORECAST_HOURS",
    "DEFAULT_CACHE_TTL_SECONDS",
    "DEFAULT_CACHE_MAX_ENTRIES",
    "DEFAULT_HTTP_TIMEOUT_SECONDS",
    "DEFAULT_HTTP_CONNECT_TIMEOUT_SECONDS",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_RETRY_BACKOFF_SECONDS",
    "COORDINATE_DECIMAL_PLACES",
    "is_valid_latitude",
    "is_valid_longitude",
    "is_within_india_bounds",
]