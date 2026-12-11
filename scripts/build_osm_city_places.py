"""Build the local OSM place index from the saved 15-city snapshot."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from backend.osm_catalog import OSMPlaceCatalog


if __name__ == "__main__":
    snapshot = PROJECT_ROOT / "data" / "raw" / "osm" / "india_15cities.json"
    database = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "openstreetmap_15cities.sqlite3"
    )
    if not snapshot.is_file():
        raise SystemExit(
            "The OSM city-area snapshot is missing. Run "
            "scripts/update_osm_city_places.py first."
        )
    count = OSMPlaceCatalog(database).build(snapshot)
    print(f"Indexed {count} OSM place objects: {database}")
