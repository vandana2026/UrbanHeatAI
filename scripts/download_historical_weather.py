"""Download and validate Open-Meteo historical hourly weather for India."""

from __future__ import annotations

import csv
import json
import logging
import math
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIRECTORY = PROJECT_ROOT / "data" / "raw"
CSV_PATH = OUTPUT_DIRECTORY / "urbanheat_weather_2025.csv"
REPORT_PATH = OUTPUT_DIRECTORY / "dataset_validation_report.json"

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
START_DATE = date(2025, 1, 1)
END_DATE = date(2025, 12, 31)
TIMEZONE = "Asia/Kolkata"
UTC_OFFSET_SECONDS = 19_800
MAX_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRYABLE_ERRORS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
)

HOURLY_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "wind_speed_10m",
    "precipitation",
    "shortwave_radiation",
    "direct_radiation",
)

# Coordinates are Open-Meteo geocoding API results for the named Indian cities.
CITIES = (
    {"city": "Satna", "latitude": 24.57726, "longitude": 80.82719, "timezone": TIMEZONE},
    {"city": "Delhi", "latitude": 28.65195, "longitude": 77.23149, "timezone": TIMEZONE},
    {"city": "Mumbai", "latitude": 19.07283, "longitude": 72.88261, "timezone": TIMEZONE},
    {"city": "Bengaluru", "latitude": 12.97194, "longitude": 77.59369, "timezone": TIMEZONE},
    {"city": "Ahmedabad", "latitude": 23.02579, "longitude": 72.58727, "timezone": TIMEZONE},
    {"city": "Hyderabad", "latitude": 17.38405, "longitude": 78.45636, "timezone": TIMEZONE},
    {"city": "Kolkata", "latitude": 22.56263, "longitude": 88.36304, "timezone": TIMEZONE},
    {"city": "Chennai", "latitude": 13.08784, "longitude": 80.27847, "timezone": TIMEZONE},
    {"city": "Jaipur", "latitude": 26.91962, "longitude": 75.78781, "timezone": TIMEZONE},
    {"city": "Bhopal", "latitude": 23.25469, "longitude": 77.40289, "timezone": TIMEZONE},
)

CSV_COLUMNS = (
    "city",
    "latitude",
    "longitude",
    "timezone",
    "timestamp",
    *HOURLY_VARIABLES,
)
EXPECTED_HOURS_PER_CITY = (
    datetime.combine(END_DATE + timedelta(days=1), datetime.min.time())
    - datetime.combine(START_DATE, datetime.min.time())
).days * 24
EXPECTED_TOTAL_RECORDS = EXPECTED_HOURS_PER_CITY * len(CITIES)
EXPECTED_TIMESTAMPS = tuple(
    (datetime.combine(START_DATE, datetime.min.time()) + timedelta(hours=hour)).isoformat(
        timespec="minutes"
    )
    for hour in range(EXPECTED_HOURS_PER_CITY)
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
LOGGER = logging.getLogger("urbanheat.dataset")


def _request_json(
    client: httpx.Client,
    url: str,
    params: dict[str, Any],
    city_name: str,
) -> dict[str, Any]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.get(url, params=params)
            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_ATTEMPTS
            ):
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(max(float(retry_after), 0), 30) if retry_after else 2 ** (attempt - 1)
                except ValueError:
                    delay = 2 ** (attempt - 1)
                LOGGER.warning(
                    "%s: HTTP %s; retrying attempt %s/%s in %.1f seconds",
                    city_name,
                    response.status_code,
                    attempt + 1,
                    MAX_ATTEMPTS,
                    delay,
                )
                time.sleep(delay)
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("API response root must be a JSON object.")
            return payload
        except RETRYABLE_ERRORS as exc:
            if attempt == MAX_ATTEMPTS:
                raise RuntimeError(
                    f"{type(exc).__name__} after {MAX_ATTEMPTS} attempts: {exc}"
                ) from exc
            delay = 2 ** (attempt - 1)
            LOGGER.warning(
                "%s: %s; retrying attempt %s/%s in %s seconds",
                city_name,
                type(exc).__name__,
                attempt + 1,
                MAX_ATTEMPTS,
                delay,
            )
            time.sleep(delay)
        except httpx.HTTPStatusError as exc:
            if (
                exc.response.status_code not in RETRYABLE_STATUS_CODES
                or attempt == MAX_ATTEMPTS
            ):
                raise RuntimeError(
                    f"HTTP {exc.response.status_code} after {attempt} attempt(s)."
                ) from exc
        except (json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError(f"Invalid JSON response: {exc}") from exc

    raise RuntimeError(f"Request failed after {MAX_ATTEMPTS} attempts.")


def _validate_city_payload(
    payload: dict[str, Any],
    city: dict[str, Any],
) -> list[dict[str, Any]]:
    if payload.get("timezone") != city["timezone"]:
        raise ValueError(
            f"Expected timezone {city['timezone']!r}; got {payload.get('timezone')!r}."
        )
    if payload.get("utc_offset_seconds") != UTC_OFFSET_SECONDS:
        raise ValueError(
            "API UTC offset does not match Asia/Kolkata (+05:30)."
        )

    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise ValueError("Response is missing the hourly object.")

    times = hourly.get("time")
    if not isinstance(times, list):
        raise ValueError("Response hourly.time must be an array.")

    arrays: dict[str, list[Any]] = {}
    for variable in HOURLY_VARIABLES:
        values = hourly.get(variable)
        if not isinstance(values, list):
            raise ValueError(f"Response is missing hourly variable {variable!r}.")
        if len(values) != len(times):
            raise ValueError(
                f"Hourly array length mismatch for {variable}: "
                f"{len(values)} values for {len(times)} timestamps."
            )
        arrays[variable] = values

    rows: list[dict[str, Any]] = []
    for index, timestamp in enumerate(times):
        if not isinstance(timestamp, str):
            raise ValueError(f"Timestamp at position {index} is not text.")
        try:
            parsed_timestamp = datetime.fromisoformat(timestamp)
        except ValueError as exc:
            raise ValueError(
                f"Invalid timestamp at position {index}: {timestamp!r}."
            ) from exc
        if parsed_timestamp.tzinfo is not None:
            raise ValueError(
                "API returned an offset timestamp despite the requested local timezone."
            )

        row: dict[str, Any] = {
            "city": city["city"],
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "timezone": city["timezone"],
            "timestamp": timestamp,
        }
        for variable, values in arrays.items():
            value = values[index]
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"Non-numeric source value for {variable} at {timestamp}."
                )
            row[variable] = value
        rows.append(row)

    if not rows:
        raise ValueError("API returned no hourly records.")
    return rows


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
            writer = csv.DictWriter(temporary_file, fieldnames=CSV_COLUMNS)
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


def _load_saved_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
            raise ValueError("Saved CSV header does not match the declared schema.")
        rows = list(reader)

    for row_number, row in enumerate(rows, start=2):
        try:
            datetime.fromisoformat(row["timestamp"])
            float(row["latitude"])
            float(row["longitude"])
            for variable in HOURLY_VARIABLES:
                if row[variable] != "":
                    value = float(row[variable])
                    if not math.isfinite(value):
                        raise ValueError("non-finite numeric value")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Saved CSV contains an invalid value on row {row_number}: {exc}"
            ) from exc
    return rows


def _build_validation_report(
    rows: list[dict[str, Any]],
    failed_cities: dict[str, str],
    saved_csv_rows: list[dict[str, Any]],
    downloaded_at: str,
) -> dict[str, Any]:
    timestamps_by_city: dict[str, list[str]] = {city["city"]: [] for city in CITIES}
    missing_values = {column: 0 for column in CSV_COLUMNS}
    for row in saved_csv_rows:
        city_name = row["city"]
        if city_name in timestamps_by_city:
            timestamps_by_city[city_name].append(row["timestamp"])
        for column in CSV_COLUMNS:
            if row.get(column, "") == "":
                missing_values[column] += 1

    seen: set[tuple[str, str]] = set()
    duplicate_count = 0
    invalid_timestamps: list[dict[str, str]] = []
    for row in saved_csv_rows:
        key = (row["city"], row["timestamp"])
        if key in seen:
            duplicate_count += 1
        seen.add(key)
        try:
            datetime.fromisoformat(row["timestamp"])
        except ValueError:
            invalid_timestamps.append(
                {"city": row["city"], "timestamp": row["timestamp"]}
            )

    per_city: dict[str, Any] = {}
    for city in CITIES:
        city_name = city["city"]
        timestamps = timestamps_by_city[city_name]
        unique_timestamps = set(timestamps)
        unexpected = sorted(unique_timestamps.difference(EXPECTED_TIMESTAMPS))
        missing_hours = len(set(EXPECTED_TIMESTAMPS).difference(unique_timestamps))
        per_city[city_name] = {
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "timezone": city["timezone"],
            "record_count": len(timestamps),
            "expected_record_count": EXPECTED_HOURS_PER_CITY,
            "observed_start": min(timestamps) if timestamps else None,
            "observed_end": max(timestamps) if timestamps else None,
            "expected_start": EXPECTED_TIMESTAMPS[0],
            "expected_end": EXPECTED_TIMESTAMPS[-1],
            "missing_expected_hours": missing_hours,
            "unexpected_timestamps": unexpected,
            "hourly_continuous": (
                len(timestamps) == EXPECTED_HOURS_PER_CITY
                and len(unique_timestamps) == EXPECTED_HOURS_PER_CITY
                and missing_hours == 0
                and not unexpected
            ),
            "request_or_validation_failure": failed_cities.get(city_name),
        }

    complete = (
        len(saved_csv_rows) == EXPECTED_TOTAL_RECORDS
        and duplicate_count == 0
        and not invalid_timestamps
        and not failed_cities
        and all(city["hourly_continuous"] for city in per_city.values())
    )

    return {
        "dataset_name": "urbanheat_weather_2025",
        "source": {
            "provider": "Open-Meteo Historical Weather API",
            "endpoint": ARCHIVE_URL,
            "documentation": "https://open-meteo.com/en/docs/historical-weather-api",
            "coordinates_source": GEOCODING_URL,
            "coordinates_note": "City coordinates were verified using the Open-Meteo geocoding API.",
        },
        "downloaded_at_utc": downloaded_at,
        "requested_period": {
            "start_date": START_DATE.isoformat(),
            "end_date": END_DATE.isoformat(),
            "timezone": TIMEZONE,
            "timestamp_convention": "Local wall-clock ISO timestamps without an offset; timezone is in its own column.",
            "expected_hours_per_city": EXPECTED_HOURS_PER_CITY,
            "expected_total_records": EXPECTED_TOTAL_RECORDS,
        },
        "available_variables": list(HOURLY_VARIABLES),
        "column_types": {
            "city": "string",
            "latitude": "float",
            "longitude": "float",
            "timezone": "IANA timezone string",
            "timestamp": "ISO 8601 local datetime string",
            **{variable: "float or missing" for variable in HOURLY_VARIABLES},
        },
        "total_record_count": len(saved_csv_rows),
        "successfully_collected_cities": [
            city_name
            for city_name, details in per_city.items()
            if details["record_count"] > 0
        ],
        "successful_city_count": sum(
            details["record_count"] > 0 for details in per_city.values()
        ),
        "failed_cities": failed_cities,
        "per_city": per_city,
        "missing_values_per_column": missing_values,
        "duplicate_city_timestamp_combinations": duplicate_count,
        "invalid_timestamps": invalid_timestamps,
        "csv_reopened_and_parsed": True,
        "csv_row_count_matches_report": len(rows) == len(saved_csv_rows),
        "complete_expected_coverage": complete,
    }


def download_dataset() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    failed_cities: dict[str, str] = {}
    downloaded_at = datetime.now(timezone.utc).isoformat()
    timeout = httpx.Timeout(connect=10.0, read=45.0, write=10.0, pool=10.0)

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for city in CITIES:
            LOGGER.info("Downloading %s", city["city"])
            params = {
                "latitude": city["latitude"],
                "longitude": city["longitude"],
                "start_date": START_DATE.isoformat(),
                "end_date": END_DATE.isoformat(),
                "hourly": ",".join(HOURLY_VARIABLES),
                "timezone": city["timezone"],
            }
            try:
                payload = _request_json(client, ARCHIVE_URL, params, city["city"])
                city_rows = _validate_city_payload(payload, city)
                rows.extend(city_rows)
                LOGGER.info(
                    "%s succeeded: %s hourly rows returned",
                    city["city"],
                    len(city_rows),
                )
            except (RuntimeError, ValueError) as exc:
                failed_cities[city["city"]] = str(exc)
                LOGGER.error("%s failed: %s", city["city"], exc)

    rows.sort(key=lambda row: (row["city"], row["timestamp"]))
    _atomic_write_csv(CSV_PATH, rows)

    saved_csv_rows = _load_saved_csv(CSV_PATH)
    report = _build_validation_report(
        rows,
        failed_cities,
        saved_csv_rows,
        downloaded_at,
    )
    _atomic_write_json(REPORT_PATH, report)
    return report


def main() -> int:
    try:
        report = download_dataset()
    except (OSError, ValueError, httpx.HTTPError) as exc:
        LOGGER.exception("Dataset acquisition could not be completed: %s", exc)
        return 2

    LOGGER.info(
        "Saved %s records from %s/%s cities to %s",
        report["total_record_count"],
        report["successful_city_count"],
        len(CITIES),
        CSV_PATH,
    )
    LOGGER.info("Validation report: %s", REPORT_PATH)
    if report["complete_expected_coverage"]:
        LOGGER.info("All requested coverage and data-quality checks passed.")
        return 0

    LOGGER.error(
        "Dataset is incomplete: expected %s records; saved %s. "
        "See the validation report for city-level failures.",
        EXPECTED_TOTAL_RECORDS,
        report["total_record_count"],
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
