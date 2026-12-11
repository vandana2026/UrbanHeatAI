
"""
UrbanHeatAI - API Response Cache
================================

Thread-safe asynchronous in-memory cache for external API responses.

Responsibilities
----------------
- Store API responses temporarily.
- Enforce TTL (time-to-live).
- Limit maximum cache entries.
- Provide cache hit/miss/expired information.
- Prevent uncontrolled memory growth.
- Generate deterministic cache keys.
- Support explicit invalidation.

This cache is intentionally application-level and in-memory.

It is NOT:
- a database,
- permanent storage,
- a source of truth,
- a replacement for external APIs.

For production horizontal scaling, this interface can later be backed by
Redis or another distributed cache without changing service contracts.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections import OrderedDict
from dataclasses import dataclass
from time import monotonic
from typing import Any, Mapping

from constants import (
    CacheStatus,
    DEFAULT_CACHE_MAX_ENTRIES,
    DEFAULT_CACHE_TTL_SECONDS,
)
from settings import Settings, get_settings


class APICacheError(Exception):
    """Base exception for API cache failures."""


class APICacheConfigurationError(APICacheError):
    """Raised when cache configuration is invalid."""


@dataclass(frozen=True, slots=True)
class CacheEntry:
    """
    One cached API response.

    Attributes
    ----------
    key:
        Deterministic cache key.

    value:
        Cached response payload.

    created_at:
        Monotonic timestamp when entry was created.

    expires_at:
        Monotonic timestamp when entry expires.
    """

    key: str
    value: Any
    created_at: float
    expires_at: float

    @property
    def ttl_remaining(self) -> float:
        """Return remaining TTL in seconds."""
        return max(0.0, self.expires_at - monotonic())

    @property
    def is_expired(self) -> bool:
        """Return whether the cache entry has expired."""
        return monotonic() >= self.expires_at


@dataclass(frozen=True, slots=True)
class CacheResult:
    """
    Result returned by a cache lookup.

    Attributes
    ----------
    status:
        HIT, MISS, EXPIRED, or DISABLED.

    value:
        Cached value when available.

    key:
        Cache key involved in the operation.

    ttl_remaining:
        Remaining TTL for a hit.
    """

    status: CacheStatus
    value: Any = None
    key: str = ""
    ttl_remaining: float = 0.0

    @property
    def hit(self) -> bool:
        """Return True when the lookup returned a valid cached value."""
        return self.status is CacheStatus.HIT


@dataclass(frozen=True, slots=True)
class CacheStats:
    """
    Snapshot of cache runtime statistics.
    """

    hits: int
    misses: int
    expirations: int
    sets: int
    evictions: int
    invalidations: int
    entries: int
    max_entries: int
    ttl_seconds: int
    enabled: bool


class APICache:
    """
    Bounded asynchronous in-memory API cache.

    Design
    ------
    - OrderedDict provides predictable LRU-style eviction.
    - asyncio.Lock protects concurrent async access.
    - monotonic() is used for TTL calculations because wall-clock changes
      must not affect expiration.
    """

    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.enabled = bool(self.settings.cache_enabled)
        self.ttl_seconds = int(self.settings.cache_ttl)
        self.max_entries = int(self.settings.cache_max_entries)

        if self.ttl_seconds < 0:
            raise APICacheConfigurationError(
                "cache_ttl cannot be negative."
            )

        if self.max_entries < 1:
            raise APICacheConfigurationError(
                "cache_max_entries must be at least 1."
            )

        self._entries: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = asyncio.Lock()

        self._hits = 0
        self._misses = 0
        self._expirations = 0
        self._sets = 0
        self._evictions = 0
        self._invalidations = 0

    @staticmethod
    def build_key(
        *,
        method: str,
        url: str,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, Any] | None = None,
    ) -> str:
        """
        Build a deterministic SHA-256 cache key.

        Headers are intentionally included only when provided because some
        APIs may vary responses based on request headers.
        """

        normalized_params = APICache._normalize_value(params or {})
        normalized_headers = APICache._normalize_value(headers or {})

        payload = {
            "method": method.upper(),
            "url": url,
            "params": normalized_params,
            "headers": normalized_headers,
        }

        serialized = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _normalize_value(value: Any) -> Any:
        """
        Normalize common Python structures so equivalent requests produce
        identical cache keys.
        """

        if isinstance(value, Mapping):
            return {
                str(key): APICache._normalize_value(item)
                for key, item in sorted(
                    value.items(),
                    key=lambda item: str(item[0]),
                )
            }

        if isinstance(value, (list, tuple)):
            return [
                APICache._normalize_value(item)
                for item in value
            ]

        if isinstance(value, set):
            normalized = [
                APICache._normalize_value(item)
                for item in value
            ]
            return sorted(normalized, key=str)

        if value is None or isinstance(
            value,
            (str, int, float, bool),
        ):
            return value

        return str(value)

    async def get(
        self,
        key: str,
    ) -> CacheResult:
        """
        Retrieve a value from the cache.

        Returns
        -------
        CacheResult
            HIT when a valid value exists.
            MISS when no entry exists.
            EXPIRED when an entry existed but TTL elapsed.
            DISABLED when caching is disabled.
        """

        if not self.enabled:
            return CacheResult(
                status=CacheStatus.DISABLED,
                key=key,
            )

        async with self._lock:
            entry = self._entries.get(key)

            if entry is None:
                self._misses += 1

                return CacheResult(
                    status=CacheStatus.MISS,
                    key=key,
                )

            if entry.is_expired:
                self._entries.pop(key, None)
                self._expirations += 1
                self._misses += 1

                return CacheResult(
                    status=CacheStatus.EXPIRED,
                    key=key,
                )

            self._entries.move_to_end(key)
            self._hits += 1

            return CacheResult(
                status=CacheStatus.HIT,
                value=entry.value,
                key=key,
                ttl_remaining=entry.ttl_remaining,
            )

    async def set(
        self,
        key: str,
        value: Any,
        *,
        ttl_seconds: int | None = None,
    ) -> bool:
        """
        Store a value in the cache.

        Returns True when the value is stored.
        """

        if not self.enabled:
            return False

        ttl = (
            self.ttl_seconds
            if ttl_seconds is None
            else int(ttl_seconds)
        )

        if ttl < 0:
            raise APICacheConfigurationError(
                "ttl_seconds cannot be negative."
            )

        if ttl == 0:
            return False

        now = monotonic()

        entry = CacheEntry(
            key=key,
            value=value,
            created_at=now,
            expires_at=now + ttl,
        )

        async with self._lock:
            self._remove_expired_locked()

            if key in self._entries:
                self._entries.pop(key, None)

            self._entries[key] = entry
            self._entries.move_to_end(key)

            self._sets += 1

            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)
                self._evictions += 1

        return True

    async def delete(
        self,
        key: str,
    ) -> bool:
        """
        Delete one cache entry.

        Returns True when an entry existed and was removed.
        """

        if not self.enabled:
            return False

        async with self._lock:
            removed = self._entries.pop(key, None)

            if removed is not None:
                self._invalidations += 1
                return True

            return False

    async def clear(self) -> int:
        """
        Remove all cache entries.

        Returns the number of removed entries.
        """

        async with self._lock:
            count = len(self._entries)

            self._entries.clear()

            if count:
                self._invalidations += count

            return count

    async def contains(
        self,
        key: str,
    ) -> bool:
        """Return whether a valid cache entry exists."""
        result = await self.get(key)
        return result.hit

    async def size(self) -> int:
        """Return current number of valid cache entries."""

        if not self.enabled:
            return 0

        async with self._lock:
            self._remove_expired_locked()
            return len(self._entries)

    async def cleanup(self) -> int:
        """
        Remove expired entries.

        Returns the number of removed entries.
        """

        async with self._lock:
            return self._remove_expired_locked()

    def _remove_expired_locked(self) -> int:
        """
        Remove expired entries.

        Caller must hold self._lock.
        """

        expired_keys = [
            key
            for key, entry in self._entries.items()
            if entry.is_expired
        ]

        for key in expired_keys:
            self._entries.pop(key, None)

        if expired_keys:
            self._expirations += len(expired_keys)

        return len(expired_keys)

    async def stats(self) -> CacheStats:
        """Return a snapshot of cache statistics."""

        if self.enabled:
            async with self._lock:
                self._remove_expired_locked()
                entries = len(self._entries)
        else:
            entries = 0

        return CacheStats(
            hits=self._hits,
            misses=self._misses,
            expirations=self._expirations,
            sets=self._sets,
            evictions=self._evictions,
            invalidations=self._invalidations,
            entries=entries,
            max_entries=self.max_entries,
            ttl_seconds=self.ttl_seconds,
            enabled=self.enabled,
        )

    async def reset_stats(self) -> None:
        """Reset runtime cache counters without deleting cached values."""

        self._hits = 0
        self._misses = 0
        self._expirations = 0
        self._sets = 0
        self._evictions = 0
        self._invalidations = 0


_default_cache: APICache | None = None
_default_cache_lock = asyncio.Lock()


async def get_api_cache() -> APICache:
    """
    Return the process-wide API cache.

    The cache is initialized lazily because asyncio.Lock instances should
    belong to the active event loop.
    """

    global _default_cache

    async with _default_cache_lock:
        if _default_cache is None:
            _default_cache = APICache(get_settings())

        return _default_cache


def get_default_cache_configuration() -> dict[str, int]:
    """
    Return stable cache defaults used by the application.
    """

    return {
        "ttl_seconds": DEFAULT_CACHE_TTL_SECONDS,
        "max_entries": DEFAULT_CACHE_MAX_ENTRIES,
    }


__all__ = [
    "APICache",
    "APICacheError",
    "APICacheConfigurationError",
    "CacheEntry",
    "CacheResult",
    "CacheStats",
    "get_api_cache",
    "get_default_cache_configuration",
]