
"""Analytics service for UrbanHeatAI."""

from collections import Counter
from typing import Any


class AnalyticsService:
    """Calculate summary analytics for multiple locations."""

    VALID_RISK_LEVELS = {"LOW", "MODERATE", "HIGH", "EXTREME"}

    def analyze_locations(
        self,
        locations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Generate temperature, humidity, and risk summaries."""

        if not locations:
            raise ValueError("At least one location is required.")

        validated = []

        for location in locations:
            name = str(location.get("name", "")).strip()

            if not name:
                raise ValueError("Every location must have a name.")

            try:
                temperature = float(location["temperature_c"])
                humidity = float(location["humidity_percent"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    "Each location needs valid temperature_c "
                    "and humidity_percent values."
                ) from exc

            if not -50 <= temperature <= 60:
                raise ValueError(
                    f"Temperature for {name} must be between -50 and 60°C."
                )

            if not 0 <= humidity <= 100:
                raise ValueError(
                    f"Humidity for {name} must be between 0 and 100%."
                )

            risk_level = str(
                location.get("risk_level", "LOW")
            ).strip().upper()

            if risk_level not in self.VALID_RISK_LEVELS:
                raise ValueError(
                    f"Invalid risk level for {name}: {risk_level}."
                )

            validated.append(
                {
                    "name": name,
                    "temperature_c": temperature,
                    "humidity_percent": humidity,
                    "risk_level": risk_level,
                }
            )

        temperatures = [item["temperature_c"] for item in validated]
        humidities = [item["humidity_percent"] for item in validated]
        risk_counts = Counter(
            item["risk_level"] for item in validated
        )

        hottest = max(validated, key=lambda item: item["temperature_c"])
        coolest = min(validated, key=lambda item: item["temperature_c"])

        return {
            "total_locations": len(validated),
            "average_temperature_c": round(
                sum(temperatures) / len(temperatures), 2
            ),
            "average_humidity_percent": round(
                sum(humidities) / len(humidities), 2
            ),
            "hottest_location": hottest["name"],
            "hottest_temperature_c": hottest["temperature_c"],
            "coolest_location": coolest["name"],
            "coolest_temperature_c": coolest["temperature_c"],
            "risk_level_counts": {
                level: risk_counts.get(level, 0)
                for level in sorted(self.VALID_RISK_LEVELS)
            },
            "locations": validated,
            "note": (
                "Analytics summarize the supplied records; "
                "they do not predict future weather."
            ),
        }