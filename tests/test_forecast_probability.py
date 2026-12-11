import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from api_transformer import NormalizedLocation, NormalizedWeatherResponse
from forecast_service import ForecastService
from weather_service import (
    HOURLY_WEATHER_VARIABLES,
    WeatherRequest,
    WeatherService,
    WeatherServiceResult,
)


class TestForecastProbability(unittest.TestCase):
    def test_open_meteo_request_includes_hourly_probability(self):
        service = WeatherService(
            client=Mock(),
            registry=Mock(),
            transformer=Mock(),
        )

        params = service._build_parameters(
            WeatherRequest(
                latitude=22.7196,
                longitude=75.8577,
                current=False,
                hourly=True,
                forecast_days=2,
            )
        )

        self.assertIn("precipitation_probability", HOURLY_WEATHER_VARIABLES)
        self.assertIn("precipitation_probability", params["hourly"].split(","))

    def test_forecast_maps_probability_by_timestamp_and_keeps_zero(self):
        normalized = NormalizedWeatherResponse(
            location=NormalizedLocation(
                latitude=22.7196,
                longitude=75.8577,
                timezone="Asia/Kolkata",
                elevation_m=550,
            ),
            current=None,
            hourly={
                "time": [
                    "2026-11-06T09:00",
                    "2026-11-06T10:00",
                    "2026-11-06T11:00",
                ],
                "temperature_2m": [25.0, 26.0, 27.0],
                "precipitation": [0.0, 0.4, 1.2],
                "precipitation_probability": [0, 25, None],
            },
            raw_metadata={},
        )
        weather_service = Mock()
        weather_service.get_hourly_forecast = AsyncMock(
            return_value=WeatherServiceResult(
                latitude=22.7196,
                longitude=75.8577,
                data=normalized,
                provider="open_meteo_weather",
                endpoint="https://api.open-meteo.com/v1/forecast",
            )
        )
        forecast_service = ForecastService(weather_service=weather_service)

        result = asyncio.run(
            forecast_service.get_forecast(
                22.7196,
                75.8577,
                hours=3,
            )
        )

        self.assertEqual(
            [point.time for point in result.points],
            [
                "2026-11-06T09:00:00",
                "2026-11-06T10:00:00",
                "2026-11-06T11:00:00",
            ],
        )
        self.assertEqual(
            [point.precipitation_probability_percent for point in result.points],
            [0.0, 25.0, None],
        )
        self.assertEqual(
            [point.precipitation_mm for point in result.points],
            [0.0, 0.4, 1.2],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
