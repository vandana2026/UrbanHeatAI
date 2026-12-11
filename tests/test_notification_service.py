"""Unit tests for the UrbanHeatAI notification service."""

import unittest
from datetime import datetime
from unittest.mock import patch

from backend.notification_service import NotificationService


class TestNotificationService(unittest.TestCase):
    def setUp(self):
        self.service = NotificationService()

    def create_notification(self, **overrides):
        data = {
            "location_name": "Gwalior",
            "risk_level": "HIGH",
            "temperature_c": 38.5,
        }
        data.update(overrides)
        return self.service.create_notification(**data)

    def test_creates_notification_successfully(self):
        result = self.create_notification()
        self.assertEqual(result["location"], "Gwalior")
        self.assertEqual(result["risk_level"], "HIGH")
        self.assertEqual(result["temperature_c"], 38.5)

    def test_returns_expected_keys(self):
        result = self.create_notification()
        expected = {
            "notification_id", "created_at_utc", "location",
            "temperature_c", "risk_level", "severity", "title",
            "priority", "message", "read", "note",
        }
        self.assertEqual(set(result.keys()), expected)

    def test_notification_id_has_heat_prefix(self):
        result = self.create_notification()
        self.assertTrue(result["notification_id"].startswith("heat-"))

    def test_notification_ids_are_unique(self):
        first = self.create_notification()
        second = self.create_notification()
        self.assertNotEqual(
            first["notification_id"], second["notification_id"]
        )

    def test_timestamp_is_valid_utc(self):
        result = self.create_notification()
        timestamp = datetime.fromisoformat(result["created_at_utc"])
        self.assertIsNotNone(timestamp.tzinfo)
        self.assertEqual(timestamp.utcoffset().total_seconds(), 0)

    def test_notification_is_unread_by_default(self):
        result = self.create_notification()
        self.assertFalse(result["read"])

    def test_strips_location_whitespace(self):
        result = self.create_notification(location_name="  Gwalior  ")
        self.assertEqual(result["location"], "Gwalior")

    def test_rejects_empty_location(self):
        with self.assertRaisesRegex(ValueError, "Location name"):
            self.create_notification(location_name="   ")

    def test_normalizes_lowercase_risk_level(self):
        result = self.create_notification(risk_level="high")
        self.assertEqual(result["risk_level"], "HIGH")

    def test_strips_risk_level_whitespace(self):
        result = self.create_notification(risk_level=" HIGH ")
        self.assertEqual(result["risk_level"], "HIGH")

    def test_rejects_empty_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.create_notification(risk_level=" ")

    def test_rejects_invalid_risk_level(self):
        with self.assertRaisesRegex(ValueError, "Risk level"):
            self.create_notification(risk_level="UNKNOWN")

    def test_low_risk_settings(self):
        result = self.create_notification(risk_level="LOW")
        self.assertEqual(result["severity"], "INFO")
        self.assertEqual(result["title"], "Low Heat Risk")
        self.assertEqual(result["priority"], 1)

    def test_moderate_risk_settings(self):
        result = self.create_notification(risk_level="MODERATE")
        self.assertEqual(result["severity"], "CAUTION")
        self.assertEqual(result["title"], "Moderate Heat Risk")
        self.assertEqual(result["priority"], 2)

    def test_high_risk_settings(self):
        result = self.create_notification(risk_level="HIGH")
        self.assertEqual(result["severity"], "WARNING")
        self.assertEqual(result["title"], "High Heat Risk")
        self.assertEqual(result["priority"], 3)

    def test_extreme_risk_settings(self):
        result = self.create_notification(risk_level="EXTREME")
        self.assertEqual(result["severity"], "CRITICAL")
        self.assertEqual(result["title"], "Extreme Heat Risk")
        self.assertEqual(result["priority"], 4)

    def test_default_message_for_each_risk_level(self):
        for level in ("LOW", "MODERATE", "HIGH", "EXTREME"):
            with self.subTest(risk_level=level):
                result = self.create_notification(
                    risk_level=level, message=None
                )
                self.assertTrue(result["message"].strip())

    def test_blank_custom_message_uses_default(self):
        result = self.create_notification(message="   ")
        self.assertIn("High heat risk", result["message"])

    def test_custom_message_is_preserved_after_stripping(self):
        result = self.create_notification(message="  Stay cool!  ")
        self.assertEqual(result["message"], "Stay cool!")

    def test_temperature_is_rounded_to_two_decimal_places(self):
        result = self.create_notification(temperature_c=38.567)
        self.assertEqual(result["temperature_c"], 38.57)

    def test_accepts_minimum_temperature(self):
        result = self.create_notification(temperature_c=-50)
        self.assertEqual(result["temperature_c"], -50)

    def test_accepts_maximum_temperature(self):
        result = self.create_notification(temperature_c=60)
        self.assertEqual(result["temperature_c"], 60)

    def test_rejects_temperature_below_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.create_notification(temperature_c=-50.1)

    def test_rejects_temperature_above_range(self):
        with self.assertRaisesRegex(ValueError, "Temperature"):
            self.create_notification(temperature_c=60.1)

    def test_accepts_numeric_temperature_string(self):
        result = self.create_notification(temperature_c="39.5")
        self.assertEqual(result["temperature_c"], 39.5)

    def test_rejects_non_numeric_temperature(self):
        with self.assertRaises(ValueError):
            self.create_notification(temperature_c="hot")

    def test_includes_public_health_disclaimer(self):
        result = self.create_notification()
        self.assertIn("not an official", result["note"])


if __name__ == "__main__":
    unittest.main()
