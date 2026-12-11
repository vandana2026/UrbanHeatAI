import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

import main
from heat_engine import HeatEngine
from heatmap_service import HeatmapService


class TestHeatmapMetrics(unittest.TestCase):
    def setUp(self):
        self.service = HeatmapService()

    def test_rothfusz_heat_index_for_valid_hot_humid_conditions(self):
        heat_index = HeatEngine.calculate_heat_index(32.2, 70)

        self.assertIsNotNone(heat_index)
        self.assertAlmostEqual(heat_index, 40.7, delta=0.4)

    def test_indore_low_humidity_conditions_can_produce_a_valid_heat_index(self):
        heat_index = HeatEngine.calculate_heat_index(30.1, 24)

        self.assertIsNotNone(heat_index)

    def test_provider_apparent_temperature_drives_risk_and_is_returned(self):
        result = self.service.generate_heatmap([{
            "latitude": 22.7,
            "longitude": 75.8,
            "temperature_c": 33.0,
            "humidity_percent": 60,
            "apparent_temperature_c": 37.0,
        }])

        location = result.locations[0]
        self.assertEqual(location["apparent_temperature_c"], 37.0)
        self.assertEqual(location["risk_level"], "HIGH")
        self.assertEqual(location["risk_basis"], "provider_apparent_temperature")
        self.assertEqual(result.risk_summary["HIGH"], 1)
        self.assertIsNotNone(location["heat_index_c"])

    def test_unavailable_apparent_temperature_is_not_replaced_for_risk(self):
        result = self.service.generate_heatmap([{
            "latitude": 22.7,
            "longitude": 75.8,
            "temperature_c": 29.7,
            "humidity_percent": 25,
        }])

        location = result.locations[0]
        self.assertIsNone(location["apparent_temperature_c"])
        self.assertEqual(location["risk_level"], "UNAVAILABLE")
        self.assertEqual(location["risk_basis"], "unavailable")
        self.assertEqual(result.risk_summary["UNAVAILABLE"], 1)
        self.assertIn("apparent temperature is unavailable", location["message"])

    def test_heat_index_is_unavailable_without_humidity(self):
        result = self.service.generate_heatmap([{
            "latitude": 22.7,
            "longitude": 75.8,
            "temperature_c": 29.7,
            "humidity_percent": None,
            "apparent_temperature_c": 29.1,
        }])

        location = result.locations[0]
        self.assertIsNone(location["heat_index_c"])
        self.assertEqual(
            location["heat_index_unavailable_reason"],
            "Relative humidity is unavailable.",
        )
        self.assertEqual(location["risk_level"], "LOW")

    def test_heat_index_is_unavailable_outside_valid_operating_conditions(self):
        result = self.service.generate_heatmap([{
            "latitude": 22.7,
            "longitude": 75.8,
            "temperature_c": 20.0,
            "humidity_percent": 80,
            "apparent_temperature_c": 20.0,
        }])

        location = result.locations[0]
        self.assertIsNone(location["heat_index_c"])
        self.assertIn("valid operating range", location["heat_index_unavailable_reason"])
        self.assertEqual(location["risk_level"], "LOW")

    def test_heatmap_api_returns_apparent_temperature_and_risk_basis(self):
        with TestClient(main.app) as client:
            response = client.post("/api/v1/heatmap", json=[{
                "latitude": 22.7,
                "longitude": 75.8,
                "temperature_c": 33.0,
                "humidity_percent": 60,
                "apparent_temperature_c": 37.0,
            }])

        self.assertEqual(response.status_code, 200)
        location = response.json()["locations"][0]
        self.assertEqual(location["apparent_temperature_c"], 37.0)
        self.assertEqual(location["risk_level"], "HIGH")
        self.assertEqual(location["risk_basis"], "provider_apparent_temperature")


if __name__ == "__main__":
    unittest.main(verbosity=2)
