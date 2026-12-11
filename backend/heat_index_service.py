
"""Heat index service for UrbanHeatAI."""

from heat_engine import HeatEngine, HeatRiskResult


class HeatIndexService:
    """Provide a simple service interface for heat analysis."""

    def __init__(self) -> None:
        self.engine = HeatEngine()

    def analyze(
        self,
        temperature_c: float,
        humidity_percent: float,
    ) -> HeatRiskResult:
        """Calculate heat index and classify heat risk."""

        return self.engine.analyze(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

    def get_heat_index(
        self,
        temperature_c: float,
        humidity_percent: float,
    ) -> float | None:
        """Return the calculated heat index when available."""

        return self.engine.calculate_heat_index(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

    def get_risk_level(
        self,
        temperature_c: float,
        humidity_percent: float,
    ) -> str:
        """Return the estimated heat-risk category."""

        result = self.analyze(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

        return result.risk_level