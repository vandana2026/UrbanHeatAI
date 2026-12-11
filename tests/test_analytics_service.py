import unittest

from backend.analytics_service import AnalyticsService


class TestAnalyticsService(unittest.TestCase):
    def setUp(self):
        self.service = AnalyticsService()

    def test_single_location(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": 35,
                "humidity_percent": 60,
                "risk_level": "HIGH",
            }
        ])

        self.assertEqual(result["total_locations"], 1)
        self.assertEqual(result["average_temperature_c"], 35)
        self.assertEqual(result["average_humidity_percent"], 60)
        self.assertEqual(result["hottest_location"], "Indore")
        self.assertEqual(result["coolest_location"], "Indore")

    def test_multiple_locations_and_averages(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": 40,
                "humidity_percent": 70,
                "risk_level": "EXTREME",
            },
            {
                "name": "Bhopal",
                "temperature_c": 30,
                "humidity_percent": 50,
                "risk_level": "MODERATE",
            },
        ])

        self.assertEqual(result["total_locations"], 2)
        self.assertEqual(result["average_temperature_c"], 35)
        self.assertEqual(result["average_humidity_percent"], 60)
        self.assertEqual(result["hottest_location"], "Indore")
        self.assertEqual(result["hottest_temperature_c"], 40)
        self.assertEqual(result["coolest_location"], "Bhopal")
        self.assertEqual(result["coolest_temperature_c"], 30)

    def test_averages_are_rounded_to_two_decimal_places(self):
        result = self.service.analyze_locations([
            {
                "name": "A",
                "temperature_c": 30,
                "humidity_percent": 40,
            },
            {
                "name": "B",
                "temperature_c": 31,
                "humidity_percent": 41,
            },
            {
                "name": "C",
                "temperature_c": 32,
                "humidity_percent": 42,
            },
        ])

        self.assertEqual(result["average_temperature_c"], 31)
        self.assertEqual(result["average_humidity_percent"], 41)

    def test_risk_counts_include_all_levels(self):
        result = self.service.analyze_locations([
            {
                "name": "A",
                "temperature_c": 30,
                "humidity_percent": 40,
                "risk_level": "LOW",
            },
            {
                "name": "B",
                "temperature_c": 34,
                "humidity_percent": 50,
                "risk_level": "MODERATE",
            },
            {
                "name": "C",
                "temperature_c": 37,
                "humidity_percent": 60,
                "risk_level": "HIGH",
            },
            {
                "name": "D",
                "temperature_c": 40,
                "humidity_percent": 70,
                "risk_level": "EXTREME",
            },
            {
                "name": "E",
                "temperature_c": 36,
                "humidity_percent": 55,
                "risk_level": "HIGH",
            },
        ])

        self.assertEqual(
            result["risk_level_counts"],
            {
                "EXTREME": 1,
                "HIGH": 2,
                "LOW": 1,
                "MODERATE": 1,
            },
        )

    def test_default_risk_level_is_low(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": 30,
                "humidity_percent": 50,
            }
        ])

        self.assertEqual(result["risk_level_counts"]["LOW"], 1)

    def test_risk_level_is_normalized(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": 35,
                "humidity_percent": 60,
                "risk_level": " high ",
            }
        ])

        self.assertEqual(result["locations"][0]["risk_level"], "HIGH")

    def test_location_name_is_trimmed(self):
        result = self.service.analyze_locations([
            {
                "name": "  Indore  ",
                "temperature_c": 35,
                "humidity_percent": 60,
            }
        ])

        self.assertEqual(result["locations"][0]["name"], "Indore")

    def test_empty_locations_raise_error(self):
        with self.assertRaisesRegex(ValueError, "At least one location"):
            self.service.analyze_locations([])

    def test_missing_location_name_raises_error(self):
        with self.assertRaisesRegex(ValueError, "must have a name"):
            self.service.analyze_locations([
                {
                    "temperature_c": 30,
                    "humidity_percent": 50,
                }
            ])

    def test_blank_location_name_raises_error(self):
        with self.assertRaisesRegex(ValueError, "must have a name"):
            self.service.analyze_locations([
                {
                    "name": "   ",
                    "temperature_c": 30,
                    "humidity_percent": 50,
                }
            ])

    def test_missing_temperature_raises_error(self):
        with self.assertRaisesRegex(ValueError, "valid temperature_c"):
            self.service.analyze_locations([
                {
                    "name": "Indore",
                    "humidity_percent": 50,
                }
            ])

    def test_missing_humidity_raises_error(self):
        with self.assertRaisesRegex(ValueError, "valid temperature_c"):
            self.service.analyze_locations([
                {
                    "name": "Indore",
                    "temperature_c": 30,
                }
            ])

    def test_invalid_numeric_values_raise_error(self):
        for value in ("invalid", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "valid temperature_c"):
                    self.service.analyze_locations([
                        {
                            "name": "Indore",
                            "temperature_c": value,
                            "humidity_percent": 50,
                        }
                    ])

    def test_temperature_lower_boundary_is_valid(self):
        result = self.service.analyze_locations([
            {
                "name": "Cold",
                "temperature_c": -50,
                "humidity_percent": 0,
            }
        ])

        self.assertEqual(result["hottest_temperature_c"], -50)

    def test_temperature_upper_boundary_is_valid(self):
        result = self.service.analyze_locations([
            {
                "name": "Hot",
                "temperature_c": 60,
                "humidity_percent": 100,
            }
        ])

        self.assertEqual(result["hottest_temperature_c"], 60)

    def test_temperature_below_range_raises_error(self):
        with self.assertRaisesRegex(ValueError, "between -50 and 60"):
            self.service.analyze_locations([
                {
                    "name": "Cold",
                    "temperature_c": -51,
                    "humidity_percent": 50,
                }
            ])

    def test_temperature_above_range_raises_error(self):
        with self.assertRaisesRegex(ValueError, "between -50 and 60"):
            self.service.analyze_locations([
                {
                    "name": "Hot",
                    "temperature_c": 61,
                    "humidity_percent": 50,
                }
            ])

    def test_humidity_below_range_raises_error(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            self.service.analyze_locations([
                {
                    "name": "Indore",
                    "temperature_c": 30,
                    "humidity_percent": -1,
                }
            ])

    def test_humidity_above_range_raises_error(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            self.service.analyze_locations([
                {
                    "name": "Indore",
                    "temperature_c": 30,
                    "humidity_percent": 101,
                }
            ])

    def test_invalid_risk_level_raises_error(self):
        with self.assertRaisesRegex(ValueError, "Invalid risk level"):
            self.service.analyze_locations([
                {
                    "name": "Indore",
                    "temperature_c": 35,
                    "humidity_percent": 60,
                    "risk_level": "DANGEROUS",
                }
            ])

    def test_result_contains_explanatory_note(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": 35,
                "humidity_percent": 60,
            }
        ])

        self.assertIn("do not predict future weather", result["note"])

    def test_numeric_strings_are_accepted(self):
        result = self.service.analyze_locations([
            {
                "name": "Indore",
                "temperature_c": "35.5",
                "humidity_percent": "60",
            }
        ])

        self.assertEqual(result["hottest_temperature_c"], 35.5)
        self.assertEqual(result["average_humidity_percent"], 60)

    def test_non_dictionary_location_raises_error(self):
        with self.assertRaises((AttributeError, TypeError)):
            self.service.analyze_locations([None])


if __name__ == "__main__":
    unittest.main()