"""Location comparison service for UrbanHeatAI."""

from typing import Any


class ComparisonService:
    """Compare weather and heat-risk conditions across locations."""

    def compare_locations(
        self,
        locations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Compare temperature, humidity, and heat-risk levels."""

        if len(locations) < 2:
            raise ValueError("At least two locations are required for comparison.")

        validated_locations: list[dict[str, Any]] = []

        risk_priority = {
            "LOW": 1,
            "MODERATE": 2,
            "HIGH": 3,
            "EXTREME": 4,
        }

        for location in locations:
            latitude = float(location["latitude"])
            longitude = float(location["longitude"])
            temperature = float(location["temperature_c"])
            humidity = float(location["humidity_percent"])
            risk_level = str(location["risk_level"]).strip().upper()

            if not -90 <= latitude <= 90:
                raise ValueError("Latitude must be between -90 and 90.")

            if not -180 <= longitude <= 180:
                raise ValueError("Longitude must be between -180 and 180.")

            if not -50 <= temperature <= 60:
                raise ValueError("Temperature must be between -50 and 60°C.")

            if not 0 <= humidity <= 100:
                raise ValueError("Humidity must be between 0 and 100%.")

            if risk_level not in risk_priority and risk_level != "UNAVAILABLE":
                raise ValueError(
                    "Risk level must be LOW, MODERATE, HIGH, EXTREME, or UNAVAILABLE."
                )

            validated_locations.append(
                {
                    "name": str(location.get("name", "Unknown location")),
                    "latitude": latitude,
                    "longitude": longitude,
                    "temperature_c": temperature,
                    "humidity_percent": humidity,
                    "risk_level": risk_level,
                }
            )

        hottest = max(
            validated_locations,
            key=lambda item: item["temperature_c"],
        )

        coolest = min(
            validated_locations,
            key=lambda item: item["temperature_c"],
        )

        classified_locations = [
            item
            for item in validated_locations
            if item["risk_level"] in risk_priority
        ]
        highest_risk = max(
            classified_locations,
            key=lambda item: risk_priority[item["risk_level"]],
            default=None,
        )

        return {
            "total_locations": len(validated_locations),
            "average_temperature_c": round(
                sum(item["temperature_c"] for item in validated_locations)
                / len(validated_locations),
                2,
            ),
            "average_humidity_percent": round(
                sum(item["humidity_percent"] for item in validated_locations)
                / len(validated_locations),
                2,
            ),
            "hottest_location": hottest,
            "coolest_location": coolest,
            "highest_risk_location": highest_risk,
            "locations": validated_locations,
        }
