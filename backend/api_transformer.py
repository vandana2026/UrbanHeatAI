
"""
UrbanHeatAI - API Response Transformer
======================================

Normalizes external API responses into stable internal structures.

Responsibilities
----------------
- Validate basic API payload shape.
- Normalize weather responses.
- Normalize air-quality responses.
- Normalize timestamps and units.
- Protect the application from provider-specific response structures.
- Provide safe extraction helpers.

This module does NOT:
- perform HTTP requests,
- calculate heat scores,
- classify heat zones,
- make recommendations,
- train ML models.

External API
      ↓
API Client
      ↓
API Transformer
      ↓
Domain Services
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping


class APITransformerError(Exception):
    """Base exception for API transformation failures."""


class InvalidAPIPayloadError(APITransformerError):
    """Raised when an external API payload has an invalid structure."""


class MissingAPIFieldError(APITransformerError):
    """Raised when a required API field is missing."""


class UnsupportedAPIResponseError(APITransformerError):
    """Raised when an API response cannot be normalized."""


@dataclass(frozen=True, slots=True)
class NormalizedWeatherCurrent:
    """Normalized current-weather observation."""

    temperature_c: float | None
    relative_humidity_percent: float | None
    apparent_temperature_c: float | None
    dew_point_c: float | None
    wind_speed_kmh: float | None
    wind_direction_degrees: float | None
    wind_gusts_kmh: float | None
    precipitation_mm: float | None
    rain_mm: float | None
    showers_mm: float | None
    precipitation_probability_percent: float | None
    shortwave_radiation_w_m2: float | None
    direct_radiation_w_m2: float | None
    diffuse_radiation_w_m2: float | None
    uv_index: float | None
    time: str | None


@dataclass(frozen=True, slots=True)
class NormalizedAirQualityCurrent:
    """Normalized current-air-quality observation."""

    pm2_5: float | None
    pm10: float | None
    carbon_monoxide: float | None
    nitrogen_dioxide: float | None
    ozone: float | None
    european_aqi: float | None
    us_aqi: float | None
    time: str | None


@dataclass(frozen=True, slots=True)
class NormalizedLocation:
    """Normalized geographic metadata returned by an API."""

    latitude: float
    longitude: float
    timezone: str | None
    elevation_m: float | None


@dataclass(frozen=True, slots=True)
class NormalizedWeatherResponse:
    """Normalized Open-Meteo weather response."""

    location: NormalizedLocation
    current: NormalizedWeatherCurrent | None
    hourly: Mapping[str, Any]
    raw_metadata: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class NormalizedAirQualityResponse:
    """Normalized Open-Meteo air-quality response."""

    location: NormalizedLocation
    current: NormalizedAirQualityCurrent | None
    hourly: Mapping[str, Any]
    raw_metadata: Mapping[str, Any]


class APITransformer:
    """
    Provider-response normalization layer.

    The transformer currently targets Open-Meteo's response format, but the
    public normalized structures intentionally avoid provider-specific names.
    """

    def transform_weather(
        self,
        payload: Mapping[str, Any],
    ) -> NormalizedWeatherResponse:
        """Transform an Open-Meteo weather payload."""

        self._validate_payload(payload)

        location = self._extract_location(payload)

        current_payload = payload.get("current")

        current = None

        if current_payload is not None:
            if not isinstance(current_payload, Mapping):
                raise InvalidAPIPayloadError(
                    "'current' must be a JSON object."
                )

            current = NormalizedWeatherCurrent(
                temperature_c=self._number(
                    current_payload.get("temperature_2m")
                ),
                relative_humidity_percent=self._number(
                    current_payload.get("relative_humidity_2m")
                ),
                apparent_temperature_c=self._number(
                    current_payload.get("apparent_temperature")
                ),
                dew_point_c=self._number(
                    current_payload.get("dew_point_2m")
                ),
                wind_speed_kmh=self._number(
                    current_payload.get("wind_speed_10m")
                ),
                wind_direction_degrees=self._number(
                    current_payload.get("wind_direction_10m")
                ),
                wind_gusts_kmh=self._number(
                    current_payload.get("wind_gusts_10m")
                ),
                precipitation_mm=self._number(
                    current_payload.get("precipitation")
                ),
                rain_mm=self._number(
                    current_payload.get("rain")
                ),
                showers_mm=self._number(
                    current_payload.get("showers")
                ),
                precipitation_probability_percent=self._number(
                    current_payload.get("precipitation_probability")
                ),
                shortwave_radiation_w_m2=self._number(
                    current_payload.get("shortwave_radiation")
                ),
                direct_radiation_w_m2=self._number(
                    current_payload.get("direct_radiation")
                ),
                diffuse_radiation_w_m2=self._number(
                    current_payload.get("diffuse_radiation")
                ),
                uv_index=self._number(
                    current_payload.get("uv_index")
                ),
                time=self._string_or_none(
                    current_payload.get("time")
                ),
            )

        hourly_payload = payload.get("hourly", {})

        if not isinstance(hourly_payload, Mapping):
            raise InvalidAPIPayloadError(
                "'hourly' must be a JSON object when present."
            )

        metadata = self._extract_metadata(payload)

        return NormalizedWeatherResponse(
            location=location,
            current=current,
            hourly=dict(hourly_payload),
            raw_metadata=metadata,
        )

    def transform_air_quality(
        self,
        payload: Mapping[str, Any],
    ) -> NormalizedAirQualityResponse:
        """Transform an Open-Meteo air-quality payload."""

        self._validate_payload(payload)

        location = self._extract_location(payload)

        current_payload = payload.get("current")

        current = None

        if current_payload is not None:
            if not isinstance(current_payload, Mapping):
                raise InvalidAPIPayloadError(
                    "'current' must be a JSON object."
                )

            current = NormalizedAirQualityCurrent(
                pm2_5=self._number(
                    current_payload.get("pm2_5")
                ),
                pm10=self._number(
                    current_payload.get("pm10")
                ),
                carbon_monoxide=self._number(
                    current_payload.get("carbon_monoxide")
                ),
                nitrogen_dioxide=self._number(
                    current_payload.get("nitrogen_dioxide")
                ),
                ozone=self._number(
                    current_payload.get("ozone")
                ),
                european_aqi=self._number(
                    current_payload.get("european_aqi")
                ),
                us_aqi=self._number(
                    current_payload.get("us_aqi")
                ),
                time=self._string_or_none(
                    current_payload.get("time")
                ),
            )

        hourly_payload = payload.get("hourly", {})

        if not isinstance(hourly_payload, Mapping):
            raise InvalidAPIPayloadError(
                "'hourly' must be a JSON object when present."
            )

        metadata = self._extract_metadata(payload)

        return NormalizedAirQualityResponse(
            location=location,
            current=current,
            hourly=dict(hourly_payload),
            raw_metadata=metadata,
        )

    def extract_hourly_series(
        self,
        payload: Mapping[str, Any],
        variable: str,
    ) -> list[Any]:
        """
        Extract one hourly variable from a normalized or raw API payload.
        """

        self._validate_payload(payload)

        hourly = payload.get("hourly")

        if not isinstance(hourly, Mapping):
            raise MissingAPIFieldError(
                "API response does not contain an 'hourly' object."
            )

        values = hourly.get(variable)

        if values is None:
            return []

        if not isinstance(values, list):
            raise InvalidAPIPayloadError(
                f"Hourly variable '{variable}' must be a list."
            )

        return list(values)

    def extract_current_value(
        self,
        payload: Mapping[str, Any],
        variable: str,
    ) -> Any:
        """Extract a value from the API's current object."""

        self._validate_payload(payload)

        current = payload.get("current")

        if not isinstance(current, Mapping):
            raise MissingAPIFieldError(
                "API response does not contain a valid 'current' object."
            )

        return current.get(variable)

    def normalize_timestamp(
        self,
        value: Any,
    ) -> str | None:
        """
        Normalize a timestamp to an ISO-compatible string.

        API timestamps are kept timezone-aware when timezone information is
        present. Invalid values are rejected instead of silently changed.
        """

        if value is None:
            return None

        if isinstance(value, datetime):
            return value.isoformat()

        if not isinstance(value, str):
            raise InvalidAPIPayloadError(
                "Timestamp must be a string or datetime."
            )

        normalized = value.strip()

        if not normalized:
            return None

        try:
            parsed = datetime.fromisoformat(
                normalized.replace("Z", "+00:00")
            )
        except ValueError as error:
            raise InvalidAPIPayloadError(
                f"Invalid timestamp: {value}"
            ) from error

        return parsed.isoformat()

    def _extract_location(
        self,
        payload: Mapping[str, Any],
    ) -> NormalizedLocation:
        """Extract geographic metadata."""

        latitude = self._number(payload.get("latitude"))
        longitude = self._number(payload.get("longitude"))

        if latitude is None:
            raise MissingAPIFieldError(
                "API response is missing latitude."
            )

        if longitude is None:
            raise MissingAPIFieldError(
                "API response is missing longitude."
            )

        timezone = self._string_or_none(
            payload.get("timezone")
        )

        elevation = self._number(
            payload.get("elevation")
        )

        return NormalizedLocation(
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
            elevation_m=elevation,
        )

    @staticmethod
    def _extract_metadata(
        payload: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        """
        Keep non-domain API metadata that may be useful for diagnostics.
        """

        metadata_keys = (
            "generationtime_ms",
            "utc_offset_seconds",
            "timezone_abbreviation",
        )

        return {
            key: payload[key]
            for key in metadata_keys
            if key in payload
        }

    @staticmethod
    def _validate_payload(
        payload: Mapping[str, Any],
    ) -> None:
        """Validate basic JSON object structure."""

        if not isinstance(payload, Mapping):
            raise InvalidAPIPayloadError(
                "API payload must be a JSON object."
            )

        if not payload:
            raise InvalidAPIPayloadError(
                "API payload cannot be empty."
            )

    @staticmethod
    def _number(
        value: Any,
    ) -> float | None:
        """
        Convert numeric API values safely.

        Boolean values are rejected because bool is a subclass of int in
        Python but should never represent weather measurements.
        """

        if value is None:
            return None

        if isinstance(value, bool):
            raise InvalidAPIPayloadError(
                "Boolean values cannot be used as numeric measurements."
            )

        if isinstance(value, (int, float)):
            return float(value)

        raise InvalidAPIPayloadError(
            f"Expected numeric value, received {type(value).__name__}."
        )

    @staticmethod
    def _string_or_none(
        value: Any,
    ) -> str | None:
        """Convert a value to a clean optional string."""

        if value is None:
            return None

        if not isinstance(value, str):
            raise InvalidAPIPayloadError(
                f"Expected string value, received {type(value).__name__}."
            )

        normalized = value.strip()

        return normalized or None


_default_transformer = APITransformer()


def get_api_transformer() -> APITransformer:
    """Return the process-wide API transformer."""
    return _default_transformer


__all__ = [
    "APITransformer",
    "APITransformerError",
    "InvalidAPIPayloadError",
    "MissingAPIFieldError",
    "UnsupportedAPIResponseError",
    "NormalizedWeatherCurrent",
    "NormalizedAirQualityCurrent",
    "NormalizedLocation",
    "NormalizedWeatherResponse",
    "NormalizedAirQualityResponse",
    "get_api_transformer",
]