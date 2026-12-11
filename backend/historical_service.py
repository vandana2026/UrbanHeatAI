"""Historical weather analysis service for UrbanHeatAI."""

from datetime import datetime
from typing import Any


class HistoricalService:
    """Analyze historical weather records and temperature trends."""

    def analyze_history(
        self,
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Summarize historical temperatures and humidity."""

        if not records:
            raise ValueError("At least one historical record is required.")

        validated_records: list[dict[str, Any]] = []

        for record in records:
            timestamp = str(record["timestamp"])
            temperature = float(record["temperature_c"])
            humidity = float(record["humidity_percent"])

            try:
                datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(
                    f"Invalid timestamp: {timestamp}. Use ISO format."
                ) from exc

            if not -50 <= temperature <= 60:
                raise ValueError(
                    "Temperature must be between -50 and 60°C."
                )

            if not 0 <= humidity <= 100:
                raise ValueError(
                    "Humidity must be between 0 and 100%."
                )

            validated_records.append(
                {
                    "timestamp": timestamp,
                    "temperature_c": temperature,
                    "humidity_percent": humidity,
                }
            )

        validated_records.sort(
            key=lambda record: datetime.fromisoformat(
                record["timestamp"].replace("Z", "+00:00")
            ).timestamp()
        )

        temperatures = [
            record["temperature_c"] for record in validated_records
        ]

        humidities = [
            record["humidity_percent"] for record in validated_records
        ]

        first_temperature = validated_records[0]["temperature_c"]
        last_temperature = validated_records[-1]["temperature_c"]
        temperature_change = last_temperature - first_temperature

        if temperature_change > 0:
            trend = "RISING"
        elif temperature_change < 0:
            trend = "FALLING"
        else:
            trend = "STABLE"

        return {
            "total_records": len(validated_records),
            "average_temperature_c": round(
                sum(temperatures) / len(temperatures), 2
            ),
            "minimum_temperature_c": min(temperatures),
            "maximum_temperature_c": max(temperatures),
            "average_humidity_percent": round(
                sum(humidities) / len(humidities), 2
            ),
            "first_temperature_c": first_temperature,
            "latest_temperature_c": last_temperature,
            "temperature_change_c": round(temperature_change, 2),
            "temperature_trend": trend,
            "records": validated_records,
        }
