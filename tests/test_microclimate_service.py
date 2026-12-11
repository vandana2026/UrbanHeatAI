import unittest

from backend.microclimate_service import (
    MicroclimateResult,
    MicroclimateService,
)


class TestMicroclimateService(unittest.TestCase):
    def setUp(self):
        self.service = MicroclimateService()
        self.locations = [
            {
                "latitude": 23.18,
                "longitude": 79.93,
                "temperature_c": 32,
                "humidity_percent": 50,
            },
            {
                "latitude": 28.61,
                "longitude": 77.20,
                "temperature_c": 38,
                "humidity_percent": 60,
            },
            {
                "latitude": 19.07,
                "longitude": 72.87,
                "temperature_c": 28,
                "humidity_percent": 70,
            },
        ]

    def test_returns_microclimate_result(self):
        result = self.service.analyze_locations(self.locations)
        self.assertIsInstance(result, MicroclimateResult)

    def test_total_locations(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(result.total_locations, 3)

    def test_average_temperature(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(result.average_temperature_c, 32.67)

    def test_average_humidity(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(result.average_humidity_percent, 60.0)

    def test_identifies_hottest_location(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(result.hottest_location["temperature_c"], 38.0)

    def test_identifies_coolest_location(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(result.coolest_location["temperature_c"], 28.0)

    def test_returns_all_analyzed_locations(self):
        result = self.service.analyze_locations(self.locations)
        self.assertEqual(len(result.location_analysis), 3)

    def test_converts_numeric_strings(self):
        location = [{
            "latitude": "23.18",
            "longitude": "79.93",
            "temperature_c": "32.5",
            "humidity_percent": "55",
        }]
        result = self.service.analyze_locations(location)
        self.assertEqual(result.average_temperature_c, 32.5)
        self.assertEqual(result.average_humidity_percent, 55.0)

    def test_accepts_temperature_boundaries(self):
        locations = [
            {
                "latitude": 0,
                "longitude": 0,
                "temperature_c": -50,
                "humidity_percent": 0,
            },
            {
                "latitude": 1,
                "longitude": 1,
                "temperature_c": 60,
                "humidity_percent": 100,
            },
        ]
        result = self.service.analyze_locations(locations)
        self.assertEqual(result.total_locations, 2)

    def test_accepts_coordinate_boundaries(self):
        locations = [
            {
                "latitude": -90,
                "longitude": -180,
                "temperature_c": 20,
                "humidity_percent": 50,
            },
            {
                "latitude": 90,
                "longitude": 180,
                "temperature_c": 30,
                "humidity_percent": 60,
            },
        ]
        result = self.service.analyze_locations(locations)
        self.assertEqual(result.total_locations, 2)

    def test_rejects_empty_locations(self):
        with self.assertRaisesRegex(ValueError, "At least one location"):
            self.service.analyze_locations([])

    def test_rejects_latitude_above_range(self):
        locations = [dict(self.locations[0], latitude=91)]
        with self.assertRaisesRegex(ValueError, "Latitude"):
            self.service.analyze_locations(locations)

    def test_rejects_latitude_below_range(self):
        locations = [dict(self.locations[0], latitude=-91)]
        with self.assertRaisesRegex(ValueError, "Latitude"):
            self.service.analyze_locations(locations)

    def test_rejects_longitude_above_range(self):
        locations = [dict(self.locations[0], longitude=181)]
        with self.assertRaisesRegex(ValueError, "Longitude"):
            self.service.analyze_locations(locations)

    def test_rejects_longitude_below_range(self):
        locations = [dict(self.locations[0], longitude=-181)]
        with self.assertRaisesRegex(ValueError, "Longitude"):
            self.service.analyze_locations(locations)

    def test_rejects_temperature_above_range(self):
        locations = [dict(self.locations[0], temperature_c=61)]
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_locations(locations)

    def test_rejects_temperature_below_range(self):
        locations = [dict(self.locations[0], temperature_c=-51)]
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_locations(locations)

    def test_rejects_humidity_above_range(self):
        locations = [dict(self.locations[0], humidity_percent=101)]
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.analyze_locations(locations)

    def test_rejects_humidity_below_range(self):
        locations = [dict(self.locations[0], humidity_percent=-1)]
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.analyze_locations(locations)

    def test_rejects_missing_temperature(self):
        location = dict(self.locations[0])
        del location["temperature_c"]
        with self.assertRaises(KeyError):
            self.service.analyze_locations([location])

    def test_rejects_missing_humidity(self):
        location = dict(self.locations[0])
        del location["humidity_percent"]
        with self.assertRaises(KeyError):
            self.service.analyze_locations([location])

    def test_rejects_missing_latitude(self):
        location = dict(self.locations[0])
        del location["latitude"]
        with self.assertRaises(KeyError):
            self.service.analyze_locations([location])

    def test_rejects_missing_longitude(self):
        location = dict(self.locations[0])
        del location["longitude"]
        with self.assertRaises(KeyError):
            self.service.analyze_locations([location])

    def test_rejects_non_numeric_temperature(self):
        locations = [dict(self.locations[0], temperature_c="hot")]
        with self.assertRaises(ValueError):
            self.service.analyze_locations(locations)

    def test_rejects_non_numeric_humidity(self):
        locations = [dict(self.locations[0], humidity_percent="unknown")]
        with self.assertRaises(ValueError):
            self.service.analyze_locations(locations)

    def test_rejects_non_numeric_latitude(self):
        locations = [dict(self.locations[0], latitude="north")]
        with self.assertRaises(ValueError):
            self.service.analyze_locations(locations)

    def test_rejects_non_numeric_longitude(self):
        locations = [dict(self.locations[0], longitude="east")]
        with self.assertRaises(ValueError):
            self.service.analyze_locations(locations)


if __name__ == "__main__":
    unittest.main()
