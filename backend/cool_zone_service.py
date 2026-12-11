"""Cool zone identification service for UrbanHeatAI."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CoolZoneResult:
    total_locations: int
    cool_zones: list[dict[str, Any]]
    message: str


class CoolZoneService:
    """Identify comparatively cooler locations using temperature data."""

    def __init__(self, cool_temperature_threshold: float = 32.0) -> None:
        if not -50 <= cool_temperature_threshold <= 60:
            raise ValueError(
                "Temperature threshold must be between -50 and 60 degrees Celsius."
            )

        self.cool_temperature_threshold = cool_temperature_threshold

    def identify_cool_zones(
        self,
        locations: list[dict[str, Any]],
    ) -> CoolZoneResult:
        """Return locations at or below the configured temperature threshold."""

        cool_zones: list[dict[str, Any]] = []

        for location in locations:
            latitude = float(location["latitude"])
            longitude = float(location["longitude"])
            temperature_c = float(location["temperature_c"])

            if not -90 <= latitude <= 90:
                raise ValueError("Latitude must be between -90 and 90.")

            if not -180 <= longitude <= 180:
                raise ValueError("Longitude must be between -180 and 180.")

            if not -50 <= temperature_c <= 60:
                raise ValueError("Temperature must be between -50 and 60 degrees Celsius.")

            if temperature_c <= self.cool_temperature_threshold:
                cool_zones.append(
                    {
                        "latitude": latitude,
                        "longitude": longitude,
                        "temperature_c": temperature_c,
                        "zone_type": "POTENTIAL_COOL_ZONE",
                    }
                )

        return CoolZoneResult(
            total_locations=len(cool_zones),
            cool_zones=cool_zones,
            message=(
                f"Found {len(cool_zones)} potential cool zone(s) "
                f"at or below {self.cool_temperature_threshold}°C."
            ),
        )
