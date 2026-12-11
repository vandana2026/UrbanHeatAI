"""Refresh the local OSM place index for the configured 15 city areas."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from backend.osm_catalog import OSMPlaceCatalog


OVERPASS_ENDPOINTS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)
MIN_REQUEST_INTERVAL_SECONDS = 1.1
RELATION_AREA_OFFSET = 3_600_000_000
PLACE_TYPES = (
    "borough|city|hamlet|isolated_dwelling|locality|municipality|"
    "neighbourhood|quarter|suburb|town|village|ward"
)

CITY_AREAS = (
    ("Delhi", "Delhi", "Delhi", 1_942_586, 4),
    ("Jaipur", "Rajasthan", "Jaipur", 1_950_062, 5),
    ("Bhopal", "Madhya Pradesh", "Bhopal", 1_976_080, 5),
    ("Indore", "Madhya Pradesh", "Indore", 1_976_160, 5),
    ("Jabalpur", "Madhya Pradesh", "Jabalpur", 1_982_904, 5),
    ("Mumbai", "Maharashtra", "Mumbai City District", 7_964_376, 5),
    ("Mumbai", "Maharashtra", "Mumbai Suburban District", 7_964_375, 5),
    ("Nagpur", "Maharashtra", "Nagpur", 1_991_091, 5),
    ("Gwalior", "Madhya Pradesh", "Gwalior", 1_973_950, 5),
    ("Lucknow", "Uttar Pradesh", "Lucknow", 1_959_018, 5),
    ("Pune", "Maharashtra", "Pune", 1_986_140, 5),
    ("Chennai", "Tamil Nadu", "Chennai District", 7_910_817, 5),
    ("Kolkata", "West Bengal", "Kolkata", 10_371_838, 5),
    ("Hyderabad", "Telangana", "Hyderabad", 7_255_986, 5),
    ("Ahmedabad", "Gujarat", "Ahmedabad", 1_953_566, 5),
    ("Satna", "Madhya Pradesh", "Satna", 1_973_984, 5),
)


class OverpassImporter:
    """Fetch one verified administrative area at a time."""

    def __init__(self) -> None:
        self._client = httpx.Client(
            timeout=httpx.Timeout(connect=15, read=120, write=30, pool=15),
            headers={
                "User-Agent": "UrbanHeatAI/1.0",
                "Accept": "application/json",
            },
        )
        self._last_request_started = 0.0

    def close(self) -> None:
        self._client.close()

    def fetch_area(self, area: tuple[str, str, str, int, int]) -> list[dict[str, Any]]:
        city, state, district, relation_id, _admin_level = area
        area_id = RELATION_AREA_OFFSET + relation_id
        query = (
            "[out:json][timeout:90];"
            f"area({area_id})->.target;"
            f'(nwr(area.target)["place"~"^({PLACE_TYPES})$"];);'
            "out center tags;"
        )
        errors: list[str] = []
        for endpoint in OVERPASS_ENDPOINTS:
            self._wait_for_slot()
            try:
                response = self._client.post(
                    endpoint,
                    data={"data": query},
                )
                self._last_request_started = time.monotonic()
                response.raise_for_status()
            except httpx.HTTPStatusError as error:
                self._last_request_started = time.monotonic()
                if error.response.status_code not in {429, 502, 503, 504}:
                    raise RuntimeError(
                        f"Overpass rejected the {district} query "
                        f"(HTTP {error.response.status_code})."
                    ) from error
                errors.append(f"{endpoint}: HTTP {error.response.status_code}")
                continue
            except httpx.RequestError as error:
                self._last_request_started = time.monotonic()
                errors.append(f"{endpoint}: {error.__class__.__name__}")
                continue

            try:
                payload = response.json()
            except ValueError as error:
                raise RuntimeError(
                    f"Overpass returned invalid JSON for {district}."
                ) from error
            if not isinstance(payload, dict) or not isinstance(
                payload.get("elements"),
                list,
            ):
                raise RuntimeError(
                    f"Overpass returned an unexpected response for {district}."
                )
            if payload.get("remark"):
                raise RuntimeError(
                    f"Overpass could not complete the {district} query: "
                    f"{payload['remark']}"
                )
            elements = payload["elements"]
            if not elements:
                raise RuntimeError(
                    f"Overpass returned no place records for {district}; "
                    "the snapshot was not updated."
                )
            return elements

        raise RuntimeError(
            f"Overpass failed for {district}: {'; '.join(errors)}"
        )

    def _wait_for_slot(self) -> None:
        remaining = MIN_REQUEST_INTERVAL_SECONDS - (
            time.monotonic() - self._last_request_started
        )
        if self._last_request_started and remaining > 0:
            time.sleep(remaining)


def main() -> None:
    raw_directory = PROJECT_ROOT / "data" / "raw" / "osm"
    processed_directory = PROJECT_ROOT / "data" / "processed"
    raw_directory.mkdir(parents=True, exist_ok=True)
    processed_directory.mkdir(parents=True, exist_ok=True)
    snapshot_path = raw_directory / "india_15cities.json"
    database_path = processed_directory / "openstreetmap_15cities.sqlite3"

    importer = OverpassImporter()
    areas = []
    try:
        for city_area in CITY_AREAS:
            city, _state, district, _relation_id, _admin_level = city_area
            elements = importer.fetch_area(city_area)
            print(f"{district}: {len(elements)} OSM place objects")
            areas.append(
                {
                    "area": {
                        "city": city,
                        "state": city_area[1],
                        "district": district,
                        "relation_id": city_area[3],
                        "admin_level": city_area[4],
                    },
                    "elements": elements,
                }
            )
    finally:
        importer.close()

    payload = {
        "source": "OpenStreetMap contributors via Overpass API",
        "license": "Open Database License (ODbL)",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "areas": areas,
    }
    with tempfile.TemporaryDirectory(
        prefix=".osm-city-snapshot.",
        dir=raw_directory,
    ) as temporary_directory:
        candidate_snapshot = Path(temporary_directory) / snapshot_path.name
        with candidate_snapshot.open(
            "w",
            encoding="utf-8",
            newline="\n",
        ) as file:
            json.dump(payload, file, ensure_ascii=False, separators=(",", ":"))

        candidate_database = processed_directory / (
            f".{database_path.name}.{os.getpid()}.candidate"
        )
        backup_snapshot = None
        try:
            indexed_count = OSMPlaceCatalog(candidate_database).build(
                candidate_snapshot
            )
            if snapshot_path.exists():
                descriptor, backup_name = tempfile.mkstemp(
                    prefix=".india_15cities.previous.",
                    dir=raw_directory,
                )
                os.close(descriptor)
                backup_candidate = Path(backup_name)
                try:
                    shutil.copy2(snapshot_path, backup_candidate)
                except OSError:
                    backup_candidate.unlink(missing_ok=True)
                    raise
                backup_snapshot = backup_candidate
            os.replace(candidate_snapshot, snapshot_path)
            os.replace(candidate_database, database_path)
        except Exception:
            if backup_snapshot and backup_snapshot.exists():
                os.replace(backup_snapshot, snapshot_path)
            elif snapshot_path.exists() and not candidate_snapshot.exists():
                snapshot_path.unlink()
            raise
        finally:
            if candidate_database.exists():
                candidate_database.unlink()
            if backup_snapshot and backup_snapshot.exists():
                backup_snapshot.unlink()

    print(f"Indexed {indexed_count} OSM place objects: {database_path}")
    print(f"Snapshot saved: {snapshot_path}")


if __name__ == "__main__":
    main()
