import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from api_client import APIHTTPError, APIResponse
from weather_service import WeatherService


class TestWeatherProviderFallback(unittest.TestCase):
    def test_uses_met_norway_when_open_meteo_is_unavailable(self):
        primary_error = APIHTTPError(
            "Open-Meteo overloaded",
            status_code=503,
            url="https://api.open-meteo.com/v1/forecast",
        )
        fallback_response = APIResponse(
            status_code=200,
            url="https://api.met.no/weatherapi/locationforecast/2.0/compact",
            headers={},
            data={
                "geometry": {"coordinates": [77.209, 28.6139, 215]},
                "properties": {
                    "meta": {"updated_at": "2026-11-02T13:17:25Z"},
                    "timeseries": [
                        {
                            "time": "2026-11-02T13:00:00Z",
                            "data": {
                                "instant": {
                                    "details": {
                                        "air_temperature": 23.0,
                                        "relative_humidity": 67.4,
                                        "wind_speed": 2.0,
                                        "wind_from_direction": 290.8,
                                    }
                                },
                                "next_1_hours": {
                                    "details": {"precipitation_amount": 0.1}
                                },
                            },
                        },
                        {
                            "time": "2026-11-02T14:00:00Z",
                            "data": {
                                "instant": {
                                    "details": {
                                        "air_temperature": 24.0,
                                        "relative_humidity": 65.0,
                                        "wind_speed": 2.5,
                                        "wind_from_direction": 300.0,
                                    }
                                }
                            },
                        },
                    ],
                },
            },
            elapsed_seconds=0.1,
        )
        client = Mock()
        client.get = AsyncMock(side_effect=[primary_error, fallback_response])
        registry = Mock()
        registry.get_endpoint.return_value = Mock(
            url="https://api.open-meteo.com/v1/forecast",
            provider=Mock(value="open_meteo_weather"),
        )
        service = WeatherService(
            client=client,
            registry=registry,
            transformer=Mock(),
        )

        result = asyncio.run(service.get_current_weather(28.6139, 77.209))

        self.assertEqual(result.provider, "met_norway_locationforecast")
        self.assertEqual(result.data.current.temperature_c, 23.0)
        self.assertEqual(result.data.current.relative_humidity_percent, 67.4)
        self.assertEqual(result.data.current.wind_speed_kmh, 7.2)
        self.assertEqual(result.data.current.precipitation_mm, 0.1)
        self.assertEqual(result.data.hourly["temperature_2m"], [23.0, 24.0])
        self.assertEqual(
            result.data.raw_metadata["provider"],
            "MET Norway Locationforecast",
        )
        self.assertEqual(client.get.await_count, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
