
"""
UrbanHeatAI - Forecast Service
==============================

Dedicated forecast orchestration layer.

Purpose
-------
The WeatherService is responsible for communicating with the weather
provider. This service focuses specifically on forecast-oriented operations
that the rest of UrbanHeatAI can consume.

Architecture
------------

Caller / FastAPI
       ↓
ForecastService
       ↓
WeatherService
       ↓
API Client
       ↓
Retry Engine
       ↓
Open-Meteo
       ↓
API Transformer
       ↓
Normalized Forecast Data

Important
---------
This is an API-driven forecasting system.

It does NOT train a machine-learning model and does NOT require a
historical dataset.

Forecast values originate from the configured weather API. UrbanHeatAI
can later apply its own heat-zone, risk, trend, anomaly, and scenario
logic on top of this data.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from api_transformer import NormalizedWeatherResponse
from constants import (
    DEFAULT_FORECAST_HOURS,
    MAX_FORECAST_HOURS,
    MIN_FORECAST_HOURS,
    is_valid_latitude,
    is_valid_longitude,
)
from weather_service import (
    WeatherAPIError,
    WeatherResponseError,
    WeatherService,
    WeatherValidationError,
    get_weather_service,
)


class ForecastServiceError(Exception):
    """Base exception for forecast-service failures."""


class ForecastValidationError(ForecastServiceError):
    """Raised when forecast parameters are invalid."""


class ForecastAPIError(ForecastServiceError):
    """Raised when the upstream forecast API fails."""


class ForecastDataError(ForecastServiceError):
    """Raised when forecast data cannot be interpreted."""


@dataclass(frozen=True, slots=True)
class ForecastRequest:
    """Immutable forecast request."""

    latitude: float
    longitude: float
    hours: int = DEFAULT_FORECAST_HOURS

    def validate(self) -> None:
        """Validate forecast request parameters."""

        if not is_valid_latitude(self.latitude):
            raise ForecastValidationError(
                f"Invalid latitude: {self.latitude}"
            )

        if not is_valid_longitude(self.longitude):
            raise ForecastValidationError(
                f"Invalid longitude: {self.longitude}"
            )

        if not (
            MIN_FORECAST_HOURS
            <= self.hours
            <= MAX_FORECAST_HOURS
        ):
            raise ForecastValidationError(
                "hours must be between "
                f"{MIN_FORECAST_HOURS} and "
                f"{MAX_FORECAST_HOURS}."
            )


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    """
    Single normalized hourly forecast observation.

    Values are optional because upstream APIs may occasionally omit a
    measurement.
    """

    time: str

    temperature_c: float | None
    apparent_temperature_c: float | None
    relative_humidity_percent: float | None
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


@dataclass(frozen=True, slots=True)
class ForecastResult:
    """Complete forecast-service response."""

    latitude: float
    longitude: float
    hours_requested: int
    points: tuple[ForecastPoint, ...]
    source: str
    timezone: str | None


# ---------------------------------------------------------------------------
# Provider-independent variable names.
# ---------------------------------------------------------------------------

TIME_VARIABLE: Final[str] = "time"
TEMPERATURE_VARIABLE: Final[str] = "temperature_2m"
APPARENT_TEMPERATURE_VARIABLE: Final[str] = "apparent_temperature"
HUMIDITY_VARIABLE: Final[str] = "relative_humidity_2m"
DEW_POINT_VARIABLE: Final[str] = "dew_point_2m"
WIND_SPEED_VARIABLE: Final[str] = "wind_speed_10m"
WIND_DIRECTION_VARIABLE: Final[str] = "wind_direction_10m"
WIND_GUST_VARIABLE: Final[str] = "wind_gusts_10m"
PRECIPITATION_VARIABLE: Final[str] = "precipitation"
RAIN_VARIABLE: Final[str] = "rain"
SHOWERS_VARIABLE: Final[str] = "showers"
PRECIPITATION_PROBABILITY_VARIABLE: Final[str] = (
    "precipitation_probability"
)
SHORTWAVE_RADIATION_VARIABLE: Final[str] = (
    "shortwave_radiation"
)
DIRECT_RADIATION_VARIABLE: Final[str] = "direct_radiation"
DIFFUSE_RADIATION_VARIABLE: Final[str] = "diffuse_radiation"
UV_INDEX_VARIABLE: Final[str] = "uv_index"


class ForecastService:
    """
    Forecast orchestration service.

    It deliberately depends on WeatherService rather than making HTTP
    requests directly. This keeps networking, retries, and provider
    configuration centralized.
    """

    def __init__(
        self,
        weather_service: WeatherService | None = None,
    ) -> None:
        self._weather_service = (
            weather_service
            or get_weather_service()
        )

    async def get_forecast(
        self,
        latitude: float,
        longitude: float,
        *,
        hours: int = DEFAULT_FORECAST_HOURS,
    ) -> ForecastResult:
        """
        Return an hourly forecast for the requested location.

        Parameters
        ----------
        latitude:
            Latitude in decimal degrees.

        longitude:
            Longitude in decimal degrees.

        hours:
            Number of hourly observations requested.
        """

        request = ForecastRequest(
            latitude=latitude,
            longitude=longitude,
            hours=hours,
        )

        request.validate()

        try:
            weather_result = (
                await self._weather_service.get_hourly_forecast(
                    latitude,
                    longitude,
                    forecast_days=self._calculate_forecast_days(
                        hours
                    ),
                )
            )
        except WeatherValidationError as error:
            raise ForecastValidationError(
                str(error)
            ) from error
        except WeatherAPIError as error:
            raise ForecastAPIError(
                str(error)
            ) from error
        except WeatherResponseError as error:
            raise ForecastDataError(
                str(error)
            ) from error

        return self._build_forecast_result(
            weather_result.data,
            latitude=latitude,
            longitude=longitude,
            hours=hours,
            source=weather_result.provider,
        )

    async def get_next_hours(
        self,
        latitude: float,
        longitude: float,
        *,
        hours: int = 24,
    ) -> ForecastResult:
        """Convenience method for the next N hours."""

        return await self.get_forecast(
            latitude,
            longitude,
            hours=hours,
        )

    async def get_next_24_hours(
        self,
        latitude: float,
        longitude: float,
    ) -> ForecastResult:
        """Return the next 24 hourly observations."""

        return await self.get_forecast(
            latitude,
            longitude,
            hours=24,
        )

    async def get_next_12_hours(
        self,
        latitude: float,
        longitude: float,
    ) -> ForecastResult:
        """Return the next 12 hourly observations."""

        return await self.get_forecast(
            latitude,
            longitude,
            hours=12,
        )

    async def get_next_6_hours(
        self,
        latitude: float,
        longitude: float,
    ) -> ForecastResult:
        """Return the next 6 hourly observations."""

        return await self.get_forecast(
            latitude,
            longitude,
            hours=6,
        )

    @staticmethod
    def _calculate_forecast_days(hours: int) -> int:
        """
        Convert requested hours into the minimum number of provider
        forecast days needed.

        A small safety margin is intentionally used because the current
        hour may already be partially elapsed.
        """

        return max(1, min(16, (hours + 23) // 24))

    def _build_forecast_result(
        self,
        response: NormalizedWeatherResponse,
        *,
        latitude: float,
        longitude: float,
        hours: int,
        source: str = "open_meteo",
    ) -> ForecastResult:
        """Convert normalized hourly API arrays into typed points."""

        hourly = response.hourly

        times = self._extract_list(
            hourly,
            TIME_VARIABLE,
        )

        if not times:
            raise ForecastDataError(
                "Forecast response does not contain hourly time data."
            )

        points: list[ForecastPoint] = []

        available_count = len(times)
        target_count = min(hours, available_count)

        for index in range(target_count):
            timestamp = self._normalize_forecast_time(
                times[index]
            )

            point = ForecastPoint(
                time=timestamp,
                temperature_c=self._value(
                    hourly,
                    TEMPERATURE_VARIABLE,
                    index,
                ),
                apparent_temperature_c=self._value(
                    hourly,
                    APPARENT_TEMPERATURE_VARIABLE,
                    index,
                ),
                relative_humidity_percent=self._value(
                    hourly,
                    HUMIDITY_VARIABLE,
                    index,
                ),
                dew_point_c=self._value(
                    hourly,
                    DEW_POINT_VARIABLE,
                    index,
                ),
                wind_speed_kmh=self._value(
                    hourly,
                    WIND_SPEED_VARIABLE,
                    index,
                ),
                wind_direction_degrees=self._value(
                    hourly,
                    WIND_DIRECTION_VARIABLE,
                    index,
                ),
                wind_gusts_kmh=self._value(
                    hourly,
                    WIND_GUST_VARIABLE,
                    index,
                ),
                precipitation_mm=self._value(
                    hourly,
                    PRECIPITATION_VARIABLE,
                    index,
                ),
                rain_mm=self._value(
                    hourly,
                    RAIN_VARIABLE,
                    index,
                ),
                showers_mm=self._value(
                    hourly,
                    SHOWERS_VARIABLE,
                    index,
                ),
                precipitation_probability_percent=self._value(
                    hourly,
                    PRECIPITATION_PROBABILITY_VARIABLE,
                    index,
                ),
                shortwave_radiation_w_m2=self._value(
                    hourly,
                    SHORTWAVE_RADIATION_VARIABLE,
                    index,
                ),
                direct_radiation_w_m2=self._value(
                    hourly,
                    DIRECT_RADIATION_VARIABLE,
                    index,
                ),
                diffuse_radiation_w_m2=self._value(
                    hourly,
                    DIFFUSE_RADIATION_VARIABLE,
                    index,
                ),
                uv_index=self._value(
                    hourly,
                    UV_INDEX_VARIABLE,
                    index,
                ),
            )

            points.append(point)

        if not points:
            raise ForecastDataError(
                "Forecast API returned no usable hourly observations."
            )

        return ForecastResult(
            latitude=latitude,
            longitude=longitude,
            hours_requested=hours,
            points=tuple(points),
            source=source,
            timezone=response.location.timezone,
        )

    @staticmethod
    def _extract_list(
        hourly: Any,
        variable: str,
    ) -> list[Any]:
        """Safely extract an hourly list."""

        value = hourly.get(variable)

        if value is None:
            return []

        if not isinstance(value, list):
            raise ForecastDataError(
                f"Hourly variable '{variable}' must be a list."
            )

        return value

    def _value(
        self,
        hourly: Any,
        variable: str,
        index: int,
    ) -> float | None:
        """
        Safely retrieve one hourly value.

        Missing arrays or short arrays produce None instead of causing
        the complete forecast request to fail.
        """

        values = self._extract_list(
            hourly,
            variable,
        )

        if index >= len(values):
            return None

        value = values[index]

        if value is None:
            return None

        if isinstance(value, bool):
            raise ForecastDataError(
                f"Invalid boolean value in '{variable}'."
            )

        if isinstance(value, (int, float)):
            return float(value)

        raise ForecastDataError(
            f"Invalid value in '{variable}' at index {index}."
        )

    @staticmethod
    def _normalize_forecast_time(
        value: Any,
    ) -> str:
        """Normalize provider timestamp into an ISO-compatible string."""

        if isinstance(value, datetime):
            return value.isoformat()

        if not isinstance(value, str):
            raise ForecastDataError(
                "Forecast timestamp must be a string."
            )

        normalized = value.strip()

        if not normalized:
            raise ForecastDataError(
                "Forecast timestamp cannot be empty."
            )

        try:
            parsed = datetime.fromisoformat(
                normalized.replace("Z", "+00:00")
            )
        except ValueError as error:
            raise ForecastDataError(
                f"Invalid forecast timestamp: {value}"
            ) from error

        return parsed.isoformat()

    async def close(self) -> None:
        """Release the underlying weather-service resources."""

        await self._weather_service.close()

    async def __aenter__(self) -> "ForecastService":
        """Enter async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        """Exit async context manager."""
        await self.close()


_default_forecast_service: ForecastService | None = None


def get_forecast_service() -> ForecastService:
    """Return the lazily initialized process-wide forecast service."""

    global _default_forecast_service

    if _default_forecast_service is None:
        _default_forecast_service = ForecastService()

    return _default_forecast_service


__all__ = [
    "ForecastService",
    "ForecastServiceError",
    "ForecastValidationError",
    "ForecastAPIError",
    "ForecastDataError",
    "ForecastRequest",
    "ForecastPoint",
    "ForecastResult",
    "get_forecast_service",
]