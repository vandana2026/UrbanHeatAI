
"""
UrbanHeatAI - Location Service
==============================

Central geographic validation and location-context service.

Responsibilities
----------------
- Validate latitude/longitude.
- Validate India geographic bounds when required.
- Normalize coordinate precision.
- Calculate approximate distance between coordinates.
- Provide a stable internal location representation.

This service does NOT:
- call external APIs,
- perform geocoding,
- render maps,
- generate heat scores.

External geocoding/reverse-geocoding belongs to their dedicated services.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from constants import (
    COORDINATE_DECIMAL_PLACES,
    INDIA_MAX_LATITUDE,
    INDIA_MAX_LONGITUDE,
    INDIA_MIN_LATITUDE,
    INDIA_MIN_LONGITUDE,
    is_valid_latitude,
    is_valid_longitude,
    is_within_india_bounds,
)


class LocationServiceError(Exception):
    """Base exception for location-service failures."""


class LocationValidationError(LocationServiceError):
    """Raised when geographic coordinates are invalid."""


@dataclass(frozen=True, slots=True)
class LocationPoint:
    """Normalized geographic point."""

    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not is_valid_latitude(self.latitude):
            raise LocationValidationError(
                f"Invalid latitude: {self.latitude}"
            )

        if not is_valid_longitude(self.longitude):
            raise LocationValidationError(
                f"Invalid longitude: {self.longitude}"
            )


@dataclass(frozen=True, slots=True)
class LocationContext:
    """Location plus India-boundary information."""

    point: LocationPoint
    is_in_india: bool


class LocationService:
    """
    Central location utility service.

    Geographic calculations use the WGS84-style mean Earth radius for
    practical application-level distance calculations.
    """

    EARTH_RADIUS_KM = 6371.0088

    def normalize(
        self,
        latitude: float,
        longitude: float,
    ) -> LocationPoint:
        """Validate and normalize geographic coordinates."""

        if not is_valid_latitude(latitude):
            raise LocationValidationError(
                f"Latitude must be between -90 and 90. "
                f"Received: {latitude}"
            )

        if not is_valid_longitude(longitude):
            raise LocationValidationError(
                f"Longitude must be between -180 and 180. "
                f"Received: {longitude}"
            )

        normalized_latitude = round(
            float(latitude),
            COORDINATE_DECIMAL_PLACES,
        )

        normalized_longitude = round(
            float(longitude),
            COORDINATE_DECIMAL_PLACES,
        )

        return LocationPoint(
            latitude=normalized_latitude,
            longitude=normalized_longitude,
        )

    def get_context(
        self,
        latitude: float,
        longitude: float,
    ) -> LocationContext:
        """Return normalized coordinates and India-boundary status."""

        point = self.normalize(
            latitude,
            longitude,
        )

        return LocationContext(
            point=point,
            is_in_india=is_within_india_bounds(
                point.latitude,
                point.longitude,
            ),
        )

    def validate_india_location(
        self,
        latitude: float,
        longitude: float,
    ) -> LocationPoint:
        """
        Validate that coordinates fall inside the application's
        India operating bounds.
        """

        point = self.normalize(
            latitude,
            longitude,
        )

        if not self.is_in_india(
            point.latitude,
            point.longitude,
        ):
            raise LocationValidationError(
                "The supplied coordinates are outside the configured "
                "India operating bounds."
            )

        return point

    @staticmethod
    def is_in_india(
        latitude: float,
        longitude: float,
    ) -> bool:
        """Return whether coordinates fall inside configured India bounds."""

        return (
            INDIA_MIN_LATITUDE <= latitude <= INDIA_MAX_LATITUDE
            and INDIA_MIN_LONGITUDE <= longitude <= INDIA_MAX_LONGITUDE
        )

    @classmethod
    def distance_km(
        cls,
        latitude_1: float,
        longitude_1: float,
        latitude_2: float,
        longitude_2: float,
    ) -> float:
        """
        Calculate great-circle distance using the Haversine formula.

        Returns
        -------
        float
            Approximate surface distance in kilometres.
        """

        first = LocationPoint(
            latitude=float(latitude_1),
            longitude=float(longitude_1),
        )

        second = LocationPoint(
            latitude=float(latitude_2),
            longitude=float(longitude_2),
        )

        lat1 = radians(first.latitude)
        lat2 = radians(second.latitude)

        delta_lat = radians(
            second.latitude - first.latitude
        )
        delta_lon = radians(
            second.longitude - first.longitude
        )

        haversine = (
            sin(delta_lat / 2) ** 2
            + cos(lat1)
            * cos(lat2)
            * sin(delta_lon / 2) ** 2
        )

        central_angle = 2 * asin(
            min(1.0, sqrt(haversine))
        )

        return cls.EARTH_RADIUS_KM * central_angle

    @staticmethod
    def bounding_box(
        latitude: float,
        longitude: float,
        radius_km: float,
    ) -> tuple[float, float, float, float]:
        """
        Calculate an approximate geographic bounding box.

        Returns
        -------
        tuple
            (min_latitude, max_latitude, min_longitude, max_longitude)
        """

        point = LocationPoint(
            latitude=float(latitude),
            longitude=float(longitude),
        )

        if radius_km <= 0:
            raise LocationValidationError(
                "radius_km must be greater than zero."
            )

        # Approximate conversion:
        # 1 degree latitude ≈ 111.32 km.
        latitude_delta = radius_km / 111.32

        # Longitude degree length decreases with latitude.
        longitude_scale = cos(
            radians(point.latitude)
        )

        if abs(longitude_scale) < 1e-12:
            raise LocationValidationError(
                "Longitude calculation is unstable near the poles."
            )

        longitude_delta = radius_km / (
            111.32 * longitude_scale
        )

        return (
            point.latitude - latitude_delta,
            point.latitude + latitude_delta,
            point.longitude - longitude_delta,
            point.longitude + longitude_delta,
        )


_default_location_service = LocationService()


def get_location_service() -> LocationService:
    """Return the process-wide location service."""

    return _default_location_service


__all__ = [
    "LocationService",
    "LocationServiceError",
    "LocationValidationError",
    "LocationPoint",
    "LocationContext",
    "get_location_service",
]