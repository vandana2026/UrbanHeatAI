import unittest

from backend.validation_service import ValidationService


class TestValidationService(unittest.TestCase):

    def setUp(self):
        self.validator = ValidationService()

    def test_valid_temperature(self):
        result = self.validator.validate_temperature(35)
        self.assertTrue(result["valid"])
        self.assertEqual(result["temperature_c"], 35.0)

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            self.validator.validate_temperature(100)

    def test_valid_humidity(self):
        result = self.validator.validate_humidity(60)
        self.assertTrue(result["valid"])
        self.assertEqual(result["humidity_percent"], 60.0)

    def test_invalid_humidity(self):
        with self.assertRaises(ValueError):
            self.validator.validate_humidity(120)

    def test_valid_coordinates(self):
        result = self.validator.validate_coordinates(23.17, 79.95)
        self.assertTrue(result["valid"])
        self.assertEqual(result["latitude"], 23.17)
        self.assertEqual(result["longitude"], 79.95)

    def test_invalid_latitude(self):
        with self.assertRaises(ValueError):
            self.validator.validate_coordinates(100, 79.95)

    def test_invalid_longitude(self):
        with self.assertRaises(ValueError):
            self.validator.validate_coordinates(23.17, 200)

    def test_valid_risk_level(self):
        result = self.validator.validate_risk_level(" high ")
        self.assertTrue(result["valid"])
        self.assertEqual(result["risk_level"], "HIGH")

    def test_invalid_risk_level(self):
        with self.assertRaises(ValueError):
            self.validator.validate_risk_level("DANGEROUS")

    def test_valid_weather_record(self):
        record = {
            "temperature_c": 35,
            "humidity_percent": 60,
            "latitude": 23.17,
            "longitude": 79.95,
        }

        result = self.validator.validate_weather_record(record)

        self.assertTrue(result["valid"])
        self.assertEqual(result["temperature_c"], 35.0)
        self.assertEqual(result["humidity_percent"], 60.0)

    def test_invalid_weather_record(self):
        record = {
            "temperature_c": 100,
            "humidity_percent": 60,
            "latitude": 23.17,
            "longitude": 79.95,
        }

        with self.assertRaises(ValueError):
            self.validator.validate_weather_record(record)


if __name__ == "__main__":
    unittest.main()