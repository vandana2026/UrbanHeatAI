
"""Heat analysis report generation service for UrbanHeatAI."""

from datetime import datetime, timezone
from typing import Any


class ReportService:
    """Create structured reports from heat-analysis results."""

    def generate_report(
        self,
        location_name: str,
        temperature_c: float,
        humidity_percent: float,
        risk_level: str,
        analysis: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate a report for a location's heat conditions."""

        location_name = location_name.strip()
        risk_level = risk_level.strip().upper()
        temperature_c = float(temperature_c)
        humidity_percent = float(humidity_percent)

        if not location_name:
            raise ValueError("Location name cannot be empty.")

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        if not 0 <= humidity_percent <= 100:
            raise ValueError("Humidity must be between 0 and 100%.")

        valid_risk_levels = {"LOW", "MODERATE", "HIGH", "EXTREME"}

        if risk_level not in valid_risk_levels:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        if analysis is not None and not isinstance(analysis, dict):
            raise ValueError("Analysis must be a dictionary or None.")

        risk_descriptions = {
            "LOW": "Low heat risk",
            "MODERATE": "Moderate heat risk",
            "HIGH": "High heat risk",
            "EXTREME": "Extreme heat risk",
        }

        return {
            "report_title": "UrbanHeatAI Heat Analysis Report",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "location": location_name,
            "weather_conditions": {
                "temperature_c": round(temperature_c, 2),
                "humidity_percent": round(humidity_percent, 2),
            },
            "heat_assessment": {
                "risk_level": risk_level,
                "description": risk_descriptions[risk_level],
            },
            "analysis": analysis or {},
            "disclaimer": (
                "This report is based on the supplied input data. "
                "It is not an official weather warning or medical diagnosis."
            ),
        }