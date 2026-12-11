import unittest
from datetime import datetime

from backend.dashboard_service import DashboardService


class TestDashboardService(unittest.TestCase):

    def setUp(self):
        self.service = DashboardService()

        self.analytics = {
            "total_locations": 3,
            "average_temperature_c": 35.456,
            "average_humidity_percent": 65.789,
            "hottest_location": "Indore",
            "hottest_temperature_c": 40,
            "coolest_location": "Bhopal",
            "coolest_temperature_c": 30,
            "risk_level_counts": {
                "LOW": 1,
                "MODERATE": 1,
                "HIGH": 1,
                "EXTREME": 0,
            },
        }

    def test_build_summary_success(self):
        result = self.service.build_summary(self.analytics)

        self.assertEqual(
            result["dashboard_title"],
            "UrbanHeatAI Dashboard",
        )
        self.assertEqual(
            result["summary_cards"]["total_locations"],
            3,
        )
        self.assertEqual(
            result["summary_cards"]["average_temperature_c"],
            35.46,
        )
        self.assertEqual(
            result["summary_cards"]["average_humidity_percent"],
            65.79,
        )
        self.assertEqual(
            result["summary_cards"]["hottest_location"]["name"],
            "Indore",
        )
        self.assertEqual(
            result["summary_cards"]["coolest_location"]["name"],
            "Bhopal",
        )

    def test_generated_timestamp_is_valid_utc(self):
        result = self.service.build_summary(self.analytics)
        timestamp = result["generated_at_utc"]

        parsed = datetime.fromisoformat(timestamp)

        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed.utcoffset().total_seconds(), 0)

    def test_risk_distribution_contains_all_levels(self):
        result = self.service.build_summary(self.analytics)

        self.assertEqual(
            set(result["risk_distribution"]),
            {"LOW", "MODERATE", "HIGH", "EXTREME"},
        )
        self.assertEqual(result["risk_distribution"]["HIGH"], 1)

    def test_missing_risk_levels_default_to_zero(self):
        analytics = self.analytics.copy()
        analytics["risk_level_counts"] = {"HIGH": 2}

        result = self.service.build_summary(analytics)

        self.assertEqual(result["risk_distribution"]["HIGH"], 2)
        self.assertEqual(result["risk_distribution"]["LOW"], 0)
        self.assertEqual(result["risk_distribution"]["MODERATE"], 0)
        self.assertEqual(result["risk_distribution"]["EXTREME"], 0)

    def test_negative_total_locations_raises_error(self):
        analytics = self.analytics.copy()
        analytics["total_locations"] = -1

        with self.assertRaisesRegex(ValueError, "at least 1"):
            self.service.build_summary(analytics)

    def test_zero_total_locations_raises_error(self):
        analytics = self.analytics.copy()
        analytics["total_locations"] = 0

        with self.assertRaisesRegex(ValueError, "at least 1"):
            self.service.build_summary(analytics)

    def test_temperature_below_range_raises_error(self):
        analytics = self.analytics.copy()
        analytics["average_temperature_c"] = -51

        with self.assertRaisesRegex(ValueError, "outside valid limits"):
            self.service.build_summary(analytics)

    def test_temperature_above_range_raises_error(self):
        analytics = self.analytics.copy()
        analytics["average_temperature_c"] = 61

        with self.assertRaisesRegex(ValueError, "outside valid limits"):
            self.service.build_summary(analytics)

    def test_humidity_below_range_raises_error(self):
        analytics = self.analytics.copy()
        analytics["average_humidity_percent"] = -1

        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            self.service.build_summary(analytics)

    def test_humidity_above_range_raises_error(self):
        analytics = self.analytics.copy()
        analytics["average_humidity_percent"] = 101

        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            self.service.build_summary(analytics)

    def test_non_dictionary_input_raises_error(self):
        with self.assertRaisesRegex(ValueError, "dictionary"):
            self.service.build_summary([])

    def test_missing_required_field_raises_error(self):
        analytics = self.analytics.copy()
        del analytics["hottest_location"]

        with self.assertRaisesRegex(ValueError, "Missing analytics fields"):
            self.service.build_summary(analytics)

    def test_non_dictionary_risk_counts_raise_error(self):
        analytics = self.analytics.copy()
        analytics["risk_level_counts"] = []

        with self.assertRaisesRegex(ValueError, "must be a dictionary"):
            self.service.build_summary(analytics)

    def test_negative_risk_count_raises_error(self):
        analytics = self.analytics.copy()
        analytics["risk_level_counts"] = {"HIGH": -1}

        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            self.service.build_summary(analytics)

    def test_numeric_strings_are_accepted(self):
        analytics = self.analytics.copy()
        analytics["total_locations"] = "3"
        analytics["average_temperature_c"] = "35.5"
        analytics["average_humidity_percent"] = "60"

        result = self.service.build_summary(analytics)

        self.assertEqual(
            result["summary_cards"]["average_temperature_c"],
            35.5,
        )
        self.assertEqual(
            result["summary_cards"]["average_humidity_percent"],
            60.0,
        )

    def test_temperature_boundary_values_are_accepted(self):
        for temperature in (-50, 60):
            with self.subTest(temperature=temperature):
                analytics = self.analytics.copy()
                analytics["average_temperature_c"] = temperature

                result = self.service.build_summary(analytics)

                self.assertEqual(
                    result["summary_cards"]["average_temperature_c"],
                    temperature,
                )

    def test_humidity_boundary_values_are_accepted(self):
        for humidity in (0, 100):
            with self.subTest(humidity=humidity):
                analytics = self.analytics.copy()
                analytics["average_humidity_percent"] = humidity

                result = self.service.build_summary(analytics)

                self.assertEqual(
                    result["summary_cards"]["average_humidity_percent"],
                    humidity,
                )

    def test_result_contains_explanatory_note(self):
        result = self.service.build_summary(self.analytics)

        self.assertIn("supplied analytics data", result["note"])


if __name__ == "__main__":
    unittest.main()