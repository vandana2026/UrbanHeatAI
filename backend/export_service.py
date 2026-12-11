"""JSON and CSV export service for UrbanHeatAI."""

import csv
import json
from io import StringIO
from typing import Any


class ExportService:
    """Export structured heat-analysis reports to JSON and CSV."""

    def export_json(self, report: Any) -> str:
        """Convert a dictionary or list of records into formatted JSON."""

        if not isinstance(report, (dict, list)):
            raise ValueError("Report must be a dictionary or list.")

        return json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str,
        )

    def export_csv(self, report: Any) -> str:
        """Convert a report dictionary or list of records into CSV."""

        if isinstance(report, dict):
            records = [report]
        elif isinstance(report, list):
            records = report
        else:
            raise ValueError("Report must be a dictionary or list.")

        if not records:
            raise ValueError("Report list cannot be empty.")

        if not all(isinstance(record, dict) for record in records):
            raise ValueError("Every report record must be a dictionary.")

        if not any(records):
            raise ValueError("Report records cannot all be empty.")

        # Collect every column, including keys missing from some records.
        fieldnames: list[str] = []
        for record in records:
            for key in record:
                if not isinstance(key, str):
                    raise ValueError("All report field names must be strings.")
                if key not in fieldnames:
                    fieldnames.append(key)

        if not fieldnames:
            raise ValueError("Report records must contain fields.")

        output = StringIO(newline="")
        writer = csv.DictWriter(
            output,
            fieldnames=fieldnames,
            extrasaction="raise",
        )

        writer.writeheader()

        for record in records:
            row = {
                key: (
                    json.dumps(value, ensure_ascii=False, default=str)
                    if isinstance(value, (dict, list))
                    else value
                )
                for key, value in record.items()
            }
            writer.writerow(row)

        return output.getvalue()