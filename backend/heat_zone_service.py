"""Heat zone classification service for UrbanHeatAI."""

from dataclasses import dataclass
from typing import Optional

from heat_engine import HeatEngine


@dataclass(frozen=True)
class HeatZoneResult:
    latitude: float
    longitude: float
    temperature_c: float | None
    humidity_percent: float | None
    apparent_temperature_c: float | None
    heat_index_c: Optional[float]
    heat_index_unavailable_reason: str | None
    risk_level: str
    risk_basis: str
    zone_color: str
    message: str


class HeatZoneService:
    """Classify a location into a preliminary heat-risk zone."""

    def __init__(self) -> None:
        self.heat_engine = HeatEngine()

    def classify_location(
        self,
        latitude: float,
        longitude: float,
        temperature_c: float | None,
        humidity_percent: float | None,
        apparent_temperature_c: float | None = None,
    ) -> HeatZoneResult:
        """Calculate the heat risk for a geographic location."""

        if not -90 <= latitude <= 90:
            raise ValueError("Latitude must be between -90 and 90.")

        if not -180 <= longitude <= 180:
            raise ValueError("Longitude must be between -180 and 180.")

        if temperature_c is not None and not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60 degrees Celsius.")
        if humidity_percent is not None and not 0 <= humidity_percent <= 100:
            raise ValueError("Humidity must be between 0 and 100 percent.")
        if apparent_temperature_c is not None and not -50 <= apparent_temperature_c <= 60:
            raise ValueError("Apparent temperature must be between -50 and 60 degrees Celsius.")

        heat_index_c = None
        if temperature_c is None:
            heat_index_unavailable_reason = "Air temperature is unavailable."
        elif humidity_percent is None:
            heat_index_unavailable_reason = "Relative humidity is unavailable."
        else:
            heat_index_c = self.heat_engine.calculate_heat_index(
                temperature_c=temperature_c,
                humidity_percent=humidity_percent,
            )
            heat_index_unavailable_reason = (
                None
                if heat_index_c is not None
                else "Conditions are below the valid operating range for the Heat Index calculation."
            )

        if apparent_temperature_c is None:
            risk_level = "UNAVAILABLE"
            risk_basis = "unavailable"
            message = "Provider apparent temperature is unavailable; risk was not classified."
        else:
            risk_level, message = self.heat_engine.classify_risk(apparent_temperature_c)
            risk_basis = "provider_apparent_temperature"

        zone_colors = {
            "LOW": "green",
            "MODERATE": "yellow",
            "HIGH": "orange",
            "EXTREME": "red",
            "UNAVAILABLE": "gray",
        }

        return HeatZoneResult(
            latitude=latitude,
            longitude=longitude,
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
            apparent_temperature_c=apparent_temperature_c,
            heat_index_c=heat_index_c,
            heat_index_unavailable_reason=heat_index_unavailable_reason,
            risk_level=risk_level,
            risk_basis=risk_basis,
            zone_color=zone_colors[risk_level],
            message=message,
        )
