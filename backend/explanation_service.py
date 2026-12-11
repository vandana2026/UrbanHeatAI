"""Explanation service for UrbanHeatAI."""

from typing import Any


class ExplanationService:
    """Generate readable explanations for heat-risk results."""

    def explain_heat_risk(
        self,
        temperature_c: float,
        humidity_percent: float,
        risk_level: str,
        heat_index_c: float | None = None,
    ) -> dict[str, Any]:
        """Explain the supplied heat-risk classification."""

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        if not 0 <= humidity_percent <= 100:
            raise ValueError("Humidity must be between 0 and 100%.")

        normalized_risk = risk_level.strip().upper()

        descriptions = {
            "LOW": "Current conditions indicate relatively low heat risk.",
            "MODERATE": "Heat exposure may cause discomfort, especially outdoors.",
            "HIGH": "Heat exposure may pose a greater risk during outdoor activity.",
            "EXTREME": "Conditions indicate a potentially serious heat-exposure risk.",
        }

        recommendations = {
            "LOW": "Stay hydrated and follow normal heat-safety precautions.",
            "MODERATE": "Drink water regularly and take breaks in the shade.",
            "HIGH": "Reduce strenuous outdoor activity and seek cooler places.",
            "EXTREME": "Avoid strenuous outdoor activity and move to a cooler place.",
        }

        if normalized_risk not in descriptions:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        if heat_index_c is not None and not -50 <= heat_index_c <= 100:
            raise ValueError("Heat index must be between -50 and 100°C.")

        factors = [
            f"Air temperature is {temperature_c:.1f}°C.",
            f"Relative humidity is {humidity_percent:.1f}%.",
        ]

        if heat_index_c is not None:
            factors.append(
                f"Calculated heat index is {heat_index_c:.1f}°C."
            )

        if humidity_percent >= 60:
            factors.append(
                "Higher humidity can reduce the effectiveness of sweat evaporation."
            )

        return {
            "risk_level": normalized_risk,
            "summary": descriptions[normalized_risk],
            "contributing_conditions": factors,
            "recommendation": recommendations[normalized_risk],
            "disclaimer": (
                "This is a rule-based explanation, not proof of the cause "
                "of local heat conditions or a medical diagnosis."
            ),
        }
