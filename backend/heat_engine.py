
"""Core heat-index and heat-risk calculations for UrbanHeatAI."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class HeatRiskResult:
    temperature_c: float
    humidity_percent: float
    heat_index_c: Optional[float]
    risk_level: str
    message: str


class HeatEngine:
    """Calculate heat index and provide a basic heat-risk category."""

    @staticmethod
    def calculate_heat_index(
        temperature_c: float,
        humidity_percent: float,
    ) -> Optional[float]:
        """Calculate heat index using the Rothfusz regression in hot conditions."""

        if not 0 <= humidity_percent <= 100:
            raise ValueError("Humidity must be between 0 and 100 percent.")

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60 degrees Celsius.")

        temperature_f = temperature_c * 9 / 5 + 32
        preliminary_f = 0.5 * (
            temperature_f
            + 61.0
            + (temperature_f - 68.0) * 1.2
            + humidity_percent * 0.094
        )
        preliminary_f = (preliminary_f + temperature_f) / 2
        if preliminary_f < 80:
            return None

        humidity = humidity_percent

        heat_index_f = (
            -42.379
            + 2.04901523 * temperature_f
            + 10.14333127 * humidity
            - 0.22475541 * temperature_f * humidity
            - 0.00683783 * temperature_f**2
            - 0.05481717 * humidity**2
            + 0.00122874 * temperature_f**2 * humidity
            + 0.00085282 * temperature_f * humidity**2
            - 0.00000199 * temperature_f**2 * humidity**2
        )

        if humidity < 13 and 80 <= temperature_f <= 112:
            heat_index_f -= (
                (13 - humidity)
                / 4
                * ((17 - abs(temperature_f - 95)) / 17) ** 0.5
            )
        elif humidity > 85 and 80 <= temperature_f <= 87:
            heat_index_f += (
                (humidity - 85)
                / 10
                * ((87 - temperature_f) / 5)
            )

        return round((heat_index_f - 32) * 5 / 9, 1)

    @staticmethod
    def classify_risk(
        temperature_c: float,
        heat_index_c: Optional[float] = None,
    ) -> tuple[str, str]:
        """Classify heat risk using preliminary temperature thresholds."""

        effective_temperature = (
            heat_index_c if heat_index_c is not None else temperature_c
        )

        if effective_temperature < 32:
            return "LOW", "Heat risk is relatively low. Stay hydrated."

        if effective_temperature < 35:
            return "MODERATE", "Limit prolonged exposure to strong sunlight."

        if effective_temperature < 38:
            return "HIGH", "Reduce strenuous outdoor activity and seek shade."

        return "EXTREME", "Avoid strenuous outdoor exposure and seek a cool place."

    def analyze(
        self,
        temperature_c: float,
        humidity_percent: float,
    ) -> HeatRiskResult:
        """Calculate heat index and return a heat-risk summary."""

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60 degrees Celsius.")

        heat_index = self.calculate_heat_index(
            temperature_c,
            humidity_percent,
        )

        risk_level, message = self.classify_risk(
            temperature_c,
            heat_index,
        )

        return HeatRiskResult(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
            heat_index_c=heat_index,
            risk_level=risk_level,
            message=message,
        )