import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from api_client import APIClientError
from geocoding_service import (
    GeocodedLocation,
    GeocodingAPIError,
    GeocodingResponseError,
    GeocodingResult,
    GeocodingService,
    GeocodingServiceError,
    GeocodingValidationError,
    get_geocoding_service,
)


class TestGeocodingService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.client = MagicMock()
        self.client.get = AsyncMock()
        self.client.close = AsyncMock()
        self.service = GeocodingService(client=self.client)

    def set_response(self, data):
        self.client.get.return_value = SimpleNamespace(data=data)

    def valid_location(self, **overrides):
        location = {
            "name": "Indore",
            "latitude": 22.7196,
            "longitude": 75.8577,
            "country": "India",
            "country_code": "IN",
            "admin1": "Madhya Pradesh",
            "admin2": "Indore",
            "timezone": "Asia/Kolkata",
            "population": 2000000,
            "elevation": 550,
        }
        location.update(overrides)
        return location

    async def test_successful_search(self):
        self.set_response({"results": [self.valid_location()]})
        result = await self.service.search("Indore")

        self.assertIsInstance(result, GeocodingResult)
        self.assertEqual(result.query, "Indore")
        self.assertEqual(result.count, 1)
        self.assertEqual(result.provider, "open_meteo_geocoding")
        self.assertEqual(result.results[0].name, "Indore")

    async def test_search_normalizes_query(self):
        self.set_response({"results": []})
        result = await self.service.search("  Indore  ")
        self.assertEqual(result.query, "Indore")

    async def test_search_passes_expected_parameters(self):
        self.set_response({"results": []})
        await self.service.search("Indore", count=5, language="EN")

        kwargs = self.client.get.await_args.kwargs
        self.assertEqual(kwargs["params"]["name"], "Indore")
        self.assertEqual(kwargs["params"]["count"], 5)
        self.assertEqual(kwargs["params"]["language"], "en")
        self.assertEqual(kwargs["params"]["format"], "json")

    async def test_search_with_country_code(self):
        self.set_response({"results": []})
        await self.service.search("Indore", country_code="in")

        params = self.client.get.await_args_list[0].kwargs["params"]
        self.assertEqual(params["countryCode"], "IN")

    async def test_search_without_country_code(self):
        self.set_response({"results": []})
        await self.service.search("Indore")

        params = self.client.get.await_args_list[0].kwargs["params"]
        self.assertNotIn("countryCode", params)

    async def test_search_india(self):
        self.set_response({"results": []})
        result = await self.service.search_india("Indore", count=3)

        params = self.client.get.await_args_list[0].kwargs["params"]
        self.assertEqual(params["countryCode"], "IN")
        self.assertEqual(params["count"], 100)
        self.assertEqual(result.query, "Indore")

    async def test_search_india_applies_district_and_state_context_and_deduplicates(self):
        matching_locality = self.valid_location(
            name="Mahadeva",
            latitude=24.6005,
            longitude=80.8322,
            admin1="Madhya Pradesh",
            admin2="Satna",
        )
        unrelated_locality = self.valid_location(
            name="Mahadeva",
            latitude=27.15489,
            longitude=82.02399,
            admin1="Uttar Pradesh",
            admin2="Gonda",
        )
        duplicate_locality = self.valid_location(
            name="Mahadeva",
            latitude=24.600501,
            longitude=80.832201,
            admin1="Madhya Pradesh",
            admin2="Satna",
        )
        self.set_response({"results": [unrelated_locality, matching_locality, duplicate_locality]})

        result = await self.service.search_india(
            "Mahadeva, Satna, Madhya Pradesh"
        )

        self.assertEqual(result.query, "Mahadeva, Satna, Madhya Pradesh")
        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].admin1, "Madhya Pradesh")
        self.assertEqual(result.results[0].admin2, "Satna")
        self.assertEqual(
            self.client.get.await_args_list[0].kwargs["params"]["name"],
            "Mahadeva",
        )
        self.assertEqual(
            self.client.get.await_args_list[0].kwargs["params"]["count"],
            100,
        )

    async def test_search_india_state_abbreviation_matches_state_name(self):
        matching = self.valid_location(
            name="Dhawari",
            admin1="Madhya Pradesh",
            admin2="Satna",
        )
        self.set_response({"results": [matching]})

        result = await self.service.search_india("Dhawari, Satna, MP")

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].admin1, "Madhya Pradesh")

    async def test_search_india_ignores_country_suffix_without_dropping_place_context(self):
        examples = (
            (
                "Delhi, India",
                self.valid_location(
                    name="Delhi",
                    admin1="Delhi",
                    admin2=None,
                ),
                "Delhi",
            ),
            (
                "Nagod, Satna, Madhya Pradesh, India",
                self.valid_location(
                    name="Nagod",
                    admin1="Madhya Pradesh",
                    admin2="Satna",
                ),
                "Nagod",
            ),
        )

        for query, matching_location, provider_query in examples:
            with self.subTest(query=query):
                self.set_response({"results": [matching_location]})
                result = await self.service.search_india(query)

                self.assertEqual(result.count, 1)
                self.assertEqual(result.results[0].name, matching_location["name"])
                self.assertEqual(
                    self.client.get.await_args.kwargs["params"]["name"],
                    provider_query,
                )

    async def test_city_query_prefers_matching_administrative_area(self):
        matching_city = self.valid_location(
            name="Satna",
            admin1="Madhya Pradesh",
            admin2="Satna",
            population=282977,
        )
        same_name_other_district = self.valid_location(
            name="Satna",
            latitude=24.79646,
            longitude=79.72777,
            admin1="Madhya Pradesh",
            admin2="Chhatarpur",
        )
        self.set_response({"results": [same_name_other_district, matching_city]})

        result = await self.service.search_india("Satna, Madhya Pradesh")

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].admin2, "Satna")

    async def test_generic_city_search_prefers_settlement_over_admin_areas(self):
        examples = (
            (
                "Delhi, Delhi",
                self.valid_location(
                    name="National Capital Territory of Delhi",
                    latitude=28.6667,
                    longitude=77.1,
                    admin1="Delhi",
                    admin2=None,
                    place_type="State or territory",
                    alternate_names=["Delhi"],
                    population=16787941,
                ),
                self.valid_location(
                    name="Delhi",
                    latitude=28.65195,
                    longitude=77.23149,
                    admin1="Delhi",
                    admin2=None,
                    place_type="Administrative seat",
                    population=11034555,
                ),
            ),
            (
                "Indore, Madhya Pradesh",
                self.valid_location(
                    name="Indore",
                    latitude=22.72734,
                    longitude=75.87124,
                    admin1="Madhya Pradesh",
                    admin2="Indore",
                    place_type="Third-order administrative area",
                    population=2064818,
                ),
                self.valid_location(
                    name="Indore",
                    latitude=22.71792,
                    longitude=75.8333,
                    admin1="Madhya Pradesh",
                    admin2="Indore",
                    place_type="Populated place",
                    population=1994397,
                ),
            ),
        )

        for query, administrative_area, settlement in examples:
            with self.subTest(query=query):
                self.set_response({
                    "results": [administrative_area, settlement]
                })
                result = await self.service.search_india(query)
                self.assertEqual(result.results[0].place_type, settlement["place_type"])
                self.assertEqual(
                    (result.results[0].latitude, result.results[0].longitude),
                    (settlement["latitude"], settlement["longitude"]),
                )

    async def test_search_india_rejects_candidates_when_context_metadata_is_missing(self):
        candidate = self.valid_location(
            name="Mahadeva",
            admin1=None,
            admin2=None,
        )
        self.set_response({"results": [candidate]})

        result = await self.service.search_india(
            "Mahadeva, Satna, Madhya Pradesh"
        )

        self.assertEqual(result.count, 0)

    async def test_local_catalog_results_match_aliases_and_keep_source(self):
        catalog = MagicMock()
        catalog.state_code_for_name.return_value = "35"
        catalog.district_codes_for_name.return_value = ("429",)
        catalog.search.return_value = [{
            "name": "Mahādeva",
            "ascii_name": "Mahadeva",
            "alternate_names": ["महादेव"],
            "latitude": 24.6,
            "longitude": 80.83,
            "geoname_id": 123,
            "feature_code": "PPL",
            "feature_class": "P",
            "admin1_name": "Madhya Pradesh",
            "admin2_name": "Satna",
            "timezone": "Asia/Kolkata",
            "population": 1000,
            "elevation": None,
        }]
        self.set_response({"results": []})
        service = GeocodingService(client=self.client, catalog=catalog)

        result = await service.search_india(
            "Mahadeva, Satna, Madhya Pradesh"
        )

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].name, "Mahādeva")
        self.assertEqual(result.results[0].source, "GeoNames")
        self.assertEqual(result.results[0].place_type, "Populated place")
        self.assertEqual(result.results[0].alternate_names, ("महादेव",))
        catalog.search.assert_called_once_with(
            "Mahadeva",
            admin1_code="35",
            admin2_codes=("429",),
        )

    async def test_local_catalog_results_survive_provider_network_failure(self):
        catalog = MagicMock()
        catalog.state_code_for_name.return_value = None
        catalog.search.return_value = [{
            "name": "Rewa",
            "ascii_name": "Rewa",
            "alternate_names": [],
            "latitude": 24.53,
            "longitude": 81.29,
            "geoname_id": 124,
            "feature_code": "PPLA",
            "feature_class": "P",
            "admin1_name": "Madhya Pradesh",
            "admin2_name": "Rewa",
            "timezone": "Asia/Kolkata",
            "population": 100000,
            "elevation": None,
        }]
        self.client.get.side_effect = APIClientError("network unavailable")
        service = GeocodingService(client=self.client, catalog=catalog)

        result = await service.search_india("Rewa")

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].source, "GeoNames")
        self.assertEqual(len(result.provider_errors), 1)

    async def test_search_india_does_not_fallback_after_primary_match(self):
        self.set_response({"results": [self.valid_location()]})

        result = await self.service.search_india("Indore, Madhya Pradesh")

        self.assertEqual(result.count, 1)
        self.client.get.assert_awaited_once()

    async def test_search_india_returns_empty_when_all_fallbacks_miss(self):
        self.set_response({"results": []})

        result = await self.service.search_india("Unknown place, Madhya Pradesh")

        self.assertEqual(result.results, ())
        self.assertEqual(result.count, 0)
        self.assertEqual(self.client.get.await_count, 3)

    async def test_empty_results_default(self):
        self.set_response({})
        result = await self.service.search("Indore")
        self.assertEqual(result.results, ())
        self.assertEqual(result.count, 0)

    async def test_none_results_become_empty(self):
        self.set_response({"results": None})
        result = await self.service.search("Indore")
        self.assertEqual(result.results, ())

    async def test_non_list_results_raises(self):
        self.set_response({"results": "invalid"})
        with self.assertRaises(GeocodingResponseError):
            await self.service.search("Indore")

    async def test_non_dictionary_payload_raises(self):
        self.set_response([])
        with self.assertRaises(GeocodingResponseError):
            await self.service.search("Indore")

    async def test_api_client_error_is_wrapped(self):
        self.client.get.side_effect = APIClientError("network failed")

        with self.assertRaises(GeocodingAPIError) as context:
            await self.service.search("Indore")

        self.assertIsInstance(context.exception.__cause__, APIClientError)

    async def test_query_must_be_string(self):
        for query in (None, 123, [], {}):
            with self.subTest(query=query):
                with self.assertRaises(GeocodingValidationError):
                    await self.service.search(query)

    async def test_query_cannot_be_empty(self):
        for query in ("", "   "):
            with self.subTest(query=query):
                with self.assertRaises(GeocodingValidationError):
                    await self.service.search(query)

    async def test_query_too_long(self):
        with self.assertRaises(GeocodingValidationError):
            await self.service.search("a" * 201)

    async def test_query_at_maximum_length(self):
        self.set_response({"results": []})
        result = await self.service.search("a" * 200)
        self.assertEqual(len(result.query), 200)

    async def test_query_control_character(self):
        with self.assertRaises(GeocodingValidationError):
            await self.service.search("Indore\nCity")

    async def test_count_must_be_integer(self):
        for count in (True, False, 1.5, "5", None):
            with self.subTest(count=count):
                with self.assertRaises(GeocodingValidationError):
                    await self.service.search("Indore", count=count)

    async def test_count_below_minimum(self):
        with self.assertRaises(GeocodingValidationError):
            await self.service.search("Indore", count=0)

    async def test_count_above_maximum(self):
        with self.assertRaises(GeocodingValidationError):
            await self.service.search("Indore", count=101)

    async def test_count_boundaries(self):
        for count in (1, 100):
            with self.subTest(count=count):
                self.set_response({"results": []})
                result = await self.service.search("Indore", count=count)
                self.assertEqual(result.count, 0)

    async def test_empty_language_raises(self):
        for language in ("", "   "):
            with self.subTest(language=language):
                with self.assertRaises(GeocodingValidationError):
                    await self.service.search("Indore", language=language)

    async def test_language_is_normalized(self):
        self.set_response({"results": []})
        await self.service.search("Indore", language=" HI ")
        params = self.client.get.await_args.kwargs["params"]
        self.assertEqual(params["language"], "hi")

    async def test_invalid_country_codes(self):
        for code in ("I", "IND", "1N", "!!"):
            with self.subTest(code=code):
                with self.assertRaises(GeocodingValidationError):
                    await self.service.search("Indore", country_code=code)

    async def test_blank_country_code_is_rejected(self):
        with self.assertRaises(GeocodingValidationError):
            await self.service.search("Indore", country_code="  ")

    async def test_valid_location_optional_fields(self):
        self.set_response({"results": [self.valid_location()]})
        location = (await self.service.search("Indore")).results[0]

        self.assertIsInstance(location, GeocodedLocation)
        self.assertEqual(location.country, "India")
        self.assertEqual(location.country_code, "IN")
        self.assertEqual(location.admin1, "Madhya Pradesh")
        self.assertEqual(location.admin2, "Indore")
        self.assertEqual(location.timezone, "Asia/Kolkata")
        self.assertEqual(location.population, 2000000)
        self.assertEqual(location.elevation, 550.0)

    async def test_optional_strings_are_trimmed(self):
        self.set_response({
            "results": [
                self.valid_location(
                    name="  Indore  ",
                    country=" India ",
                    country_code=" IN ",
                    admin1=" MP ",
                    admin2=" District ",
                    timezone=" Asia/Kolkata ",
                )
            ]
        })
        location = (await self.service.search("Indore")).results[0]

        self.assertEqual(location.name, "Indore")
        self.assertEqual(location.country, "India")
        self.assertEqual(location.country_code, "IN")
        self.assertEqual(location.admin1, "MP")
        self.assertEqual(location.admin2, "District")
        self.assertEqual(location.timezone, "Asia/Kolkata")

    async def test_invalid_optional_strings_become_none(self):
        self.set_response({
            "results": [
                self.valid_location(
                    country=123,
                    country_code=None,
                    admin1="  ",
                    admin2=[],
                    timezone=False,
                )
            ]
        })
        location = (await self.service.search("Indore")).results[0]

        self.assertIsNone(location.country)
        self.assertIsNone(location.country_code)
        self.assertIsNone(location.admin1)
        self.assertIsNone(location.admin2)
        self.assertIsNone(location.timezone)

    async def test_missing_optional_fields(self):
        self.set_response({
            "results": [{
                "name": "Indore",
                "latitude": 22.7,
                "longitude": 75.8,
            }]
        })
        location = (await self.service.search("Indore")).results[0]

        self.assertIsNone(location.country)
        self.assertIsNone(location.population)
        self.assertIsNone(location.elevation)
        self.assertIsNone(location.identifier)
        self.assertIsNone(location.feature_code)
        self.assertIsNone(location.admin3)

    async def test_geocoding_place_metadata_is_preserved(self):
        self.set_response({
            "results": [
                self.valid_location(
                    id=12345,
                    feature_code="PPL",
                    admin3="Satna Tehsil",
                )
            ]
        })

        location = (await self.service.search("Mahadeva")).results[0]

        self.assertEqual(location.identifier, 12345)
        self.assertEqual(location.feature_code, "PPL")
        self.assertEqual(location.admin3, "Satna Tehsil")

    async def test_invalid_population_becomes_none(self):
        for population in (True, "100", -1, -0.5):
            with self.subTest(population=population):
                self.set_response({
                    "results": [self.valid_location(population=population)]
                })
                location = (await self.service.search("Indore")).results[0]
                self.assertIsNone(location.population)

    async def test_numeric_population_is_converted_to_integer(self):
        self.set_response({
            "results": [self.valid_location(population=1234.9)]
        })
        location = (await self.service.search("Indore")).results[0]
        self.assertEqual(location.population, 1234)

    async def test_invalid_elevation_becomes_none(self):
        for elevation in (True, "550", None):
            with self.subTest(elevation=elevation):
                self.set_response({
                    "results": [self.valid_location(elevation=elevation)]
                })
                location = (await self.service.search("Indore")).results[0]
                self.assertIsNone(location.elevation)

    async def test_boolean_coordinates_are_rejected(self):
        for field in ("latitude", "longitude"):
            with self.subTest(field=field):
                self.set_response({
                    "results": [self.valid_location(**{field: True})]
                })
                with self.assertRaises(GeocodingResponseError):
                    await self.service.search("Indore")

    async def test_string_coordinates_are_rejected(self):
        for field in ("latitude", "longitude"):
            with self.subTest(field=field):
                self.set_response({
                    "results": [self.valid_location(**{field: "22.7"})]
                })
                with self.assertRaises(GeocodingResponseError):
                    await self.service.search("Indore")

    async def test_invalid_place_name_in_response(self):
        for name in ("", "   ", None, 123):
            with self.subTest(name=name):
                self.set_response({
                    "results": [self.valid_location(name=name)]
                })
                with self.assertRaises(GeocodingResponseError):
                    await self.service.search("Indore")

    async def test_non_object_result_is_rejected(self):
        self.set_response({"results": ["Indore"]})
        with self.assertRaises(GeocodingResponseError):
            await self.service.search("Indore")

    async def test_latitude_out_of_range(self):
        for latitude in (-90.1, 90.1):
            with self.subTest(latitude=latitude):
                self.set_response({
                    "results": [self.valid_location(latitude=latitude)]
                })
                with self.assertRaises(GeocodingResponseError):
                    await self.service.search("Indore")

    async def test_longitude_out_of_range(self):
        for longitude in (-180.1, 180.1):
            with self.subTest(longitude=longitude):
                self.set_response({
                    "results": [self.valid_location(longitude=longitude)]
                })
                with self.assertRaises(GeocodingResponseError):
                    await self.service.search("Indore")

    async def test_coordinate_boundaries_are_valid(self):
        for latitude, longitude in ((-90, -180), (90, 180)):
            with self.subTest(latitude=latitude, longitude=longitude):
                self.set_response({
                    "results": [
                        self.valid_location(
                            latitude=latitude,
                            longitude=longitude,
                        )
                    ]
                })
                location = (await self.service.search("Indore")).results[0]
                self.assertEqual(location.latitude, float(latitude))
                self.assertEqual(location.longitude, float(longitude))

    async def test_result_object_is_frozen(self):
        self.set_response({"results": [self.valid_location()]})
        location = (await self.service.search("Indore")).results[0]

        with self.assertRaises(AttributeError):
            location.name = "Bhopal"

    async def test_result_tuple_is_immutable(self):
        self.set_response({"results": [self.valid_location()]})
        result = await self.service.search("Indore")

        with self.assertRaises(AttributeError):
            result.count = 5

    async def test_close_calls_client_close(self):
        await self.service.close()
        self.client.close.assert_awaited_once()

    async def test_search_india_includes_contextual_osm_catalog_results(self):
        matching = {
            "name": "Dhawari",
            "latitude": 24.5705,
            "longitude": 80.5868,
            "osm_id": 101,
            "osm_type": "node",
            "place_type": "Village",
            "country": "India",
            "country_code": "IN",
            "admin1": "Madhya Pradesh",
            "admin2": "Satna",
            "admin3": "",
            "ascii_name": "",
            "alternate_names": [],
            "population": None,
            "source": "OpenStreetMap (ODbL city-area snapshot)",
        }
        unrelated = {
            **matching,
            "latitude": 27.1,
            "longitude": 82.0,
            "osm_id": 202,
            "admin1": "Uttar Pradesh",
            "admin2": "Gonda",
        }
        osm_catalog = MagicMock()
        osm_catalog.search.return_value = [unrelated, matching]
        self.set_response({"results": []})
        service = GeocodingService(
            client=self.client,
            osm_catalog=osm_catalog,
        )

        result = await service.search_india(
            "Dhawari, Satna, Madhya Pradesh"
        )

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].identifier, 101)
        self.assertEqual(result.results[0].admin2, "Satna")
        self.assertIn("osm_city_catalog", result.provider)
        self.assertIn("OpenStreetMap", result.results[0].source)
        osm_catalog.search.assert_called_once_with(
            "Dhawari",
            admin1="madhya pradesh",
            admin2=("Satna",),
        )

    async def test_osm_results_report_live_provider_failure_without_becoming_no_result(self):
        matching = {
            "name": "Nagod",
            "latitude": 24.5705,
            "longitude": 80.5868,
            "osm_id": 101,
            "osm_type": "node",
            "place_type": "Town",
            "country": "India",
            "country_code": "IN",
            "admin1": "Madhya Pradesh",
            "admin2": "Satna",
            "admin3": "",
            "ascii_name": "",
            "alternate_names": [],
            "population": None,
            "source": "OpenStreetMap (ODbL city-area snapshot)",
        }
        osm_catalog = MagicMock()
        osm_catalog.search.return_value = [matching]
        self.client.get.side_effect = APIClientError("simulated provider timeout")
        service = GeocodingService(
            client=self.client,
            osm_catalog=osm_catalog,
        )

        result = await service.search_india(
            "Nagod, Satna, Madhya Pradesh"
        )

        self.assertEqual(result.count, 1)
        self.assertEqual(result.results[0].name, "Nagod")
        self.assertTrue(result.provider_errors)
        self.assertIn("osm_city_catalog", result.provider)

    async def test_async_context_manager_closes_client(self):
        async with self.service as entered:
            self.assertIs(entered, self.service)

        self.client.close.assert_awaited_once()

    async def test_context_manager_closes_after_exception(self):
        with self.assertRaises(RuntimeError):
            async with self.service:
                raise RuntimeError("test error")

        self.client.close.assert_awaited_once()

    def test_get_geocoding_service_is_singleton(self):
        with patch("geocoding_service.GeocodingService") as service_class:
            with patch("geocoding_service._default_geocoding_service", None):
                first = get_geocoding_service()
                second = get_geocoding_service()

        self.assertIs(first, second)
        service_class.assert_called_once()

    def test_base_exception_hierarchy(self):
        self.assertTrue(
            issubclass(GeocodingValidationError, GeocodingServiceError)
        )
        self.assertTrue(issubclass(GeocodingAPIError, GeocodingServiceError))
        self.assertTrue(issubclass(GeocodingResponseError, GeocodingServiceError))


if __name__ == "__main__":
    unittest.main()