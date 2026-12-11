import unittest

from backend.recommendation_service import RecommendationService


class TestRecommendationService(unittest.TestCase):
    def setUp(self):
        self.service = RecommendationService()

    def test_low_risk_recommendations(self):
        result = self.service.get_recommendations("LOW", 25, 40)

        self.assertEqual(result["risk_level"], "LOW")
        self.assertIn("Drink water regularly.", result["recommendations"])

    def test_moderate_risk_recommendations(self):
        result = self.service.get_recommendations("MODERATE", 33, 50)

        self.assertEqual(result["risk_level"], "MODERATE")
        self.assertTrue(len(result["recommendations"]) >= 3)

    def test_high_risk_recommendations(self):
        result = self.service.get_recommendations("HIGH", 36, 55)

        self.assertEqual(result["risk_level"], "HIGH")
        self.assertTrue(len(result["recommendations"]) >= 3)

    def test_extreme_risk_recommendations(self):
        result = self.service.get_recommendations("EXTREME", 40, 70)

        self.assertEqual(result["risk_level"], "EXTREME")
        self.assertTrue(len(result["recommendations"]) >= 4)

    def test_normalizes_lowercase_risk_level(self):
        result = self.service.get_recommendations("high", 35, 50)

        self.assertEqual(result["risk_level"], "HIGH")

    def test_strips_risk_level_whitespace(self):
        result = self.service.get_recommendations("  MODERATE  ", 33, 50)

        self.assertEqual(result["risk_level"], "MODERATE")

    def test_rejects_invalid_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level must be"):
            self.service.get_recommendations("UNKNOWN", 30, 50)

    def test_rejects_empty_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level must be"):
            self.service.get_recommendations("", 30, 50)

    def test_accepts_minimum_temperature(self):
        result = self.service.get_recommendations("LOW", -50, 40)

        self.assertEqual(result["temperature_c"], -50.0)

    def test_accepts_maximum_temperature(self):
        result = self.service.get_recommendations("HIGH", 60, 50)

        self.assertEqual(result["temperature_c"], 60.0)

    def test_rejects_temperature_above_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature must be between"):
            self.service.get_recommendations("HIGH", 60.1, 50)

    def test_rejects_temperature_below_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature must be between"):
            self.service.get_recommendations("LOW", -50.1, 50)

    def test_rejects_non_numeric_temperature(self):
        with self.assertRaises(ValueError):
            self.service.get_recommendations("LOW", "hot", 50)

    def test_accepts_minimum_humidity(self):
        result = self.service.get_recommendations("LOW", 25, 0)

        self.assertEqual(result["humidity_percent"], 0.0)

    def test_accepts_maximum_humidity(self):
        result = self.service.get_recommendations("LOW", 25, 100)

        self.assertEqual(result["humidity_percent"], 100.0)

    def test_rejects_humidity_above_range(self):
        with self.assertRaisesRegex(ValueError, "Humidity must be between"):
            self.service.get_recommendations("LOW", 25, 100.1)

    def test_rejects_humidity_below_range(self):
        with self.assertRaisesRegex(ValueError, "Humidity must be between"):
            self.service.get_recommendations("LOW", 25, -0.1)

    def test_rejects_non_numeric_humidity(self):
        with self.assertRaises(ValueError):
            self.service.get_recommendations("LOW", 25, "humid")

    def test_numeric_strings_are_accepted(self):
        result = self.service.get_recommendations("MODERATE", "32.5", "55.5")

        self.assertEqual(result["temperature_c"], 32.5)
        self.assertEqual(result["humidity_percent"], 55.5)

    def test_high_humidity_adds_extra_note(self):
        result = self.service.get_recommendations("LOW", 25, 60)

        self.assertTrue(
            any("High humidity" in note for note in result["additional_notes"])
        )

    def test_humidity_below_threshold_adds_no_humidity_note(self):
        result = self.service.get_recommendations("LOW", 25, 59.9)

        self.assertFalse(
            any("High humidity" in note for note in result["additional_notes"])
        )

    def test_high_temperature_adds_extra_note(self):
        result = self.service.get_recommendations("HIGH", 38, 40)

        self.assertTrue(
            any(
                "Very high air temperature" in note
                for note in result["additional_notes"]
            )
        )

    def test_temperature_below_threshold_adds_no_temperature_note(self):
        result = self.service.get_recommendations("MODERATE", 37.9, 40)

        self.assertFalse(
            any(
                "Very high air temperature" in note
                for note in result["additional_notes"]
            )
        )

    def test_both_conditions_add_two_extra_notes(self):
        result = self.service.get_recommendations("EXTREME", 40, 80)

        self.assertEqual(len(result["additional_notes"]), 2)

    def test_no_extra_notes_when_conditions_are_below_thresholds(self):
        result = self.service.get_recommendations("LOW", 25, 40)

        self.assertEqual(result["additional_notes"], [])

    def test_returns_expected_output_keys(self):
        result = self.service.get_recommendations("LOW", 25, 40)

        expected_keys = {
            "risk_level",
            "temperature_c",
            "humidity_percent",
            "recommendations",
            "additional_notes",
            "note",
        }

        self.assertEqual(set(result.keys()), expected_keys)

    def test_temperature_is_rounded_to_two_decimal_places(self):
        result = self.service.get_recommendations("LOW", 25.678, 40)

        self.assertEqual(result["temperature_c"], 25.68)

    def test_humidity_is_rounded_to_two_decimal_places(self):
        result = self.service.get_recommendations("LOW", 25, 40.678)

        self.assertEqual(result["humidity_percent"], 40.68)

    def test_note_contains_medical_disclaimer(self):
        result = self.service.get_recommendations("EXTREME", 40, 80)

        self.assertIn("medical", result["note"])
        self.assertIn("official local advisories", result["note"])


if __name__ == "__main__":
    unittest.main()
