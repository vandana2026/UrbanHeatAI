"""Indexed local search over the GeoNames India gazetteer extract."""

from __future__ import annotations

import json
import os
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import unicodedata
import zipfile
from typing import Any


class GeoNamesCatalogError(Exception):
    """Raised when the local GeoNames catalog cannot be built or queried."""


def normalize_place_name(value: str) -> str:
    """Normalize accents, punctuation, and case for matching."""

    decomposed = unicodedata.normalize("NFKD", value)
    unaccented = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    return " ".join(
        token.casefold()
        for token in re.findall(r"[^\W_]+", unaccented, re.UNICODE)
    )


def _read_admin_codes(path: Path) -> dict[str, tuple[str, str]]:
    codes: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8") as file:
        for line in file:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) >= 3 and parts[0].startswith("IN."):
                codes[parts[0]] = (
                    parts[1].strip(),
                    parts[2].strip(),
                )
    return codes


class GeoNamesCatalog:
    """Build and query a local SQLite FTS index for India place records."""

    CATALOG_VERSION = "2"

    def __init__(
        self,
        archive_path: Path,
        admin1_path: Path,
        admin2_path: Path,
        database_path: Path,
    ) -> None:
        self.archive_path = Path(archive_path)
        self.admin1_path = Path(admin1_path)
        self.admin2_path = Path(admin2_path)
        self.database_path = Path(database_path)
        self._ensure_database()

    def _source_signature(self) -> str:
        parts = []
        for path in (self.archive_path, self.admin1_path, self.admin2_path):
            try:
                stat = path.stat()
            except OSError as error:
                raise GeoNamesCatalogError(
                    f"GeoNames source file is unavailable: {path.name}"
                ) from error
            parts.append(f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}")
        return "|".join(parts)

    def _ensure_database(self) -> None:
        signature = self._source_signature()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        if self.database_path.is_file():
            try:
                with closing(sqlite3.connect(self.database_path)) as connection:
                    values = dict(
                        connection.execute(
                            """
                            SELECT key, value
                            FROM catalog_metadata
                            WHERE key IN ('source_signature', 'catalog_version')
                            """
                        ).fetchall()
                    )
                if (
                    values.get("source_signature") == signature
                    and values.get("catalog_version") == self.CATALOG_VERSION
                ):
                    return
            except sqlite3.Error:
                pass

        temporary_path = self.database_path.with_name(
            f".{self.database_path.name}.{os.getpid()}.tmp"
        )
        try:
            self._build_database(temporary_path, signature)
            os.replace(temporary_path, self.database_path)
        except Exception as error:
            temporary_path.unlink(missing_ok=True)
            if isinstance(error, GeoNamesCatalogError):
                raise
            raise GeoNamesCatalogError(
                "Unable to build the local GeoNames search index."
            ) from error

    def _build_database(self, database_path: Path, signature: str) -> None:
        admin1_names = _read_admin_codes(self.admin1_path)
        admin2_names = _read_admin_codes(self.admin2_path)

        try:
            with zipfile.ZipFile(self.archive_path) as archive:
                source_name = next(
                    (
                        item.filename
                        for item in archive.infolist()
                        if item.filename.lower().endswith(".txt")
                        and Path(item.filename).name.casefold() == "in.txt"
                    ),
                    None,
                )
                if source_name is None:
                    raise GeoNamesCatalogError(
                        "The GeoNames archive does not contain IN.txt."
                    )

                with closing(sqlite3.connect(database_path)) as connection:
                    connection.execute("PRAGMA journal_mode = OFF")
                    connection.execute("PRAGMA synchronous = OFF")
                    connection.execute(
                        """
                        CREATE TABLE places (
                            geoname_id INTEGER PRIMARY KEY,
                            name TEXT NOT NULL,
                            ascii_name TEXT NOT NULL,
                            alternate_names TEXT NOT NULL,
                            name_norm TEXT NOT NULL,
                            ascii_name_norm TEXT NOT NULL,
                            latitude REAL NOT NULL,
                            longitude REAL NOT NULL,
                            feature_class TEXT NOT NULL,
                            feature_code TEXT NOT NULL,
                            country_code TEXT NOT NULL,
                            admin1_code TEXT NOT NULL,
                            admin1_name TEXT NOT NULL,
                            admin1_name_norm TEXT NOT NULL,
                            admin2_code TEXT NOT NULL,
                            admin2_name TEXT NOT NULL,
                            admin2_name_norm TEXT NOT NULL,
                            admin3_code TEXT NOT NULL,
                            admin4_code TEXT NOT NULL,
                            population INTEGER,
                            elevation REAL,
                            timezone TEXT,
                            modified_date TEXT
                        )
                        """
                    )
                    connection.execute(
                        """
                        CREATE TABLE catalog_metadata (
                            key TEXT PRIMARY KEY,
                            value TEXT NOT NULL
                        )
                        """
                    )
                    connection.execute(
                        """
                        CREATE TABLE admin1_lookup (
                            admin1_code TEXT NOT NULL,
                            admin1_name_norm TEXT NOT NULL,
                            PRIMARY KEY (admin1_code, admin1_name_norm)
                        )
                        """
                    )
                    connection.execute(
                        """
                        CREATE TABLE admin2_lookup (
                            admin1_code TEXT NOT NULL,
                            admin2_code TEXT NOT NULL,
                            admin2_name_norm TEXT NOT NULL,
                            PRIMARY KEY (
                                admin1_code, admin2_code, admin2_name_norm
                            )
                        )
                        """
                    )

                    batch: list[tuple[Any, ...]] = []
                    with archive.open(source_name) as source:
                        for raw_line in source:
                            fields = raw_line.decode("utf-8").rstrip(
                                "\r\n"
                            ).split("\t")
                            if len(fields) != 19:
                                continue

                            (
                                geoname_id,
                                name,
                                ascii_name,
                                alternate_names,
                                latitude,
                                longitude,
                                feature_class,
                                feature_code,
                                country_code,
                                _country_codes,
                                admin1_code,
                                admin2_code,
                                admin3_code,
                                admin4_code,
                                population,
                                elevation,
                                _dem,
                                timezone,
                                modified_date,
                            ) = fields

                            if country_code != "IN" or feature_class not in {"P", "A"}:
                                continue
                            try:
                                numeric_latitude = float(latitude)
                                numeric_longitude = float(longitude)
                                if not (
                                    -90 <= numeric_latitude <= 90
                                    and -180 <= numeric_longitude <= 180
                                ):
                                    continue
                                numeric_id = int(geoname_id)
                            except (TypeError, ValueError):
                                continue

                            admin1_key = f"IN.{admin1_code}"
                            admin2_key = f"{admin1_key}.{admin2_code}"
                            admin1_name, admin1_ascii = admin1_names.get(
                                admin1_key,
                                ("", ""),
                            )
                            admin2_name, admin2_ascii = admin2_names.get(
                                admin2_key,
                                ("", ""),
                            )
                            normalized_alternates = [
                                alias.strip()
                                for alias in alternate_names.split(",")
                                if alias.strip()
                            ]

                            try:
                                numeric_population = int(population) if population else None
                            except ValueError:
                                numeric_population = None
                            try:
                                numeric_elevation = float(elevation) if elevation else None
                            except ValueError:
                                numeric_elevation = None

                            batch.append(
                                (
                                    numeric_id,
                                    name.strip(),
                                    ascii_name.strip(),
                                    json.dumps(
                                        normalized_alternates,
                                        ensure_ascii=False,
                                    ),
                                    normalize_place_name(name),
                                    normalize_place_name(ascii_name),
                                    numeric_latitude,
                                    numeric_longitude,
                                    feature_class,
                                    feature_code,
                                    country_code,
                                    admin1_code,
                                    admin1_name or admin1_ascii,
                                    normalize_place_name(admin1_ascii or admin1_name),
                                    admin2_code,
                                    admin2_name or admin2_ascii,
                                    normalize_place_name(admin2_ascii or admin2_name),
                                    admin3_code,
                                    admin4_code,
                                    numeric_population,
                                    numeric_elevation,
                                    timezone or None,
                                    modified_date or None,
                                )
                            )
                            if len(batch) >= 5000:
                                connection.executemany(
                                    self._insert_sql(),
                                    batch,
                                )
                                batch.clear()

                    if batch:
                        connection.executemany(self._insert_sql(), batch)

                    connection.execute(
                        "CREATE INDEX places_admin1_idx ON places(admin1_code)"
                    )
                    connection.execute(
                        "CREATE INDEX places_admin2_idx ON places(admin1_code, admin2_code)"
                    )
                    connection.execute(
                        "CREATE INDEX places_admin1_name_idx ON places(admin1_name_norm)"
                    )
                    connection.execute(
                        "CREATE INDEX places_admin2_name_idx ON places(admin1_code, admin2_name_norm)"
                    )
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO admin1_lookup(
                            admin1_code, admin1_name_norm
                        )
                        SELECT admin1_code, admin1_name_norm
                        FROM places
                        WHERE admin1_name_norm != ''
                        """
                    )
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO admin2_lookup(
                            admin1_code, admin2_code, admin2_name_norm
                        )
                        SELECT admin1_code, admin2_code, admin2_name_norm
                        FROM places
                        WHERE admin2_name_norm != ''
                        """
                    )
                    connection.execute(
                        """
                        CREATE INDEX admin2_lookup_state_idx
                        ON admin2_lookup(admin1_code, admin2_name_norm)
                        """
                    )
                    connection.execute(
                        """
                        CREATE VIRTUAL TABLE place_search USING fts5(
                            name,
                            ascii_name,
                            alternate_names,
                            tokenize = 'unicode61 remove_diacritics 2'
                        )
                        """
                    )
                    connection.execute(
                        """
                        INSERT INTO place_search(
                            rowid, name, ascii_name, alternate_names
                        )
                        SELECT geoname_id, name, ascii_name, alternate_names
                        FROM places
                        """
                    )
                    connection.execute(
                        """
                        INSERT INTO catalog_metadata(key, value)
                        VALUES ('source_signature', ?)
                        """,
                        (signature,),
                    )
                    connection.execute(
                        """
                        INSERT INTO catalog_metadata(key, value)
                        VALUES ('catalog_version', ?)
                        """,
                        (self.CATALOG_VERSION,),
                    )
                    connection.commit()
        except zipfile.BadZipFile as error:
            raise GeoNamesCatalogError(
                "The GeoNames India archive is not a valid ZIP file."
            ) from error

    @staticmethod
    def _insert_sql() -> str:
        return """
            INSERT OR IGNORE INTO places (
                geoname_id, name, ascii_name, alternate_names, name_norm,
                ascii_name_norm, latitude, longitude, feature_class,
                feature_code, country_code, admin1_code, admin1_name,
                admin1_name_norm, admin2_code, admin2_name,
                admin2_name_norm, admin3_code, admin4_code, population,
                elevation, timezone, modified_date
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?
            )
        """

    @staticmethod
    def _fts_query(query: str) -> str:
        tokens = re.findall(r"[^\W_]+", query, re.UNICODE)
        return " AND ".join(f'"{token}"*' for token in tokens)

    def state_code_for_name(self, requested_name: str) -> str | None:
        requested = normalize_place_name(requested_name)
        if not requested:
            return None

        with closing(sqlite3.connect(self.database_path)) as connection:
            rows = connection.execute(
                """
                SELECT admin1_code, admin1_name_norm
                FROM admin1_lookup
                """
            ).fetchall()
        matching = [
            code
            for code, actual in rows
            if actual == requested
            or requested in actual.split()
        ]
        return matching[0] if len(set(matching)) == 1 else None

    def district_codes_for_name(
        self,
        state_code: str,
        requested_name: str,
    ) -> tuple[str, ...]:
        requested = normalize_place_name(requested_name)
        if requested.endswith(" district"):
            requested = requested[:-len(" district")].strip()
        if not requested:
            return ()

        with closing(sqlite3.connect(self.database_path)) as connection:
            rows = connection.execute(
                """
                SELECT admin2_code, admin2_name_norm
                FROM admin2_lookup
                WHERE admin1_code = ? AND admin2_name_norm != ''
                """,
                (state_code,),
            ).fetchall()

        def matches(actual: str) -> bool:
            if actual == requested:
                return True
            return (
                actual == f"{requested} district"
                or actual == f"{requested} district division"
            )

        return tuple(sorted({code for code, actual in rows if matches(actual)}))

    def search(
        self,
        query: str,
        *,
        limit: int = 500,
        admin1_code: str | None = None,
        admin2_codes: tuple[str, ...] = (),
    ) -> list[dict[str, Any]]:
        fts_query = self._fts_query(query)
        if not fts_query:
            return []

        sql = """
            SELECT places.*
            FROM place_search
            JOIN places ON places.geoname_id = place_search.rowid
            WHERE place_search MATCH ?
        """
        parameters: list[Any] = [fts_query]
        if admin1_code:
            sql += " AND places.admin1_code = ?"
            parameters.append(admin1_code)
        if admin2_codes:
            placeholders = ",".join("?" for _ in admin2_codes)
            sql += f" AND places.admin2_code IN ({placeholders})"
            parameters.extend(admin2_codes)
        sql += """
            ORDER BY
                CASE
                    WHEN places.name_norm = ? THEN 0
                    WHEN places.ascii_name_norm = ? THEN 1
                    ELSE 2
                END,
                COALESCE(places.population, 0) DESC,
                places.name COLLATE NOCASE
            LIMIT ?
        """
        normalized_query = normalize_place_name(query)
        parameters.extend((normalized_query, normalized_query, limit))

        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(sql, parameters).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["alternate_names"] = json.loads(item["alternate_names"])
            results.append(item)
        return results


def get_default_geonames_catalog() -> GeoNamesCatalog | None:
    """Return the project catalog when its licensed source files are present."""

    project_root = Path(__file__).resolve().parents[1]
    raw_dir = project_root / "data" / "raw"
    archive = raw_dir / "geonames_IN.zip"
    admin1 = raw_dir / "geonames_admin1CodesASCII.txt"
    admin2 = raw_dir / "geonames_admin2Codes.txt"
    if not (archive.is_file() and admin1.is_file() and admin2.is_file()):
        return None

    database = project_root / "data" / "processed" / "geonames_IN.sqlite3"
    return GeoNamesCatalog(archive, admin1, admin2, database)
