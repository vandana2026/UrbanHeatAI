
"""Microclimate analysis service for UrbanHeatAI."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MicroclimateResult:
    total_locations: int
    average_temperature_c: float
    average_humidity_percent: float
    hottest_location: dict[str, Any]
    coolest_location: dict[str, Any]
    location_analysis: list[dict[str, Any]]


class MicroclimateService:
    """Analyze temperature and humidity variations across locations."""

    def analyze_locations(
        self,
        locations: list[dict[str, Any]],
    ) -> MicroclimateResult:
        """Calculate average conditions and identify temperature extremes."""

        if not locations:
            raise ValueError("At least one location is required.")

        analyzed_locations: list[dict[str, Any]] = []

        for location in locations:
            latitude = float(location["latitude"])
            longitude = float(location["longitude"])
            temperature = float(location["temperature_c"])
            humidity = float(location["humidity_percent"])

            if not -90 <= latitude <= 90:
                raise ValueError("Latitude must be between -90 and 90.")

            if not -180 <= longitude <= 180:
                raise ValueError("Longitude must be between -180 and 180.")

            if not -50 <= temperature <= 60:
                raise ValueError(
                    "Temperature must be between -50 and 60 degrees Celsius."
                )

            if not 0 <= humidity <= 100:
                raise ValueError("Humidity must be between 0 and 100 percent.")

            analyzed_locations.append(
                {
                    "latitude": latitude,
                    "longitude": longitude,
                    "temperature_c": temperature,
                    "humidity_percent": humidity,
                }
            )

        average_temperature = sum(
            item["temperature_c"] for item in analyzed_locations
        ) / len(analyzed_locations)

        average_humidity = sum(
            item["humidity_percent"] for item in analyzed_locations
        ) / len(analyzed_locations)

        hottest_location = max(
            analyzed_locations,
            key=lambda item: item["temperature_c"],
        )

        coolest_location = min(
            analyzed_locations,
            key=lambda item: item["temperature_c"],
        )

        return MicroclimateResult(
            total_locations=len(analyzed_locations),
            average_temperature_c=round(average_temperature, 2),
            average_humidity_percent=round(average_humidity, 2),
            hottest_location=hottest_location,
            coolest_location=coolest_location,
            location_analysis=analyzed_locations,
        )