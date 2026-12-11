"""Unit tests for the UrbanHeatAI alert service."""

import unittest

from backend.alert_service import AlertService


class TestAlertService(unittest.TestCase):

    def setUp(self):
        self.service = AlertService()

    def test_low_risk_alert(self):
        result = self.service.generate_alert(30, "LOW", "Indore")

        self.assertEqual(result["location"], "Indore")
        self.assertEqual(result["temperature_c"], 30.0)
        self.assertEqual(result["risk_level"], "LOW")
        self.assertEqual(result["severity"], "INFO")
        self.assertEqual(result["title"], "Low Heat Risk")
        self.assertFalse(result["alert_required"])

    def test_moderate_risk_alert(self):
        result = self.service.generate_alert(34, "MODERATE", "Bhopal")

        self.assertEqual(result["severity"], "CAUTION")
        self.assertEqual(result["title"], "Moderate Heat Risk")
        self.assertTrue(result["alert_required"])

    def test_high_risk_alert(self):
        result = self.service.generate_alert(37, "HIGH", "Jabalpur")

        self.assertEqual(result["severity"], "WARNING")
        self.assertEqual(result["title"], "High Heat Risk")
        self.assertTrue(result["alert_required"])

    def test_extreme_risk_alert(self):
        result = self.service.generate_alert(40, "EXTREME", "Gwalior")

        self.assertEqual(result["severity"], "CRITICAL")
        self.assertEqual(result["title"], "Extreme Heat Risk")
        self.assertTrue(result["alert_required"])

    def test_normalizes_lowercase_risk_level(self):
        result = self.service.generate_alert(35, " high ", "Indore")

        self.assertEqual(result["risk_level"], "HIGH")

    def test_strips_location_whitespace(self):
        result = self.service.generate_alert(30, "LOW", "  Indore  ")

        self.assertEqual(result["location"], "Indore")

    def test_uses_default_location_name(self):
        result = self.service.generate_alert(30, "LOW")

        self.assertEqual(result["location"], "Selected location")

    def test_rounds_temperature_to_two_decimal_places(self):
        result = self.service.generate_alert(35.678, "HIGH", "Indore")

        self.assertEqual(result["temperature_c"], 35.68)

    def test_accepts_minimum_temperature(self):
        result = self.service.generate_alert(-50, "LOW", "Indore")

        self.assertEqual(result["temperature_c"], -50.0)

    def test_accepts_maximum_temperature(self):
        result = self.service.generate_alert(60, "EXTREME", "Indore")

        self.assertEqual(result["temperature_c"], 60.0)

    def test_converts_numeric_temperature_string(self):
        result = self.service.generate_alert("36.5", "HIGH", "Indore")

        self.assertEqual(result["temperature_c"], 36.5)

    def test_rejects_temperature_below_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.generate_alert(-50.1, "LOW", "Indore")

    def test_rejects_temperature_above_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.generate_alert(60.1, "HIGH", "Indore")

    def test_rejects_invalid_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.service.generate_alert(35, "CRITICAL", "Indore")

    def test_rejects_empty_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.service.generate_alert(35, " ", "Indore")

    def test_rejects_empty_location_name(self):
        with self.assertRaisesRegex(ValueError, "Location name"):
            self.service.generate_alert(35, "HIGH", "   ")

    def test_includes_preliminary_alert_note(self):
        result = self.service.generate_alert(40, "EXTREME", "Indore")

        self.assertIn("not an official", result["note"])

    def test_every_risk_level_has_recommendation(self):
        risk_levels = ["LOW", "MODERATE", "HIGH", "EXTREME"]

        for risk_level in risk_levels:
            with self.subTest(risk_level=risk_level):
                result = self.service.generate_alert(
                    35, risk_level, "Indore"
                )

                self.assertTrue(result["recommendation"])
                self.assertTrue(result["message"])
                self.assertTrue(result["severity"])

    def test_result_contains_expected_keys(self):
        result = self.service.generate_alert(30, "LOW", "Indore")

        expected_keys = {
            "location",
            "temperature_c",
            "risk_level",
            "severity",
            "title",
            "message",
            "recommendation",
            "alert_required",
            "note",
        }

        self.assertEqual(set(result.keys()), expected_keys)


if __name__ == "__main__":
    unittest.main()