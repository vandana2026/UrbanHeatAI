import unittest

from backend.explanation_service import ExplanationService


class TestExplanationService(unittest.TestCase):
    def setUp(self):
        self.service = ExplanationService()

    def test_low_risk(self):
        result = self.service.explain_heat_risk(25, 40, "LOW")

        self.assertEqual(result["risk_level"], "LOW")
        self.assertIn("summary", result)
        self.assertIn("recommendation", result)
        self.assertIn("disclaimer", result)

    def test_moderate_risk(self):
        result = self.service.explain_heat_risk(33, 50, "MODERATE")
        self.assertEqual(result["risk_level"], "MODERATE")

    def test_high_risk(self):
        result = self.service.explain_heat_risk(37, 55, "HIGH")
        self.assertEqual(result["risk_level"], "HIGH")

    def test_extreme_risk(self):
        result = self.service.explain_heat_risk(42, 70, "EXTREME")
        self.assertEqual(result["risk_level"], "EXTREME")

    def test_risk_level_is_normalized(self):
        result = self.service.explain_heat_risk(30, 50, "  moderate  ")
        self.assertEqual(result["risk_level"], "MODERATE")

    def test_temperature_is_formatted_to_one_decimal(self):
        result = self.service.explain_heat_risk(30.567, 45, "LOW")
        self.assertIn("30.6", result["contributing_conditions"][0])

    def test_humidity_is_formatted_to_one_decimal(self):
        result = self.service.explain_heat_risk(30, 45.678, "LOW")
        self.assertIn("45.7", result["contributing_conditions"][1])

    def test_heat_index_is_included_when_supplied(self):
        result = self.service.explain_heat_risk(35, 65, "HIGH", 41.25)
        self.assertTrue(
            any("41.2" in factor for factor in result["contributing_conditions"])
        )

    def test_heat_index_is_omitted_when_not_supplied(self):
        result = self.service.explain_heat_risk(30, 40, "LOW")
        self.assertFalse(
            any("heat index" in factor.lower()
                for factor in result["contributing_conditions"])
        )

    def test_high_humidity_adds_contributing_condition(self):
        result = self.service.explain_heat_risk(35, 60, "HIGH")
        self.assertTrue(
            any("humidity" in factor.lower()
                for factor in result["contributing_conditions"])
        )

    def test_humidity_below_sixty_does_not_add_extra_condition(self):
        result = self.service.explain_heat_risk(30, 59.9, "LOW")
        self.assertEqual(len(result["contributing_conditions"]), 2)

    def test_output_has_expected_keys(self):
        result = self.service.explain_heat_risk(30, 50, "LOW")
        self.assertEqual(
            set(result.keys()),
            {
                "risk_level",
                "summary",
                "contributing_conditions",
                "recommendation",
                "disclaimer",
            },
        )

    def test_temperature_lower_boundary(self):
        result = self.service.explain_heat_risk(-50, 50, "LOW")
        self.assertEqual(result["risk_level"], "LOW")

    def test_temperature_upper_boundary(self):
        result = self.service.explain_heat_risk(60, 50, "LOW")
        self.assertEqual(result["risk_level"], "LOW")

    def test_temperature_below_lower_boundary(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(-50.1, 50, "LOW")

    def test_temperature_above_upper_boundary(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(60.1, 50, "LOW")

    def test_humidity_lower_boundary(self):
        result = self.service.explain_heat_risk(30, 0, "LOW")
        self.assertEqual(result["risk_level"], "LOW")

    def test_humidity_upper_boundary(self):
        result = self.service.explain_heat_risk(30, 100, "HIGH")
        self.assertEqual(result["risk_level"], "HIGH")

    def test_negative_humidity_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, -0.1, "LOW")

    def test_humidity_above_one_hundred_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, 100.1, "LOW")

    def test_invalid_risk_level_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, 50, "UNKNOWN")

    def test_empty_risk_level_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, 50, "")

    def test_heat_index_lower_boundary(self):
        result = self.service.explain_heat_risk(30, 50, "LOW", -50)
        self.assertTrue(
            any("heat index" in factor.lower()
                for factor in result["contributing_conditions"])
        )

    def test_heat_index_upper_boundary(self):
        result = self.service.explain_heat_risk(30, 50, "LOW", 100)
        self.assertTrue(
            any("100.0" in factor
                for factor in result["contributing_conditions"])
        )

    def test_heat_index_below_lower_boundary_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, 50, "LOW", -50.1)

    def test_heat_index_above_upper_boundary_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.explain_heat_risk(30, 50, "LOW", 100.1)

    def test_disclaimer_explains_rule_based_limitation(self):
        result = self.service.explain_heat_risk(30, 50, "LOW")
        self.assertIn("rule-based", result["disclaimer"])
        self.assertIn("medical diagnosis", result["disclaimer"])

    def test_recommendation_is_not_empty(self):
        for risk in ("LOW", "MODERATE", "HIGH", "EXTREME"):
            with self.subTest(risk=risk):
                result = self.service.explain_heat_risk(35, 65, risk)
                self.assertTrue(result["recommendation"].strip())


if __name__ == "__main__":
    unittest.main()
