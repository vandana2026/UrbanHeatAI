
"""
UrbanHeatAI - Air Quality Service
=================================

Application-level service for retrieving live air-quality information.

Architecture
------------
Caller
  ↓
AirQualityService
  ↓
API Registry
  ↓
API Client
  ↓
Retry Engine
  ↓
Open-Meteo Air Quality API
  ↓
API Transformer
  ↓
Normalized Air Quality Data

Responsibilities
----------------
- Validate geographic coordinates.
- Build air-quality API requests.
- Request current air-quality variables.
- Request hourly air-quality variables.
- Normalize provider responses.
- Keep provider-specific details isolated.

This service does NOT:
- train ML models,
- calculate heat zones,
- make health diagnoses,
- generate recommendations,
- render maps.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from api_client import APIClient, APIClientError
from api_registry import (
    APIEndpointType,
    APIRegistry,
    get_api_registry,
)
from api_transformer import (
    APITransformer,
    NormalizedAirQualityResponse,
    get_api_transformer,
)
from constants import (
    AirQualityVariable,
    APIProvider,
    is_valid_latitude,
    is_valid_longitude,
)
from settings import Settings, get_settings


class AirQualityServiceError(Exception):
    """Base exception for air-quality service failures."""


class AirQualityValidationError(AirQualityServiceError):
    """Raised when air-quality request parameters are invalid."""


class AirQualityAPIError(AirQualityServiceError):
    """Raised when the external air-quality API fails."""


class AirQualityResponseError(AirQualityServiceError):
    """Raised when the API response cannot be normalized."""


@dataclass(frozen=True, slots=True)
class AirQualityRequest:
    """Immutable air-quality request."""

    latitude: float
    longitude: float
    current: bool = True
    hourly: bool = True
    forecast_days: int = 5

    def validate(self) -> None:
        """Validate geographic and forecast parameters."""

        if not is_valid_latitude(self.latitude):
            raise AirQualityValidationError(
                f"Invalid latitude: {self.latitude}"
            )

        if not is_valid_longitude(self.longitude):
            raise AirQualityValidationError(
                f"Invalid longitude: {self.longitude}"
            )

        if self.forecast_days < 1:
            raise AirQualityValidationError(
                "forecast_days must be at least 1."
            )

        if self.forecast_days > 7:
            raise AirQualityValidationError(
                "forecast_days cannot exceed 7."
            )

        if not self.current and not self.hourly:
            raise AirQualityValidationError(
                "At least one of current or hourly must be enabled."
            )


@dataclass(frozen=True, slots=True)
class AirQualityServiceResult:
    """Service-level normalized air-quality result."""

    latitude: float
    longitude: float
    data: NormalizedAirQualityResponse
    provider: str
    endpoint: str


CURRENT_AIR_QUALITY_VARIABLES: Final[tuple[str, ...]] = (
    AirQualityVariable.PM2_5.value,
    AirQualityVariable.PM10.value,
    AirQualityVariable.CARBON_MONOXIDE.value,
    AirQualityVariable.NITROGEN_DIOXIDE.value,
    AirQualityVariable.OZONE.value,
    AirQualityVariable.EUROPEAN_AQI.value,
    AirQualityVariable.US_AQI.value,
)

HOURLY_AIR_QUALITY_VARIABLES: Final[tuple[str, ...]] = (
    AirQualityVariable.PM2_5.value,
    AirQualityVariable.PM10.value,
    AirQualityVariable.CARBON_MONOXIDE.value,
    AirQualityVariable.NITROGEN_DIOXIDE.value,
    AirQualityVariable.OZONE.value,
    AirQualityVariable.EUROPEAN_AQI.value,
    AirQualityVariable.US_AQI.value,
)


class AirQualityService:
    """
    Live air-quality data service.

    The HTTP client is injected optionally so the service remains testable
    without requiring network access in unit tests.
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
        self._transformer = transformer or get_api_transformer()

    async def get_air_quality(
        self,
        latitude: float,
        longitude: float,
        *,
        current: bool = True,
        hourly: bool = True,
        forecast_days: int = 5,
    ) -> AirQualityServiceResult:
        """
        Fetch live air-quality data for a geographic location.
        """

        request = AirQualityRequest(
            latitude=latitude,
            longitude=longitude,
            current=current,
            hourly=hourly,
            forecast_days=forecast_days,
        )

        request.validate()

        endpoint = self._registry.get_endpoint(
            provider=APIProvider.OPEN_METEO_AIR_QUALITY,
            endpoint_type=APIEndpointType.AIR_QUALITY,
        )

        params = self._build_parameters(request)

        try:
            response = await self._client.get(
                endpoint.url,
                params=params,
            )
        except APIClientError as error:
            raise AirQualityAPIError(
                f"Air-quality API request failed: {error}"
            ) from error

        try:
            normalized = self._transformer.transform_air_quality(
                response.data
            )
        except Exception as error:
            raise AirQualityResponseError(
                f"Could not normalize air-quality API response: {error}"
            ) from error

        return AirQualityServiceResult(
            latitude=request.latitude,
            longitude=request.longitude,
            data=normalized,
            provider=endpoint.provider.value,
            endpoint=endpoint.url,
        )

    async def get_current_air_quality(
        self,
        latitude: float,
        longitude: float,
    ) -> AirQualityServiceResult:
        """Fetch only current air-quality conditions."""

        return await self.get_air_quality(
            latitude,
            longitude,
            current=True,
            hourly=False,
            forecast_days=1,
        )

    async def get_hourly_air_quality(
        self,
        latitude: float,
        longitude: float,
        *,
        forecast_days: int = 5,
    ) -> AirQualityServiceResult:
        """Fetch hourly air-quality forecast data."""

        return await self.get_air_quality(
            latitude,
            longitude,
            current=False,
            hourly=True,
            forecast_days=forecast_days,
        )

    def _build_parameters(
        self,
        request: AirQualityRequest,
    ) -> dict[str, Any]:
        """Build Open-Meteo Air Quality API query parameters."""

        params: dict[str, Any] = {
            "latitude": request.latitude,
            "longitude": request.longitude,
            "timezone": "auto",
            "forecast_days": request.forecast_days,
        }

        if request.current:
            params["current"] = ",".join(
                CURRENT_AIR_QUALITY_VARIABLES
            )

        if request.hourly:
            params["hourly"] = ",".join(
                HOURLY_AIR_QUALITY_VARIABLES
            )

        return params

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._client.close()

    async def __aenter__(self) -> "AirQualityService":
        """Enter async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        """Exit async context manager and release resources."""
        await self.close()


_default_air_quality_service: AirQualityService | None = None


def get_air_quality_service() -> AirQualityService:
    """Return the lazily initialized process-wide service."""

    global _default_air_quality_service

    if _default_air_quality_service is None:
        _default_air_quality_service = AirQualityService()

    return _default_air_quality_service


__all__ = [
    "AirQualityService",
    "AirQualityServiceError",
    "AirQualityValidationError",
    "AirQualityAPIError",
    "AirQualityResponseError",
    "AirQualityRequest",
    "AirQualityServiceResult",
    "CURRENT_AIR_QUALITY_VARIABLES",
    "HOURLY_AIR_QUALITY_VARIABLES",
    "get_air_quality_service",
]