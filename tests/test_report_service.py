import unittest
from datetime import datetime

from backend.report_service import ReportService


class TestReportService(unittest.TestCase):
    def setUp(self):
        self.service = ReportService()

    def generate(self, **overrides):
        data = {
            "location_name": "Indore",
            "temperature_c": 35.5,
            "humidity_percent": 65,
            "risk_level": "HIGH",
        }
        data.update(overrides)
        return self.service.generate_report(**data)

    def test_generates_report_successfully(self):
        report = self.generate()
        self.assertEqual(
            report["report_title"],
            "UrbanHeatAI Heat Analysis Report",
        )
        self.assertEqual(report["location"], "Indore")

    def test_returns_expected_top_level_keys(self):
        report = self.generate()
        self.assertEqual(
            set(report.keys()),
            {
                "report_title",
                "generated_at_utc",
                "location",
                "weather_conditions",
                "heat_assessment",
                "analysis",
                "disclaimer",
            },
        )

    def test_generated_timestamp_is_valid(self):
        report = self.generate()
        timestamp = datetime.fromisoformat(
            report["generated_at_utc"]
        )
        self.assertIsNotNone(timestamp.tzinfo)
        self.assertEqual(timestamp.utcoffset().total_seconds(), 0)

    def test_strips_location_whitespace(self):
        report = self.generate(location_name="  Bhopal  ")
        self.assertEqual(report["location"], "Bhopal")

    def test_rejects_empty_location(self):
        with self.assertRaisesRegex(ValueError, "Location name"):
            self.generate(location_name="   ")

    def test_accepts_lowercase_risk_level(self):
        report = self.generate(risk_level="high")
        self.assertEqual(
            report["heat_assessment"]["risk_level"], "HIGH"
        )

    def test_strips_risk_level_whitespace(self):
        report = self.generate(risk_level="  moderate  ")
        self.assertEqual(
            report["heat_assessment"]["risk_level"], "MODERATE"
        )

    def test_rejects_invalid_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.generate(risk_level="DANGEROUS")

    def test_rejects_empty_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.generate(risk_level=" ")

    def test_accepts_all_valid_risk_levels(self):
        expected = {
            "LOW": "Low heat risk",
            "MODERATE": "Moderate heat risk",
            "HIGH": "High heat risk",
            "EXTREME": "Extreme heat risk",
        }
        for level, description in expected.items():
            with self.subTest(level=level):
                report = self.generate(risk_level=level)
                self.assertEqual(
                    report["heat_assessment"]["description"],
                    description,
                )

    def test_accepts_minimum_temperature(self):
        report = self.generate(temperature_c=-50)
        self.assertEqual(
            report["weather_conditions"]["temperature_c"], -50
        )

    def test_accepts_maximum_temperature(self):
        report = self.generate(temperature_c=60)
        self.assertEqual(
            report["weather_conditions"]["temperature_c"], 60
        )

    def test_rejects_temperature_below_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.generate(temperature_c=-50.1)

    def test_rejects_temperature_above_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.generate(temperature_c=60.1)

    def test_rejects_non_numeric_temperature(self):
        with self.assertRaises(ValueError):
            self.generate(temperature_c="hot")

    def test_accepts_minimum_humidity(self):
        report = self.generate(humidity_percent=0)
        self.assertEqual(
            report["weather_conditions"]["humidity_percent"], 0
        )

    def test_accepts_maximum_humidity(self):
        report = self.generate(humidity_percent=100)
        self.assertEqual(
            report["weather_conditions"]["humidity_percent"], 100
        )

    def test_rejects_negative_humidity(self):
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.generate(humidity_percent=-0.1)

    def test_rejects_humidity_above_range(self):
        with self.assertRaisesRegex(ValueError, "Humidity"):
            self.generate(humidity_percent=100.1)

    def test_rejects_non_numeric_humidity(self):
        with self.assertRaises(ValueError):
            self.generate(humidity_percent="humid")

    def test_accepts_numeric_strings(self):
        report = self.generate(
            temperature_c="36.25",
            humidity_percent="72.5",
        )
        self.assertEqual(
            report["weather_conditions"]["temperature_c"], 36.25
        )
        self.assertEqual(
            report["weather_conditions"]["humidity_percent"], 72.5
        )

    def test_rounds_temperature_to_two_decimal_places(self):
        report = self.generate(temperature_c=36.456)
        self.assertEqual(
            report["weather_conditions"]["temperature_c"], 36.46
        )

    def test_rounds_humidity_to_two_decimal_places(self):
        report = self.generate(humidity_percent=67.456)
        self.assertEqual(
            report["weather_conditions"]["humidity_percent"], 67.46
        )

    def test_includes_supplied_analysis(self):
        analysis = {"summary": "High heat exposure", "score": 8}
        report = self.generate(analysis=analysis)
        self.assertEqual(report["analysis"], analysis)

    def test_none_analysis_becomes_empty_dictionary(self):
        report = self.generate(analysis=None)
        self.assertEqual(report["analysis"], {})

    def test_empty_analysis_becomes_empty_dictionary(self):
        report = self.generate(analysis={})
        self.assertEqual(report["analysis"], {})

    def test_rejects_non_dictionary_analysis(self):
        with self.assertRaisesRegex(ValueError, "Analysis"):
            self.generate(analysis=["not", "a", "dictionary"])

    def test_disclaimer_mentions_official_warning(self):
        report = self.generate()
        self.assertIn("official weather warning", report["disclaimer"])

    def test_disclaimer_mentions_medical_diagnosis(self):
        report = self.generate()
        self.assertIn("medical diagnosis", report["disclaimer"])


if __name__ == "__main__":
    unittest.main()
