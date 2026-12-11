
"""
UrbanHeatAI - External API Registry
===================================

Central registry for all external API integrations.

Responsibilities
----------------
- Define supported API providers.
- Define API service metadata.
- Store base URLs and endpoint paths.
- Provide a consistent lookup mechanism.
- Keep external integration configuration out of business services.

This module does NOT perform network requests.
Actual HTTP communication is handled by api_client.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from typing import Final

from constants import APIProvider, APIService
from settings import Settings, get_settings


class APIRegistryError(Exception):
    """Base exception for API registry failures."""


class APIProviderNotFoundError(APIRegistryError):
    """Raised when a requested API provider is not registered."""


class APIServiceNotFoundError(APIRegistryError):
    """Raised when a requested API service is not registered."""


class APIConfigurationError(APIRegistryError):
    """Raised when an API configuration is invalid."""


class APIEndpointType(StrEnum):
    """Supported endpoint categories."""

    FORECAST = "forecast"
    AIR_QUALITY = "air_quality"
    GEOCODING = "geocoding"
    REVERSE_GEOCODING = "reverse_geocoding"


@dataclass(frozen=True, slots=True)
class APIEndpoint:
    """
    Describes one external API endpoint.

    Attributes
    ----------
    provider:
        Registered external provider.

    service:
        Internal service category.

    endpoint_type:
        Functional purpose of the endpoint.

    base_url:
        API host/base URL.

    path:
        Relative endpoint path.

    requires_api_key:
        Whether the endpoint requires authentication.
    """

    provider: APIProvider
    service: APIService
    endpoint_type: APIEndpointType
    base_url: str
    path: str
    requires_api_key: bool = False

    def __post_init__(self) -> None:
        if not self.base_url:
            raise APIConfigurationError(
                "API endpoint base_url cannot be empty."
            )

        if not self.path:
            raise APIConfigurationError(
                "API endpoint path cannot be empty."
            )

        if not self.base_url.startswith(("http://", "https://")):
            raise APIConfigurationError(
                f"Invalid API base URL: {self.base_url}"
            )

    @property
    def normalized_base_url(self) -> str:
        """Return base URL without a trailing slash."""
        return self.base_url.rstrip("/")

    @property
    def normalized_path(self) -> str:
        """Return endpoint path with exactly one leading slash."""
        return "/" + self.path.lstrip("/")

    @property
    def url(self) -> str:
        """Return the complete endpoint URL."""
        return f"{self.normalized_base_url}{self.normalized_path}"


@dataclass(frozen=True, slots=True)
class APIProviderConfig:
    """
    Configuration describing one external API provider.
    """

    provider: APIProvider
    display_name: str
    base_url: str
    enabled: bool = True
    requires_api_key: bool = False

    def __post_init__(self) -> None:
        if not self.display_name.strip():
            raise APIConfigurationError(
                "API provider display_name cannot be empty."
            )

        if not self.base_url.startswith(("http://", "https://")):
            raise APIConfigurationError(
                f"Invalid provider base URL: {self.base_url}"
            )

    @property
    def normalized_base_url(self) -> str:
        """Return normalized provider base URL."""
        return self.base_url.rstrip("/")


class APIRegistry:
    """
    Immutable-style registry for configured external APIs.

    The registry is intentionally separate from APIClient so that:

    - registry = WHAT API exists and WHERE it lives
    - client = HOW HTTP communication happens
    - services = WHAT the application does with the data
    """

    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self._providers: dict[APIProvider, APIProviderConfig] = {}
        self._endpoints: dict[
            tuple[APIProvider, APIEndpointType],
            APIEndpoint,
        ] = {}

        self._register_default_providers()
        self._register_default_endpoints()

        self._validate_registry()

    def _register_default_providers(self) -> None:
        """Register all supported external API providers."""

        self.register_provider(
            APIProviderConfig(
                provider=APIProvider.OPEN_METEO_WEATHER,
                display_name="Open-Meteo Weather API",
                base_url=self.settings.weather_api_base_url,
                enabled=True,
                requires_api_key=False,
            )
        )

        self.register_provider(
            APIProviderConfig(
                provider=APIProvider.OPEN_METEO_AIR_QUALITY,
                display_name="Open-Meteo Air Quality API",
                base_url=self.settings.air_quality_api_base_url,
                enabled=True,
                requires_api_key=False,
            )
        )

    def _register_default_endpoints(self) -> None:
        """Register all application endpoints."""

        self.register_endpoint(
            APIEndpoint(
                provider=APIProvider.OPEN_METEO_WEATHER,
                service=APIService.WEATHER,
                endpoint_type=APIEndpointType.FORECAST,
                base_url=self.settings.weather_api_base_url,
                path="/v1/forecast",
                requires_api_key=False,
            )
        )

        self.register_endpoint(
            APIEndpoint(
                provider=APIProvider.OPEN_METEO_AIR_QUALITY,
                service=APIService.AIR_QUALITY,
                endpoint_type=APIEndpointType.AIR_QUALITY,
                base_url=self.settings.air_quality_api_base_url,
                path="/v1/air-quality",
                requires_api_key=False,
            )
        )

    def register_provider(
        self,
        provider: APIProviderConfig,
    ) -> None:
        """
        Register or replace an API provider.

        Duplicate registration is allowed intentionally so configuration
        can be constructed programmatically during testing.
        """
        self._providers[provider.provider] = provider

    def register_endpoint(
        self,
        endpoint: APIEndpoint,
    ) -> None:
        """
        Register or replace an API endpoint.
        """

        key = (
            endpoint.provider,
            endpoint.endpoint_type,
        )

        if endpoint.provider not in self._providers:
            raise APIProviderNotFoundError(
                (
                    f"Cannot register endpoint because provider "
                    f"'{endpoint.provider}' is not registered."
                )
            )

        self._endpoints[key] = endpoint

    def get_provider(
        self,
        provider: APIProvider,
    ) -> APIProviderConfig:
        """
        Retrieve provider configuration.
        """

        try:
            config = self._providers[provider]
        except KeyError as error:
            raise APIProviderNotFoundError(
                f"API provider '{provider}' is not registered."
            ) from error

        if not config.enabled:
            raise APIProviderNotFoundError(
                f"API provider '{provider}' is disabled."
            )

        return config

    def get_endpoint(
        self,
        provider: APIProvider,
        endpoint_type: APIEndpointType,
    ) -> APIEndpoint:
        """
        Retrieve a registered endpoint.
        """

        try:
            endpoint = self._endpoints[
                (provider, endpoint_type)
            ]
        except KeyError as error:
            raise APIServiceNotFoundError(
                (
                    f"Endpoint '{endpoint_type}' for provider "
                    f"'{provider}' is not registered."
                )
            ) from error

        provider_config = self.get_provider(provider)

        if provider_config.requires_api_key and not endpoint.requires_api_key:
            raise APIConfigurationError(
                (
                    f"Provider '{provider}' requires an API key, "
                    "but its endpoint is configured without one."
                )
            )

        return endpoint

    def list_providers(self) -> tuple[APIProviderConfig, ...]:
        """Return all registered providers."""
        return tuple(self._providers.values())

    def list_endpoints(self) -> tuple[APIEndpoint, ...]:
        """Return all registered endpoints."""
        return tuple(self._endpoints.values())

    def is_provider_available(
        self,
        provider: APIProvider,
    ) -> bool:
        """Return whether a provider is registered and enabled."""
        config = self._providers.get(provider)
        return config is not None and config.enabled

    def _validate_registry(self) -> None:
        """
        Validate internal consistency of the complete registry.
        """

        if not self._providers:
            raise APIConfigurationError(
                "API registry contains no providers."
            )

        if not self._endpoints:
            raise APIConfigurationError(
                "API registry contains no endpoints."
            )

        for endpoint in self._endpoints.values():
            if endpoint.provider not in self._providers:
                raise APIConfigurationError(
                    (
                        f"Endpoint '{endpoint.endpoint_type}' references "
                        f"unknown provider '{endpoint.provider}'."
                    )
                )

            provider = self._providers[endpoint.provider]

            if endpoint.base_url.rstrip("/") != (
                provider.base_url.rstrip("/")
            ):
                raise APIConfigurationError(
                    (
                        f"Endpoint '{endpoint.endpoint_type}' base URL "
                        "does not match its provider configuration."
                    )
                )


@lru_cache(maxsize=1)
def get_api_registry() -> APIRegistry:
    """
    Return the application-wide API registry singleton.

    Caching prevents every service from constructing a separate registry.
    """
    return APIRegistry(get_settings())


# ---------------------------------------------------------------------------
# Stable endpoint aliases
# ---------------------------------------------------------------------------

OPEN_METEO_WEATHER_FORECAST_ENDPOINT: Final[
    APIEndpointType
] = APIEndpointType.FORECAST

OPEN_METEO_AIR_QUALITY_ENDPOINT: Final[
    APIEndpointType
] = APIEndpointType.AIR_QUALITY


__all__ = [
    "APIRegistry",
    "APIRegistryError",
    "APIProviderNotFoundError",
    "APIServiceNotFoundError",
    "APIConfigurationError",
    "APIEndpointType",
    "APIEndpoint",
    "APIProviderConfig",
    "OPEN_METEO_WEATHER_FORECAST_ENDPOINT",
    "OPEN_METEO_AIR_QUALITY_ENDPOINT",
    "get_api_registry",
]