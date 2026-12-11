import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.geonames_catalog import get_default_geonames_catalog


if __name__ == "__main__":
    catalog = get_default_geonames_catalog()
    if catalog is None:
        raise SystemExit(
            "GeoNames sources are missing. Place the India archive and both "
            "admin-code files under data/raw/."
        )
    print(f"GeoNames search index is ready: {catalog.database_path}")
