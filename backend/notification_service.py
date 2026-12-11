"""Notification formatting service for UrbanHeatAI."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


class NotificationService:
    """Create structured notifications from heat-risk information."""

    VALID_RISK_LEVELS = {"LOW", "MODERATE", "HIGH", "EXTREME"}

    def create_notification(
        self,
        location_name: str,
        risk_level: str,
        temperature_c: float,
        message: str | None = None,
    ) -> dict[str, Any]:
        """Build a notification for a location's heat-risk condition."""

        location_name = location_name.strip()
        risk_level = risk_level.strip().upper()
        temperature_c = float(temperature_c)

        if not location_name:
            raise ValueError("Location name cannot be empty.")

        if risk_level not in self.VALID_RISK_LEVELS:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        settings = {
            "LOW": {
                "severity": "INFO",
                "title": "Low Heat Risk",
                "priority": 1,
            },
            "MODERATE": {
                "severity": "CAUTION",
                "title": "Moderate Heat Risk",
                "priority": 2,
            },
            "HIGH": {
                "severity": "WARNING",
                "title": "High Heat Risk",
                "priority": 3,
            },
            "EXTREME": {
                "severity": "CRITICAL",
                "title": "Extreme Heat Risk",
                "priority": 4,
            },
        }

        default_messages = {
            "LOW": "Heat risk is currently low. Stay hydrated.",
            "MODERATE": (
                "Moderate heat risk detected. Take breaks in shaded areas."
            ),
            "HIGH": (
                "High heat risk detected. Reduce strenuous outdoor activity."
            ),
            "EXTREME": (
                "Extreme heat risk detected. Seek a cool place and "
                "follow local public-health advisories."
            ),
        }

        notification_message = (
            message.strip() if message is not None else ""
        )

        if not notification_message:
            notification_message = default_messages[risk_level]

        now = datetime.now(timezone.utc)

        return {
            "notification_id": f"heat-{uuid4().hex}",
            "created_at_utc": now.isoformat(),
            "location": location_name,
            "temperature_c": round(temperature_c, 2),
            "risk_level": risk_level,
            **settings[risk_level],
            "message": notification_message,
            "read": False,
            "note": (
                "This notification is generated from supplied data; "
                "it is not an official public-health alert."
            ),
        }