import csv
import json
import unittest
from io import StringIO

from backend.export_service import ExportService


class TestExportService(unittest.TestCase):

    def setUp(self):
        self.service = ExportService()

    # ---------------- JSON TESTS ----------------

    def test_export_json_dictionary(self):
        report = {
            "city": "Gwalior",
            "temperature_c": 38,
        }

        result = self.service.export_json(report)
        data = json.loads(result)

        self.assertEqual(data["city"], "Gwalior")
        self.assertEqual(data["temperature_c"], 38)

    def test_export_json_list(self):
        report = [
            {"city": "Gwalior", "temperature_c": 38},
            {"city": "Indore", "temperature_c": 35},
        ]

        result = self.service.export_json(report)
        data = json.loads(result)

        self.assertEqual(len(data), 2)
        self.assertEqual(data[1]["city"], "Indore")

    def test_export_json_unicode(self):
        report = {"city": "ग्वालियर"}

        result = self.service.export_json(report)

        self.assertIn("ग्वालियर", result)

    def test_export_json_nested_data(self):
        report = {
            "city": "Gwalior",
            "weather": {"humidity": 45},
        }

        result = self.service.export_json(report)
        data = json.loads(result)

        self.assertEqual(data["weather"]["humidity"], 45)

    def test_export_json_invalid_input(self):
        with self.assertRaises(ValueError):
            self.service.export_json("invalid report")

    def test_export_json_number_input(self):
        with self.assertRaises(ValueError):
            self.service.export_json(123)

    # ---------------- CSV TESTS ----------------

    def test_export_csv_dictionary(self):
        report = {
            "city": "Gwalior",
            "temperature_c": 38,
        }

        result = self.service.export_csv(report)
        rows = list(csv.DictReader(StringIO(result)))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["city"], "Gwalior")
        self.assertEqual(rows[0]["temperature_c"], "38")

    def test_export_csv_multiple_records(self):
        report = [
            {"city": "Gwalior", "temperature_c": 38},
            {"city": "Indore", "humidity_percent": 45},
        ]

        result = self.service.export_csv(report)
        rows = list(csv.DictReader(StringIO(result)))

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["city"], "Gwalior")
        self.assertEqual(rows[1]["city"], "Indore")

        # Columns from both records should be included.
        self.assertIn("temperature_c", rows[1])
        self.assertIn("humidity_percent", rows[0])

    def test_export_csv_nested_data(self):
        report = {
            "city": "Gwalior",
            "weather": {"humidity": 45},
        }

        result = self.service.export_csv(report)
        rows = list(csv.DictReader(StringIO(result)))

        weather = json.loads(rows[0]["weather"])

        self.assertEqual(weather["humidity"], 45)

    def test_export_csv_unicode(self):
        report = {"city": "ग्वालियर"}

        result = self.service.export_csv(report)
        rows = list(csv.DictReader(StringIO(result)))

        self.assertEqual(rows[0]["city"], "ग्वालियर")

    def test_export_csv_empty_list(self):
        with self.assertRaises(ValueError):
            self.service.export_csv([])

    def test_export_csv_invalid_input(self):
        with self.assertRaises(ValueError):
            self.service.export_csv("invalid report")

    def test_export_csv_non_dictionary_record(self):
        with self.assertRaises(ValueError):
            self.service.export_csv([{"city": "Gwalior"}, "invalid"])

    def test_export_csv_empty_records(self):
        with self.assertRaises(ValueError):
            self.service.export_csv([{}, {}])

    def test_export_csv_empty_dictionary(self):
        with self.assertRaises(ValueError):
            self.service.export_csv({})

    def test_export_csv_non_string_field_name(self):
        with self.assertRaises(ValueError):
            self.service.export_csv({123: "invalid field"})

    def test_export_csv_list_value(self):
        report = {
            "city": "Gwalior",
            "temperatures": [35, 36, 38],
        }

        result = self.service.export_csv(report)
        rows = list(csv.DictReader(StringIO(result)))

        temperatures = json.loads(rows[0]["temperatures"])

        self.assertEqual(temperatures, [35, 36, 38])


if __name__ == "__main__":
    unittest.main()