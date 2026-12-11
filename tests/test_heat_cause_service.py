import unittest

from backend.heat_cause_service import HeatCauseService


class TestHeatCauseService(unittest.TestCase):
    def setUp(self):
        self.service = HeatCauseService()

    def test_returns_expected_result_structure(self):
        result = self.service.analyze_heat_causes(35)

        self.assertEqual(result["temperature_c"], 35)
        self.assertIn("possible_heat_contributors", result)
        self.assertIn("unavailable_data", result)
        self.assertIn("analysis_note", result)

    def test_identifies_high_solar_radiation(self):
        result = self.service.analyze_heat_causes(
            35, solar_radiation_wm2=700
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("High solar radiation", factors)

    def test_solar_radiation_below_threshold_is_not_flagged(self):
        result = self.service.analyze_heat_causes(
            35, solar_radiation_wm2=699.9
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertNotIn("High solar radiation", factors)

    def test_identifies_low_vegetation(self):
        result = self.service.analyze_heat_causes(
            35, vegetation_percent=19.9
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("Low vegetation cover", factors)

    def test_vegetation_at_twenty_percent_is_not_flagged(self):
        result = self.service.analyze_heat_causes(
            35, vegetation_percent=20
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertNotIn("Low vegetation cover", factors)

    def test_identifies_high_built_up_coverage(self):
        result = self.service.analyze_heat_causes(
            35, built_up_percent=70
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("High built-up coverage", factors)

    def test_built_up_below_threshold_is_not_flagged(self):
        result = self.service.analyze_heat_causes(
            35, built_up_percent=69.9
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertNotIn("High built-up coverage", factors)

    def test_identifies_high_traffic(self):
        result = self.service.analyze_heat_causes(35, traffic_level="HIGH")
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("High traffic activity", factors)

    def test_normalizes_traffic_level(self):
        result = self.service.analyze_heat_causes(35, traffic_level=" high ")
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("High traffic activity", factors)

    def test_low_traffic_is_not_flagged(self):
        result = self.service.analyze_heat_causes(35, traffic_level="LOW")
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertNotIn("High traffic activity", factors)

    def test_identifies_high_humidity(self):
        result = self.service.analyze_heat_causes(
            35, humidity_percent=60
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertIn("High humidity", factors)

    def test_humidity_below_threshold_is_not_flagged(self):
        result = self.service.analyze_heat_causes(
            35, humidity_percent=59.9
        )
        factors = [
            item["factor"] for item in result["possible_heat_contributors"]
        ]
        self.assertNotIn("High humidity", factors)

    def test_reports_all_missing_environmental_data(self):
        result = self.service.analyze_heat_causes(35)
        self.assertEqual(
            result["unavailable_data"],
            [
                "solar radiation",
                "vegetation cover",
                "built-up area",
                "traffic level",
                "humidity",
            ],
        )

    def test_available_data_is_not_reported_as_missing(self):
        result = self.service.analyze_heat_causes(
            35,
            solar_radiation_wm2=500,
            vegetation_percent=50,
            built_up_percent=40,
            traffic_level="LOW",
            humidity_percent=40,
        )
        self.assertEqual(result["unavailable_data"], [])

    def test_identifies_multiple_contributors(self):
        result = self.service.analyze_heat_causes(
            40,
            solar_radiation_wm2=800,
            vegetation_percent=10,
            built_up_percent=80,
            traffic_level="HIGH",
            humidity_percent=70,
        )
        self.assertEqual(len(result["possible_heat_contributors"]), 5)

    def test_accepts_temperature_boundaries(self):
        self.assertEqual(
            self.service.analyze_heat_causes(-50)["temperature_c"], -50
        )
        self.assertEqual(
            self.service.analyze_heat_causes(60)["temperature_c"], 60
        )

    def test_rejects_temperature_below_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_heat_causes(-50.1)

    def test_rejects_temperature_above_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.service.analyze_heat_causes(60.1)

    def test_rejects_negative_solar_radiation(self):
        with self.assertRaisesRegex(ValueError, "Solar radiation"):
            self.service.analyze_heat_causes(
                35, solar_radiation_wm2=-1
            )

    def test_accepts_zero_solar_radiation(self):
        result = self.service.analyze_heat_causes(
            35, solar_radiation_wm2=0
        )
        self.assertNotIn("solar radiation", result["unavailable_data"])

    def test_rejects_invalid_vegetation_percentage(self):
        for value in (-0.1, 100.1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Vegetation"):
                    self.service.analyze_heat_causes(
                        35, vegetation_percent=value
                    )

    def test_rejects_invalid_built_up_percentage(self):
        for value in (-0.1, 100.1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Built-up area"):
                    self.service.analyze_heat_causes(
                        35, built_up_percent=value
                    )

    def test_rejects_invalid_humidity(self):
        for value in (-0.1, 100.1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Humidity"):
                    self.service.analyze_heat_causes(
                        35, humidity_percent=value
                    )

    def test_accepts_percentage_boundaries(self):
        result = self.service.analyze_heat_causes(
            35,
            vegetation_percent=0,
            built_up_percent=100,
            humidity_percent=100,
        )
        self.assertEqual(result["unavailable_data"], [
            "solar radiation", "traffic level"
        ])

    def test_rejects_invalid_traffic_level(self):
        with self.assertRaisesRegex(ValueError, "Traffic level"):
            self.service.analyze_heat_causes(35, traffic_level="VERY HIGH")

    def test_accepts_all_supported_traffic_levels(self):
        for level in ("LOW", "MODERATE", "HIGH"):
            with self.subTest(level=level):
                result = self.service.analyze_heat_causes(
                    35, traffic_level=level
                )
                self.assertNotIn("traffic level", result["unavailable_data"])

    def test_analysis_note_does_not_claim_confirmed_causes(self):
        result = self.service.analyze_heat_causes(
            35, vegetation_percent=10
        )
        self.assertIn("not confirmed causes", result["analysis_note"])
        self.assertIn("preliminary", result["analysis_note"])

    def test_contributor_contains_factor_observation_and_interpretation(self):
        result = self.service.analyze_heat_causes(
            35, vegetation_percent=10
        )
        contributor = result["possible_heat_contributors"][0]
        self.assertEqual(
            set(contributor),
            {"factor", "observation", "interpretation"},
        )
        self.assertTrue(contributor["observation"])
        self.assertTrue(contributor["interpretation"])


if __name__ == "__main__":
    unittest.main()
