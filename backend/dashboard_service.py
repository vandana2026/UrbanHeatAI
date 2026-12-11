"""Dashboard summary service for UrbanHeatAI."""

from datetime import datetime, timezone
from typing import Any


class DashboardService:
    """Prepare a dashboard-ready summary from analytics data."""

    def build_summary(
        self,
        analytics: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate analytics data and create a dashboard summary."""

        if not isinstance(analytics, dict):
            raise ValueError("Analytics must be a dictionary.")

        required_fields = [
            "total_locations",
            "average_temperature_c",
            "average_humidity_percent",
            "hottest_location",
            "hottest_temperature_c",
            "coolest_location",
            "coolest_temperature_c",
            "risk_level_counts",
        ]

        missing_fields = [
            field for field in required_fields if field not in analytics
        ]

        if missing_fields:
            raise ValueError(
                f"Missing analytics fields: {', '.join(missing_fields)}"
            )

        total_locations = int(analytics["total_locations"])
        average_temperature = float(analytics["average_temperature_c"])
        average_humidity = float(analytics["average_humidity_percent"])

        if total_locations < 1:
            raise ValueError("Total locations must be at least 1.")

        if not -50 <= average_temperature <= 60:
            raise ValueError("Average temperature is outside valid limits.")

        if not 0 <= average_humidity <= 100:
            raise ValueError("Average humidity must be between 0 and 100%.")

        risk_counts = analytics["risk_level_counts"]

        if not isinstance(risk_counts, dict):
            raise ValueError("Risk-level counts must be a dictionary.")

        valid_levels = {"LOW", "MODERATE", "HIGH", "EXTREME"}
        normalized_counts = {}

        for level in valid_levels:
            count = int(risk_counts.get(level, 0))

            if count < 0:
                raise ValueError("Risk counts cannot be negative.")

            normalized_counts[level] = count

        return {
            "dashboard_title": "UrbanHeatAI Dashboard",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "summary_cards": {
                "total_locations": total_locations,
                "average_temperature_c": round(average_temperature, 2),
                "average_humidity_percent": round(average_humidity, 2),
                "hottest_location": {
                    "name": str(analytics["hottest_location"]),
                    "temperature_c": float(
                        analytics["hottest_temperature_c"]
                    ),
                },
                "coolest_location": {
                    "name": str(analytics["coolest_location"]),
                    "temperature_c": float(
                        analytics["coolest_temperature_c"]
                    ),
                },
            },
            "risk_distribution": normalized_counts,
            "note": (
                "Dashboard summary is based on the supplied analytics data."
            ),
        }
