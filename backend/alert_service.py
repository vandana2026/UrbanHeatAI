"""Heat alert generation service for UrbanHeatAI."""

from typing import Any


class AlertService:
    """Generate alerts based on temperature and heat-risk level."""

    VALID_RISK_LEVELS = {"LOW", "MODERATE", "HIGH", "EXTREME"}

    def generate_alert(
        self,
        temperature_c: float,
        risk_level: str,
        location_name: str = "Selected location",
    ) -> dict[str, Any]:
        """Generate a heat alert for the supplied location."""

        temperature_c = float(temperature_c)
        risk_level = risk_level.strip().upper()
        location_name = location_name.strip()

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        if risk_level not in self.VALID_RISK_LEVELS:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        if not location_name:
            raise ValueError("Location name cannot be empty.")

        alert_settings = {
            "LOW": {
                "severity": "INFO",
                "title": "Low Heat Risk",
                "message": "Current conditions indicate a low heat risk.",
                "recommendation": (
                    "Continue normal activities and stay hydrated."
                ),
                "alert_required": False,
            },
            "MODERATE": {
                "severity": "CAUTION",
                "title": "Moderate Heat Risk",
                "message": (
                    "Conditions may cause discomfort during prolonged "
                    "outdoor activity."
                ),
                "recommendation": (
                    "Drink water regularly and take breaks in the shade."
                ),
                "alert_required": True,
            },
            "HIGH": {
                "severity": "WARNING",
                "title": "High Heat Risk",
                "message": (
                    "High heat risk detected. Prolonged outdoor exposure "
                    "may be harmful."
                ),
                "recommendation": (
                    "Reduce strenuous outdoor activity and use a cool "
                    "or shaded place."
                ),
                "alert_required": True,
            },
            "EXTREME": {
                "severity": "CRITICAL",
                "title": "Extreme Heat Risk",
                "message": (
                    "Extreme heat risk detected. Heat-related illness "
                    "may become a serious concern."
                ),
                "recommendation": (
                    "Avoid strenuous outdoor activity, seek a cool place, "
                    "and follow local public-health advisories."
                ),
                "alert_required": True,
            },
        }

        settings = alert_settings[risk_level]

        return {
            "location": location_name,
            "temperature_c": round(temperature_c, 2),
            "risk_level": risk_level,
            **settings,
            "note": (
                "This is a preliminary project alert, not an official "
                "public-health warning."
            ),
        }
