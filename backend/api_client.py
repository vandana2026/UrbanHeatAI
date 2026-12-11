
"""
UrbanHeatAI - Central Async API Client
=======================================

Production-oriented HTTP client used by UrbanHeatAI services to communicate
with external APIs.

Responsibilities
----------------
- Async HTTP communication using httpx
- Connection pooling
- Request timeout management
- Retry integration
- Standard User-Agent
- HTTP status validation
- JSON response handling
- Clean custom exceptions
- Request/response metadata
- Safe URL construction
- Explicit resource lifecycle

Architecture
------------
Service Layer
      ↓
API Client
      ↓
Retry Engine
      ↓
External API

This module intentionally contains no domain-specific weather, air-quality,
heat-zone, or business logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urljoin

import httpx

from api_retry import RetryConfig, execute_with_retry
from settings import Settings, get_settings


class APIClientError(Exception):
    """Base exception for API client failures."""


class APIConnectionError(APIClientError):
    """Raised when an external API cannot be reached."""


class APITimeoutError(APIClientError):
    """Raised when an external API request times out."""


class APIHTTPError(APIClientError):
    """Raised when an external API returns an unsuccessful HTTP status."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        url: str,
        response_body: str | None = None,
    ) -> None:
        super().__init__(message)

        self.status_code = status_code
        self.url = url
        self.response_body = response_body


class APIResponseError(APIClientError):
    """Raised when an API response cannot be interpreted as expected."""


@dataclass(frozen=True, slots=True)
class APIResponse:
    """
    Standardized response returned by the API client.

    Attributes
    ----------
    status_code:
        HTTP status returned by the external API.

    url:
        Final request URL.

    headers:
        Response headers.

    data:
        Parsed JSON payload.

    elapsed_seconds:
        Total request duration in seconds.
    """

    status_code: int
    url: str
    headers: Mapping[str, str]
    data: Any
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class APIRequest:
    """
    Immutable representation of an outgoing API request.
    """

    method: str
    url: str
    params: Mapping[str, Any] | None = None
    headers: Mapping[str, str] | None = None


class APIClient:
    """
    Central asynchronous HTTP client.

    The client owns one reusable httpx.AsyncClient instance so multiple API
    calls can share TCP connections through connection pooling.
    """

    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        timeout = httpx.Timeout(
            timeout=self.settings.http_timeout,
            connect=self.settings.http_connect_timeout,
        )

        limits = httpx.Limits(
            max_connections=self.settings.http_max_connections,
            max_keepalive_connections=(
                self.settings.http_max_keepalive_connections
            ),
        )

        self._client = httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            headers={
                "User-Agent": self.settings.api_user_agent,
                "Accept": "application/json",
            },
            follow_redirects=True,
        )

        self._retry_config = RetryConfig(
            max_attempts=self.settings.max_retries + 1,
            base_delay=self.settings.retry_backoff_factor,
            max_delay=30.0,
            jitter=0.25,
        )

    @property
    def is_closed(self) -> bool:
        """Return whether the underlying HTTP client is closed."""
        return self._client.is_closed

    async def __aenter__(self) -> "APIClient":
        """Support async context-manager usage."""
        return self

    async def __aexit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """Close the HTTP client when leaving the context manager."""
        await self.close()

    async def close(self) -> None:
        """
        Close the underlying HTTP connection pool.

        Safe to call multiple times.
        """
        if not self._client.is_closed:
            await self._client.aclose()

    def build_url(
        self,
        base_url: str,
        path: str = "",
    ) -> str:
        """
        Safely combine an API base URL and relative path.
        """
        normalized_base = base_url.rstrip("/") + "/"
        normalized_path = path.lstrip("/")

        return urljoin(normalized_base, normalized_path)

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> APIResponse:
        """
        Execute an HTTP request with centralized retry and error handling.

        Parameters
        ----------
        method:
            HTTP method such as GET or POST.

        url:
            Fully qualified request URL.

        params:
            Optional query parameters.

        headers:
            Optional request-specific headers.
        """

        if not url.startswith(("http://", "https://")):
            raise ValueError(
                "API request URL must start with http:// or https://"
            )

        request_headers = dict(headers or {})

        async def operation() -> APIResponse:
            try:
                response = await self._client.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    headers=request_headers,
                )

                response.raise_for_status()

                return await self._build_response(response)

            except httpx.TimeoutException as error:
                raise APITimeoutError(
                    f"API request timed out: {url}"
                ) from error

            except httpx.NetworkError as error:
                raise APIConnectionError(
                    f"Could not connect to API: {url}"
                ) from error

            except httpx.HTTPStatusError as error:
                response = error.response

                body: str | None

                try:
                    body = response.text[:2000]
                except Exception:
                    body = None

                raise APIHTTPError(
                    (
                        f"API returned HTTP {response.status_code} "
                        f"for {response.request.url}"
                    ),
                    status_code=response.status_code,
                    url=str(response.request.url),
                    response_body=body,
                ) from error

        return await execute_with_retry(
            operation,
            config=self._retry_config,
        )

    async def get(
        self,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> APIResponse:
        """Execute a GET request."""
        return await self.request(
            "GET",
            url,
            params=params,
            headers=headers,
        )

    async def post(
        self,
        url: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> APIResponse:
        """
        Execute a POST request.

        JSON payload support is intentionally kept here because future
        integrations may require POST-based external APIs.
        """

        if not url.startswith(("http://", "https://")):
            raise ValueError(
                "API request URL must start with http:// or https://"
            )

        request_headers = dict(headers or {})

        async def operation() -> APIResponse:
            try:
                response = await self._client.post(
                    url=url,
                    params=params,
                    json=json,
                    headers=request_headers,
                )

                response.raise_for_status()

                return await self._build_response(response)

            except httpx.TimeoutException as error:
                raise APITimeoutError(
                    f"API request timed out: {url}"
                ) from error

            except httpx.NetworkError as error:
                raise APIConnectionError(
                    f"Could not connect to API: {url}"
                ) from error

            except httpx.HTTPStatusError as error:
                response = error.response

                body: str | None

                try:
                    body = response.text[:2000]
                except Exception:
                    body = None

                raise APIHTTPError(
                    (
                        f"API returned HTTP {response.status_code} "
                        f"for {response.request.url}"
                    ),
                    status_code=response.status_code,
                    url=str(response.request.url),
                    response_body=body,
                ) from error

        return await execute_with_retry(
            operation,
            config=self._retry_config,
        )

    async def _build_response(
        self,
        response: httpx.Response,
    ) -> APIResponse:
        """
        Convert an httpx response into the project's standard APIResponse.
        """

        try:
            data = response.json()
        except ValueError as error:
            raise APIResponseError(
                (
                    "External API returned a non-JSON response. "
                    f"URL: {response.request.url}"
                )
            ) from error

        return APIResponse(
            status_code=response.status_code,
            url=str(response.request.url),
            headers=dict(response.headers),
            data=data,
            elapsed_seconds=(
                response.elapsed.total_seconds()
                if response.elapsed is not None
                else 0.0
            ),
        )

    async def health_check(
        self,
        url: str,
    ) -> bool:
        """
        Perform a lightweight API availability check.

        Returns True only when the endpoint responds successfully with
        valid JSON.
        """

        try:
            response = await self.get(url)
            return response.status_code == 200
        except APIClientError:
            return False


__all__ = [
    "APIClient",
    "APIClientError",
    "APIConnectionError",
    "APITimeoutError",
    "APIHTTPError",
    "APIResponseError",
    "APIResponse",
    "APIRequest",
]