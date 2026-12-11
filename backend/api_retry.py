
"""
UrbanHeatAI - API Retry Engine
==============================

Production-oriented retry and backoff utilities for external API calls.

Responsibilities:
- Detect retryable HTTP status codes
- Detect transient network/timeout errors
- Parse Retry-After headers
- Calculate exponential backoff
- Add jitter to reduce synchronized retries
- Execute async operations with bounded retries

This module does not know anything about a specific API.
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from time import time
from typing import Awaitable, Callable, TypeVar

import httpx

from constants import RETRYABLE_STATUS_CODES


T = TypeVar("T")


# ============================================================================
# EXCEPTIONS
# ============================================================================


class RetryError(Exception):
    """Base exception for retry-related failures."""


class RetryExhaustedError(RetryError):
    """Raised when all configured retry attempts are exhausted."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int,
        last_error: Exception | None = None,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error


# ============================================================================
# CONFIGURATION
# ============================================================================


@dataclass(frozen=True, slots=True)
class RetryConfig:
    """
    Retry configuration.

    max_attempts includes the initial request.

    Example:
        max_attempts=4
        -> initial attempt + 3 retries
    """

    max_attempts: int = 4
    base_delay: float = 0.5
    max_delay: float = 30.0
    jitter: float = 0.25

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError(
                "max_attempts must be at least 1."
            )

        if self.base_delay < 0:
            raise ValueError(
                "base_delay cannot be negative."
            )

        if self.max_delay < self.base_delay:
            raise ValueError(
                "max_delay cannot be smaller than base_delay."
            )

        if self.jitter < 0:
            raise ValueError(
                "jitter cannot be negative."
            )


@dataclass(frozen=True, slots=True)
class RetryDecision:
    """Describes whether an operation should be retried."""

    should_retry: bool

    delay_seconds: float

    reason: str


# ============================================================================
# RETRYABLE ERROR DETECTION
# ============================================================================


def is_retryable_status(status_code: int) -> bool:
    """
    Return True when an HTTP status is considered transient.

    Client errors such as 400, 401, 403 and 404 are not retried because
    repeating the same invalid request normally will not fix the problem.
    """

    return status_code in RETRYABLE_STATUS_CODES


def is_retryable_exception(error: BaseException) -> bool:
    """
    Return True for transient network/API-client failures.

    We intentionally do not retry arbitrary exceptions because programmer
    errors should fail fast rather than being hidden by retries.
    """

    retryable_types = (
        httpx.TimeoutException,
        httpx.NetworkError,
        httpx.RemoteProtocolError,
        httpx.PoolTimeout,
        ConnectionError,
        TimeoutError,
    )

    return isinstance(error, retryable_types)


# ============================================================================
# RETRY-AFTER
# ============================================================================


def parse_retry_after(
    value: str | None,
) -> float | None:
    """
    Parse an HTTP Retry-After header.

    Supported formats:
    1. Number of seconds
    2. HTTP-date

    Returns:
        Delay in seconds, or None if the header is invalid/missing.
    """

    if not value:
        return None

    raw = value.strip()

    if not raw:
        return None

    # ------------------------------------------------------------
    # Format 1: delay in seconds
    # ------------------------------------------------------------

    try:
        seconds = float(raw)

        if seconds < 0:
            return None

        return seconds

    except ValueError:
        pass

    # ------------------------------------------------------------
    # Format 2: HTTP date
    # ------------------------------------------------------------

    try:
        retry_at = parsedate_to_datetime(raw)

        if retry_at is None:
            return None

        if retry_at.tzinfo is None:
            return None

        delay = retry_at.timestamp() - time()

        return max(0.0, delay)

    except (TypeError, ValueError, OverflowError):
        return None


# ============================================================================
# BACKOFF
# ============================================================================


def calculate_backoff(
    retry_number: int,
    config: RetryConfig,
) -> float:
    """
    Calculate exponential backoff with bounded jitter.

    Formula:

        base_delay * 2^(retry_number - 1)

    followed by:
        min(delay, max_delay)

    and finally bounded random jitter.
    """

    if retry_number < 1:
        raise ValueError(
            "retry_number must be at least 1."
        )

    exponential_delay = config.base_delay * (
        2 ** (retry_number - 1)
    )

    bounded_delay = min(
        exponential_delay,
        config.max_delay,
    )

    if config.jitter == 0:
        return bounded_delay

    jitter_amount = random.uniform(
        0.0,
        config.jitter,
    )

    return min(
        bounded_delay + jitter_amount,
        config.max_delay,
    )


# ============================================================================
# RETRY DECISION
# ============================================================================


def get_retry_decision(
    *,
    attempt_number: int,
    config: RetryConfig,
    status_code: int | None = None,
    error: BaseException | None = None,
    retry_after: str | None = None,
) -> RetryDecision:
    """
    Decide whether another attempt should be made.

    attempt_number is 1-based.

    Example:
        attempt_number=1 means the first request has just failed.
    """

    if attempt_number >= config.max_attempts:
        return RetryDecision(
            should_retry=False,
            delay_seconds=0.0,
            reason="maximum_attempts_reached",
        )

    if status_code is not None:
        if not is_retryable_status(status_code):
            return RetryDecision(
                should_retry=False,
                delay_seconds=0.0,
                reason=f"non_retryable_http_status:{status_code}",
            )

        server_delay = parse_retry_after(retry_after)

        if server_delay is not None:
            delay = min(
                server_delay,
                config.max_delay,
            )

            return RetryDecision(
                should_retry=True,
                delay_seconds=delay,
                reason=f"retryable_http_status:{status_code}",
            )

        delay = calculate_backoff(
            attempt_number,
            config,
        )

        return RetryDecision(
            should_retry=True,
            delay_seconds=delay,
            reason=f"retryable_http_status:{status_code}",
        )

    if error is not None:
        if not is_retryable_exception(error):
            return RetryDecision(
                should_retry=False,
                delay_seconds=0.0,
                reason=f"non_retryable_exception:{type(error).__name__}",
            )

        delay = calculate_backoff(
            attempt_number,
            config,
        )

        return RetryDecision(
            should_retry=True,
            delay_seconds=delay,
            reason=f"retryable_exception:{type(error).__name__}",
        )

    return RetryDecision(
        should_retry=False,
        delay_seconds=0.0,
        reason="no_retry_condition",
    )


# ============================================================================
# ASYNC WAIT
# ============================================================================


async def wait_before_retry(
    delay_seconds: float,
) -> None:
    """Asynchronously wait before the next retry."""

    if delay_seconds <= 0:
        return

    await asyncio.sleep(delay_seconds)


# ============================================================================
# GENERIC ASYNC RETRY EXECUTOR
# ============================================================================


async def execute_with_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    config: RetryConfig | None = None,
) -> T:
    """
    Execute an async operation with bounded retry handling.

    The operation should raise:
    - httpx.HTTPStatusError for HTTP failures
    - httpx transport/timeout errors for network failures

    Successful results are returned immediately.

    Non-retryable errors are raised immediately.
    """

    retry_config = config or RetryConfig()

    last_error: Exception | None = None

    for attempt in range(
        1,
        retry_config.max_attempts + 1,
    ):
        try:
            return await operation()

        except httpx.HTTPStatusError as error:
            last_error = error

            decision = get_retry_decision(
                attempt_number=attempt,
                config=retry_config,
                status_code=error.response.status_code,
                retry_after=error.response.headers.get(
                    "Retry-After"
                ),
            )

            if not decision.should_retry:
                raise

            await wait_before_retry(
                decision.delay_seconds
            )

        except Exception as error:
            last_error = error

            decision = get_retry_decision(
                attempt_number=attempt,
                config=retry_config,
                error=error,
            )

            if not decision.should_retry:
                raise

            await wait_before_retry(
                decision.delay_seconds
            )

    raise RetryExhaustedError(
        "Retry attempts exhausted.",
        attempts=retry_config.max_attempts,
        last_error=last_error,
    )


# ============================================================================
# PUBLIC API
# ============================================================================


__all__ = [
    "RetryError",
    "RetryExhaustedError",
    "RetryConfig",
    "RetryDecision",
    "is_retryable_status",
    "is_retryable_exception",
    "parse_retry_after",
    "calculate_backoff",
    "get_retry_decision",
    "wait_before_retry",
    "execute_with_retry",
]