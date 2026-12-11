import unittest

from backend.cool_zone_service import CoolZoneResult, CoolZoneService


class TestCoolZoneService(unittest.TestCase):

    def setUp(self):
        self.service = CoolZoneService()
        self.locations = [
            {
                "latitude": 23.18,
                "longitude": 79.93,
                "temperature_c": 28,
            },
            {
                "latitude": 22.72,
                "longitude": 75.85,
                "temperature_c": 32,
            },
            {
                "latitude": 28.61,
                "longitude": 77.20,
                "temperature_c": 36,
            },
        ]

    def test_returns_cool_zone_result(self):
        result = self.service.identify_cool_zones(self.locations)
        self.assertIsInstance(result, CoolZoneResult)

    def test_identifies_locations_at_or_below_threshold(self):
        result = self.service.identify_cool_zones(self.locations)
        self.assertEqual(result.total_locations, 2)
        self.assertEqual(
            [zone["temperature_c"] for zone in result.cool_zones],
            [28.0, 32.0],
        )

    def test_excludes_locations_above_threshold(self):
        result = self.service.identify_cool_zones(self.locations)
        self.assertTrue(
            all(zone["temperature_c"] <= 32 for zone in result.cool_zones)
        )

    def test_returns_expected_zone_type(self):
        result = self.service.identify_cool_zones(self.locations)
        for zone in result.cool_zones:
            self.assertEqual(zone["zone_type"], "POTENTIAL_COOL_ZONE")

    def test_converts_numeric_strings_to_float(self):
        result = self.service.identify_cool_zones([
            {
                "latitude": "23.18",
                "longitude": "79.93",
                "temperature_c": "25.5",
            }
        ])
        self.assertEqual(result.cool_zones[0]["temperature_c"], 25.5)
        self.assertEqual(result.cool_zones[0]["latitude"], 23.18)

    def test_custom_threshold(self):
        service = CoolZoneService(cool_temperature_threshold=30)
        result = service.identify_cool_zones(self.locations)
        self.assertEqual(result.total_locations, 1)

    def test_empty_locations(self):
        result = self.service.identify_cool_zones([])
        self.assertEqual(result.total_locations, 0)
        self.assertEqual(result.cool_zones, [])

    def test_message_reports_zone_count(self):
        result = self.service.identify_cool_zones(self.locations)
        self.assertIn("Found 2 potential cool zone(s)", result.message)

    def test_invalid_threshold_below_minimum(self):
        with self.assertRaises(ValueError):
            CoolZoneService(cool_temperature_threshold=-50.1)

    def test_invalid_threshold_above_maximum(self):
        with self.assertRaises(ValueError):
            CoolZoneService(cool_temperature_threshold=60.1)

    def test_threshold_lower_boundary(self):
        service = CoolZoneService(cool_temperature_threshold=-50)
        self.assertEqual(service.cool_temperature_threshold, -50)

    def test_threshold_upper_boundary(self):
        service = CoolZoneService(cool_temperature_threshold=60)
        self.assertEqual(service.cool_temperature_threshold, 60)

    def test_invalid_latitude_below_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": -90.1, "longitude": 0, "temperature_c": 20}
            ])

    def test_invalid_latitude_above_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 90.1, "longitude": 0, "temperature_c": 20}
            ])

    def test_latitude_boundaries(self):
        result = self.service.identify_cool_zones([
            {"latitude": -90, "longitude": 0, "temperature_c": 20},
            {"latitude": 90, "longitude": 0, "temperature_c": 20},
        ])
        self.assertEqual(result.total_locations, 2)

    def test_invalid_longitude_below_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": -180.1, "temperature_c": 20}
            ])

    def test_invalid_longitude_above_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": 180.1, "temperature_c": 20}
            ])

    def test_longitude_boundaries(self):
        result = self.service.identify_cool_zones([
            {"latitude": 0, "longitude": -180, "temperature_c": 20},
            {"latitude": 0, "longitude": 180, "temperature_c": 20},
        ])
        self.assertEqual(result.total_locations, 2)

    def test_invalid_temperature_below_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": 0, "temperature_c": -50.1}
            ])

    def test_invalid_temperature_above_range(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": 0, "temperature_c": 60.1}
            ])

    def test_temperature_boundaries(self):
        result = self.service.identify_cool_zones([
            {"latitude": 0, "longitude": 0, "temperature_c": -50},
            {"latitude": 0, "longitude": 1, "temperature_c": 60},
        ])
        self.assertEqual(result.total_locations, 1)
        self.assertEqual(result.cool_zones[0]["temperature_c"], -50.0)

    def test_missing_latitude(self):
        with self.assertRaises(KeyError):
            self.service.identify_cool_zones([
                {"longitude": 0, "temperature_c": 20}
            ])

    def test_missing_longitude(self):
        with self.assertRaises(KeyError):
            self.service.identify_cool_zones([
                {"latitude": 0, "temperature_c": 20}
            ])

    def test_missing_temperature(self):
        with self.assertRaises(KeyError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": 0}
            ])

    def test_nonnumeric_latitude(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": "invalid", "longitude": 0, "temperature_c": 20}
            ])

    def test_nonnumeric_longitude(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": "invalid", "temperature_c": 20}
            ])

    def test_nonnumeric_temperature(self):
        with self.assertRaises(ValueError):
            self.service.identify_cool_zones([
                {"latitude": 0, "longitude": 0, "temperature_c": "invalid"}
            ])

    def test_result_is_immutable(self):
        result = self.service.identify_cool_zones(self.locations)
        with self.assertRaises(AttributeError):
            result.total_locations = 10


if __name__ == "__main__":
    unittest.main()
