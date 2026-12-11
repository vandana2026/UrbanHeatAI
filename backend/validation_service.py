
"""Input validation service for UrbanHeatAI."""

from typing import Any


class ValidationService:
    """Validate weather, location, and heat-risk inputs."""

    VALID_RISK_LEVELS = {"LOW", "MODERATE", "HIGH", "EXTREME"}

    def validate_temperature(self, temperature_c: float) -> dict[str, Any]:
        """Validate air temperature in Celsius."""

        try:
            value = float(temperature_c)
        except (TypeError, ValueError) as exc:
            raise ValueError("Temperature must be a valid number.") from exc

        if not -50 <= value <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        return {"valid": True, "temperature_c": value}

    def validate_humidity(self, humidity_percent: float) -> dict[str, Any]:
        """Validate relative humidity percentage."""

        try:
            value = float(humidity_percent)
        except (TypeError, ValueError) as exc:
            raise ValueError("Humidity must be a valid number.") from exc

        if not 0 <= value <= 100:
            raise ValueError("Humidity must be between 0 and 100%.")

        return {"valid": True, "humidity_percent": value}

    def validate_coordinates(
        self,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any]:
        """Validate geographic coordinates."""

        try:
            lat = float(latitude)
            lon = float(longitude)
        except (TypeError, ValueError) as exc:
            raise ValueError("Coordinates must be valid numbers.") from exc

        if not -90 <= lat <= 90:
            raise ValueError("Latitude must be between -90 and 90.")

        if not -180 <= lon <= 180:
            raise ValueError("Longitude must be between -180 and 180.")

        return {
            "valid": True,
            "latitude": lat,
            "longitude": lon,
        }

    def validate_risk_level(self, risk_level: str) -> dict[str, Any]:
        """Validate and normalize a heat-risk level."""

        if not isinstance(risk_level, str):
            raise ValueError("Risk level must be a string.")

        normalized = risk_level.strip().upper()

        if normalized not in self.VALID_RISK_LEVELS:
            raise ValueError(
                "Risk level must be LOW, MODERATE, HIGH, or EXTREME."
            )

        return {"valid": True, "risk_level": normalized}

    def validate_weather_record(
        self,
        record: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate a combined weather and location record."""

        if not isinstance(record, dict):
            raise ValueError("Weather record must be a dictionary.")

        temperature = self.validate_temperature(record.get("temperature_c"))
        humidity = self.validate_humidity(record.get("humidity_percent"))
        coordinates = self.validate_coordinates(
            record.get("latitude"),
            record.get("longitude"),
        )

        return {
            "valid": True,
            "temperature_c": temperature["temperature_c"],
            "humidity_percent": humidity["humidity_percent"],
            "latitude": coordinates["latitude"],
            "longitude": coordinates["longitude"],
        }