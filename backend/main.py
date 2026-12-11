"""
UrbanHeatAI - FastAPI Application
India-wide API-driven urban microclimate intelligence.
"""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from config import get_config
from weather_service import WeatherAPIError, WeatherService
from air_quality_service import AirQualityService
from forecast_service import ForecastService
from geocoding_service import GeocodingService
from geonames_catalog import get_default_geonames_catalog
from osm_catalog import get_default_osm_place_catalog
from openstreetmap_service import OpenStreetMapSearchError, OpenStreetMapService
from heat_index_service import HeatIndexService
from explanation_service import ExplanationService
from heatmap_service import HeatmapService
from cool_zone_service import CoolZoneService
from microclimate_service import MicroclimateService
from comparison_service import ComparisonService
from historical_service import HistoricalService
from alert_service import AlertService
from recommendation_service import RecommendationService
from report_service import ReportService
from export_service import ExportService
from analytics_service import AnalyticsService
from dashboard_service import DashboardService
from notification_service import NotificationService
from heat_cause_service import HeatCauseService
from api_health import APIHealthService
from schemas import GeocodingResultSchema



config = get_config()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application services and clean up resources."""

    weather_service = WeatherService()
    air_quality_service = AirQualityService()
    forecast_service = ForecastService(
        weather_service=weather_service
    )
    geocoding_service = GeocodingService(
        catalog=get_default_geonames_catalog(),
        osm_catalog=get_default_osm_place_catalog(),
    )
    openstreetmap_service = OpenStreetMapService()

    heat_index_service = HeatIndexService()
    explanation_service = ExplanationService()
    heatmap_service = HeatmapService()
    cool_zone_service = CoolZoneService()
    microclimate_service = MicroclimateService()
    comparison_service = ComparisonService()
    historical_service = HistoricalService()
    alert_service = AlertService()
    recommendation_service = RecommendationService()
    report_service = ReportService()
    export_service = ExportService()
    analytics_service = AnalyticsService()
    dashboard_service = DashboardService()
    notification_service = NotificationService()
    heat_cause_service = HeatCauseService()
    api_health_service = APIHealthService()

    app.state.heat_cause_service = heat_cause_service
    app.state.notification_service = notification_service
    app.state.dashboard_service = dashboard_service
    app.state.analytics_service = analytics_service
    app.state.alert_service = alert_service
    app.state.historical_service = historical_service
    app.state.comparison_service = comparison_service
    app.state.microclimate_service = microclimate_service
    app.state.cool_zone_service = cool_zone_service
    app.state.heatmap_service = heatmap_service
    app.state.recommendation_service = recommendation_service
    app.state.report_service = report_service
    app.state.export_service = export_service
    app.state.weather_service = weather_service
    app.state.air_quality_service = air_quality_service
    app.state.forecast_service = forecast_service
    app.state.geocoding_service = geocoding_service
    app.state.openstreetmap_service = openstreetmap_service
    app.state.heat_index_service = heat_index_service
    app.state.explanation_service = explanation_service
    app.state.api_health_service = api_health_service

    try:
        yield
    finally:
        await geocoding_service.close()
        await openstreetmap_service.close()
        await forecast_service.close()
        await air_quality_service.close()
        await weather_service.close()





app = FastAPI(
    title="UrbanHeatAI",
    description=(
        "India-wide Urban Micro-Climate Intelligence Platform. "
        "Provides live weather, air quality, location search, "
        "hourly forecasts, heat-index calculations, and heat-risk "
        "analysis."
    ),
    version=config.app_version,
    debug=config.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def get_service(request: Request, service_name: str) -> Any:
    """Return an initialized application service."""

    service = getattr(
        request.app.state,
        service_name,
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Service is not initialized.",
        )

    return service


def normalize_result(result: Any) -> dict[str, Any]:
    """Convert supported service result objects into dictionaries."""

    if isinstance(result, dict):
        return result

    if hasattr(result, "__dataclass_fields__"):
        return {
            key: getattr(result, key)
            for key in result.__dataclass_fields__
        }

    if hasattr(result, "model_dump"):
        return result.model_dump()

    raise ValueError("Unexpected service result format.")


@app.get("/", tags=["System"])
async def root() -> dict[str, str]:
    """Return basic API information."""

    return {
        "name": config.app_name,
        "version": config.app_version,
        "status": "running",
        "documentation": "/docs",
    }


@app.get(
    "/api/v1/weather/current",
    tags=["Weather"],
)
async def current_weather(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
) -> Any:
    """Get current weather for geographic coordinates."""

    service = get_service(request, "weather_service")

    try:
        return await service.get_current_weather(
            latitude=latitude,
            longitude=longitude,
        )
    except WeatherAPIError as exc:
        upstream_status = getattr(exc.__cause__, "status_code", None)
        if upstream_status == 503:
            raise HTTPException(
                status_code=503,
                detail="Weather provider is temporarily overloaded. Retry shortly.",
            ) from exc
        raise HTTPException(
            status_code=502,
            detail="Weather provider request failed.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Weather provider request failed.",
        ) from exc


@app.get(
    "/api/v1/weather/forecast",
    tags=["Weather"],
)
async def weather_forecast(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    forecast_days: int = Query(7, ge=1, le=16),
) -> Any:
    """Get hourly weather forecast."""

    service = get_service(request, "weather_service")

    try:
        return await service.get_hourly_forecast(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Weather forecast request failed.",
        ) from exc


@app.get(
    "/api/v1/air-quality",
    tags=["Air Quality"],
)
async def air_quality(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    include_hourly: bool = Query(False),
) -> Any:
    """Get current air quality, optionally including the provider's hourly outlook."""

    service = get_service(request, "air_quality_service")

    try:
        if include_hourly:
            return await service.get_air_quality(
                latitude=latitude,
                longitude=longitude,
                current=True,
                hourly=True,
                forecast_days=2,
            )
        return await service.get_current_air_quality(
            latitude=latitude,
            longitude=longitude,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Air quality provider request failed.",
        ) from exc


@app.get(
    "/api/v1/forecast",
    tags=["Forecast"],
)
async def forecast(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    hours: int = Query(24, ge=1, le=168),
) -> Any:
    """Get forecast for the requested number of hours."""

    service = get_service(request, "forecast_service")

    try:
        return await service.get_forecast(
            latitude=latitude,
            longitude=longitude,
            hours=hours,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Forecast provider request failed.",
        ) from exc


@app.get(
    "/api/v1/geocoding/search",
    tags=["Location"],
    response_model=GeocodingResultSchema,
)
async def search_location(
    request: Request,
    name: str = Query(..., min_length=2, max_length=100),
) -> Any:
    """Search for a place by name in India."""

    service = get_service(request, "geocoding_service")

    try:
        return await service.search_india(name)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Location search request failed.",
        ) from exc


@app.get(
    "/api/v1/geocoding/search/openstreetmap",
    tags=["Location"],
    response_model=GeocodingResultSchema,
)
async def search_openstreetmap_location(
    request: Request,
    name: str = Query(..., min_length=2, max_length=200),
) -> Any:
    """Run an explicit, rate-limited OpenStreetMap place search."""

    service = get_service(request, "openstreetmap_service")
    try:
        return await service.search(name)
    except OpenStreetMapSearchError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc


@app.get(
    "/api/v1/heat-index",
    tags=["Heat Intelligence"],
)
async def calculate_heat_index(
    request: Request,
    temperature_c: float = Query(..., ge=-50, le=60),
    humidity_percent: float = Query(..., ge=0, le=100),
) -> dict[str, Any]:
    """Calculate heat index from temperature and humidity."""

    service = get_service(request, "heat_index_service")

    try:
        result = service.analyze(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

        return normalize_result(result)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heat-index calculation failed.",
        ) from exc


@app.get(
    "/api/v1/heat-risk",
    tags=["Heat Intelligence"],
)
async def calculate_heat_risk(
    request: Request,
    temperature_c: float = Query(..., ge=-50, le=60),
    humidity_percent: float = Query(..., ge=0, le=100),
    location_name: str = Query(
        "Selected location",
        min_length=1,
        max_length=100,
    ),
) -> dict[str, Any]:
    """Calculate preliminary heat risk and provide an explanation."""

    heat_service = get_service(
        request,
        "heat_index_service",
    )
    explanation_service = get_service(
        request,
        "explanation_service",
    )

    try:
        result = heat_service.analyze(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

        result_data = normalize_result(result)
        risk_level = result_data.get("risk_level")

        if not risk_level:
            raise ValueError(
                "Heat-index service did not return a risk level."
            )

        heat_index_c = result_data.get("heat_index_c")

        explanation = explanation_service.explain_heat_risk(
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
            risk_level=risk_level,
            heat_index_c=heat_index_c,
        )

        if not isinstance(explanation, dict):
            explanation = normalize_result(explanation)

        return {
            "location_name": location_name.strip(),
            "temperature_c": temperature_c,
            "humidity_percent": humidity_percent,
            "heat_index": result_data,
            "risk_level": risk_level,
            "explanation": explanation,
            "disclaimer": (
                "Preliminary project estimate; not an official "
                "medical or public-health warning."
            ),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heat-risk calculation failed.",
        ) from exc

@app.post(
    "/api/v1/heatmap",
    tags=["Heat Intelligence"],
)
async def generate_heatmap(
    request: Request,
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate heat-risk zones for multiple locations."""

    service = get_service(request, "heatmap_service")

    if not locations:
        raise HTTPException(
            status_code=422,
            detail="At least one location is required.",
        )

    if len(locations) > 500:
        raise HTTPException(
            status_code=422,
            detail="A maximum of 500 locations is allowed.",
        )

    try:
        result = service.generate_heatmap(locations)

        if hasattr(result, "__dataclass_fields__"):
            return {
                key: getattr(result, key)
                for key in result.__dataclass_fields__
            }

        if isinstance(result, dict):
            return result

        raise ValueError("Unexpected heatmap result format.")

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid heatmap input: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heatmap generation failed.",
        ) from exc

@app.post(
    "/api/v1/cool-zones",
    tags=["Heat Intelligence"],
)
async def identify_cool_zones(
    request: Request,
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identify locations at or below the cool-zone temperature threshold."""

    service = get_service(request, "cool_zone_service")

    if not locations:
        raise HTTPException(
            status_code=422,
            detail="At least one location is required.",
        )

    if len(locations) > 500:
        raise HTTPException(
            status_code=422,
            detail="A maximum of 500 locations is allowed.",
        )

    try:
        result = service.identify_cool_zones(locations)

        if hasattr(result, "__dataclass_fields__"):
            return {
                key: getattr(result, key)
                for key in result.__dataclass_fields__
            }

        if isinstance(result, dict):
            return result

        raise ValueError("Unexpected cool-zone result format.")

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid cool-zone input: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Cool-zone identification failed.",
        ) from exc

@app.post(
    "/api/v1/microclimate/analyze",
    tags=["Microclimate"],
)
async def analyze_microclimate(
    request: Request,
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze temperature and humidity across multiple locations."""

    service = get_service(request, "microclimate_service")

    if not locations:
        raise HTTPException(
            status_code=422,
            detail="At least one location is required.",
        )

    if len(locations) > 500:
        raise HTTPException(
            status_code=422,
            detail="A maximum of 500 locations is allowed.",
        )

    try:
        result = service.analyze_locations(locations)

        if hasattr(result, "__dataclass_fields__"):
            return {
                key: getattr(result, key)
                for key in result.__dataclass_fields__
            }

        if isinstance(result, dict):
            return result

        raise ValueError("Unexpected microclimate result format.")

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid microclimate input: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Microclimate analysis failed.",
        ) from exc
@app.post(
    "/api/v1/locations/compare",
    tags=["Location Analysis"],
)
async def compare_locations(
    request: Request,
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare weather and heat-risk conditions across locations."""

    service = get_service(request, "comparison_service")

    if len(locations) < 2:
        raise HTTPException(
            status_code=422,
            detail="At least two locations are required for comparison.",
        )

    if len(locations) > 500:
        raise HTTPException(
            status_code=422,
            detail="A maximum of 500 locations is allowed.",
        )

    try:
        return service.compare_locations(locations)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid comparison input: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Location comparison failed.",
        ) from exc
@app.post(
    "/api/v1/history/analyze",
    tags=["Historical Analysis"],
)
async def analyze_historical_trends(
    request: Request,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze historical temperature records."""

    service = get_service(request, "historical_service")

    if len(records) < 2:
        raise HTTPException(
            status_code=422,
            detail="At least two historical records are required.",
        )

    if len(records) > 10000:
        raise HTTPException(
            status_code=422,
            detail="A maximum of 10000 records is allowed.",
        )

    try:
        result = service.analyze_history(records)
        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid historical data: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Historical analysis failed.",
        ) from exc
@app.post(
    "/api/v1/alerts/generate",
    tags=["Heat Alerts"],
)
async def generate_heat_alert(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Generate a heat-risk alert for a location."""

    service = get_service(request, "alert_service")

    location_name = payload.get("location_name", "Selected location")
    temperature_c = payload.get("temperature_c")
    risk_level = payload.get("risk_level")

    if temperature_c is None or risk_level is None:
        raise HTTPException(
            status_code=422,
            detail="temperature_c and risk_level are required.",
        )

    try:
        temperature_c = float(temperature_c)

        if not -50 <= temperature_c <= 60:
            raise ValueError(
                "temperature_c must be between -50 and 60."
            )

        if not isinstance(location_name, str) or not location_name.strip():
            raise ValueError("location_name must be a non-empty string.")

        if not isinstance(risk_level, str):
            raise ValueError("risk_level must be a string.")

        result = service.generate_alert(
            temperature_c=temperature_c,
            risk_level=risk_level,
            location_name=location_name.strip(),
        )

        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid alert input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heat alert generation failed.",
        ) from exc
@app.post(
    "/api/v1/recommendations",
    tags=["Recommendations"],
)
async def get_heat_recommendations(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Generate safety recommendations based on heat risk."""

    service = get_service(request, "recommendation_service")

    risk_level = payload.get("risk_level")
    temperature_c = payload.get("temperature_c")
    humidity_percent = payload.get("humidity_percent")

    if (
        risk_level is None
        or temperature_c is None
        or humidity_percent is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "risk_level, temperature_c and "
                "humidity_percent are required."
            ),
        )

    try:
        temperature_c = float(temperature_c)
        humidity_percent = float(humidity_percent)

        if not -50 <= temperature_c <= 60:
            raise ValueError(
                "temperature_c must be between -50 and 60."
            )

        if not 0 <= humidity_percent <= 100:
            raise ValueError(
                "humidity_percent must be between 0 and 100."
            )

        if not isinstance(risk_level, str) or not risk_level.strip():
            raise ValueError("risk_level must be a non-empty string.")

        result = service.get_recommendations(
            risk_level=risk_level.strip().upper(),
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
        )

        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid recommendation input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Recommendation generation failed.",
        ) from exc

@app.post(
    "/api/v1/reports/generate",
    tags=["Reports"],
)
async def generate_heat_report(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Generate a structured urban heat report."""

    service = get_service(request, "report_service")

    location_name = payload.get("location_name")
    temperature_c = payload.get("temperature_c")
    humidity_percent = payload.get("humidity_percent")
    risk_level = payload.get("risk_level")
    analysis = payload.get("analysis")

    if (
        location_name is None
        or temperature_c is None
        or humidity_percent is None
        or risk_level is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "location_name, temperature_c, humidity_percent "
                "and risk_level are required."
            ),
        )

    try:
        if not isinstance(location_name, str) or not location_name.strip():
            raise ValueError("location_name must be a non-empty string.")

        if not isinstance(risk_level, str) or not risk_level.strip():
            raise ValueError("risk_level must be a non-empty string.")

        if analysis is not None and not isinstance(analysis, dict):
            raise ValueError("analysis must be a JSON object.")

        temperature_c = float(temperature_c)
        humidity_percent = float(humidity_percent)

        if not -50 <= temperature_c <= 60:
            raise ValueError(
                "temperature_c must be between -50 and 60."
            )

        if not 0 <= humidity_percent <= 100:
            raise ValueError(
                "humidity_percent must be between 0 and 100."
            )

        result = service.generate_report(
            location_name=location_name.strip(),
            temperature_c=temperature_c,
            humidity_percent=humidity_percent,
            risk_level=risk_level.strip().upper(),
            analysis=analysis,
        )

        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid report input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heat report generation failed.",
        ) from exc
@app.post(
    "/api/v1/export",
    tags=["Data Export"],
)
async def export_analysis_data(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Export supplied analysis data as JSON or CSV."""

    service = get_service(request, "export_service")

    export_format = payload.get("format", "json")
    data = payload.get("data")

    if data is None:
        raise HTTPException(
            status_code=422,
            detail="data is required.",
        )

    if not isinstance(export_format, str):
        raise HTTPException(
            status_code=422,
            detail="format must be json or csv.",
        )

    export_format = export_format.strip().lower()

    if export_format not in {"json", "csv"}:
        raise HTTPException(
            status_code=422,
            detail="Unsupported format. Use json or csv.",
        )

    if not isinstance(data, (dict, list)):
        raise HTTPException(
            status_code=422,
            detail="data must be a JSON object or array.",
        )

    try:
        if export_format == "json":
            result = service.export_json(data)
        else:
            result = service.export_csv(data)

        return {
            "format": export_format,
            "data": result,
            "note": (
                "Export content is returned as text. "
                "File download is not implemented by this endpoint."
            ),
        }

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid export data: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Data export failed.",
        ) from exc
@app.post(
    "/api/v1/analytics",
    tags=["Analytics"],
)
async def analyze_weather_data(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Generate analytics from multiple location records."""

    service = get_service(request, "analytics_service")
    locations = payload.get("locations")

    if not isinstance(locations, list) or not locations:
        raise HTTPException(
            status_code=422,
            detail="locations must be a non-empty list.",
        )

    try:
        result = service.analyze_locations(locations)
        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid analytics input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Weather analytics failed.",
        ) from exc
@app.post(
    "/api/v1/dashboard/summary",
    tags=["Dashboard"],
)
async def get_dashboard_summary(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Build a dashboard summary from location analytics."""

    service = get_service(request, "dashboard_service")
    analytics = payload.get("analytics")

    if not isinstance(analytics, dict):
        raise HTTPException(
            status_code=422,
            detail="analytics must be a JSON object.",
        )

    try:
        result = service.build_summary(analytics)
        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid dashboard analytics: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Dashboard summary generation failed.",
        ) from exc
@app.post(
    "/api/v1/notifications",
    tags=["Notifications"],
)
async def create_heat_notification(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Create a notification for a location's heat risk."""

    service = get_service(request, "notification_service")

    location_name = payload.get("location_name")
    risk_level = payload.get("risk_level")
    temperature_c = payload.get("temperature_c")
    message = payload.get("message")

    if (
        location_name is None
        or risk_level is None
        or temperature_c is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "location_name, risk_level and "
                "temperature_c are required."
            ),
        )

    try:
        if not isinstance(location_name, str) or not location_name.strip():
            raise ValueError("location_name must be a non-empty string.")

        if not isinstance(risk_level, str) or not risk_level.strip():
            raise ValueError("risk_level must be a non-empty string.")

        if message is not None and not isinstance(message, str):
            raise ValueError("message must be a string.")

        temperature_c = float(temperature_c)

        if not -50 <= temperature_c <= 60:
            raise ValueError(
                "temperature_c must be between -50 and 60."
            )

        result = service.create_notification(
            location_name=location_name.strip(),
            risk_level=risk_level.strip().upper(),
            temperature_c=temperature_c,
            message=message,
        )

        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid notification input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Notification creation failed.",
        ) from exc
@app.post(
    "/api/v1/heat-causes/analyze",
    tags=["Heat Cause Analysis"],
)
async def analyze_heat_causes(
    request: Request,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Analyze possible contributors to local heat conditions."""

    service = get_service(request, "heat_cause_service")

    temperature_c = payload.get("temperature_c")

    if temperature_c is None:
        raise HTTPException(
            status_code=422,
            detail="temperature_c is required.",
        )

    try:
        temperature_c = float(temperature_c)

        if not -50 <= temperature_c <= 60:
            raise ValueError(
                "temperature_c must be between -50 and 60."
            )

        optional_numeric_fields = [
            "solar_radiation_wm2",
            "vegetation_percent",
            "built_up_percent",
            "humidity_percent",
        ]

        optional_values: dict[str, float | None] = {}

        for field in optional_numeric_fields:
            value = payload.get(field)

            if value is None:
                optional_values[field] = None
                continue

            number = float(value)

            if field in {"vegetation_percent", "built_up_percent"}:
                if not 0 <= number <= 100:
                    raise ValueError(
                        f"{field} must be between 0 and 100."
                    )

            if field == "solar_radiation_wm2" and number < 0:
                raise ValueError(
                    "solar_radiation_wm2 cannot be negative."
                )

            if field == "humidity_percent" and not 0 <= number <= 100:
                raise ValueError(
                    "humidity_percent must be between 0 and 100."
                )

            optional_values[field] = number

        traffic_level = payload.get("traffic_level")

        if traffic_level is not None and not isinstance(traffic_level, str):
            raise ValueError("traffic_level must be a string.")

        result = service.analyze_heat_causes(
            temperature_c=temperature_c,
            solar_radiation_wm2=optional_values["solar_radiation_wm2"],
            vegetation_percent=optional_values["vegetation_percent"],
            built_up_percent=optional_values["built_up_percent"],
            traffic_level=traffic_level,
            humidity_percent=optional_values["humidity_percent"],
        )

        return normalize_result(result)

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid heat-cause input: {exc}",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Heat-cause analysis failed.",
        ) from exc
@app.get("/health", tags=["System"])
async def health(request: Request) -> dict[str, Any]:
    """Check application health and report uptime."""

    service = getattr(
        request.app.state,
        "api_health_service",
        None,
    )

    if service is None:
        raise HTTPException(
            status_code=503,
            detail="API health service is not initialized.",
        )

    result = service.get_health()

    return {
        **result,
        "service": config.app_name,
    }
