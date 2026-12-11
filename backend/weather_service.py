
"""
UrbanHeatAI - Weather Service
=============================

Application-level weather service responsible for retrieving live weather
data from the configured external weather provider.

Architecture
------------
Caller
  ↓
WeatherService
  ↓
API Registry
  ↓
API Client
  ↓
Retry Engine
  ↓
Open-Meteo
  ↓
API Transformer
  ↓
Normalized Weather Response

Responsibilities
----------------
- Build weather API requests.
- Validate geographic coordinates.
- Request current weather variables.
- Request hourly forecast variables.
- Normalize external API responses.
- Keep provider-specific details out of higher-level services.

This service does NOT:
- train ML models,
- calculate heat zones,
- calculate risk scores,
- generate recommendations,
- render maps.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final, Mapping

from api_client import APIClient, APIClientError
from api_registry import (
    APIEndpointType,
    APIRegistry,
    get_api_registry,
)
from api_transformer import (
    APITransformer,
    NormalizedLocation,
    NormalizedWeatherCurrent,
    NormalizedWeatherResponse,
    get_api_transformer,
)
from constants import (
    WeatherVariable,
    is_valid_latitude,
    is_valid_longitude,
)
from settings import Settings, get_settings


class WeatherServiceError(Exception):
    """Base exception for weather-service failures."""


class WeatherValidationError(WeatherServiceError):
    """Raised when weather request parameters are invalid."""


class WeatherAPIError(WeatherServiceError):
    """Raised when the external weather API fails."""


class WeatherResponseError(WeatherServiceError):
    """Raised when weather API data cannot be normalized."""


@dataclass(frozen=True, slots=True)
class WeatherRequest:
    """
    Immutable weather request.

    Attributes
    ----------
    latitude:
        Geographic latitude.

    longitude:
        Geographic longitude.

    current:
        Whether current weather should be requested.

    hourly:
        Whether hourly forecast data should be requested.

    forecast_days:
        Number of forecast days requested.
    """

    latitude: float
    longitude: float
    current: bool = True
    hourly: bool = True
    forecast_days: int = 7

    def validate(self) -> None:
        """Validate request parameters."""

        if not is_valid_latitude(self.latitude):
            raise WeatherValidationError(
                f"Invalid latitude: {self.latitude}"
            )

        if not is_valid_longitude(self.longitude):
            raise WeatherValidationError(
                f"Invalid longitude: {self.longitude}"
            )

        if self.forecast_days < 1:
            raise WeatherValidationError(
                "forecast_days must be at least 1."
            )

        if self.forecast_days > 16:
            raise WeatherValidationError(
                "forecast_days cannot exceed 16."
            )

        if not self.current and not self.hourly:
            raise WeatherValidationError(
                "At least one of current or hourly must be enabled."
            )


@dataclass(frozen=True, slots=True)
class WeatherServiceResult:
    """
    Final service-level weather result.

    The normalized API response is preserved together with request metadata.
    """

    latitude: float
    longitude: float
    data: NormalizedWeatherResponse
    provider: str
    endpoint: str


# ---------------------------------------------------------------------------
# Open-Meteo request variables
# ---------------------------------------------------------------------------

CURRENT_WEATHER_VARIABLES: Final[tuple[str, ...]] = (
    WeatherVariable.TEMPERATURE.value,
    WeatherVariable.RELATIVE_HUMIDITY.value,
    WeatherVariable.APPARENT_TEMPERATURE.value,
    WeatherVariable.DEW_POINT.value,
    WeatherVariable.WIND_SPEED.value,
    WeatherVariable.WIND_DIRECTION.value,
    WeatherVariable.WIND_GUSTS.value,
    WeatherVariable.PRECIPITATION.value,
    WeatherVariable.RAIN.value,
    WeatherVariable.SHOWERS.value,
    WeatherVariable.PRECIPITATION_PROBABILITY.value,
    WeatherVariable.SHORTWAVE_RADIATION.value,
    WeatherVariable.DIRECT_RADIATION.value,
    WeatherVariable.DIFFUSE_RADIATION.value,
    WeatherVariable.UV_INDEX.value,
)

HOURLY_WEATHER_VARIABLES: Final[tuple[str, ...]] = (
    WeatherVariable.TEMPERATURE.value,
    WeatherVariable.RELATIVE_HUMIDITY.value,
    WeatherVariable.APPARENT_TEMPERATURE.value,
    WeatherVariable.DEW_POINT.value,
    WeatherVariable.WIND_SPEED.value,
    WeatherVariable.WIND_DIRECTION.value,
    WeatherVariable.WIND_GUSTS.value,
    WeatherVariable.PRECIPITATION.value,
    WeatherVariable.RAIN.value,
    WeatherVariable.SHOWERS.value,
    WeatherVariable.PRECIPITATION_PROBABILITY.value,
    WeatherVariable.SHORTWAVE_RADIATION.value,
    WeatherVariable.DIRECT_RADIATION.value,
    WeatherVariable.DIFFUSE_RADIATION.value,
    WeatherVariable.UV_INDEX.value,
)


class WeatherService:
    """
    Live weather data service.

    A single APIClient is reused for connection pooling and consistent
    timeout/retry behavior.
    """

    def __init__(
        self,
        client: APIClient | None = None,
        registry: APIRegistry | None = None,
        transformer: APITransformer | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client or APIClient(self._settings)
        self._registry = registry or get_api_registry()
        self._transformer = (
            transformer
            or get_api_transformer()
        )

    async def get_weather(
        self,
        latitude: float,
        longitude: float,
        *,
        current: bool = True,
        hourly: bool = True,
        forecast_days: int = 7,
    ) -> WeatherServiceResult:
        """
        Fetch live weather data for a geographic location.

        Parameters
        ----------
        latitude:
            Latitude in decimal degrees.

        longitude:
            Longitude in decimal degrees.

        current:
            Request current weather variables.

        hourly:
            Request hourly weather variables.

        forecast_days:
            Number of forecast days. Open-Meteo supports up to 16 days
            for the forecast endpoint.
        """

        request = WeatherRequest(
            latitude=latitude,
            longitude=longitude,
            current=current,
            hourly=hourly,
            forecast_days=forecast_days,
        )

        request.validate()

        endpoint = self._registry.get_endpoint(
            provider=self._weather_provider,
            endpoint_type=APIEndpointType.FORECAST,
        )

        params = self._build_parameters(request)

        try:
            response = await self._client.get(
                endpoint.url,
                params=params,
            )
        except APIClientError as error:
            try:
                return await self._get_met_norway_weather(request)
            except (APIClientError, WeatherResponseError) as fallback_error:
                raise WeatherAPIError(
                    "Open-Meteo and MET Norway weather providers are "
                    f"unavailable: {fallback_error}"
                ) from fallback_error

        try:
            normalized = self._transformer.transform_weather(
                response.data
            )
        except Exception as error:
            if isinstance(error, WeatherServiceError):
                raise

            raise WeatherResponseError(
                f"Could not normalize weather API response: {error}"
            ) from error

        return WeatherServiceResult(
            latitude=request.latitude,
            longitude=request.longitude,
            data=normalized,
            provider=endpoint.provider.value,
            endpoint=endpoint.url,
        )

    async def _get_met_norway_weather(
        self,
        request: WeatherRequest,
    ) -> WeatherServiceResult:
        """Use MET Norway's public forecast when Open-Meteo is unavailable."""

        endpoint = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
        response = await self._client.get(
            endpoint,
            params={
                "lat": request.latitude,
                "lon": request.longitude,
            },
        )
        try:
            payload = response.data
            properties = payload["properties"]
            timeseries = properties["timeseries"]
            if not isinstance(timeseries, list) or not timeseries:
                raise ValueError("No forecast timeseries was returned.")

            first = timeseries[0]
            instant = first["data"]["instant"]["details"]
            if not isinstance(instant, Mapping):
                raise ValueError("Current weather details are invalid.")

            def number(value: Any) -> float | None:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    return None
                return float(value)

            def hourly_value(
                item: Mapping[str, Any],
                key: str,
                *,
                period: str | None = None,
                factor: float = 1.0,
            ) -> float | None:
                data = item.get("data", {})
                details = data.get("instant", {}).get("details", {})
                value = details.get(key)
                if value is None and period:
                    value = (
                        data.get(period, {})
                        .get("details", {})
                        .get(key)
                    )
                parsed = number(value)
                return parsed * factor if parsed is not None else None

            geometry = payload.get("geometry", {})
            coordinates = geometry.get("coordinates", [])
            latitude = number(coordinates[1]) if len(coordinates) > 1 else None
            longitude = number(coordinates[0]) if coordinates else None
            elevation = number(coordinates[2]) if len(coordinates) > 2 else None

            current = NormalizedWeatherCurrent(
                temperature_c=number(instant.get("air_temperature")),
                relative_humidity_percent=number(instant.get("relative_humidity")),
                apparent_temperature_c=None,
                dew_point_c=None,
                wind_speed_kmh=(
                    number(instant.get("wind_speed")) * 3.6
                    if number(instant.get("wind_speed")) is not None
                    else None
                ),
                wind_direction_degrees=number(instant.get("wind_from_direction")),
                wind_gusts_kmh=None,
                precipitation_mm=hourly_value(
                    first,
                    "precipitation_amount",
                    period="next_1_hours",
                ),
                rain_mm=None,
                showers_mm=None,
                precipitation_probability_percent=None,
                shortwave_radiation_w_m2=None,
                direct_radiation_w_m2=None,
                diffuse_radiation_w_m2=None,
                uv_index=None,
                time=first.get("time"),
            )

            usable_timeseries = timeseries[: request.forecast_days * 24]
            hourly: dict[str, list[Any]] = {
                "time": [item.get("time") for item in usable_timeseries],
                "temperature_2m": [
                    hourly_value(item, "air_temperature")
                    for item in usable_timeseries
                ],
                "relative_humidity_2m": [
                    hourly_value(item, "relative_humidity")
                    for item in usable_timeseries
                ],
                "wind_speed_10m": [
                    hourly_value(item, "wind_speed", factor=3.6)
                    for item in usable_timeseries
                ],
                "wind_direction_10m": [
                    hourly_value(item, "wind_from_direction")
                    for item in usable_timeseries
                ],
                "precipitation": [
                    hourly_value(
                        item,
                        "precipitation_amount",
                        period="next_1_hours",
                    )
                    for item in usable_timeseries
                ],
            }
            if current.temperature_c is None or current.relative_humidity_percent is None:
                raise ValueError("Required temperature or humidity is missing.")

            normalized = NormalizedWeatherResponse(
                location=NormalizedLocation(
                    latitude=latitude if latitude is not None else request.latitude,
                    longitude=longitude if longitude is not None else request.longitude,
                    timezone=None,
                    elevation_m=elevation,
                ),
                current=current if request.current else None,
                hourly=hourly,
                raw_metadata={
                    "provider": "MET Norway Locationforecast",
                    "updated_at": properties.get("meta", {}).get("updated_at"),
                    "forecast_type": "numerical weather forecast",
                },
            )
        except (KeyError, TypeError, ValueError) as error:
            raise WeatherResponseError(
                f"Could not normalize MET Norway weather response: {error}"
            ) from error

        return WeatherServiceResult(
            latitude=request.latitude,
            longitude=request.longitude,
            data=normalized,
            provider="met_norway_locationforecast",
            endpoint=endpoint,
        )

    async def get_current_weather(
        self,
        latitude: float,
        longitude: float,
    ) -> WeatherServiceResult:
        """
        Fetch current weather only.

        Hourly forecast data is not requested in this lightweight operation.
        """

        return await self.get_weather(
            latitude,
            longitude,
            current=True,
            hourly=False,
            forecast_days=1,
        )

    async def get_hourly_forecast(
        self,
        latitude: float,
        longitude: float,
        *,
        forecast_days: int = 7,
    ) -> WeatherServiceResult:
        """
        Fetch hourly weather forecast.
        """

        return await self.get_weather(
            latitude,
            longitude,
            current=False,
            hourly=True,
            forecast_days=forecast_days,
        )

    def _build_parameters(
        self,
        request: WeatherRequest,
    ) -> dict[str, Any]:
        """
        Build Open-Meteo query parameters.

        Provider-specific parameter construction is intentionally isolated
        here rather than being scattered across the application.
        """

        params: dict[str, Any] = {
            "latitude": request.latitude,
            "longitude": request.longitude,
            "timezone": "auto",
            "forecast_days": request.forecast_days,
        }

        if request.current:
            params["current"] = ",".join(
                CURRENT_WEATHER_VARIABLES
            )

        if request.hourly:
            params["hourly"] = ",".join(
                HOURLY_WEATHER_VARIABLES
            )

        return params

    @property
    def _weather_provider(self):
        """Return the configured weather provider enum."""

        from constants import APIProvider

        return APIProvider.OPEN_METEO_WEATHER

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._client.close()

    async def __aenter__(self) -> "WeatherService":
        """Support async context-manager usage."""
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        """Close resources when leaving the context manager."""
        await self.close()


_default_weather_service: WeatherService | None = None


def get_weather_service() -> WeatherService:
    """
    Return the process-wide weather service.

    The service is initialized lazily so importing the backend does not
    immediately perform network activity.
    """

    global _default_weather_service

    if _default_weather_service is None:
        _default_weather_service = WeatherService()

    return _default_weather_service


__all__ = [
    "WeatherService",
    "WeatherServiceError",
    "WeatherValidationError",
    "WeatherAPIError",
    "WeatherResponseError",
    "WeatherRequest",
    "WeatherServiceResult",
    "CURRENT_WEATHER_VARIABLES",
    "HOURLY_WEATHER_VARIABLES",
    "get_weather_service",
]