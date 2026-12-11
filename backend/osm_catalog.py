"""Local SQLite search index for the 15-city OpenStreetMap snapshot."""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import unicodedata
from typing import Any

from geonames_catalog import normalize_place_name


class OSMPlaceCatalogError(Exception):
    """Raised when the local OSM place catalog cannot be read or built."""


class OSMPlaceCatalog:
    """Build and query an ODbL-attributed SQLite FTS index."""

    CATALOG_VERSION = "1"
    SOURCE_LABEL = "OpenStreetMap (ODbL city-area snapshot)"
    PLACE_TYPES = {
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

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)

    @staticmethod
    def _source_signature(snapshot_path: Path) -> str:
        try:
            digest = hashlib.sha256()
            with snapshot_path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as error:
            raise OSMPlaceCatalogError(
                "The OpenStreetMap city-area snapshot is unavailable."
            ) from error
        return f"{snapshot_path.name}:{digest.hexdigest()}"

    def is_current(self, snapshot_path: Path) -> bool:
        """Return whether the index was built from the current snapshot."""

        if not self.database_path.is_file():
            return False
        try:
            with closing(sqlite3.connect(self.database_path)) as connection:
                metadata = dict(
                    connection.execute(
                        """
                        SELECT key, value
                        FROM catalog_metadata
                        WHERE key IN ('source_signature', 'catalog_version')
                        """
                    ).fetchall()
                )
        except sqlite3.Error as error:
            raise OSMPlaceCatalogError(
                "The local OpenStreetMap search index is invalid."
            ) from error
        return (
            metadata.get("source_signature")
            == self._source_signature(snapshot_path)
            and metadata.get("catalog_version") == self.CATALOG_VERSION
        )

    def build(self, snapshot_path: Path) -> int:
        """Build the index atomically from a validated Overpass snapshot."""

        snapshot_path = Path(snapshot_path)
        signature = self._source_signature(snapshot_path)
        try:
            with snapshot_path.open(encoding="utf-8") as source:
                payload = json.load(source)
        except (OSError, json.JSONDecodeError) as error:
            raise OSMPlaceCatalogError(
                "The OpenStreetMap city-area snapshot is invalid."
            ) from error

        areas = payload.get("areas") if isinstance(payload, dict) else None
        if not isinstance(areas, list) or not areas:
            raise OSMPlaceCatalogError(
                "The OpenStreetMap snapshot contains no city areas."
            )

        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.database_path.with_name(
            f".{self.database_path.name}.{os.getpid()}.tmp"
        )
        try:
            with closing(sqlite3.connect(temporary_path)) as connection:
                connection.execute("PRAGMA journal_mode = OFF")
                connection.execute("PRAGMA synchronous = OFF")
                connection.executescript(
                    """
                    CREATE TABLE places (
                        id INTEGER PRIMARY KEY,
                        osm_type TEXT NOT NULL,
                        osm_id INTEGER NOT NULL,
                        name TEXT NOT NULL,
                        ascii_name TEXT NOT NULL,
                        alternate_names TEXT NOT NULL,
                        name_norm TEXT NOT NULL,
                        ascii_name_norm TEXT NOT NULL,
                        latitude REAL NOT NULL,
                        longitude REAL NOT NULL,
                        place_type TEXT NOT NULL,
                        admin1 TEXT NOT NULL,
                        admin1_norm TEXT NOT NULL,
                        admin2 TEXT NOT NULL,
                        admin2_norm TEXT NOT NULL,
                        admin3 TEXT NOT NULL,
                        population INTEGER,
                        coverage_city TEXT NOT NULL,
                        relation_id INTEGER NOT NULL,
                        UNIQUE(osm_type, osm_id, admin2_norm)
                    );
                    CREATE INDEX places_admin_context_idx
                        ON places(admin1_norm, admin2_norm);
                    CREATE VIRTUAL TABLE place_search USING fts5(
                        name,
                        ascii_name,
                        alternate_names,
                        tokenize = 'unicode61 remove_diacritics 2'
                    );
                    CREATE TABLE catalog_metadata (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );
                    """
                )

                batch: list[tuple[Any, ...]] = []
                for area in areas:
                    if not isinstance(area, dict):
                        continue
                    metadata = area.get("area")
                    elements = area.get("elements")
                    if not isinstance(metadata, dict) or not isinstance(elements, list):
                        continue

                    city = self._text(metadata.get("city"))
                    state = self._text(metadata.get("state"))
                    district = self._text(metadata.get("district"))
                    relation_id = metadata.get("relation_id")
                    try:
                        relation_id = int(relation_id)
                    except (TypeError, ValueError):
                        continue
                    if not city or not state or not district:
                        continue

                    for element in elements:
                        row = self._make_row(
                            element,
                            city=city,
                            state=state,
                            district=district,
                            relation_id=relation_id,
                        )
                        if row is None:
                            continue
                        batch.append(row)
                        if len(batch) >= 2000:
                            connection.executemany(self._insert_sql(), batch)
                            batch.clear()

                if batch:
                    connection.executemany(self._insert_sql(), batch)
                indexed_count = connection.execute(
                    "SELECT COUNT(*) FROM places"
                ).fetchone()[0]

                connection.execute(
                    """
                    INSERT INTO place_search(rowid, name, ascii_name, alternate_names)
                    SELECT id, name, ascii_name, alternate_names
                    FROM places
                    """
                )
                connection.executemany(
                    """
                    INSERT INTO catalog_metadata(key, value)
                    VALUES (?, ?)
                    """,
                    (
                        ("source_signature", signature),
                        ("catalog_version", self.CATALOG_VERSION),
                        ("source", "OpenStreetMap contributors via Overpass API"),
                        ("license", "Open Database License (ODbL)"),
                        ("indexed_place_count", str(indexed_count)),
                    ),
                )
                connection.commit()
            os.replace(temporary_path, self.database_path)
        except Exception as error:
            temporary_path.unlink(missing_ok=True)
            if isinstance(error, OSMPlaceCatalogError):
                raise
            raise OSMPlaceCatalogError(
                "Unable to build the local OpenStreetMap search index."
            ) from error
        return indexed_count

    @classmethod
    def _make_row(
        cls,
        element: Any,
        *,
        city: str,
        state: str,
        district: str,
        relation_id: int,
    ) -> tuple[Any, ...] | None:
        if not isinstance(element, dict):
            return None
        tags = element.get("tags")
        if not isinstance(tags, dict):
            return None

        place_type = cls._text(tags.get("place"))
        if place_type not in cls.PLACE_TYPES:
            return None

        name = cls._text(tags.get("name")) or cls._text(tags.get("name:en"))
        if not name:
            return None
        ascii_name = cls._text(tags.get("name:en"))
        aliases = {
            alias.strip()
            for key, value in tags.items()
            if (
                key in {
                    "alt_name",
                    "alt_name:en",
                    "official_name",
                    "short_name",
                    "loc_name",
                    "old_name",
                }
                or re.fullmatch(
                    r"name:[a-z]{2,3}(?:[-_][a-z0-9]{2,8})*",
                    key,
                    re.IGNORECASE,
                )
            )
            and isinstance(value, str)
            for alias in re.split(r"[;|]", value)
            if alias.strip() and alias.strip().casefold() != name.casefold()
        }
        if ascii_name and ascii_name.casefold() != name.casefold():
            aliases.add(ascii_name)

        coordinates = element.get("center", element)
        if not isinstance(coordinates, dict):
            return None
        try:
            latitude = float(coordinates["lat"])
            longitude = float(coordinates["lon"])
            osm_id = int(element["id"])
        except (KeyError, TypeError, ValueError):
            return None
        if not (
            -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            return None

        population = None
        try:
            population = int(float(str(tags.get("population", "")).replace(",", "")))
            if population < 0:
                population = None
        except (TypeError, ValueError):
            pass

        admin3 = (
            cls._text(tags.get("addr:subdistrict"))
            or cls._text(tags.get("addr:city_district"))
            or ""
        )
        osm_type = cls._text(element.get("type"))
        if osm_type not in {"node", "way", "relation"}:
            return None
        alias_text = json.dumps(sorted(aliases), ensure_ascii=False)
        return (
            osm_type,
            osm_id,
            name,
            ascii_name,
            alias_text,
            normalize_place_name(name),
            normalize_place_name(ascii_name),
            latitude,
            longitude,
            place_type,
            state,
            normalize_place_name(state),
            district,
            normalize_place_name(district),
            admin3,
            population,
            city,
            relation_id,
        )

    @staticmethod
    def _text(value: Any) -> str:
        return value.strip() if isinstance(value, str) else ""

    @staticmethod
    def _insert_sql() -> str:
        return """
            INSERT OR IGNORE INTO places (
                osm_type, osm_id, name, ascii_name, alternate_names,
                name_norm, ascii_name_norm, latitude, longitude, place_type,
                admin1, admin1_norm, admin2, admin2_norm, admin3, population,
                coverage_city, relation_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

    @staticmethod
    def _fts_query(query: str) -> str:
        tokens = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", query), re.UNICODE)
        return " AND ".join(f'"{token}"*' for token in tokens)

    def search(
        self,
        query: str,
        *,
        limit: int = 500,
        admin1: str | None = None,
        admin2: tuple[str, ...] = (),
    ) -> list[dict[str, Any]]:
        """Search OSM place names and aliases in the local city-area index."""

        fts_query = self._fts_query(query)
        if not fts_query:
            return []
        if not self.database_path.is_file():
            raise OSMPlaceCatalogError(
                "The local OpenStreetMap search index is not built."
            )

        normalized_query = normalize_place_name(query)
        filters = ["place_search MATCH ?"]
        parameters: list[Any] = [fts_query]
        normalized_admin1 = normalize_place_name(admin1) if admin1 else ""
        if normalized_admin1:
            filters.append("places.admin1_norm = ?")
            parameters.append(normalized_admin1)

        normalized_admin2 = []
        for area in admin2:
            normalized_area = normalize_place_name(area)
            if normalized_area.endswith(" district"):
                normalized_area = normalized_area[:-len(" district")].strip()
            if normalized_area and normalized_area not in normalized_admin2:
                normalized_admin2.append(normalized_area)
        if normalized_admin2:
            area_filters = []
            for area in normalized_admin2:
                area_filters.append(
                    "(places.admin2_norm = ? OR places.admin2_norm LIKE ?)"
                )
                parameters.extend((area, f"{area} %"))
            filters.append(f"({' OR '.join(area_filters)})")

        parameters.extend((normalized_query, normalized_query, limit))
        try:
            with closing(sqlite3.connect(self.database_path)) as connection:
                connection.row_factory = sqlite3.Row
                rows = connection.execute(
                    f"""
                    SELECT places.*
                    FROM place_search
                    JOIN places ON places.id = place_search.rowid
                    WHERE {' AND '.join(filters)}
                    ORDER BY
                        CASE
                            WHEN places.name_norm = ? THEN 0
                            WHEN places.ascii_name_norm = ? THEN 1
                            ELSE 2
                        END,
                        COALESCE(places.population, 0) DESC,
                        places.name COLLATE NOCASE,
                        places.latitude,
                        places.longitude
                    LIMIT ?
                    """,
                    parameters,
                ).fetchall()
        except sqlite3.Error as error:
            raise OSMPlaceCatalogError(
                "The local OpenStreetMap search index could not be queried."
            ) from error

        results = []
        for row in rows:
            item = dict(row)
            try:
                item["alternate_names"] = json.loads(item["alternate_names"])
            except json.JSONDecodeError as error:
                raise OSMPlaceCatalogError(
                    "The local OpenStreetMap search index contains invalid aliases."
                ) from error
            item["country"] = "India"
            item["country_code"] = "IN"
            item["source"] = self.SOURCE_LABEL
            item["place_type"] = item["place_type"].replace("_", " ").title()
            results.append(item)
        return results


def get_default_osm_place_catalog() -> OSMPlaceCatalog | None:
    """Load the generated city-area index when it is present and current."""

    project_root = Path(__file__).resolve().parents[1]
    snapshot = project_root / "data" / "raw" / "osm" / "india_15cities.json"
    database = (
        project_root
        / "data"
        / "processed"
        / "openstreetmap_15cities.sqlite3"
    )
    if not (snapshot.is_file() and database.is_file()):
        return None

    catalog = OSMPlaceCatalog(database)
    if not catalog.is_current(snapshot):
        raise OSMPlaceCatalogError(
            "The local OpenStreetMap index is stale. Run "
            "scripts/update_osm_city_places.py before starting the backend."
        )
    return catalog
