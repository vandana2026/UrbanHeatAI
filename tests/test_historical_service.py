import unittest

from backend.historical_service import HistoricalService


class TestHistoricalService(unittest.TestCase):
    def setUp(self):
        self.service = HistoricalService()

    @staticmethod
    def record(timestamp, temperature, humidity):
        return {
            "timestamp": timestamp,
            "temperature_c": temperature,
            "humidity_percent": humidity,
        }

    def test_analyzes_single_record(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T10:00:00Z", 32, 50)
        ])

        self.assertEqual(result["total_records"], 1)
        self.assertEqual(result["average_temperature_c"], 32)
        self.assertEqual(result["minimum_temperature_c"], 32)
        self.assertEqual(result["maximum_temperature_c"], 32)
        self.assertEqual(result["average_humidity_percent"], 50)
        self.assertEqual(result["temperature_trend"], "STABLE")

    def test_calculates_average_temperature_and_humidity(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 30, 40),
            self.record("2026-06-01T12:00:00Z", 34, 60),
            self.record("2026-06-01T15:00:00Z", 38, 50),
        ])

        self.assertEqual(result["average_temperature_c"], 34)
        self.assertEqual(result["average_humidity_percent"], 50)
        self.assertEqual(result["minimum_temperature_c"], 30)
        self.assertEqual(result["maximum_temperature_c"], 38)

    def test_detects_rising_temperature_trend(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 30, 40),
            self.record("2026-06-01T12:00:00Z", 35, 50),
        ])

        self.assertEqual(result["temperature_trend"], "RISING")
        self.assertEqual(result["temperature_change_c"], 5)

    def test_detects_falling_temperature_trend(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 38, 40),
            self.record("2026-06-01T12:00:00Z", 32, 50),
        ])

        self.assertEqual(result["temperature_trend"], "FALLING")
        self.assertEqual(result["temperature_change_c"], -6)

    def test_detects_stable_temperature_trend(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 32, 40),
            self.record("2026-06-01T12:00:00Z", 32, 50),
        ])

        self.assertEqual(result["temperature_trend"], "STABLE")
        self.assertEqual(result["temperature_change_c"], 0)

    def test_sorts_records_chronologically(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T15:00:00Z", 38, 50),
            self.record("2026-06-01T09:00:00Z", 30, 40),
            self.record("2026-06-01T12:00:00Z", 34, 45),
        ])

        timestamps = [
            record["timestamp"] for record in result["records"]
        ]

        self.assertEqual(timestamps, [
            "2026-06-01T09:00:00Z",
            "2026-06-01T12:00:00Z",
            "2026-06-01T15:00:00Z",
        ])
        self.assertEqual(result["first_temperature_c"], 30)
        self.assertEqual(result["latest_temperature_c"], 38)

    def test_temperature_change_uses_sorted_records(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T15:00:00Z", 40, 50),
            self.record("2026-06-01T09:00:00Z", 30, 40),
        ])

        self.assertEqual(result["temperature_change_c"], 10)
        self.assertEqual(result["temperature_trend"], "RISING")

    def test_accepts_iso_timestamp_with_z_suffix(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T10:00:00Z", 30, 50)
        ])

        self.assertEqual(result["total_records"], 1)

    def test_accepts_iso_timestamp_with_timezone_offset(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T10:00:00+05:30", 30, 50)
        ])

        self.assertEqual(result["total_records"], 1)

    def test_rejects_empty_records(self):
        with self.assertRaisesRegex(ValueError, "At least one"):
            self.service.analyze_history([])

    def test_rejects_invalid_timestamp(self):
        with self.assertRaisesRegex(ValueError, "Invalid timestamp"):
            self.service.analyze_history([
                self.record("not-a-date", 30, 50)
            ])

    def test_rejects_temperature_below_minimum(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", -50.1, 50)
            ])

    def test_rejects_temperature_above_maximum(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", 60.1, 50)
            ])

    def test_accepts_temperature_boundaries(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", -50, 50),
            self.record("2026-06-01T10:00:00Z", 60, 50),
        ])

        self.assertEqual(result["minimum_temperature_c"], -50)
        self.assertEqual(result["maximum_temperature_c"], 60)

    def test_rejects_humidity_below_zero(self):
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", 30, -0.1)
            ])

    def test_rejects_humidity_above_one_hundred(self):
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", 30, 100.1)
            ])

    def test_accepts_humidity_boundaries(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 30, 0),
            self.record("2026-06-01T10:00:00Z", 32, 100),
        ])

        self.assertEqual(result["average_humidity_percent"], 50)

    def test_converts_numeric_strings_to_numbers(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T10:00:00Z", "32.5", "60")
        ])

        self.assertEqual(result["records"][0]["temperature_c"], 32.5)
        self.assertEqual(result["records"][0]["humidity_percent"], 60.0)

    def test_rounds_averages_to_two_decimal_places(self):
        result = self.service.analyze_history([
            self.record("2026-06-01T09:00:00Z", 30, 40),
            self.record("2026-06-01T10:00:00Z", 31, 41),
            self.record("2026-06-01T11:00:00Z", 32, 42),
        ])

        self.assertEqual(result["average_temperature_c"], 31)
        self.assertEqual(result["average_humidity_percent"], 41)

    def test_returns_validated_record_fields(self):
        result = self.service.analyze_history([
            {
                "timestamp": "2026-06-01T10:00:00Z",
                "temperature_c": 32,
                "humidity_percent": 50,
                "extra_field": "ignored",
            }
        ])

        self.assertEqual(
            set(result["records"][0]),
            {"timestamp", "temperature_c", "humidity_percent"},
        )

    def test_missing_timestamp_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.service.analyze_history([
                {"temperature_c": 30, "humidity_percent": 50}
            ])

    def test_missing_temperature_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.service.analyze_history([
                {
                    "timestamp": "2026-06-01T10:00:00Z",
                    "humidity_percent": 50,
                }
            ])

    def test_missing_humidity_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.service.analyze_history([
                {
                    "timestamp": "2026-06-01T10:00:00Z",
                    "temperature_c": 30,
                }
            ])

    def test_invalid_temperature_string_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", "hot", 50)
            ])

    def test_invalid_humidity_string_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.service.analyze_history([
                self.record("2026-06-01T10:00:00Z", 30, "humid")
            ])

    def test_rejects_non_dictionary_record(self):
        with self.assertRaises((TypeError, KeyError)):
            self.service.analyze_history(["invalid record"])


if __name__ == "__main__":
    unittest.main()
