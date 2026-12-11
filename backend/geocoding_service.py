
"""
UrbanHeatAI - Geocoding Service
================================

Converts a place name into geographic coordinates using the Open-Meteo
Geocoding API and the optional local GeoNames India catalog.

Responsibilities
----------------
- Validate place-name queries.
- Search for matching places.
- Support India-focused searches.
- Normalize API results into typed structures.
- Handle API and response errors explicitly.

This module does not perform weather requests or calculate heat scores.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
import unicodedata

from api_client import APIClient, APIClientError
from geonames_catalog import GeoNamesCatalog
from osm_catalog import OSMPlaceCatalog
from settings import Settings, get_settings


class GeocodingServiceError(Exception):
    """Base exception for geocoding failures."""


class GeocodingValidationError(GeocodingServiceError):
    """Raised when a geocoding query is invalid."""


class GeocodingAPIError(GeocodingServiceError):
    """Raised when the geocoding provider request fails."""


class GeocodingResponseError(GeocodingServiceError):
    """Raised when the geocoding response is malformed."""


@dataclass(frozen=True, slots=True)
class GeocodedLocation:
    """Normalized geographic search result."""

    name: str
    latitude: float
    longitude: float
    identifier: int | None = None
    feature_code: str | None = None
    country: str | None = None
    country_code: str | None = None
    admin1: str | None = None
    admin2: str | None = None
    admin3: str | None = None
    ascii_name: str | None = None
    alternate_names: tuple[str, ...] = ()
    place_type: str | None = None
    source: str | None = None
    timezone: str | None = None
    population: int | None = None
    elevation: float | None = None


@dataclass(frozen=True, slots=True)
class GeocodingResult:
    """Geocoding response with query metadata."""

    query: str
    results: tuple[GeocodedLocation, ...]
    count: int
    provider: str
    provider_errors: tuple[str, ...] = ()


class GeocodingService:
    """Search place names through Open-Meteo's public geocoding API."""

    _INDIAN_STATES_AND_TERRITORIES = {
        "andaman and nicobar islands",
        "andhra pradesh",
        "arunachal pradesh",
        "assam",
        "bihar",
        "chandigarh",
        "chhattisgarh",
        "dadra and nagar haveli and daman and diu",
        "delhi",
        "goa",
        "gujarat",
        "haryana",
        "himachal pradesh",
        "jammu and kashmir",
        "jharkhand",
        "karnataka",
        "kerala",
        "ladakh",
        "lakshadweep",
        "madhya pradesh",
        "maharashtra",
        "manipur",
        "meghalaya",
        "mizoram",
        "nagaland",
        "odisha",
        "puducherry",
        "punjab",
        "rajasthan",
        "sikkim",
        "tamil nadu",
        "telangana",
        "tripura",
        "uttar pradesh",
        "uttarakhand",
        "west bengal",
    }
    _STATE_ABBREVIATIONS = {
        "ap": "andhra pradesh",
        "ar": "arunachal pradesh",
        "as": "assam",
        "br": "bihar",
        "cg": "chhattisgarh",
        "ch": "chandigarh",
        "dd": "dadra and nagar haveli and daman and diu",
        "dl": "delhi",
        "ga": "goa",
        "gj": "gujarat",
        "hp": "himachal pradesh",
        "hr": "haryana",
        "jh": "jharkhand",
        "jk": "jammu and kashmir",
        "ka": "karnataka",
        "kl": "kerala",
        "la": "ladakh",
        "ld": "lakshadweep",
        "mh": "maharashtra",
        "ml": "meghalaya",
        "mn": "manipur",
        "mp": "madhya pradesh",
        "mz": "mizoram",
        "nl": "nagaland",
        "od": "odisha",
        "pb": "punjab",
        "py": "puducherry",
        "rj": "rajasthan",
        "sk": "sikkim",
        "tg": "telangana",
        "tn": "tamil nadu",
        "tr": "tripura",
        "uk": "uttarakhand",
        "up": "uttar pradesh",
        "wb": "west bengal",
    }
    _ADMINISTRATIVE_PLACE_TYPES = {
        "Administrative area",
        "State or territory",
        "District",
        "Second-order administrative area",
        "Third-order administrative area",
        "Fourth-order administrative area",
    }

    def __init__(
        self,
        client: APIClient | None = None,
        settings: Settings | None = None,
        catalog: GeoNamesCatalog | None = None,
        osm_catalog: OSMPlaceCatalog | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client or APIClient(self._settings)
        self._catalog = catalog
        self._osm_catalog = osm_catalog

    async def search(
        self,
        query: str,
        *,
        count: int = 10,
        language: str = "en",
        country_code: str | None = None,
    ) -> GeocodingResult:
        """
        Search for locations matching a place name.

        Parameters
        ----------
        query:
            City, town, district, or place name.
        count:
            Maximum number of results requested.
        language:
            Language code used for place names.
        country_code:
            Optional ISO country code, such as IN.
        """

        normalized_query = self._validate_query(query)

        if isinstance(count, bool) or not isinstance(count, int):
            raise GeocodingValidationError(
                "count must be an integer."
            )

        if not 1 <= count <= 100:
            raise GeocodingValidationError(
                "count must be between 1 and 100."
            )

        normalized_language = language.strip().lower()

        if not normalized_language:
            raise GeocodingValidationError(
                "language cannot be empty."
            )

        if country_code is not None:
            country_code = country_code.strip().upper()

            if (
                len(country_code) != 2
                or not country_code.isalpha()
            ):
                raise GeocodingValidationError(
                    "country_code must be a two-letter country code."
                )

        params: dict[str, Any] = {
            "name": normalized_query,
            "count": count,
            "language": normalized_language,
            "format": "json",
        }

        url = "https://geocoding-api.open-meteo.com/v1/search"

        if country_code:
            params["countryCode"] = country_code



        try:
            response = await self._client.get(
                url,
                params=params,
            )
        except APIClientError as error:
            raise GeocodingAPIError(
                f"Geocoding request failed: {error}"
            ) from error

        payload = response.data

        if not isinstance(payload, dict):
            raise GeocodingResponseError(
                "Geocoding API must return a JSON object."
            )

        raw_results = payload.get("results", [])

        if raw_results is None:
            raw_results = []

        if not isinstance(raw_results, list):
            raise GeocodingResponseError(
                "'results' must be a JSON list."
            )

        normalized_results = tuple(
            self._normalize_location(
                item,
                source="Open-Meteo Geocoding",
            )
            for item in raw_results
        )

        return GeocodingResult(
            query=normalized_query,
            results=normalized_results,
            count=len(normalized_results),
            provider="open_meteo_geocoding",
        )

    async def search_india(
        self,
        query: str,
        *,
        count: int = 10,
        language: str = "en",
    ) -> GeocodingResult:
        """Search India while preserving and applying requested area context."""
        normalized_query = self._validate_query(query)
        parts = [
            part.strip()
            for part in normalized_query.split(",")
            if part.strip()
        ]
        place_query = parts[0] if parts else normalized_query
        is_explicit_district_search = self._normalize_context(
            place_query
        ).endswith(" district")
        if is_explicit_district_search:
            place_query = place_query.rsplit(None, 1)[0].strip()
        context_parts = [
            part for part in parts[1:]
            if self._normalize_context(part) not in {"", "in"}
        ]
        requested_state, requested_areas = self._requested_context(context_parts)

        local_results = self._search_local_catalog(
            place_query,
            requested_state=requested_state,
            requested_areas=requested_areas,
        )
        local_osm_results = self._search_local_osm_catalog(
            place_query,
            requested_state=requested_state,
            requested_areas=requested_areas,
        )
        provider_errors: list[str] = []
        found = [*local_results, *local_osm_results]
        primary: GeocodingResult | None = None

        try:
            primary = await self.search(
                place_query,
                count=100,
                language=language,
                country_code="IN",
            )
            found.extend(primary.results)

            if not primary.results:
                for candidate in self._fallback_queries(place_query)[1:]:
                    fallback = await self.search(
                        candidate,
                        count=100,
                        language=language,
                        country_code="IN",
                    )
                    found.extend(fallback.results)
        except GeocodingAPIError as error:
            if not found:
                raise
            provider_errors.append(str(error))

        unique: dict[tuple[Any, ...], GeocodedLocation] = {}
        for location in found:
            if location.country_code and location.country_code.casefold() != "in":
                continue
            if self._name_relevance(location, place_query) == 0:
                continue
            if not self._matches_context(location, requested_state, requested_areas):
                continue
            key = (
                round(location.latitude, 5),
                round(location.longitude, 5),
            )
            unique.setdefault(key, location)

        place_has_matching_admin2 = any(
            self._context_value_matches(place_query, location.admin2)
            for location in unique.values()
        )
        if place_has_matching_admin2:
            unique = {
                key: location
                for key, location in unique.items()
                if not location.admin2
                or self._context_value_matches(place_query, location.admin2)
            }

        ranked = sorted(
            unique.values(),
            key=lambda location: (
                -self._context_relevance(location, requested_state, requested_areas),
                -self._name_relevance(location, place_query),
                int(
                    (location.place_type == "District")
                    != is_explicit_district_search
                ),
                int(
                    not is_explicit_district_search
                    and location.place_type in self._ADMINISTRATIVE_PLACE_TYPES
                ),
                -(location.population or 0),
                location.name.casefold(),
                location.latitude,
                location.longitude,
            ),
        )[:count]
        results = tuple(ranked)
        providers = []
        if self._catalog is not None:
            providers.append("geonames")
        if self._osm_catalog is not None:
            providers.append("osm_city_catalog")
        if primary is not None:
            providers.append(primary.provider)
        if not providers:
            providers.append("geonames")
        return GeocodingResult(
            query=normalized_query,
            results=results,
            count=len(results),
            provider="+".join(providers),
            provider_errors=tuple(provider_errors),
        )

    def _search_local_catalog(
        self,
        place_query: str,
        *,
        requested_state: str | None,
        requested_areas: list[str],
    ) -> list[GeocodedLocation]:
        if self._catalog is None:
            return []

        state_code = (
            self._catalog.state_code_for_name(requested_state)
            if requested_state
            else None
        )
        district_codes: tuple[str, ...] = ()
        if state_code:
            for requested_area in requested_areas:
                district_codes = self._catalog.district_codes_for_name(
                    state_code,
                    requested_area,
                )
                if district_codes:
                    break

        locations = []
        for item in self._catalog.search(
            place_query,
            admin1_code=state_code,
            admin2_codes=district_codes,
        ):
            locations.append(
                GeocodedLocation(
                    name=item["name"],
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                    identifier=int(item["geoname_id"]),
                    feature_code=item["feature_code"] or None,
                    country="India",
                    country_code="IN",
                    admin1=item["admin1_name"] or None,
                    admin2=item["admin2_name"] or None,
                    ascii_name=item["ascii_name"] or None,
                    alternate_names=tuple(item["alternate_names"]),
                    place_type=self._geonames_place_type(
                        item["feature_class"],
                        item["feature_code"],
                    ),
                    source="GeoNames",
                    timezone=item["timezone"],
                    population=item["population"],
                    elevation=item["elevation"],
                )
            )
        return locations

    def _search_local_osm_catalog(
        self,
        place_query: str,
        *,
        requested_state: str | None,
        requested_areas: list[str],
    ) -> list[GeocodedLocation]:
        if self._osm_catalog is None:
            return []

        search_context: dict[str, Any] = {}
        if requested_state:
            search_context["admin1"] = requested_state
        if requested_areas:
            search_context["admin2"] = tuple(requested_areas)

        locations = []
        for item in self._osm_catalog.search(place_query, **search_context):
            locations.append(
                GeocodedLocation(
                    name=item["name"],
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                    identifier=int(item["osm_id"]),
                    feature_code=(
                        f"osm:{item['osm_type']}:{item['place_type']}"
                    ),
                    country=item["country"],
                    country_code=item["country_code"],
                    admin1=item["admin1"] or None,
                    admin2=item["admin2"] or None,
                    admin3=item["admin3"] or None,
                    ascii_name=item["ascii_name"] or None,
                    alternate_names=tuple(item["alternate_names"]),
                    place_type=item["place_type"],
                    source=item["source"],
                    population=item["population"],
                )
            )
        return locations

    @staticmethod
    def _geonames_place_type(feature_class: str, feature_code: str) -> str:
        if feature_code == "PPLX":
            return "Populated-place section or locality"
        if feature_class == "A":
            return {
                "ADM1": "State or territory",
                "ADM2": "District",
                "ADM3": "Third-order administrative area",
                "ADM4": "Fourth-order administrative area",
            }.get(feature_code, "Administrative area")
        return {
            "PPL": "Populated place",
            "PPLA": "Administrative seat",
            "PPLA2": "Second-order administrative seat",
            "PPLA3": "Third-order administrative seat",
            "PPLA4": "Fourth-order administrative seat",
            "PPLC": "Capital",
            "PPLF": "Farm or rural locality",
            "PPLG": "Seat of government",
            "PPLL": "Locality",
            "PPLQ": "Abandoned populated place",
            "PPLR": "Religious populated place",
            "PPLS": "Populated places",
            "STLMT": "Settlement",
        }.get(feature_code, "Populated place")

    @classmethod
    def _fallback_queries(cls, query: str) -> list[str]:
        """Return word-level retries for the place name, never its context."""
        candidates = [query]
        candidates.extend(
            word for word in re.findall(r"[^\W_]+", query, re.UNICODE)
            if len(word) > 2
        )
        unique: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            normalized = cls._normalize_context(candidate)
            if normalized in {"india", "indian"} or normalized in seen:
                continue
            seen.add(normalized)
            unique.append(candidate)
        return unique

    @staticmethod
    def _search_tokens(value: str) -> set[str]:
        normalized = unicodedata.normalize("NFKD", value)
        unaccented = "".join(
            character for character in normalized
            if not unicodedata.combining(character)
        )
        return {
            token.casefold()
            for token in re.findall(r"[^\W_]+", unaccented, re.UNICODE)
            if token.casefold() not in {"india", "indian"}
        }

    @classmethod
    def _normalize_context(cls, value: str) -> str:
        normalized = unicodedata.normalize("NFKD", value)
        unaccented = "".join(
            character for character in normalized
            if not unicodedata.combining(character)
        )
        return " ".join(
            token.casefold()
            for token in re.findall(r"[^\W_]+", unaccented, re.UNICODE)
            if token.casefold() not in {"india", "indian"}
        )

    @classmethod
    def _context_value_matches(cls, requested: str, actual: str | None) -> bool:
        if not actual:
            return False
        normalized_requested = cls._normalize_context(requested)
        normalized_actual = cls._normalize_context(actual)
        if normalized_requested.endswith(" district"):
            normalized_requested = normalized_requested[:-len(" district")].strip()
        if normalized_actual.endswith(" district"):
            normalized_actual = normalized_actual[:-len(" district")].strip()
        expanded_requested = cls._STATE_ABBREVIATIONS.get(
            normalized_requested,
            normalized_requested,
        )
        expanded_actual = cls._STATE_ABBREVIATIONS.get(
            normalized_actual,
            normalized_actual,
        )
        requested_tokens = cls._search_tokens(expanded_requested)
        actual_tokens = cls._search_tokens(expanded_actual)
        return (
            expanded_requested == expanded_actual
            or bool(requested_tokens and requested_tokens.issubset(actual_tokens))
        )

    @classmethod
    def _requested_context(
        cls,
        context_parts: list[str],
    ) -> tuple[str | None, list[str]]:
        requested_state = None
        requested_areas: list[str] = []
        for part in context_parts:
            normalized = cls._normalize_context(part)
            expanded = cls._STATE_ABBREVIATIONS.get(normalized, normalized)
            if expanded in cls._INDIAN_STATES_AND_TERRITORIES:
                requested_state = expanded
            else:
                requested_areas.append(part)
        return requested_state, requested_areas

    @classmethod
    def _matches_context(
        cls,
        location: GeocodedLocation,
        requested_state: str | None,
        requested_areas: list[str],
    ) -> bool:
        if requested_state:
            if not location.admin1 or not cls._context_value_matches(
                requested_state,
                location.admin1,
            ):
                return False

        admin_values = [
            value for value in (location.admin2, location.admin3)
            if value
        ]
        for area in requested_areas:
            if not admin_values:
                return False
            if not any(cls._context_value_matches(area, value) for value in admin_values):
                return False
        return True

    @classmethod
    def _context_relevance(
        cls,
        location: GeocodedLocation,
        requested_state: str | None,
        requested_areas: list[str],
    ) -> int:
        score = 0
        if requested_state and cls._context_value_matches(requested_state, location.admin1):
            score += 100
        for area in requested_areas:
            if any(
                cls._context_value_matches(area, value)
                for value in (location.admin2, location.admin3)
                if value
            ):
                score += 50
        return score

    @classmethod
    def _name_relevance(cls, location: GeocodedLocation, place_query: str) -> int:
        query = cls._normalize_context(place_query)
        query_tokens = cls._search_tokens(place_query)
        names = (
            location.name,
            location.ascii_name or "",
            *location.alternate_names,
        )
        normalized_names = [cls._normalize_context(name) for name in names if name]
        if query in normalized_names:
            return 100
        if any(
            query_tokens and query_tokens.issubset(cls._search_tokens(name))
            for name in names
            if name
        ):
            return 80
        if any(
            len(query_tokens) == 1
            and query_tokens & cls._search_tokens(name)
            for name in names
            if name
        ):
            return 30
        return 0

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._client.close()

    async def __aenter__(self) -> "GeocodingService":
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        await self.close()

    @staticmethod
    def _validate_query(query: str) -> str:
        """Validate and normalize a place-name query."""

        if not isinstance(query, str):
            raise GeocodingValidationError(
                "query must be a string."
            )

        normalized = query.strip()

        if not normalized:
            raise GeocodingValidationError(
                "query cannot be empty."
            )

        if len(normalized) > 200:
            raise GeocodingValidationError(
                "query cannot exceed 200 characters."
            )

        if any(ord(character) < 32 for character in normalized):
            raise GeocodingValidationError(
                "query contains unsupported control characters."
            )

        return normalized

    @staticmethod
    def _normalize_location(
        item: Any,
        *,
        source: str | None = None,
    ) -> GeocodedLocation:
        """Validate and normalize one provider result."""

        if not isinstance(item, dict):
            raise GeocodingResponseError(
                "Each geocoding result must be a JSON object."
            )

        name = item.get("name")
        latitude = item.get("latitude")
        longitude = item.get("longitude")

        if not isinstance(name, str) or not name.strip():
            raise GeocodingResponseError(
                "A geocoding result is missing its place name."
            )

        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (int, float))
        ):
            raise GeocodingResponseError(
                "A geocoding result has an invalid latitude."
            )

        if (
            isinstance(longitude, bool)
            or not isinstance(longitude, (int, float))
        ):
            raise GeocodingResponseError(
                "A geocoding result has an invalid longitude."
            )

        latitude = float(latitude)
        longitude = float(longitude)

        if not -90 <= latitude <= 90:
            raise GeocodingResponseError(
                "A geocoding result has an out-of-range latitude."
            )

        if not -180 <= longitude <= 180:
            raise GeocodingResponseError(
                "A geocoding result has an out-of-range longitude."
            )

        population = item.get("population")

        if population is not None:
            if (
                isinstance(population, bool)
                or not isinstance(population, (int, float))
                or population < 0
            ):
                population = None
            else:
                population = int(population)

        identifier = item.get("id")
        if isinstance(identifier, bool) or not isinstance(identifier, int):
            identifier = None

        elevation = item.get("elevation")

        if (
            isinstance(elevation, bool)
            or not isinstance(elevation, (int, float))
        ):
            elevation = None
        else:
            elevation = float(elevation)

        alternate_names = item.get("alternate_names")
        if not isinstance(alternate_names, (tuple, list)):
            alternate_names = ()

        return GeocodedLocation(
            name=name.strip(),
            latitude=latitude,
            longitude=longitude,
            identifier=identifier,
            feature_code=GeocodingService._optional_string(
                item.get("feature_code")
            ),
            country=GeocodingService._optional_string(
                item.get("country")
            ),
            country_code=GeocodingService._optional_string(
                item.get("country_code")
            ),
            admin1=GeocodingService._optional_string(
                item.get("admin1")
            ),
            admin2=GeocodingService._optional_string(
                item.get("admin2")
            ),
            admin3=GeocodingService._optional_string(
                item.get("admin3")
            ),
            ascii_name=GeocodingService._optional_string(
                item.get("ascii_name")
            ),
            alternate_names=tuple(
                name.strip()
                for name in alternate_names
                if isinstance(name, str) and name.strip()
            ),
            place_type=GeocodingService._optional_string(
                item.get("place_type")
            ),
            source=GeocodingService._optional_string(item.get("source"))
            or source,
            timezone=GeocodingService._optional_string(
                item.get("timezone")
            ),
            population=population,
            elevation=elevation,
        )

    @staticmethod
    def _optional_string(value: Any) -> str | None:
        """Return a clean optional string."""

        if not isinstance(value, str):
            return None

        normalized = value.strip()
        return normalized or None


_default_geocoding_service: GeocodingService | None = None


def get_geocoding_service() -> GeocodingService:
    """Return a lazily initialized process-wide geocoding service."""

    global _default_geocoding_service

    if _default_geocoding_service is None:
        _default_geocoding_service = GeocodingService()

    return _default_geocoding_service


__all__ = [
    "GeocodingService",
    "GeocodingServiceError",
    "GeocodingValidationError",
    "GeocodingAPIError",
    "GeocodingResponseError",
    "GeocodedLocation",
    "GeocodingResult",
    "get_geocoding_service",
]
