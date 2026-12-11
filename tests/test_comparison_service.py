"""Unit tests for the UrbanHeatAI comparison service."""

import unittest

from backend.comparison_service import ComparisonService


class TestComparisonService(unittest.TestCase):
    """Test location comparison, validation, and summary calculations."""

    def setUp(self):
        self.service = ComparisonService()
        self.locations = [
            {
                "name": "Location A",
                "latitude": 23.18,
                "longitude": 79.99,
                "temperature_c": 30,
                "humidity_percent": 60,
                "risk_level": "LOW",
            },
            {
                "name": "Location B",
                "latitude": 22.72,
                "longitude": 75.86,
                "temperature_c": 38,
                "humidity_percent": 80,
                "risk_level": "HIGH",
            },
            {
                "name": "Location C",
                "latitude": 26.22,
                "longitude": 78.18,
                "temperature_c": 34,
                "humidity_percent": 70,
                "risk_level": "MODERATE",
            },
        ]

    def test_compare_multiple_locations(self):
        result = self.service.compare_locations(self.locations)

        self.assertEqual(result["total_locations"], 3)
        self.assertEqual(len(result["locations"]), 3)

    def test_average_temperature(self):
        result = self.service.compare_locations(self.locations)

        self.assertEqual(result["average_temperature_c"], 34.0)

    def test_average_humidity(self):
        result = self.service.compare_locations(self.locations)

        self.assertEqual(result["average_humidity_percent"], 70.0)

    def test_identifies_hottest_location(self):
        result = self.service.compare_locations(self.locations)

        self.assertEqual(
            result["hottest_location"]["name"], "Location B"
        )

    def test_identifies_coolest_location(self):
        result = self.service.compare_locations(self.locations)

        self.assertEqual(
            result["coolest_location"]["name"], "Location A"
        )

    def test_identifies_highest_risk_location(self):
        locations = self.locations + [
            {
                "name": "Location D",
                "latitude": 25,
                "longitude": 80,
                "temperature_c": 36,
                "humidity_percent": 75,
                "risk_level": "EXTREME",
            }
        ]

        result = self.service.compare_locations(locations)

        self.assertEqual(
            result["highest_risk_location"]["name"], "Location D"
        )

    def test_requires_at_least_two_locations(self):
        with self.assertRaisesRegex(ValueError, "At least two locations"):
            self.service.compare_locations([self.locations[0]])

    def test_rejects_latitude_below_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["latitude"] = -91

        with self.assertRaisesRegex(ValueError, "Latitude"):
            self.service.compare_locations(locations)

    def test_rejects_latitude_above_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["latitude"] = 91

        with self.assertRaisesRegex(ValueError, "Latitude"):
            self.service.compare_locations(locations)

    def test_rejects_longitude_below_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["longitude"] = -181

        with self.assertRaisesRegex(ValueError, "Longitude"):
            self.service.compare_locations(locations)

    def test_rejects_longitude_above_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["longitude"] = 181

        with self.assertRaisesRegex(ValueError, "Longitude"):
            self.service.compare_locations(locations)

    def test_rejects_temperature_below_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["temperature_c"] = -51

        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.compare_locations(locations)

    def test_rejects_temperature_above_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["temperature_c"] = 61

        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.compare_locations(locations)

    def test_rejects_humidity_below_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["humidity_percent"] = -1

        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.compare_locations(locations)

    def test_rejects_humidity_above_limit(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["humidity_percent"] = 101

        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.compare_locations(locations)

    def test_rejects_invalid_risk_level(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["risk_level"] = "CRITICAL"

        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.service.compare_locations(locations)

    def test_normalizes_lowercase_risk_level(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["risk_level"] = " low "

        result = self.service.compare_locations(locations)

        self.assertEqual(result["locations"][0]["risk_level"], "LOW")

    def test_keeps_weather_reading_when_risk_is_unavailable(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["risk_level"] = "UNAVAILABLE"

        result = self.service.compare_locations(locations)

        self.assertEqual(result["total_locations"], 2)
        self.assertEqual(result["locations"][0]["risk_level"], "UNAVAILABLE")
        self.assertEqual(
            result["highest_risk_location"]["name"],
            "Location B",
        )

    def test_returns_no_highest_risk_when_all_risks_are_unavailable(self):
        locations = [dict(item) for item in self.locations[:2]]
        for location in locations:
            location["risk_level"] = "UNAVAILABLE"

        result = self.service.compare_locations(locations)

        self.assertIsNone(result["highest_risk_location"])

    def test_converts_numeric_strings(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0]["latitude"] = "23.18"
        locations[0]["longitude"] = "79.99"
        locations[0]["temperature_c"] = "30"
        locations[0]["humidity_percent"] = "60"

        result = self.service.compare_locations(locations)

        self.assertEqual(result["locations"][0]["temperature_c"], 30.0)
        self.assertEqual(result["locations"][0]["humidity_percent"], 60.0)

    def test_uses_default_name_when_missing(self):
        locations = [dict(item) for item in self.locations[:2]]
        locations[0].pop("name")

        result = self.service.compare_locations(locations)

        self.assertEqual(
            result["locations"][0]["name"], "Unknown location"
        )

    def test_accepts_boundary_values(self):
        locations = [
            {
                "name": "Boundary A",
                "latitude": -90,
                "longitude": -180,
                "temperature_c": -50,
                "humidity_percent": 0,
                "risk_level": "LOW",
            },
            {
                "name": "Boundary B",
                "latitude": 90,
                "longitude": 180,
                "temperature_c": 60,
                "humidity_percent": 100,
                "risk_level": "EXTREME",
            },
        ]

        result = self.service.compare_locations(locations)

        self.assertEqual(result["total_locations"], 2)
        self.assertEqual(result["average_temperature_c"], 5.0)
        self.assertEqual(result["average_humidity_percent"], 50.0)


if __name__ == "__main__":
    unittest.main()