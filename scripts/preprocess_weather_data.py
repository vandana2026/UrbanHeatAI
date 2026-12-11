"""Validate and prepare the saved 2025 UrbanHeatAI weather dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_PATH = PROJECT_ROOT / "data" / "raw" / "urbanheat_weather_2025.csv"
DEFAULT_PROCESSED_PATH = (
    PROJECT_ROOT / "data" / "processed" / "urbanheat_weather_2025_processed.csv"
)
DEFAULT_REPORT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "preprocessing_report.json"
)

IDENTIFIER_COLUMNS = (
    "city",
    "latitude",
    "longitude",
    "timestamp",
    "timezone",
)
WEATHER_FEATURES = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "wind_speed_10m",
    "precipitation",
    "shortwave_radiation",
    "direct_radiation",
)
DERIVED_FEATURES = ("hour", "month", "day_of_year")
REQUIRED_COLUMNS = (*IDENTIFIER_COLUMNS, *WEATHER_FEATURES)
OUTPUT_COLUMNS = (*IDENTIFIER_COLUMNS, *WEATHER_FEATURES, *DERIVED_FEATURES)
EXPECTED_CITIES = (
    "Satna",
    "Delhi",
    "Mumbai",
    "Bengaluru",
    "Ahmedabad",
    "Hyderabad",
    "Kolkata",
    "Chennai",
    "Jaipur",
    "Bhopal",
)
EXPECTED_TIMEZONE = "Asia/Kolkata"
LOCAL_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name=EXPECTED_TIMEZONE)
EXPECTED_START = datetime(2025, 1, 1, 0, 0)
EXPECTED_END = datetime(2025, 12, 31, 23, 0)
EXPECTED_HOURS_PER_CITY = 365 * 24
EXPECTED_TOTAL_RECORDS = len(EXPECTED_CITIES) * EXPECTED_HOURS_PER_CITY

# These are broad physical-plausibility bounds, not outlier filters. Values
# outside them are reported and retained; unusual but plausible weather is kept.
PHYSICAL_BOUNDS = {
    "latitude": (-90.0, 90.0),
    "longitude": (-180.0, 180.0),
    "temperature_2m": (-90.0, 60.0),
    "relative_humidity_2m": (0.0, 100.0),
    "apparent_temperature": (-90.0, 70.0),
    "wind_speed_10m": (0.0, 300.0),
    "precipitation": (0.0, 1000.0),
    "shortwave_radiation": (0.0, 2000.0),
    "direct_radiation": (0.0, 2000.0),
}
SUSPICIOUS_RULES = {
    "wind_speed_10m": {
        "upper_bound": 100.0,
        "reason": "Hourly wind speed above 100 km/h is unusually high; retain and review.",
    },
    "precipitation": {
        "upper_bound": 200.0,
        "reason": "Hourly precipitation above 200 mm is unusually high; retain and review.",
    },
    "shortwave_radiation": {
        "upper_bound": 1400.0,
        "reason": "Hourly shortwave radiation above 1400 W/m² is unusually high; retain and review.",
    },
    "direct_radiation": {
        "upper_bound": 1400.0,
        "reason": "Hourly direct radiation above 1400 W/m² is unusually high; retain and review.",
    },
}
MAX_ISSUE_EXAMPLES = 20
LOGGER = logging.getLogger("urbanheat.preprocess")


class DatasetError(ValueError):
    """Raised when an input dataset cannot be safely processed."""


def _read_number(
    value: str | None,
    *,
    column: str,
    line_number: int,
    issues: dict[str, int],
    examples: list[dict[str, Any]],
    suspicious_counts: dict[str, int],
    suspicious_examples: list[dict[str, Any]],
) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        issues[column] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": column,
                "value": value,
                "issue": "not_numeric",
            })
        return None
    if not math.isfinite(number):
        issues[column] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": column,
                "value": value,
                "issue": "not_finite",
            })
        return None
    lower, upper = PHYSICAL_BOUNDS[column]
    if not lower <= number <= upper:
        issues[column] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": column,
                "value": value,
                "issue": "outside_broad_physical_bounds",
                "allowed_range": [lower, upper],
            })
    suspicious_rule = SUSPICIOUS_RULES.get(column)
    if suspicious_rule and number > suspicious_rule["upper_bound"]:
        suspicious_counts[column] += 1
        if len(suspicious_examples) < MAX_ISSUE_EXAMPLES:
            suspicious_examples.append({
                "line_number": line_number,
                "column": column,
                "value": number,
                "issue": "unusually_high_but_retained",
                "rule": suspicious_rule["reason"],
            })
    return number


def _parse_timestamp(
    value: str | None,
    timezone_name: str | None,
    *,
    line_number: int,
    issues: dict[str, int],
    examples: list[dict[str, Any]],
) -> datetime | None:
    if not value:
        issues["timestamp"] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": "timestamp",
                "value": value,
                "issue": "missing_timestamp",
            })
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        issues["timestamp"] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": "timestamp",
                "value": value,
                "issue": "invalid_iso_timestamp",
            })
        return None

    if not timezone_name:
        issues["timezone"] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": "timezone",
                "value": timezone_name,
                "issue": "missing_timezone",
            })
        return None

    if timezone_name != EXPECTED_TIMEZONE:
        issues["timezone"] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({
                "line_number": line_number,
                "column": "timezone",
                "value": timezone_name,
                "issue": "unexpected_timezone",
                "expected_value": EXPECTED_TIMEZONE,
            })
        return None

    if parsed.tzinfo is None:
        # Asia/Kolkata has a fixed +05:30 offset; attach it without shifting
        # source local wall-clock timestamps or requiring OS timezone data.
        return parsed.replace(tzinfo=LOCAL_TIMEZONE)
    return parsed.astimezone(LOCAL_TIMEZONE)


def _atomic_write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            "w",
            newline="",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            writer = csv.DictWriter(temporary_file, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _atomic_write_json(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(report, temporary_file, indent=2, ensure_ascii=False)
            temporary_file.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_hourly_continuity(
    timestamps_by_city: dict[str, list[datetime]],
) -> dict[str, dict[str, Any]]:
    expected_count = int((EXPECTED_END - EXPECTED_START).total_seconds() // 3600) + 1
    expected_timezone = LOCAL_TIMEZONE
    per_city: dict[str, dict[str, Any]] = {}
    expected_set = {
        (EXPECTED_START + timedelta(hours=index)).replace(tzinfo=expected_timezone)
        for index in range(expected_count)
    }

    for city in EXPECTED_CITIES:
        timestamps = timestamps_by_city.get(city, [])
        unique_timestamps = set(timestamps)
        missing_hours = len(expected_set - unique_timestamps)
        outside_period = sorted(
            timestamp.isoformat(timespec="minutes")
            for timestamp in unique_timestamps
            if timestamp < EXPECTED_START.replace(tzinfo=expected_timezone)
            or timestamp > EXPECTED_END.replace(tzinfo=expected_timezone)
        )
        per_city[city] = {
            "row_count": len(timestamps),
            "unique_timestamp_count": len(unique_timestamps),
            "expected_row_count": EXPECTED_HOURS_PER_CITY,
            "observed_start": (
                min(timestamps).isoformat(timespec="minutes") if timestamps else None
            ),
            "observed_end": (
                max(timestamps).isoformat(timespec="minutes") if timestamps else None
            ),
            "expected_start_local": EXPECTED_START.isoformat(timespec="minutes"),
            "expected_end_local": EXPECTED_END.isoformat(timespec="minutes"),
            "missing_expected_hours": missing_hours,
            "timestamps_outside_expected_period": outside_period[:MAX_ISSUE_EXAMPLES],
            "hourly_continuous": (
                len(timestamps) == EXPECTED_HOURS_PER_CITY
                and len(unique_timestamps) == EXPECTED_HOURS_PER_CITY
                and missing_hours == 0
                and not outside_period
            ),
        }
    return per_city


def _load_processed_output(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", newline="", encoding="utf-8") as processed_file:
        reader = csv.DictReader(processed_file)
        columns = list(reader.fieldnames or [])
        if tuple(columns) != OUTPUT_COLUMNS:
            raise DatasetError("Processed CSV header does not match the output schema.")
        rows = list(reader)
    return columns, rows


def preprocess(
    input_path: Path = DEFAULT_RAW_PATH,
    output_path: Path = DEFAULT_PROCESSED_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> dict[str, Any]:
    input_path = input_path.resolve()
    output_path = output_path.resolve()
    report_path = report_path.resolve()
    if not input_path.is_file():
        raise DatasetError(f"Raw dataset does not exist: {input_path}")
    if input_path == output_path or input_path == report_path:
        raise DatasetError("Output paths must not overwrite the raw input dataset.")
    if output_path == report_path:
        raise DatasetError("Processed CSV and JSON report paths must be different.")

    raw_hash_before = _sha256(input_path)
    with input_path.open("r", newline="", encoding="utf-8-sig") as raw_file:
        reader = csv.DictReader(raw_file)
        input_columns = list(reader.fieldnames or [])
        if len(input_columns) != len(set(input_columns)):
            raise DatasetError("Raw dataset contains duplicate column names.")
        missing_columns = sorted(set(REQUIRED_COLUMNS) - set(input_columns))
        if missing_columns:
            raise DatasetError(
                f"Raw dataset is missing required columns: {', '.join(missing_columns)}"
            )

        rows: list[dict[str, Any]] = []
        missing_counts: Counter[str] = Counter()
        invalid_counts: Counter[str] = Counter()
        issue_examples: list[dict[str, Any]] = []
        suspicious_counts: Counter[str] = Counter()
        suspicious_examples: list[dict[str, Any]] = []
        duplicates: Counter[tuple[str, str]] = Counter()
        timestamps_by_city: dict[str, list[datetime]] = defaultdict(list)
        city_counts: Counter[str] = Counter()
        city_coordinates: dict[str, tuple[float | None, float | None]] = {}
        city_timezones: dict[str, set[str]] = defaultdict(set)
        unknown_cities: set[str] = set()

        for line_number, raw_row in enumerate(reader, start=2):
            row = {column: raw_row.get(column, "") or "" for column in REQUIRED_COLUMNS}
            city = row["city"]
            if not city:
                invalid_counts["city"] += 1
                if len(issue_examples) < MAX_ISSUE_EXAMPLES:
                    issue_examples.append({
                        "line_number": line_number,
                        "column": "city",
                        "value": row["city"],
                        "issue": "missing_city",
                    })
            elif city not in EXPECTED_CITIES:
                unknown_cities.add(city)

            city_counts[city] += 1
            for column in REQUIRED_COLUMNS:
                if row[column] == "":
                    missing_counts[column] += 1

            numeric_values: dict[str, float | None] = {}
            for column in ("latitude", "longitude", *WEATHER_FEATURES):
                numeric_values[column] = _read_number(
                    row[column],
                    column=column,
                    line_number=line_number,
                    issues=invalid_counts,
                    examples=issue_examples,
                    suspicious_counts=suspicious_counts,
                    suspicious_examples=suspicious_examples,
                )

            coordinates = (
                numeric_values["latitude"],
                numeric_values["longitude"],
            )
            if city:
                previous_coordinates = city_coordinates.setdefault(city, coordinates)
                if coordinates != previous_coordinates:
                    invalid_counts["city_coordinates"] += 1
                    if len(issue_examples) < MAX_ISSUE_EXAMPLES:
                        issue_examples.append({
                            "line_number": line_number,
                            "column": "latitude/longitude",
                            "city": city,
                            "value": list(coordinates),
                            "expected_value": list(previous_coordinates),
                            "issue": "inconsistent_coordinates_for_city",
                        })
                city_timezones[city].add(row["timezone"])

            parsed_timestamp = _parse_timestamp(
                row["timestamp"],
                row["timezone"],
                line_number=line_number,
                issues=invalid_counts,
                examples=issue_examples,
            )
            if parsed_timestamp is not None:
                if parsed_timestamp.minute != 0 or parsed_timestamp.second != 0:
                    invalid_counts["timestamp"] += 1
                    if len(issue_examples) < MAX_ISSUE_EXAMPLES:
                        issue_examples.append({
                            "line_number": line_number,
                            "column": "timestamp",
                            "value": row["timestamp"],
                            "issue": "not_on_hour_boundary",
                        })
                if city:
                    timestamps_by_city[city].append(parsed_timestamp)

            if parsed_timestamp is None:
                row.update({feature: "" for feature in DERIVED_FEATURES})
            else:
                row.update({
                    "hour": parsed_timestamp.hour,
                    "month": parsed_timestamp.month,
                    "day_of_year": parsed_timestamp.timetuple().tm_yday,
                })
            rows.append(row)

            duplicate_key = (city, row["timestamp"])
            duplicates[duplicate_key] += 1

    duplicate_count = sum(count - 1 for count in duplicates.values() if count > 1)
    per_city = _check_hourly_continuity(timestamps_by_city)
    task3_report_path = input_path.parent / "dataset_validation_report.json"
    task3_report_comparison: dict[str, Any] = {
        "report_path": str(task3_report_path),
        "available": task3_report_path.is_file(),
        "matches_raw_csv": None,
        "checks": {},
    }
    if task3_report_path.is_file():
        try:
            task3_report = json.loads(task3_report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DatasetError(
                f"Could not read Task 3 validation report {task3_report_path}: {exc}"
            ) from exc
        task3_city_counts = {
            city: details.get("record_count")
            for city, details in task3_report.get("per_city", {}).items()
        }
        task3_missing = task3_report.get("missing_values_per_column", {})
        checks = {
            "row_count": task3_report.get("total_record_count") == len(rows),
            "city_record_counts": all(
                task3_city_counts.get(city) == city_counts.get(city, 0)
                for city in EXPECTED_CITIES
            ),
            "duplicate_count": (
                task3_report.get("duplicate_city_timestamp_combinations")
                == duplicate_count
            ),
            "missing_value_counts": all(
                task3_missing.get(column) == missing_counts[column]
                for column in REQUIRED_COLUMNS
            ),
            "period": (
                task3_report.get("requested_period", {}).get("start_date")
                == EXPECTED_START.date().isoformat()
                and task3_report.get("requested_period", {}).get("end_date")
                == EXPECTED_END.date().isoformat()
            ),
        }
        task3_report_comparison["checks"] = checks
        task3_report_comparison["matches_raw_csv"] = all(checks.values())

    raw_quality_issues = {
        "missing_values_per_column": {
            column: missing_counts[column] for column in REQUIRED_COLUMNS
        },
        "invalid_values_per_column": dict(sorted(invalid_counts.items())),
        "suspicious_values_per_column": dict(sorted(suspicious_counts.items())),
        "suspicious_value_examples": suspicious_examples,
        "duplicate_city_timestamp_combinations": duplicate_count,
        "unknown_cities": sorted(unknown_cities),
        "city_timezones": {
            city: sorted(zones) for city, zones in sorted(city_timezones.items())
        },
        "examples_limited_to": MAX_ISSUE_EXAMPLES,
        "examples": issue_examples,
    }

    _atomic_write_csv(output_path, rows)
    output_columns, processed_rows = _load_processed_output(output_path)
    output_missing = {
        column: sum(row.get(column, "") == "" for row in processed_rows)
        for column in output_columns
    }
    output_city_counts = Counter(row.get("city", "") for row in processed_rows)
    output_duplicates = Counter(
        (row.get("city", ""), row.get("timestamp", ""))
        for row in processed_rows
    )
    output_duplicate_count = sum(
        count - 1 for count in output_duplicates.values() if count > 1
    )

    raw_hash_after = _sha256(input_path)
    if raw_hash_after != raw_hash_before:
        raise DatasetError("Raw dataset changed during preprocessing.")

    report = {
        "pipeline": {
            "name": "UrbanHeatAI weather data preprocessing",
            "version": 1,
            "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "files": {
            "raw": str(input_path),
            "task3_validation_report": str(task3_report_path),
            "processed": str(output_path),
            "report": str(report_path),
            "raw_sha256_before": raw_hash_before,
            "raw_sha256_after": raw_hash_after,
            "raw_unchanged": raw_hash_before == raw_hash_after,
        },
        "dataset_period": {
            "expected_start_local": EXPECTED_START.isoformat(timespec="minutes"),
            "expected_end_local": EXPECTED_END.isoformat(timespec="minutes"),
            "expected_timezone": EXPECTED_TIMEZONE,
            "timestamp_semantics": (
                "Source timestamps are naive local wall-clock times. Their declared "
                "IANA timezone is attached for validation and feature derivation; "
                "timestamps are not converted to UTC or shifted."
            ),
        },
        "row_counts": {
            "input": len(rows),
            "output": len(processed_rows),
            "removed": len(rows) - len(processed_rows),
            "source_observation_values_changed": 0,
            "derived_feature_columns_added": len(DERIVED_FEATURES),
            "expected_input": EXPECTED_TOTAL_RECORDS,
            "expected_output": EXPECTED_TOTAL_RECORDS,
        },
        "columns": {
            "input": input_columns,
            "output": output_columns,
            "input_columns_not_used_in_output": sorted(
                set(input_columns) - set(REQUIRED_COLUMNS)
            ),
            "retained_identifiers": list(IDENTIFIER_COLUMNS),
            "retained_weather_features": list(WEATHER_FEATURES),
            "derived_features": {
                "hour": "Local hour of day (0-23), derived from timestamp and row timezone.",
                "month": "Local calendar month (1-12), derived from timestamp and row timezone.",
                "day_of_year": "Local ordinal day in year (1-365/366), derived from timestamp and row timezone.",
            },
        },
        "data_types": {
            "city": "string",
            "latitude": "float",
            "longitude": "float",
            "timestamp": "ISO 8601 local wall-clock datetime string",
            "timezone": "IANA timezone string",
            **{feature: "float or missing" for feature in WEATHER_FEATURES},
            "hour": "integer or missing",
            "month": "integer or missing",
            "day_of_year": "integer or missing",
        },
        "missing_values": {
            "input": {
                column: raw_quality_issues["missing_values_per_column"][column]
                for column in REQUIRED_COLUMNS
            },
            "output": output_missing,
        },
        "duplicate_counts": {
            "input": duplicate_count,
            "output": output_duplicate_count,
            "handling": "Duplicates are reported and retained; no rows are silently removed.",
        },
        "task3_validation_report_comparison": task3_report_comparison,
        "invalid_value_checks": {
            **raw_quality_issues,
            "broad_physical_bounds": {
                column: list(bounds) for column, bounds in PHYSICAL_BOUNDS.items()
            },
            "suspicious_value_rules": SUSPICIOUS_RULES,
            "handling": (
                "Numeric source text is preserved verbatim in the processed CSV. "
                "Non-numeric/non-finite values are recorded as invalid and retained "
                "verbatim. Values outside broad physical bounds or above suspicious "
                "review thresholds are recorded and retained, not clipped, imputed, "
                "or removed."
            ),
        },
        "per_city": {
            city: {
                **per_city[city],
                "input_row_count": city_counts.get(city, 0),
                "output_row_count": output_city_counts.get(city, 0),
            }
            for city in EXPECTED_CITIES
        },
        "unexpected_city_values": sorted(unknown_cities),
        "row_changes": {
            "removed_rows": 0,
            "changed_source_observation_values": 0,
            "changed_source_identifiers": 0,
            "duplicate_removal_policy": "No deduplication performed; duplicates remain visible for review.",
            "missing_value_strategy": "No imputation; missing values remain missing.",
            "derived_columns_added": list(DERIVED_FEATURES),
        },
        "prediction_target": {
            "defined": False,
            "target_column": None,
            "issue": (
                "The inspected project describes itself as rule-based and explicitly "
                "states there is no ML model; no prediction target is defined. "
                "No target column was guessed or created."
            ),
            "leakage_note": (
                "Only same-row calendar features are derived. No target, lag, rolling, "
                "or future-weather feature is created. For any future-ahead prediction, "
                "weather inputs must be shifted to the prediction time and validated "
                "against the agreed target before model training."
            ),
        },
        "limitations": [
            "This pipeline validates and formats the observation dataset; it does not train or evaluate a model.",
            "The project prediction target and forecast horizon remain undefined.",
            "Broad physical bounds flag impossible-looking values but do not determine statistical outliers.",
        ],
        "output_checks": {
            "csv_reopened_and_parsed": True,
            "report_output_rows_match_csv": len(processed_rows) == len(rows),
            "output_city_counts_match_input": output_city_counts == city_counts,
            "input_and_output_rows_match": len(processed_rows) == len(rows),
            "raw_dataset_unchanged": raw_hash_before == raw_hash_after,
            "all_expected_cities_present": all(
                output_city_counts.get(city, 0) > 0 for city in EXPECTED_CITIES
            ),
            "expected_total_record_count": len(processed_rows) == EXPECTED_TOTAL_RECORDS,
            "complete_expected_hourly_coverage": all(
                per_city[city]["hourly_continuous"] for city in EXPECTED_CITIES
            ),
            "suspicious_values_retained": True,
        },
    }
    _atomic_write_json(report_path, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_RAW_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_PROCESSED_PATH)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        report = preprocess(args.input, args.output, args.report)
    except (DatasetError, OSError, csv.Error) as exc:
        LOGGER.error("Preprocessing failed: %s", exc)
        return 2

    LOGGER.info(
        "Processed %s input rows into %s output rows across %s expected cities.",
        report["row_counts"]["input"],
        report["row_counts"]["output"],
        len(EXPECTED_CITIES),
    )
    LOGGER.info("Processed CSV: %s", args.output.resolve())
    LOGGER.info("Report: %s", args.report.resolve())
    if (
        report["output_checks"]["expected_total_record_count"]
        and report["output_checks"]["complete_expected_hourly_coverage"]
        and report["invalid_value_checks"]["duplicate_city_timestamp_combinations"] == 0
        and not any(report["invalid_value_checks"]["invalid_values_per_column"].values())
    ):
        LOGGER.info("Dataset validation and preprocessing checks passed.")
        return 0

    LOGGER.warning(
        "Output was preserved with reported data-quality issues; review %s.",
        args.report.resolve(),
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
