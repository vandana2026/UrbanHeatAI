
"""
UrbanHeatAI - API Schemas
=========================

Pydantic schemas used for validating API requests and responses.

Responsibilities:
- Request validation
- Response serialization
- Coordinate validation
- Spatial query validation
- Weather / air-quality data contracts
- Heat intelligence contracts

This module contains data contracts only.
Business logic belongs in service/engine modules.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from constants import (
    DEFAULT_FORECAST_HOURS,
    DEFAULT_RADIUS_KM,
    HEAT_HIGH_MAX_C,
    HEAT_LOW_MAX_C,
    HEAT_MODERATE_MAX_C,
    MAX_FORECAST_HOURS,
    MAX_RADIUS_KM,
    MIN_FORECAST_HOURS,
    MIN_RADIUS_KM,
    MAX_GRID_RESOLUTION_KM,
    MIN_GRID_RESOLUTION_KM,
)


# ============================================================================
# BASE SCHEMA
# ============================================================================


class UrbanHeatBaseModel(BaseModel):
    """
    Common base model for all UrbanHeatAI schemas.

    Extra fields are rejected intentionally so API contracts remain strict.
    """

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


# ============================================================================
# LOCATION
# ============================================================================


class CoordinateSchema(UrbanHeatBaseModel):
    """Geographic coordinate."""

    latitude: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Latitude in decimal degrees.",
    )

    longitude: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Longitude in decimal degrees.",
    )

    @field_validator("latitude", "longitude")
    @classmethod
    def validate_finite_coordinate(
        cls,
        value: float,
    ) -> float:
        """Reject NaN and infinity values."""

        if not isinstance(value, (int, float)):
            raise ValueError("Coordinate must be numeric.")

        if value != value:
            raise ValueError("Coordinate cannot be NaN.")

        if value in (float("inf"), float("-inf")):
            raise ValueError("Coordinate cannot be infinite.")

        return float(value)


class LocationSchema(CoordinateSchema):
    """Coordinate plus optional human-readable location information."""

    city: str | None = Field(
        default=None,
        max_length=150,
    )

    state: str | None = Field(
        default=None,
        max_length=150,
    )

    country: str | None = Field(
        default="India",
        max_length=100,
    )

    timezone: str | None = Field(
        default=None,
        max_length=100,
    )


class GeocodedLocationSchema(CoordinateSchema):
    """A geocoding result with provider and administrative context."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1)
    identifier: int | None = None
    feature_code: str | None = None
    country: str | None = None
    country_code: str | None = None
    admin1: str | None = None
    admin2: str | None = None
    admin3: str | None = None
    ascii_name: str | None = None
    alternate_names: list[str] = Field(default_factory=list)
    place_type: str | None = None
    source: str | None = None
    timezone: str | None = None
    population: int | None = Field(default=None, ge=0)
    elevation: float | None = None


class GeocodingResultSchema(UrbanHeatBaseModel):
    """Search results and the providers used to produce them."""

    model_config = ConfigDict(from_attributes=True)

    query: str = Field(..., min_length=1)
    results: list[GeocodedLocationSchema] = Field(default_factory=list)
    count: int = Field(..., ge=0)
    provider: str = Field(..., min_length=1)
    provider_errors: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_result_count(self) -> "GeocodingResultSchema":
        if self.count != len(self.results):
            raise ValueError("count must equal the number of results.")
        return self


# ============================================================================
# SPATIAL REQUESTS
# ============================================================================


class RadiusQuerySchema(CoordinateSchema):
    """Request for hyperlocal data around a coordinate."""

    radius_km: float = Field(
        default=DEFAULT_RADIUS_KM,
        ge=MIN_RADIUS_KM,
        le=MAX_RADIUS_KM,
    )

    include_center: bool = True


class GridQuerySchema(RadiusQuerySchema):
    """Request for a spatial microclimate grid."""

    resolution_km: float = Field(
        default=1.0,
        ge=MIN_GRID_RESOLUTION_KM,
        le=MAX_GRID_RESOLUTION_KM,
    )

    max_points: int = Field(
        default=2500,
        ge=1,
        le=10000,
    )


# ============================================================================
# FORECAST REQUESTS
# ============================================================================


class ForecastQuerySchema(CoordinateSchema):
    """Forecast request."""

    forecast_hours: int = Field(
        default=DEFAULT_FORECAST_HOURS,
        ge=MIN_FORECAST_HOURS,
        le=MAX_FORECAST_HOURS,
    )

    timezone: str = Field(
        default="auto",
        min_length=1,
        max_length=100,
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        """Normalize timezone input."""

        normalized = value.strip()

        if not normalized:
            raise ValueError("timezone cannot be empty.")

        return normalized


# ============================================================================
# WEATHER DATA
# ============================================================================


class WeatherDataSchema(UrbanHeatBaseModel):
    """Normalized weather observation."""

    timestamp: datetime | None = None

    temperature_c: float | None = None

    apparent_temperature_c: float | None = None

    relative_humidity_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    dew_point_c: float | None = None

    wind_speed_kmh: float | None = Field(
        default=None,
        ge=0.0,
    )

    wind_direction_deg: float | None = Field(
        default=None,
        ge=0.0,
        le=360.0,
    )

    wind_gusts_kmh: float | None = Field(
        default=None,
        ge=0.0,
    )

    precipitation_mm: float | None = Field(
        default=None,
        ge=0.0,
    )

    rain_mm: float | None = Field(
        default=None,
        ge=0.0,
    )

    showers_mm: float | None = Field(
        default=None,
        ge=0.0,
    )

    snowfall_cm: float | None = Field(
        default=None,
        ge=0.0,
    )

    precipitation_probability_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    shortwave_radiation_w_m2: float | None = Field(
        default=None,
        ge=0.0,
    )

    direct_radiation_w_m2: float | None = Field(
        default=None,
        ge=0.0,
    )

    diffuse_radiation_w_m2: float | None = Field(
        default=None,
        ge=0.0,
    )

    uv_index: float | None = Field(
        default=None,
        ge=0.0,
    )


# ============================================================================
# AIR QUALITY
# ============================================================================


class AirQualityDataSchema(UrbanHeatBaseModel):
    """Normalized air-quality observation."""

    timestamp: datetime | None = None

    pm2_5: float | None = Field(
        default=None,
        ge=0.0,
    )

    pm10: float | None = Field(
        default=None,
        ge=0.0,
    )

    carbon_monoxide: float | None = Field(
        default=None,
        ge=0.0,
    )

    nitrogen_dioxide: float | None = Field(
        default=None,
        ge=0.0,
    )

    ozone: float | None = Field(
        default=None,
        ge=0.0,
    )

    european_aqi: float | None = Field(
        default=None,
        ge=0.0,
    )

    us_aqi: float | None = Field(
        default=None,
        ge=0.0,
    )


# ============================================================================
# MICROCLIMATE OBSERVATION
# ============================================================================


class MicroclimateObservationSchema(UrbanHeatBaseModel):
    """Combined weather + air-quality observation."""

    location: LocationSchema

    weather: WeatherDataSchema | None = None

    air_quality: AirQualityDataSchema | None = None

    observed_at: datetime | None = None

    data_source: str = "open_meteo"

    data_quality: str = "unknown"


# ============================================================================
# HEAT INTELLIGENCE
# ============================================================================


class HeatAssessmentSchema(UrbanHeatBaseModel):
    """Heat-zone assessment."""

    score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
    )

    level: str

    temperature_c: float | None = None

    apparent_temperature_c: float | None = None

    relative_humidity_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    heat_index_c: float | None = None

    thermal_comfort: str | None = None

    explanation: str | None = None

    @field_validator("level")
    @classmethod
    def validate_heat_level(cls, value: str) -> str:
        """Validate heat classification."""

        normalized = value.strip().lower()

        allowed = {
            "low",
            "moderate",
            "high",
            "extreme",
        }

        if normalized not in allowed:
            raise ValueError(
                "level must be low, moderate, high, or extreme."
            )

        return normalized


# ============================================================================
# RISK
# ============================================================================


class RiskAssessmentSchema(UrbanHeatBaseModel):
    """Environmental risk assessment."""

    score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
    )

    level: str

    factors: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    explanation: str | None = None

    @field_validator("level")
    @classmethod
    def validate_risk_level(cls, value: str) -> str:
        """Validate risk classification."""

        normalized = value.strip().lower()

        allowed = {
            "low",
            "moderate",
            "high",
            "extreme",
        }

        if normalized not in allowed:
            raise ValueError(
                "Risk level must be low, moderate, high, or extreme."
            )

        return normalized


# ============================================================================
# SPATIAL POINT
# ============================================================================


class SpatialPointSchema(CoordinateSchema):
    """Single spatial grid point."""

    point_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
    )

    distance_from_center_km: float = Field(
        default=0.0,
        ge=0.0,
    )

    weather: WeatherDataSchema | None = None

    air_quality: AirQualityDataSchema | None = None

    heat: HeatAssessmentSchema | None = None

    risk: RiskAssessmentSchema | None = None


# ============================================================================
# HEATMAP RESPONSE
# ============================================================================


class HeatmapResponseSchema(UrbanHeatBaseModel):
    """Normalized heatmap payload."""

    center: CoordinateSchema

    radius_km: float = Field(
        ...,
        gt=0.0,
        le=MAX_RADIUS_KM,
    )

    resolution_km: float = Field(
        ...,
        gt=0.0,
        le=MAX_GRID_RESOLUTION_KM,
    )

    points: list[SpatialPointSchema] = Field(
        default_factory=list,
        max_length=10000,
    )

    generated_at: datetime

    data_source: str = "open_meteo"


# ============================================================================
# FORECAST POINT
# ============================================================================


class ForecastPointSchema(UrbanHeatBaseModel):
    """One normalized forecast timestep."""

    timestamp: datetime

    temperature_c: float | None = None

    apparent_temperature_c: float | None = None

    relative_humidity_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    wind_speed_kmh: float | None = Field(
        default=None,
        ge=0.0,
    )

    precipitation_mm: float | None = Field(
        default=None,
        ge=0.0,
    )

    precipitation_probability_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    heat_level: str | None = None


# ============================================================================
# FORECAST RESPONSE
# ============================================================================


class ForecastResponseSchema(UrbanHeatBaseModel):
    """Forecast response."""

    location: CoordinateSchema

    timezone: str

    forecast_hours: int = Field(
        ...,
        ge=MIN_FORECAST_HOURS,
        le=MAX_FORECAST_HOURS,
    )

    points: list[ForecastPointSchema] = Field(
        default_factory=list,
        max_length=168,
    )

    generated_at: datetime

    data_source: str = "open_meteo"


# ============================================================================
# EXPLANATION / RECOMMENDATION
# ============================================================================


class ExplanationSchema(UrbanHeatBaseModel):
    """Human-readable explanation of environmental conditions."""

    title: str

    summary: str

    factors: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class RecommendationSchema(UrbanHeatBaseModel):
    """Actionable recommendation."""

    title: str

    message: str

    priority: str = "normal"

    category: str = "general"

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str) -> str:
        """Validate recommendation priority."""

        normalized = value.strip().lower()

        allowed = {
            "low",
            "normal",
            "high",
            "critical",
        }

        if normalized not in allowed:
            raise ValueError(
                "priority must be low, normal, high, or critical."
            )

        return normalized


# ============================================================================
# DASHBOARD RESPONSE
# ============================================================================


class DashboardResponseSchema(UrbanHeatBaseModel):
    """High-level dashboard payload."""

    location: LocationSchema

    current_weather: WeatherDataSchema | None = None

    current_air_quality: AirQualityDataSchema | None = None

    heat: HeatAssessmentSchema | None = None

    environmental_risk: RiskAssessmentSchema | None = None

    explanation: ExplanationSchema | None = None

    recommendations: list[RecommendationSchema] = Field(
        default_factory=list,
        max_length=50,
    )

    generated_at: datetime


# ============================================================================
# GENERIC API RESPONSE
# ============================================================================


class APIResponseSchema(UrbanHeatBaseModel):
    """Standard API response envelope."""

    success: bool

    message: str

    data: Any = None

    request_id: str | None = None

    timestamp: datetime


# ============================================================================
# ERROR RESPONSE
# ============================================================================


class APIErrorSchema(UrbanHeatBaseModel):
    """Standardized API error payload."""

    success: bool = False

    error_code: str

    message: str

    details: dict[str, Any] | None = None

    request_id: str | None = None

    timestamp: datetime


# ============================================================================
# HEALTH RESPONSE
# ============================================================================


class HealthResponseSchema(UrbanHeatBaseModel):
    """Backend health response."""

    status: str

    service: str

    version: str

    environment: str

    timestamp: datetime


# ============================================================================
# VALIDATION HELPERS
# ============================================================================


def validate_heat_thresholds() -> None:
    """
    Validate that configured heat thresholds are logically ordered.

    Called by tests/startup validation.
    """

    if not (
        HEAT_LOW_MAX_C
        < HEAT_MODERATE_MAX_C
        < HEAT_HIGH_MAX_C
    ):
        raise ValueError(
            "Heat thresholds must be strictly increasing."
        )


def validate_spatial_configuration() -> None:
    """
    Validate basic spatial schema configuration.
    """

    if MIN_RADIUS_KM >= MAX_RADIUS_KM:
        raise ValueError(
            "MIN_RADIUS_KM must be smaller than MAX_RADIUS_KM."
        )

    if MIN_GRID_RESOLUTION_KM >= MAX_GRID_RESOLUTION_KM:
        raise ValueError(
            "MIN_GRID_RESOLUTION_KM must be smaller than "
            "MAX_GRID_RESOLUTION_KM."
        )


# Validate static configuration as soon as the module loads.
validate_heat_thresholds()
validate_spatial_configuration()


__all__ = [
    "UrbanHeatBaseModel",
    "CoordinateSchema",
    "LocationSchema",
    "GeocodedLocationSchema",
    "GeocodingResultSchema",
    "RadiusQuerySchema",
    "GridQuerySchema",
    "ForecastQuerySchema",
    "WeatherDataSchema",
    "AirQualityDataSchema",
    "MicroclimateObservationSchema",
    "HeatAssessmentSchema",
    "RiskAssessmentSchema",
    "SpatialPointSchema",
    "HeatmapResponseSchema",
    "ForecastPointSchema",
    "ForecastResponseSchema",
    "ExplanationSchema",
    "RecommendationSchema",
    "DashboardResponseSchema",
    "APIResponseSchema",
    "APIErrorSchema",
    "HealthResponseSchema",
    "validate_heat_thresholds",
    "validate_spatial_configuration",
]