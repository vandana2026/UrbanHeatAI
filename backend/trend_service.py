"""Temperature trend analysis service for UrbanHeatAI."""

from typing import Any


class TrendService:
    """Analyze changes in temperature over time."""

    def analyze_trend(
        self,
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Calculate temperature change and classify the overall trend."""

        if len(records) < 2:
            raise ValueError(
                "At least two records are required to analyze a trend."
            )

        validated_records = []

        for record in records:
            temperature = float(record["temperature_c"])

            if not -50 <= temperature <= 60:
                raise ValueError(
                    "Temperature must be between -50 and 60°C."
                )

            validated_records.append(
                {
                    "timestamp": str(record["timestamp"]),
                    "temperature_c": temperature,
                }
            )

        validated_records.sort(key=lambda item: item["timestamp"])

        temperatures = [
            record["temperature_c"] for record in validated_records
        ]

        first_temperature = temperatures[0]
        latest_temperature = temperatures[-1]
        change = latest_temperature - first_temperature

        if change > 0:
            trend = "RISING"
        elif change < 0:
            trend = "FALLING"
        else:
            trend = "STABLE"

        return {
            "total_records": len(validated_records),
            "first_temperature_c": first_temperature,
            "latest_temperature_c": latest_temperature,
            "temperature_change_c": round(change, 2),
            "average_temperature_c": round(
                sum(temperatures) / len(temperatures), 2
            ),
            "minimum_temperature_c": min(temperatures),
            "maximum_temperature_c": max(temperatures),
            "trend": trend,
            "records": validated_records,
            "note": (
                "Trend is based on the first and latest records. "
                "It is not a future forecast."
            ),
        }
