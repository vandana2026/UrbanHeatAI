"""Rate-limited, cached place search through OpenStreetMap Nominatim."""

from __future__ import annotations

import asyncio
from contextlib import closing
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from typing import Any
import unicodedata

from api_client import APIClient, APIClientError
from geocoding_service import GeocodedLocation, GeocodingResult, GeocodingService
from settings import Settings, get_settings


class OpenStreetMapSearchError(Exception):
    """Raised when an OpenStreetMap search cannot be completed safely."""


@dataclass(frozen=True, slots=True)
class _SearchContext:
    place_query: str
    requested_state: str | None
    requested_areas: list[str]
    query_key: str


class OpenStreetMapService:
    """Supplement the local catalog with manually requested OSM searches."""

    CACHE_TTL_SECONDS = 30 * 24 * 60 * 60
    MIN_REQUEST_INTERVAL_SECONDS = 1.1
    MAX_RESULTS = 10
    _PLACE_TYPES = {
        "borough",
        "city",
        "hamlet",
        "isolated_dwelling",
        "locality",
        "municipality",
        "neighbourhood",
        "quarter",
        "suburb",
        "town",
        "village",
        "ward",
    }

    def __init__(
        self,
        *,
        cache_path: Path | None = None,
        client: APIClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        project_root = Path(__file__).resolve().parents[1]
        self._cache_path = Path(
            cache_path
            or project_root
            / "data"
            / "processed"
            / "openstreetmap_nominatim_cache.sqlite3"
        )
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_cache()
        self._client = client or APIClient(
            settings=self._settings.model_copy(update={"max_retries": 0})
        )
        self._search_url = (
            self._settings.openstreetmap_nominatim_base_url.rstrip("/")
            + "/search"
        )

    async def search(self, query: str) -> GeocodingResult:
        """Search OSM once for a user-submitted query, using local cache first."""

        context = self._parse_query(query)
        cached_candidates = self._find_cached_candidates(context)
        ranked_cached = self._select_results(cached_candidates, context)
        if ranked_cached:
            return self._result(
                query,
                ranked_cached,
                provider="openstreetmap_nominatim_cache",
            )

        cached_query = self._get_query_cache(context)
        if cached_query is not None:
            return self._result(
                query,
                self._select_results(cached_query, context),
                provider="openstreetmap_nominatim_cache",
            )

        delay = self._reserve_request_slot()
        if delay:
            await asyncio.sleep(delay)

        cached_query = self._get_query_cache(context)
        if cached_query is not None:
            return self._result(
                query,
                self._select_results(cached_query, context),
                provider="openstreetmap_nominatim_cache",
            )

        try:
            response = await self._client.get(
                self._search_url,
                params={
                    "q": query,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "namedetails": 1,
                    "countrycodes": "in",
                    "limit": 20,
                },
                headers={
                    "User-Agent": self._settings.api_user_agent,
                    "Accept": "application/json",
                },
            )
        except APIClientError as error:
            raise OpenStreetMapSearchError(
                "OpenStreetMap search is temporarily unavailable."
            ) from error

        if not isinstance(response.data, list):
            raise OpenStreetMapSearchError(
                "OpenStreetMap returned an invalid search response."
            )

        candidates = [
            location
            for item in response.data
            if (location := self._normalize_location(item)) is not None
        ]
        results = self._select_results(candidates, context)
        self._store_query_results(context, results)
        return self._result(
            query,
            results,
            provider="openstreetmap_nominatim",
        )

    def _parse_query(self, query: str) -> _SearchContext:
        if not isinstance(query, str) or not query.strip():
            raise OpenStreetMapSearchError("Search query cannot be empty.")
        normalized_query = query.strip()
        if len(normalized_query) > 200:
            raise OpenStreetMapSearchError(
                "Search query cannot exceed 200 characters."
            )

        parts = [part.strip() for part in normalized_query.split(",") if part.strip()]
        place_query = parts[0] if parts else normalized_query
        if GeocodingService._normalize_context(place_query).endswith(" district"):
            place_query = place_query.rsplit(None, 1)[0].strip()

        context_parts = [
            part
            for part in parts[1:]
            if GeocodingService._normalize_context(part) not in {"", "in"}
        ]
        requested_state, requested_areas = GeocodingService._requested_context(
            context_parts
        )
        return _SearchContext(
            place_query=place_query,
            requested_state=requested_state,
            requested_areas=requested_areas,
            query_key=self._normalize_query(normalized_query),
        )

    @staticmethod
    def _normalize_query(query: str) -> str:
        decomposed = unicodedata.normalize("NFKD", query)
        unaccented = "".join(
            char for char in decomposed if not unicodedata.combining(char)
        )
        return " ".join(
            re.findall(r"[^\W_]+", unaccented.casefold(), re.UNICODE)
        )

    @staticmethod
    def _fts_query(query: str) -> str:
        tokens = re.findall(r"[^\W_]+", query, re.UNICODE)
        return " AND ".join(f'"{token}"*' for token in tokens)

    def _find_cached_candidates(
        self,
        context: _SearchContext,
    ) -> list[GeocodedLocation]:
        fts_query = self._fts_query(context.place_query)
        if not fts_query:
            return []

        cutoff = time.time() - self.CACHE_TTL_SECONDS
        with closing(sqlite3.connect(self._cache_path)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT places.*
                FROM osm_place_search
                JOIN osm_places AS places ON places.id = osm_place_search.rowid
                WHERE osm_place_search MATCH ?
                  AND places.fetched_at >= ?
                ORDER BY places.name COLLATE NOCASE
                LIMIT 200
                """,
                (fts_query, cutoff),
            ).fetchall()
        return [self._row_to_location(row) for row in rows]

    def _get_query_cache(
        self,
        context: _SearchContext,
    ) -> list[GeocodedLocation] | None:
        cutoff = time.time() - self.CACHE_TTL_SECONDS
        with closing(sqlite3.connect(self._cache_path)) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT osm_ids
                FROM osm_query_cache
                WHERE query_key = ? AND fetched_at >= ?
                """,
                (context.query_key, cutoff),
            ).fetchone()
            if row is None:
                return None

            try:
                identifiers = json.loads(row["osm_ids"])
            except json.JSONDecodeError as error:
                raise OpenStreetMapSearchError(
                    "The local OpenStreetMap cache is invalid."
                ) from error

            results = []
            for osm_type, osm_id in identifiers:
                place = connection.execute(
                    """
                    SELECT *
                    FROM osm_places
                    WHERE osm_type = ? AND osm_id = ? AND fetched_at >= ?
                    """,
                    (osm_type, osm_id, cutoff),
                ).fetchone()
                if place is not None:
                    results.append(self._row_to_location(place))
            return results

    def _store_query_results(
        self,
        context: _SearchContext,
        locations: tuple[GeocodedLocation, ...],
    ) -> None:
        now = time.time()
        identifiers: list[tuple[str, int]] = []
        with closing(sqlite3.connect(self._cache_path)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE")
            for location in locations:
                if location.identifier is None or not location.feature_code:
                    continue
                osm_type = location.feature_code.split(":", 1)[0]
                row = connection.execute(
                    """
                    SELECT id
                    FROM osm_places
                    WHERE osm_type = ? AND osm_id = ?
                    """,
                    (osm_type, location.identifier),
                ).fetchone()
                values = (
                    location.name,
                    json.dumps(location.alternate_names, ensure_ascii=False),
                    location.latitude,
                    location.longitude,
                    location.feature_code,
                    location.place_type,
                    location.country,
                    location.country_code,
                    location.admin1,
                    location.admin2,
                    location.admin3,
                    location.ascii_name,
                    location.population,
                    now,
                )
                if row is None:
                    cursor = connection.execute(
                        """
                        INSERT INTO osm_places (
                            osm_type, osm_id, name, alternate_names,
                            latitude, longitude, feature_code, place_type,
                            country, country_code, admin1, admin2, admin3,
                            ascii_name, population, fetched_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (osm_type, location.identifier, *values),
                    )
                    place_id = cursor.lastrowid
                else:
                    place_id = row["id"]
                    connection.execute(
                        """
                        UPDATE osm_places
                        SET name = ?, alternate_names = ?, latitude = ?,
                            longitude = ?, feature_code = ?, place_type = ?,
                            country = ?, country_code = ?, admin1 = ?,
                            admin2 = ?, admin3 = ?, ascii_name = ?,
                            population = ?, fetched_at = ?
                        WHERE id = ?
                        """,
                        (*values, place_id),
                    )
                    connection.execute(
                        "DELETE FROM osm_place_search WHERE rowid = ?",
                        (place_id,),
                    )
                connection.execute(
                    """
                    INSERT INTO osm_place_search(rowid, name, alternate_names)
                    VALUES (?, ?, ?)
                    """,
                    (place_id, location.name, " ".join(location.alternate_names)),
                )
                identifiers.append((osm_type, location.identifier))

            connection.execute(
                """
                INSERT INTO osm_query_cache(query_key, osm_ids, fetched_at)
                VALUES (?, ?, ?)
                ON CONFLICT(query_key) DO UPDATE SET
                    osm_ids = excluded.osm_ids,
                    fetched_at = excluded.fetched_at
                """,
                (
                    context.query_key,
                    json.dumps(identifiers),
                    now,
                ),
            )
            connection.commit()

    def _reserve_request_slot(self) -> float:
        """Reserve a shared Nominatim request slot across local workers."""

        now = time.time()
        with closing(sqlite3.connect(self._cache_path, timeout=30)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT next_allowed_at FROM osm_request_limit WHERE id = 1"
            ).fetchone()
            slot = max(now, row[0] if row else now)
            connection.execute(
                """
                INSERT INTO osm_request_limit(id, next_allowed_at)
                VALUES (1, ?)
                ON CONFLICT(id) DO UPDATE SET
                    next_allowed_at = excluded.next_allowed_at
                """,
                (slot + self.MIN_REQUEST_INTERVAL_SECONDS,),
            )
            connection.commit()
        return max(0.0, slot - now)

    @staticmethod
    def _normalize_location(item: Any) -> GeocodedLocation | None:
        if not isinstance(item, dict):
            return None

        category = item.get("category") or item.get("class")
        place_type = item.get("type")
        if category != "place" or place_type not in OpenStreetMapService._PLACE_TYPES:
            return None

        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            return None

        try:
            latitude = float(item.get("lat"))
            longitude = float(item.get("lon"))
            identifier = int(item.get("osm_id"))
        except (TypeError, ValueError):
            return None
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            return None

        address = item.get("address")
        if not isinstance(address, dict):
            address = {}
        country_code = address.get("country_code")
        if (
            country_code
            and str(country_code).casefold() != "in"
        ):
            return None

        state = address.get("state")
        district = (
            address.get("state_district")
            or address.get("county")
            or address.get("city_district")
        )
        subdistrict = (
            address.get("county")
            if address.get("state_district")
            else address.get("city_district")
        )

        namedetails = item.get("namedetails")
        if not isinstance(namedetails, dict):
            namedetails = {}
        aliases = tuple(sorted({
            value.strip()
            for key, value in namedetails.items()
            if key.startswith("name:")
            and isinstance(value, str)
            and value.strip()
            and value.strip().casefold() != name.strip().casefold()
        }))

        population = None
        extratags = item.get("extratags")
        if isinstance(extratags, dict):
            try:
                population = int(extratags.get("population"))
                if population < 0:
                    population = None
            except (TypeError, ValueError):
                population = None

        osm_type = item.get("osm_type")
        if not isinstance(osm_type, str) or not osm_type.strip():
            return None

        return GeocodedLocation(
            name=name.strip(),
            latitude=latitude,
            longitude=longitude,
            identifier=identifier,
            feature_code=f"{osm_type.casefold()}:{place_type}",
            country=(
                address.get("country")
                if isinstance(address.get("country"), str)
                else None
            ),
            country_code=(
                str(country_code).upper()
                if isinstance(country_code, str) and country_code
                else None
            ),
            admin1=state if isinstance(state, str) else None,
            admin2=district if isinstance(district, str) else None,
            admin3=subdistrict if isinstance(subdistrict, str) else None,
            ascii_name=(
                namedetails.get("name:en")
                if isinstance(namedetails.get("name:en"), str)
                else None
            ),
            alternate_names=aliases,
            place_type=place_type.replace("_", " ").title(),
            source="OpenStreetMap Nominatim",
            population=population,
        )

    @staticmethod
    def _row_to_location(row: sqlite3.Row) -> GeocodedLocation:
        try:
            aliases = tuple(json.loads(row["alternate_names"]))
        except (TypeError, json.JSONDecodeError) as error:
            raise OpenStreetMapSearchError(
                "The local OpenStreetMap cache is invalid."
            ) from error
        osm_type = row["osm_type"]
        return GeocodedLocation(
            name=row["name"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            identifier=row["osm_id"],
            feature_code=row["feature_code"] or f"{osm_type}:place",
            country=row["country"],
            country_code=row["country_code"],
            admin1=row["admin1"],
            admin2=row["admin2"],
            admin3=row["admin3"],
            ascii_name=row["ascii_name"],
            alternate_names=aliases,
            place_type=row["place_type"],
            source="OpenStreetMap Nominatim",
            population=row["population"],
        )

    @staticmethod
    def _select_results(
        candidates: list[GeocodedLocation],
        context: _SearchContext,
    ) -> tuple[GeocodedLocation, ...]:
        unique: dict[tuple[Any, ...], GeocodedLocation] = {}
        for location in candidates:
            if (
                GeocodingService._name_relevance(
                    location,
                    context.place_query,
                ) == 0
                or not GeocodingService._matches_context(
                    location,
                    context.requested_state,
                    context.requested_areas,
                )
            ):
                continue
            key = (
                location.feature_code,
                location.identifier,
            ) if location.identifier is not None else (
                round(location.latitude, 5),
                round(location.longitude, 5),
            )
            unique.setdefault(key, location)

        ranked = sorted(
            unique.values(),
            key=lambda location: (
                -GeocodingService._context_relevance(
                    location,
                    context.requested_state,
                    context.requested_areas,
                ),
                -GeocodingService._name_relevance(
                    location,
                    context.place_query,
                ),
                -(location.population or 0),
                location.name.casefold(),
                location.latitude,
                location.longitude,
            ),
        )
        return tuple(ranked[:OpenStreetMapService.MAX_RESULTS])

    @staticmethod
    def _result(
        query: str,
        results: tuple[GeocodedLocation, ...],
        *,
        provider: str,
    ) -> GeocodingResult:
        return GeocodingResult(
            query=query,
            results=results,
            count=len(results),
            provider=provider,
        )

    def _ensure_cache(self) -> None:
        with closing(sqlite3.connect(self._cache_path)) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS osm_places (
                    id INTEGER PRIMARY KEY,
                    osm_type TEXT NOT NULL,
                    osm_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    alternate_names TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    feature_code TEXT NOT NULL,
                    place_type TEXT NOT NULL,
                    country TEXT,
                    country_code TEXT,
                    admin1 TEXT,
                    admin2 TEXT,
                    admin3 TEXT,
                    ascii_name TEXT,
                    population INTEGER,
                    fetched_at REAL NOT NULL,
                    UNIQUE(osm_type, osm_id)
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS osm_place_search USING fts5(
                    name,
                    alternate_names,
                    tokenize = 'unicode61 remove_diacritics 2'
                );
                CREATE TABLE IF NOT EXISTS osm_query_cache (
                    query_key TEXT PRIMARY KEY,
                    osm_ids TEXT NOT NULL,
                    fetched_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS osm_request_limit (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    next_allowed_at REAL NOT NULL
                );
                """
            )

    async def close(self) -> None:
        await self._client.close()


__all__ = ["OpenStreetMapSearchError", "OpenStreetMapService"]
