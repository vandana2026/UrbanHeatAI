import unittest

from backend.trend_service import TrendService


class TestTrendService(unittest.TestCase):
    def setUp(self):
        self.service = TrendService()

    def test_rising_trend(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 35},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["trend"], "RISING")
        self.assertEqual(result["temperature_change_c"], 7.0)

    def test_falling_trend(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 35},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 28},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["trend"], "FALLING")
        self.assertEqual(result["temperature_change_c"], -7.0)

    def test_stable_trend(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 30},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 35},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 30},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["trend"], "STABLE")
        self.assertEqual(result["temperature_change_c"], 0.0)

    def test_rejects_empty_records(self):
        with self.assertRaisesRegex(ValueError, "At least two records"):
            self.service.analyze_trend([])

    def test_rejects_single_record(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 30}
        ]

        with self.assertRaisesRegex(ValueError, "At least two records"):
            self.service.analyze_trend(records)

    def test_sorts_records_chronologically(self):
        records = [
            {"timestamp": "2026-10-10 12:00", "temperature_c": 35},
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
        ]

        result = self.service.analyze_trend(records)

        timestamps = [record["timestamp"] for record in result["records"]]

        self.assertEqual(
            timestamps,
            [
                "2026-10-10 10:00",
                "2026-10-10 11:00",
                "2026-10-10 12:00",
            ],
        )
        self.assertEqual(result["first_temperature_c"], 28.0)
        self.assertEqual(result["latest_temperature_c"], 35.0)

    def test_calculates_average_temperature(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 20},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 30},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 40},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["average_temperature_c"], 30.0)

    def test_calculates_minimum_and_maximum(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 25},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 40},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 30},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["minimum_temperature_c"], 25.0)
        self.assertEqual(result["maximum_temperature_c"], 40.0)

    def test_accepts_lower_temperature_boundary(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": -50},
            {"timestamp": "2026-10-10 11:00", "temperature_c": -40},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["first_temperature_c"], -50.0)

    def test_accepts_upper_temperature_boundary(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 50},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 60},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["latest_temperature_c"], 60.0)

    def test_rejects_temperature_above_range(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 30},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 60.1},
        ]

        with self.assertRaisesRegex(ValueError, "Temperature must be between"):
            self.service.analyze_trend(records)

    def test_rejects_temperature_below_range(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": -50.1},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 20},
        ]

        with self.assertRaisesRegex(ValueError, "Temperature must be between"):
            self.service.analyze_trend(records)

    def test_converts_numeric_string_temperatures(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": "28.5"},
            {"timestamp": "2026-10-10 11:00", "temperature_c": "30.5"},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["first_temperature_c"], 28.5)
        self.assertEqual(result["latest_temperature_c"], 30.5)

    def test_rejects_invalid_numeric_temperature(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": "hot"},
        ]

        with self.assertRaises(ValueError):
            self.service.analyze_trend(records)

    def test_missing_temperature_raises_key_error(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00"},
        ]

        with self.assertRaises(KeyError):
            self.service.analyze_trend(records)

    def test_missing_timestamp_raises_key_error(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"temperature_c": 30},
        ]

        with self.assertRaises(KeyError):
            self.service.analyze_trend(records)

    def test_returns_expected_result_keys(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
        ]

        result = self.service.analyze_trend(records)

        expected_keys = {
            "total_records",
            "first_temperature_c",
            "latest_temperature_c",
            "temperature_change_c",
            "average_temperature_c",
            "minimum_temperature_c",
            "maximum_temperature_c",
            "trend",
            "records",
            "note",
        }

        self.assertEqual(set(result.keys()), expected_keys)

    def test_reports_correct_record_count(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
            {"timestamp": "2026-10-10 12:00", "temperature_c": 35},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["total_records"], 3)

    def test_note_clarifies_that_result_is_not_a_forecast(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 32},
        ]

        result = self.service.analyze_trend(records)

        self.assertIn("not a future forecast", result["note"])

    def test_rounds_temperature_change_to_two_decimal_places(self):
        records = [
            {"timestamp": "2026-10-10 10:00", "temperature_c": 28.111},
            {"timestamp": "2026-10-10 11:00", "temperature_c": 30.555},
        ]

        result = self.service.analyze_trend(records)

        self.assertEqual(result["temperature_change_c"], 2.44)


if __name__ == "__main__":
    unittest.main()
