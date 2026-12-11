import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_DIR))

import main
from api_client import APIHTTPError
from geocoding_service import GeocodedLocation, GeocodingResult, GeocodingService
from geonames_catalog import get_default_geonames_catalog
from weather_service import WeatherAPIError


class TestAPIIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(main.app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)

    def test_root_endpoint(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), dict)

    def test_heat_index_valid_request(self):
        response = self.client.get(
            "/api/v1/heat-index",
            params={
                "temperature_c": 35,
                "humidity_percent": 60,
            },
        )
        self.assertEqual(
            response.status_code,
            200,
            msg=f"Unexpected response: {response.text}",
        )

    def test_air_quality_can_include_provider_hourly_outlook(self):
        service = Mock()
        service.get_air_quality = AsyncMock(return_value={"provider": "open_meteo_air_quality"})

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/air-quality",
                params={
                    "latitude": 24.6,
                    "longitude": 80.8,
                    "include_hourly": "true",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "open_meteo_air_quality")
        service.get_air_quality.assert_awaited_once_with(
            latitude=24.6,
            longitude=80.8,
            current=True,
            hourly=True,
            forecast_days=2,
        )

    def test_heatmap_empty_payload(self):
        response = self.client.post(
            "/api/v1/heatmap",
            json={},
        )

        self.assertEqual(response.status_code, 422)

    def test_forecast_route_uses_requested_location_and_duration(self):
        service = Mock()
        service.get_forecast = AsyncMock(return_value={
            "latitude": 23.2599,
            "longitude": 77.4126,
            "points": [],
        })

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/forecast",
                params={
                    "latitude": 23.2599,
                    "longitude": 77.4126,
                    "hours": 6,
                },
            )

        self.assertEqual(response.status_code, 200)
        service.get_forecast.assert_awaited_once_with(
            latitude=23.2599,
            longitude=77.4126,
            hours=6,
        )

    def test_geocoding_route_preserves_full_locality_context_and_metadata(self):
        service = Mock()
        service.search_india = AsyncMock(return_value=GeocodingResult(
            query="Dhawari, Satna, Madhya Pradesh",
            results=(GeocodedLocation(
                name="Dhawari",
                latitude=24.6,
                longitude=80.8,
                identifier=12345,
                feature_code="PPL",
                country="India",
                country_code="IN",
                admin1="Madhya Pradesh",
                admin2="Satna",
            ),),
            count=1,
            provider="open_meteo_geocoding",
        ))

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/geocoding/search",
                params={"name": "Dhawari, Satna, Madhya Pradesh"},
            )

        self.assertEqual(response.status_code, 200)
        service.search_india.assert_awaited_once_with("Dhawari, Satna, Madhya Pradesh")
        self.assertEqual(response.json()["results"][0]["admin2"], "Satna")
        self.assertEqual(response.json()["results"][0]["feature_code"], "PPL")
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["provider_errors"], [])

    def test_geocoding_response_schema_is_published_in_openapi(self):
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)
        operation = response.json()["paths"]["/api/v1/geocoding/search"]["get"]
        response_schema = operation["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        self.assertEqual(
            response_schema["$ref"],
            "#/components/schemas/GeocodingResultSchema",
        )

    def test_openstreetmap_search_is_an_explicit_typed_endpoint(self):
        service = Mock()
        service.search = AsyncMock(return_value=GeocodingResult(
            query="Nagod, Satna, Madhya Pradesh",
            results=(GeocodedLocation(
                name="Nagod",
                latitude=24.5705157,
                longitude=80.5867584,
                identifier=22826450,
                feature_code="way:city",
                country="India",
                country_code="IN",
                admin1="Madhya Pradesh",
                admin2="Satna",
                admin3="Nagod Tahsil",
                alternate_names=("नागोद",),
                place_type="City",
                source="OpenStreetMap Nominatim",
            ),),
            count=1,
            provider="openstreetmap_nominatim",
        ))

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/geocoding/search/openstreetmap",
                params={"name": "Nagod, Satna, Madhya Pradesh"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "openstreetmap_nominatim")
        self.assertEqual(response.json()["results"][0]["source"], "OpenStreetMap Nominatim")
        service.search.assert_awaited_once_with("Nagod, Satna, Madhya Pradesh")

    def test_geocoding_route_uses_bundled_catalog_and_filters_satna_district(self):
        catalog = get_default_geonames_catalog()
        if catalog is None:
            self.skipTest("Bundled GeoNames files are not installed.")
        provider_client = Mock()
        provider_client.get = AsyncMock(
            return_value=SimpleNamespace(data={"results": []})
        )
        provider_client.close = AsyncMock()
        service = GeocodingService(client=provider_client, catalog=catalog)

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/geocoding/search",
                params={"name": "Satna, Madhya Pradesh"},
            )
            missing_locality = self.client.get(
                "/api/v1/geocoding/search",
                params={"name": "Mahadeva, Satna, Madhya Pradesh"},
            )
            explicit_district = self.client.get(
                "/api/v1/geocoding/search",
                params={"name": "Satna District, Madhya Pradesh"},
            )

        self.assertEqual(response.status_code, 200)
        satna_results = response.json()["results"]
        self.assertTrue(satna_results)
        self.assertTrue(
            all(item["admin2"] == "Satna" for item in satna_results)
        )
        self.assertTrue(
            all(item["source"] == "GeoNames" for item in satna_results)
        )
        self.assertEqual(satna_results[0]["place_type"], "Populated place")
        self.assertTrue(
            all(
                -90 <= item["latitude"] <= 90
                and -180 <= item["longitude"] <= 180
                for item in satna_results
            )
        )
        self.assertEqual(missing_locality.status_code, 200)
        self.assertEqual(missing_locality.json()["results"], [])
        self.assertEqual(
            explicit_district.json()["results"][0]["place_type"],
            "District",
        )

    def test_compare_locations_invalid_payload(self):
        response = self.client.post(
            "/api/v1/locations/compare",
            json={},
        )

        self.assertEqual(response.status_code, 422)

    def test_weather_provider_overload_preserves_upstream_503(self):
        provider_error = APIHTTPError(
            "Weather provider returned HTTP 503",
            status_code=503,
            url="https://api.open-meteo.com/v1/forecast",
        )
        service_error = WeatherAPIError("Weather API request failed")
        service_error.__cause__ = provider_error
        service = Mock()
        service.get_current_weather = AsyncMock(side_effect=service_error)

        with patch("main.get_service", return_value=service):
            response = self.client.get(
                "/api/v1/weather/current",
                params={"latitude": 28.6139, "longitude": 77.209},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Weather provider is temporarily overloaded. Retry shortly.",
        )

    def test_history_invalid_payload(self):
        response = self.client.post(
            "/api/v1/history/analyze",
            json={},
        )

        self.assertEqual(response.status_code, 422)

    def test_alerts_invalid_payload(self):
        response = self.client.post(
            "/api/v1/alerts/generate",
            json={},
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main(verbosity=2)