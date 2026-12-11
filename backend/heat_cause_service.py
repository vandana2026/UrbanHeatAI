"""Heat cause analysis service for UrbanHeatAI."""

from typing import Any


class HeatCauseService:
    """Analyze environmental factors that may contribute to local heat."""

    def analyze_heat_causes(
        self,
        temperature_c: float,
        solar_radiation_wm2: float | None = None,
        vegetation_percent: float | None = None,
        built_up_percent: float | None = None,
        traffic_level: str | None = None,
        humidity_percent: float | None = None,
    ) -> dict[str, Any]:
        """Identify possible heat contributors from available input data."""

        if not -50 <= temperature_c <= 60:
            raise ValueError("Temperature must be between -50 and 60°C.")

        if solar_radiation_wm2 is not None and solar_radiation_wm2 < 0:
            raise ValueError("Solar radiation cannot be negative.")

        for name, value in (
            ("Vegetation", vegetation_percent),
            ("Built-up area", built_up_percent),
            ("Humidity", humidity_percent),
        ):
            if value is not None and not 0 <= value <= 100:
                raise ValueError(f"{name} percentage must be between 0 and 100.")

        if traffic_level is not None:
            traffic_level = traffic_level.strip().upper()

            if traffic_level not in {"LOW", "MODERATE", "HIGH"}:
                raise ValueError(
                    "Traffic level must be LOW, MODERATE, or HIGH."
                )

        possible_causes: list[dict[str, str]] = []
        unavailable_data: list[str] = []

        if solar_radiation_wm2 is None:
            unavailable_data.append("solar radiation")
        elif solar_radiation_wm2 >= 700:
            possible_causes.append(
                {
                    "factor": "High solar radiation",
                    "observation": (
                        f"Solar radiation is {solar_radiation_wm2} W/m²."
                    ),
                    "interpretation": (
                        "Strong incoming sunlight may contribute to surface heating."
                    ),
                }
            )

        if vegetation_percent is None:
            unavailable_data.append("vegetation cover")
        elif vegetation_percent < 20:
            possible_causes.append(
                {
                    "factor": "Low vegetation cover",
                    "observation": f"Vegetation cover is {vegetation_percent}%.",
                    "interpretation": (
                        "Limited vegetation may mean less shade and evaporative cooling."
                    ),
                }
            )

        if built_up_percent is None:
            unavailable_data.append("built-up area")
        elif built_up_percent >= 70:
            possible_causes.append(
                {
                    "factor": "High built-up coverage",
                    "observation": f"Built-up coverage is {built_up_percent}%.",
                    "interpretation": (
                        "Buildings and paved surfaces may store and release heat."
                    ),
                }
            )

        if traffic_level is None:
            unavailable_data.append("traffic level")
        elif traffic_level == "HIGH":
            possible_causes.append(
                {
                    "factor": "High traffic activity",
                    "observation": "Traffic level is HIGH.",
                    "interpretation": (
                        "Vehicle activity may add waste heat and related emissions."
                    ),
                }
            )

        if humidity_percent is None:
            unavailable_data.append("humidity")
        elif humidity_percent >= 60:
            possible_causes.append(
                {
                    "factor": "High humidity",
                    "observation": f"Relative humidity is {humidity_percent}%.",
                    "interpretation": (
                        "High humidity can reduce sweat evaporation and increase "
                        "perceived heat stress."
                    ),
                }
            )

        return {
            "temperature_c": temperature_c,
            "possible_heat_contributors": possible_causes,
            "unavailable_data": unavailable_data,
            "analysis_note": (
                "These are possible contributors based on supplied data, "
                "not confirmed causes or causal findings. Thresholds are preliminary."
            ),
        }