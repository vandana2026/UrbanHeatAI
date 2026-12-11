"""Unit tests for the UrbanHeatAI location service."""

import unittest

from backend.location_service import (
    LocationContext,
    LocationPoint,
    LocationService,
    LocationServiceError,
    LocationValidationError,
    get_location_service,
)
from backend.constants import COORDINATE_DECIMAL_PLACES


class TestLocationService(unittest.TestCase):

    def setUp(self):
        self.service = LocationService()

    def test_normalize_coordinates(self):
        point = self.service.normalize(23.1856789, 79.9865432)

        self.assertIsInstance(point, LocationPoint)
        self.assertEqual(
            point.latitude,
            round(23.1856789, COORDINATE_DECIMAL_PLACES),
        )
        self.assertEqual(
            point.longitude,
            round(79.9865432, COORDINATE_DECIMAL_PLACES),
        )

    def test_normalize_accepts_boundary_coordinates(self):
        point = self.service.normalize(90, 180)

        self.assertEqual(point.latitude, 90.0)
        self.assertEqual(point.longitude, 180.0)

    def test_normalize_rejects_invalid_latitude(self):
        for latitude in (-91, 91):
            with self.subTest(latitude=latitude):
                with self.assertRaises(LocationValidationError):
                    self.service.normalize(latitude, 75)

    def test_normalize_rejects_invalid_longitude(self):
        for longitude in (-181, 181):
            with self.subTest(longitude=longitude):
                with self.assertRaises(LocationValidationError):
                    self.service.normalize(23, longitude)

    def test_location_point_validates_coordinates(self):
        point = LocationPoint(23, 79)

        self.assertEqual(point.latitude, 23)
        self.assertEqual(point.longitude, 79)

    def test_location_point_rejects_invalid_latitude(self):
        with self.assertRaises(LocationValidationError):
            LocationPoint(91, 79)

    def test_location_point_rejects_invalid_longitude(self):
        with self.assertRaises(LocationValidationError):
            LocationPoint(23, 181)

    def test_get_context_returns_location_context(self):
        context = self.service.get_context(23.1856789, 79.9865432)

        self.assertIsInstance(context, LocationContext)
        self.assertIsInstance(context.point, LocationPoint)
        self.assertIsInstance(context.is_in_india, bool)

    def test_get_context_identifies_location_inside_india(self):
        context = self.service.get_context(23.18, 79.99)

        self.assertTrue(context.is_in_india)

    def test_get_context_identifies_location_outside_india(self):
        context = self.service.get_context(0, 0)

        self.assertFalse(context.is_in_india)

    def test_is_in_india_for_indian_location(self):
        self.assertTrue(LocationService.is_in_india(23.18, 79.99))

    def test_is_in_india_for_location_outside_bounds(self):
        self.assertFalse(LocationService.is_in_india(0, 0))

    def test_validate_india_location_accepts_indian_coordinates(self):
        point = self.service.validate_india_location(23.18, 79.99)

        self.assertIsInstance(point, LocationPoint)
        self.assertEqual(point.latitude, 23.18)

    def test_validate_india_location_rejects_outside_coordinates(self):
        with self.assertRaisesRegex(
            LocationValidationError,
            "outside the configured India operating bounds",
        ):
            self.service.validate_india_location(0, 0)

    def test_distance_between_same_coordinates_is_zero(self):
        distance = LocationService.distance_km(23, 79, 23, 79)

        self.assertAlmostEqual(distance, 0.0, places=6)

    def test_distance_is_symmetric(self):
        distance_ab = LocationService.distance_km(
            23.18, 79.99, 22.72, 75.86
        )
        distance_ba = LocationService.distance_km(
            22.72, 75.86, 23.18, 79.99
        )

        self.assertAlmostEqual(distance_ab, distance_ba, places=6)

    def test_distance_between_different_locations_is_positive(self):
        distance = LocationService.distance_km(
            23.18, 79.99, 22.72, 75.86
        )

        self.assertGreater(distance, 0)

    def test_distance_rejects_invalid_coordinates(self):
        with self.assertRaises(LocationValidationError):
            LocationService.distance_km(91, 79, 23, 75)

    def test_bounding_box_returns_four_values(self):
        result = LocationService.bounding_box(23, 79, 10)

        self.assertEqual(len(result), 4)

    def test_bounding_box_has_correct_order(self):
        min_lat, max_lat, min_lon, max_lon = (
            LocationService.bounding_box(23, 79, 10)
        )

        self.assertLess(min_lat, max_lat)
        self.assertLess(min_lon, max_lon)

    def test_bounding_box_is_centered_approximately(self):
        min_lat, max_lat, min_lon, max_lon = (
            LocationService.bounding_box(23, 79, 10)
        )

        self.assertAlmostEqual((min_lat + max_lat) / 2, 23)
        self.assertAlmostEqual((min_lon + max_lon) / 2, 79)

    def test_bounding_box_rejects_zero_radius(self):
        with self.assertRaisesRegex(
            LocationValidationError,
            "radius_km must be greater than zero",
        ):
            LocationService.bounding_box(23, 79, 0)

    def test_bounding_box_rejects_negative_radius(self):
        with self.assertRaises(LocationValidationError):
            LocationService.bounding_box(23, 79, -5)

    def test_bounding_box_rejects_invalid_coordinates(self):
        with self.assertRaises(LocationValidationError):
            LocationService.bounding_box(91, 79, 10)

    def test_bounding_box_rejects_radius_near_pole(self):
        with self.assertRaisesRegex(
            LocationValidationError,
            "unstable near the poles",
        ):
            LocationService.bounding_box(90, 79, 10)

    def test_get_location_service_returns_shared_instance(self):
        service_one = get_location_service()
        service_two = get_location_service()

        self.assertIs(service_one, service_two)

    def test_location_service_error_inheritance(self):
        error = LocationValidationError("Invalid coordinates")

        self.assertIsInstance(error, LocationServiceError)


if __name__ == "__main__":
    unittest.main()