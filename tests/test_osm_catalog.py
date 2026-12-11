import json
import tempfile
import unittest
from pathlib import Path

from osm_catalog import OSMPlaceCatalog


class TestOSMPlaceCatalog(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.snapshot_path = self.root / "places.json"
        self.database_path = self.root / "places.sqlite3"
        self.snapshot_path.write_text(
            json.dumps(
                {
                    "areas": [
                        {
                            "area": {
                                "city": "Satna",
                                "state": "Madhya Pradesh",
                                "district": "Satna",
                                "relation_id": 1973984,
                            },
                            "elements": [
                                {
                                    "type": "node",
                                    "id": 101,
                                    "lat": 24.5705,
                                    "lon": 80.5868,
                                    "tags": {
                                        "name": "Dhawari",
                                        "name:hi": "धवारी",
                                        "place": "village",
                                    },
                                },
                                {
                                    "type": "way",
                                    "id": 202,
                                    "center": {"lat": 24.6, "lon": 80.8},
                                    "tags": {
                                        "name": "Nagod",
                                        "name:en": "Nagod",
                                        "place": "town",
                                        "population": "12000",
                                    },
                                },
                                {
                                    "type": "node",
                                    "id": 303,
                                    "lat": 24.5,
                                    "lon": 80.5,
                                    "tags": {"name": "Not a place"},
                                },
                                {
                                    "type": "node",
                                    "id": 405,
                                    "lat": 24.7,
                                    "lon": 80.7,
                                    "tags": {
                                        "name": "Shared Name",
                                        "place": "village",
                                        "population": "100",
                                    },
                                },
                            ],
                        },
                        {
                            "area": {
                                "city": "Gonda",
                                "state": "Uttar Pradesh",
                                "district": "Gonda",
                                "relation_id": 1973985,
                            },
                            "elements": [
                                {
                                    "type": "node",
                                    "id": 404,
                                    "lat": 27.1,
                                    "lon": 82.0,
                                    "tags": {
                                        "name": "Shared Name",
                                        "place": "village",
                                        "population": "100000",
                                    },
                                },
                            ],
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )
        self.catalog = OSMPlaceCatalog(self.database_path)
        self.indexed_count = self.catalog.build(self.snapshot_path)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_builds_and_queries_named_places_and_aliases(self):
        results = self.catalog.search("Dhawari")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["place_type"], "Village")
        self.assertEqual(results[0]["admin1"], "Madhya Pradesh")
        self.assertEqual(results[0]["admin2"], "Satna")
        self.assertIn("OpenStreetMap", results[0]["source"])

        alias_results = self.catalog.search("धवारी")
        self.assertEqual(len(alias_results), 1)
        self.assertEqual(alias_results[0]["osm_id"], 101)

    def test_indexes_area_objects_using_their_reported_center(self):
        result = self.catalog.search("Nagod")[0]
        self.assertEqual(result["osm_type"], "way")
        self.assertEqual(result["latitude"], 24.6)
        self.assertEqual(result["longitude"], 80.8)
        self.assertEqual(result["population"], 12000)

    def test_source_signature_matches_the_built_snapshot(self):
        self.assertTrue(self.catalog.is_current(self.snapshot_path))
        self.snapshot_path.write_text(
            self.snapshot_path.read_text(encoding="utf-8") + " ",
            encoding="utf-8",
        )
        self.assertFalse(self.catalog.is_current(self.snapshot_path))

    def test_empty_query_returns_no_results(self):
        self.assertEqual(self.catalog.search("   "), [])

    def test_context_filter_is_applied_before_result_limit(self):
        results = self.catalog.search(
            "Shared Name",
            limit=1,
            admin1="Madhya Pradesh",
            admin2=("Satna District",),
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["admin1"], "Madhya Pradesh")
        self.assertEqual(results[0]["admin2"], "Satna")
        self.assertEqual(results[0]["population"], 100)


if __name__ == "__main__":
    unittest.main()
