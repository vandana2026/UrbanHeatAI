"""Heatmap service for UrbanHeatAI."""

from dataclasses import dataclass
from typing import Any

from heat_zone_service import HeatZoneService


@dataclass(frozen=True)
class HeatmapResult:
    total_locations: int
    locations: list[dict[str, Any]]
    risk_summary: dict[str, int]


class HeatmapService:
    """Prepare location-based heat-risk data for map visualization."""

    def __init__(self) -> None:
        self.heat_zone_service = HeatZoneService()

    def generate_heatmap(
        self,
        locations: list[dict[str, Any]],
    ) -> HeatmapResult:
        """Generate heat-risk markers from supplied location data."""

        results: list[dict[str, Any]] = []
        summary = {
            "LOW": 0,
            "MODERATE": 0,
            "HIGH": 0,
            "EXTREME": 0,
            "UNAVAILABLE": 0,
        }

        for location in locations:
            result = self.heat_zone_service.classify_location(
                latitude=location["latitude"],
                longitude=location["longitude"],
                temperature_c=location.get("temperature_c"),
                humidity_percent=location.get("humidity_percent"),
                apparent_temperature_c=location.get("apparent_temperature_c"),
            )

            summary[result.risk_level] += 1

            results.append({
                "latitude": result.latitude,
                "longitude": result.longitude,
                "temperature_c": result.temperature_c,
                "humidity_percent": result.humidity_percent,
                "apparent_temperature_c": result.apparent_temperature_c,
                "heat_index_c": result.heat_index_c,
                "heat_index_unavailable_reason": result.heat_index_unavailable_reason,
                "risk_level": result.risk_level,
                "risk_basis": result.risk_basis,
                "zone_color": result.zone_color,
                "message": result.message,
            })

        return HeatmapResult(
            total_locations=len(results),
            locations=results,
            risk_summary=summary,
        )
