"""Heat-safety recommendation service for UrbanHeatAI."""

from typing import Any


class RecommendationService:
    """Generate practical recommendations for heat-risk levels."""

    VALID_RISK_LEVELS = {"LOW", "MODERATE", "HIGH", "EXTREME"}

    def get_recommendations(
        self,
        risk_level: str,
        temperature_c: float,
        humidity_percent: float,
    ) -> dict[str, Any]:
        """Return recommendations based on temperature and humidity."""

        risk_level = risk_level.strip().upper()
        temperature_c = float(temperature_c)
        humidity_percent = float(humidity_percent)

        if risk_level not in self.VALID_RISK_LEVELS:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        if not 0 <= humidity_percent <= 100:
            raise ValueError("Humidity must be between 0 and 100%.")

        recommendations = {
            "LOW": [
                "Drink water regularly.",
                "Continue normal activities while monitoring conditions.",
            ],
            "MODERATE": [
                "Take breaks in shaded or cool areas.",
                "Drink water regularly, especially during outdoor activity.",
                "Avoid prolonged exposure to direct sunlight when possible.",
            ],
            "HIGH": [
                "Reduce strenuous outdoor activity, especially during "
                "the hottest part of the day.",
                "Spend breaks in a shaded or air-conditioned place.",
                "Drink water regularly and check on people more vulnerable "
                "to heat.",
            ],
            "EXTREME": [
                "Avoid strenuous outdoor activity where possible.",
                "Move to a cool or air-conditioned place.",
                "Follow local public-health and heat-warning advisories.",
                "Seek urgent medical help if signs of serious heat illness "
                "occur.",
            ],
        }

        extra_notes = []

        if humidity_percent >= 60:
            extra_notes.append(
                "High humidity can make it harder for sweat to cool "
                "the body."
            )

        if temperature_c >= 38:
            extra_notes.append(
                "Very high air temperature increases heat exposure risk."
            )

        return {
            "risk_level": risk_level,
            "temperature_c": round(temperature_c, 2),
            "humidity_percent": round(humidity_percent, 2),
            "recommendations": recommendations[risk_level],
            "additional_notes": extra_notes,
            "note": (
                "Recommendations are general guidance, not a medical "
                "diagnosis. Follow official local advisories."
            ),
        }
