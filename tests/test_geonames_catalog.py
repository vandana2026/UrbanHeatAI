import tempfile
import unittest
import zipfile
from pathlib import Path

from geonames_catalog import (
    GeoNamesCatalog,
    get_default_geonames_catalog,
    normalize_place_name,
)


def geonames_row(
    geoname_id,
    name,
    ascii_name,
    alternates,
    latitude,
    longitude,
    feature_class="P",
    feature_code="PPL",
    admin1="35",
    admin2="429",
):
    return "\t".join(
        [
            str(geoname_id),
            name,
            ascii_name,
            alternates,
            latitude,
            longitude,
            feature_class,
            feature_code,
            "IN",
            "",
            admin1,
            admin2,
            "",
            "",
            "1000",
            "",
            "",
            "Asia/Kolkata",
            "2026-01-01",
        ]
    )


class TestGeoNamesCatalog(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        archive = self.root / "geonames_IN.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as source:
            source.writestr(
                "IN.txt",
                "\n".join(
                    [
                        geonames_row(
                            1,
                            "Mahādeva",
                            "Mahadeva",
                            "महादेव,Mahadeva",
                            "24.60",
                            "80.83",
                        ),
                        geonames_row(
                            2,
                            "Mahadeva",
                            "Mahadeva",
                            "",
                            "27.15",
                            "82.02",
                            admin1="36",
                            admin2="110",
                        ),
                        geonames_row(
                            3,
                            "No Coordinates",
                            "No Coordinates",
                            "",
                            "",
                            "",
                        ),
                        geonames_row(
                            4,
                            "Satna District",
                            "Satna District",
                            "",
                            "24.58",
                            "80.83",
                            feature_class="A",
                            feature_code="ADM2",
                        ),
                    ]
                )
                + "\n",
            )

        self.admin1_path = self.root / "admin1.txt"
        self.admin1_path.write_text(
            "IN.35\tMadhya Pradesh\tMadhya Pradesh\n"
            "IN.36\tUttar Pradesh\tUttar Pradesh\n",
            encoding="utf-8",
        )
        self.admin2_path = self.root / "admin2.txt"
        self.admin2_path.write_text(
            "IN.35.429\tSatna\tSatna\n"
            "IN.36.110\tGonda\tGonda\n",
            encoding="utf-8",
        )
        self.catalog = GeoNamesCatalog(
            archive,
            self.admin1_path,
            self.admin2_path,
            self.root / "catalog.sqlite3",
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_normalizes_accents_and_case(self):
        self.assertEqual(normalize_place_name("Mahādeva"), "mahadeva")

    def test_searches_primary_ascii_and_alternate_names(self):
        self.assertEqual(
            [item["geoname_id"] for item in self.catalog.search("Mahadeva")],
            [2, 1],
        )
        self.assertEqual(
            [item["geoname_id"] for item in self.catalog.search("महादेव")],
            [1],
        )

    def test_state_and_district_context_disambiguate_same_name(self):
        state_code = self.catalog.state_code_for_name("Madhya Pradesh")
        district_codes = self.catalog.district_codes_for_name(
            state_code,
            "Satna",
        )
        results = self.catalog.search(
            "Mahadeva",
            admin1_code=state_code,
            admin2_codes=district_codes,
        )

        self.assertEqual([item["geoname_id"] for item in results], [1])
        self.assertEqual(results[0]["admin1_name"], "Madhya Pradesh")
        self.assertEqual(results[0]["admin2_name"], "Satna")

    def test_skips_rows_without_valid_coordinates(self):
        results = self.catalog.search("Coordinates")
        self.assertEqual(results, [])

    def test_includes_administrative_and_populated_place_records(self):
        self.assertEqual(len(self.catalog.search("Satna District")), 1)

    def test_bundled_catalog_searches_all_heatmap_cities(self):
        catalog = get_default_geonames_catalog()
        if catalog is None:
            self.skipTest("Bundled GeoNames files are not installed.")

        cities = {
            "Delhi": "Delhi",
            "Jaipur": "Rajasthan",
            "Bhopal": "Madhya Pradesh",
            "Indore": "Madhya Pradesh",
            "Jabalpur": "Madhya Pradesh",
            "Mumbai": "Maharashtra",
            "Nagpur": "Maharashtra",
            "Gwalior": "Madhya Pradesh",
            "Lucknow": "Uttar Pradesh",
            "Pune": "Maharashtra",
            "Chennai": "Tamil Nadu",
            "Kolkata": "West Bengal",
            "Hyderabad": "Telangana",
            "Ahmedabad": "Gujarat",
            "Satna": "Madhya Pradesh",
        }
        for city, state in cities.items():
            with self.subTest(city=city):
                state_code = catalog.state_code_for_name(state)
                results = catalog.search(city, admin1_code=state_code)
                self.assertTrue(
                    any(
                        normalize_place_name(city)
                        in {
                            normalize_place_name(item["name"]),
                            normalize_place_name(item["ascii_name"]),
                        }
                        for item in results
                    ),
                    f"{city} was not found in {state}.",
                )


if __name__ == "__main__":
    unittest.main()
