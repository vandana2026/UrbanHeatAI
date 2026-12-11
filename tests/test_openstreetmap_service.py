import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from api_client import APIClientError
from openstreetmap_service import OpenStreetMapSearchError, OpenStreetMapService


def place_result(
    *,
    name="Nagod",
    osm_id=22826450,
    osm_type="way",
    category="place",
    place_type="city",
    latitude="24.5705157",
    longitude="80.5867584",
    state="Madhya Pradesh",
    state_district="Satna",
    county="Nagod Tahsil",
    country_code="in",
    namedetails=None,
):
    return {
        "osm_id": osm_id,
        "osm_type": osm_type,
        "category": category,
        "type": place_type,
        "name": name,
        "lat": latitude,
        "lon": longitude,
        "address": {
            "state": state,
            "state_district": state_district,
            "county": county,
            "country": "India",
            "country_code": country_code,
        },
        "namedetails": namedetails or {
            "name": name,
            "name:en": name,
            "name:hi": "नागोद",
        },
    }


class TestOpenStreetMapService(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.cache_path = Path(self.temporary_directory.name) / "osm.sqlite3"
        self.client = Mock()
        self.client.get = AsyncMock()
        self.client.close = AsyncMock()
        self.service = OpenStreetMapService(
            cache_path=self.cache_path,
            client=self.client,
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def set_response(self, results):
        self.client.get.return_value = SimpleNamespace(data=results)

    def test_country_suffix_does_not_become_an_admin_area_filter(self):
        context = self.service._parse_query(
            "Nagod, Satna, Madhya Pradesh, India"
        )

        self.assertEqual(context.requested_state, "madhya pradesh")
        self.assertEqual(context.requested_areas, ["Satna"])

    async def test_returns_satna_place_with_source_id_and_language_aliases(self):
        self.set_response([
            place_result(),
            place_result(
                osm_id=16496419,
                category="boundary",
                place_type="administrative",
            ),
        ])

        result = await self.service.search("Nagod, Satna, Madhya Pradesh")

        self.assertEqual(result.count, 1)
        location = result.results[0]
        self.assertEqual(location.name, "Nagod")
        self.assertEqual(location.latitude, 24.5705157)
        self.assertEqual(location.longitude, 80.5867584)
        self.assertEqual(location.admin2, "Satna")
        self.assertEqual(location.admin3, "Nagod Tahsil")
        self.assertEqual(location.source, "OpenStreetMap Nominatim")
        self.assertEqual(location.identifier, 22826450)
        self.assertIn("नागोद", location.alternate_names)

        request = self.client.get.await_args
        self.assertEqual(request.kwargs["params"]["countrycodes"], "in")
        self.assertEqual(request.kwargs["params"]["namedetails"], 1)
        self.assertIn("UrbanHeatAI", request.kwargs["headers"]["User-Agent"])

    async def test_duplicate_provider_objects_are_returned_once(self):
        self.set_response([place_result(), place_result()])

        result = await self.service.search("Nagod, Satna, Madhya Pradesh")

        self.assertEqual(result.count, 1)

    async def test_ambiguous_names_keep_distinct_settlements(self):
        self.set_response([
            place_result(),
            place_result(
                osm_id=18262031,
                state="Uttar Pradesh",
                state_district="Gonda",
                county="Colonelganj Tahsil",
            ),
        ])

        result = await self.service.search("Nagod")

        self.assertEqual(result.count, 2)
        self.assertEqual(
            {location.admin2 for location in result.results},
            {"Satna", "Gonda"},
        )

    async def test_updating_a_cached_osm_object_uses_its_existing_record(self):
        query = "Nagod, Satna, Madhya Pradesh"
        self.set_response([place_result()])
        result = await self.service.search(query)
        updated_place = replace(result.results[0], name="Nagod Updated")

        self.service._store_query_results(
            self.service._parse_query(query),
            (updated_place,),
        )
        cached_result = await self.service.search(query)

        self.assertEqual(cached_result.results[0].name, "Nagod Updated")
        self.assertEqual(cached_result.provider, "openstreetmap_nominatim_cache")

    async def test_cached_results_match_hindi_alias_without_another_request(self):
        self.set_response([place_result()])

        await self.service.search("Nagod, Satna, Madhya Pradesh")
        result = await self.service.search("नागोद, Satna, Madhya Pradesh")

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].name, "Nagod")
        self.assertEqual(result.provider, "openstreetmap_nominatim_cache")
        self.client.get.assert_awaited_once()

    async def test_filters_pois_foreign_context_and_invalid_coordinates(self):
        self.set_response([
            place_result(
                name="Government Hospital, Dhawari",
                category="amenity",
                place_type="hospital",
            ),
            place_result(name="Nagod", state="Uttar Pradesh", state_district="Gonda"),
            place_result(name="Nagod", osm_id=999, latitude="nan"),
            place_result(name="Nagod", osm_id=1000, latitude=None),
        ])

        result = await self.service.search("Nagod, Satna, Madhya Pradesh")

        self.assertEqual(result.results, ())
        self.assertEqual(result.count, 0)

    async def test_does_not_infer_missing_country_fields(self):
        response = place_result()
        response["address"].pop("country")
        response["address"].pop("country_code")
        self.set_response([response])

        result = await self.service.search("Nagod")

        self.assertEqual(result.count, 1)
        self.assertIsNone(result.results[0].country)
        self.assertIsNone(result.results[0].country_code)

    async def test_empty_place_results_are_cached(self):
        self.set_response([
            place_result(
                name="Government Hospital, Dhawari",
                category="amenity",
                place_type="hospital",
            )
        ])

        first = await self.service.search("Dhawari, Satna, Madhya Pradesh")
        second = await self.service.search("Dhawari, Satna, Madhya Pradesh")

        self.assertEqual(first.results, ())
        self.assertEqual(second.results, ())
        self.assertEqual(second.provider, "openstreetmap_nominatim_cache")
        self.client.get.assert_awaited_once()

    async def test_provider_failure_is_reported(self):
        self.client.get.side_effect = APIClientError("network unavailable")

        with self.assertRaises(OpenStreetMapSearchError):
            await self.service.search("Nagod, Satna, Madhya Pradesh")

    async def test_rejects_empty_or_oversized_queries(self):
        for query in (" ", "x" * 201):
            with self.subTest(query=query):
                with self.assertRaises(OpenStreetMapSearchError):
                    await self.service.search(query)

    def test_request_slot_reserves_more_than_one_second_between_calls(self):
        first_delay = self.service._reserve_request_slot()
        second_delay = self.service._reserve_request_slot()

        self.assertEqual(first_delay, 0)
        self.assertGreater(second_delay, 1.0)


if __name__ == "__main__":
    unittest.main()
