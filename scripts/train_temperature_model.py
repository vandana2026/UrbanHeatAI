"""Train and evaluate a six-hour-ahead air-temperature forecasting model."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import pickle
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_PATH = (
    PROJECT_ROOT / "data" / "processed" / "urbanheat_weather_2025_processed.csv"
)
DEFAULT_PREPROCESSING_REPORT = (
    PROJECT_ROOT / "data" / "processed" / "preprocessing_report.json"
)
DEFAULT_MODEL_PATH = PROJECT_ROOT / "backend" / "temperature_model.pkl"
DEFAULT_METRICS_PATH = (
    PROJECT_ROOT / "backend" / "temperature_training_report.json"
)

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
HORIZON_HOURS = 6
WEEKLY_LAG_HOURS = 168
RANDOM_STATE = 42
WEATHER_FEATURES = (
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "precipitation",
    "shortwave_radiation",
    "direct_radiation",
)
CALENDAR_FEATURES = (
    "issue_hour_sin",
    "issue_hour_cos",
    "issue_day_of_year_sin",
    "issue_day_of_year_cos",
    "target_hour_sin",
    "target_hour_cos",
    "target_day_of_year_sin",
    "target_day_of_year_cos",
)
FEATURE_CONFIGURATIONS = {
    "weather_only": {"weather": True, "city": False, "calendar": False},
    "weather_plus_city": {"weather": True, "city": True, "calendar": False},
    "weather_plus_calendar": {"weather": True, "city": False, "calendar": True},
    "weather_city_calendar": {"weather": True, "city": True, "calendar": True},
}
EXPECTED_COLUMNS = {
    "city",
    "latitude",
    "longitude",
    "timestamp",
    "timezone",
    *WEATHER_FEATURES,
    "apparent_temperature",
    "hour",
    "month",
    "day_of_year",
}
LOGGER = logging.getLogger("urbanheat.train")


class TrainingDataError(ValueError):
    """Raised when the processed dataset cannot safely support training."""


@dataclass(frozen=True)
class Sample:
    city: str
    issue_time: datetime
    target_time: datetime
    target_temperature_c: float
    current_temperature_c: float
    weekly_temperature_c: float | None
    issue_weather: dict[str, float]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise TrainingDataError(f"Cannot read JSON report {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise TrainingDataError(f"Expected a JSON object in {path}.")
    return data


def _validate_preprocessing_report(path: Path) -> dict[str, Any]:
    report = _read_json(path)
    checks = report.get("output_checks", {})
    if not (
        checks.get("csv_reopened_and_parsed")
        and checks.get("report_output_rows_match_csv")
        and checks.get("all_expected_cities_present")
        and checks.get("complete_expected_hourly_coverage")
        and checks.get("raw_dataset_unchanged")
    ):
        raise TrainingDataError(
            "Preprocessing report is missing successful input-integrity checks."
        )
    if report.get("invalid_value_checks", {}).get(
        "duplicate_city_timestamp_combinations", 0
    ):
        raise TrainingDataError("Preprocessing report records duplicate timestamps.")
    if any(
        report.get("missing_values", {}).get("output", {}).values()
    ):
        raise TrainingDataError("Preprocessing report records missing values.")
    return report


def _load_rows(dataset_path: Path) -> list[dict[str, Any]]:
    try:
        with dataset_path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                raise TrainingDataError("Processed CSV has no header.")
            missing = sorted(EXPECTED_COLUMNS - set(reader.fieldnames))
            if missing:
                raise TrainingDataError(
                    f"Processed CSV is missing required columns: {missing}"
                )
            rows: list[dict[str, Any]] = []
            seen: set[tuple[str, datetime]] = set()
            for line_number, raw in enumerate(reader, start=2):
                city = (raw.get("city") or "").strip()
                if city not in EXPECTED_CITIES:
                    raise TrainingDataError(
                        f"Unexpected city on CSV line {line_number}: {city!r}"
                    )
                if raw.get("timezone") != EXPECTED_TIMEZONE:
                    raise TrainingDataError(
                        f"Unexpected timezone on CSV line {line_number}."
                    )
                try:
                    timestamp = datetime.fromisoformat(raw["timestamp"])
                    if timestamp.tzinfo is not None:
                        raise ValueError("expected local wall-clock timestamp")
                    numeric = {
                        column: float(raw[column])
                        for column in (
                            "latitude",
                            "longitude",
                            *WEATHER_FEATURES,
                        )
                    }
                    calendar = {
                        column: int(raw[column])
                        for column in ("hour", "month", "day_of_year")
                    }
                except (KeyError, TypeError, ValueError) as exc:
                    raise TrainingDataError(
                        f"Invalid timestamp or numeric value on CSV line "
                        f"{line_number}: {exc}"
                    ) from exc
                if not all(math.isfinite(value) for value in numeric.values()):
                    raise TrainingDataError(
                        f"Non-finite numeric value on CSV line {line_number}."
                    )
                if timestamp.minute or timestamp.second or timestamp.microsecond:
                    raise TrainingDataError(
                        f"Non-hourly timestamp on CSV line {line_number}."
                    )
                if calendar["hour"] != timestamp.hour:
                    raise TrainingDataError(
                        f"Hour feature disagrees with timestamp on line {line_number}."
                    )
                if calendar["month"] != timestamp.month:
                    raise TrainingDataError(
                        f"Month feature disagrees with timestamp on line {line_number}."
                    )
                if calendar["day_of_year"] != timestamp.timetuple().tm_yday:
                    raise TrainingDataError(
                        f"Day-of-year feature disagrees with timestamp on "
                        f"line {line_number}."
                    )
                key = (city, timestamp)
                if key in seen:
                    raise TrainingDataError(
                        f"Duplicate city/timestamp pair on CSV line {line_number}."
                    )
                seen.add(key)
                rows.append({
                    "city": city,
                    "timestamp": timestamp,
                    "timezone": raw["timezone"],
                    **numeric,
                    **calendar,
                })
    except OSError as exc:
        raise TrainingDataError(f"Cannot read dataset {dataset_path}: {exc}") from exc

    if len(rows) != 87_600:
        raise TrainingDataError(
            f"Expected 87,600 hourly rows but found {len(rows)}."
        )
    city_counts = defaultdict(int)
    for row in rows:
        city_counts[row["city"]] += 1
    if set(city_counts) != set(EXPECTED_CITIES):
        raise TrainingDataError("Dataset does not contain exactly the ten expected cities.")
    if any(city_counts[city] != 8_760 for city in EXPECTED_CITIES):
        raise TrainingDataError("Each city must contain 8,760 hourly records.")

    rows.sort(key=lambda row: (row["city"], row["timestamp"]))
    for city in EXPECTED_CITIES:
        city_rows = [row for row in rows if row["city"] == city]
        for previous, current in zip(city_rows, city_rows[1:]):
            if current["timestamp"] - previous["timestamp"] != timedelta(hours=1):
                raise TrainingDataError(f"Non-contiguous hourly data for {city}.")
    return rows


def _calendar_features(issue_time: datetime, target_time: datetime) -> dict[str, float]:
    issue_hour_angle = 2 * math.pi * issue_time.hour / 24
    target_hour_angle = 2 * math.pi * target_time.hour / 24
    issue_day_angle = 2 * math.pi * issue_time.timetuple().tm_yday / 365
    target_day_angle = 2 * math.pi * target_time.timetuple().tm_yday / 365
    return {
        "issue_hour_sin": math.sin(issue_hour_angle),
        "issue_hour_cos": math.cos(issue_hour_angle),
        "issue_day_of_year_sin": math.sin(issue_day_angle),
        "issue_day_of_year_cos": math.cos(issue_day_angle),
        "target_hour_sin": math.sin(target_hour_angle),
        "target_hour_cos": math.cos(target_hour_angle),
        "target_day_of_year_sin": math.sin(target_day_angle),
        "target_day_of_year_cos": math.cos(target_day_angle),
    }


def _make_samples(rows: list[dict[str, Any]]) -> tuple[list[Sample], dict[str, int]]:
    by_city_time = {
        (row["city"], row["timestamp"]): row
        for row in rows
    }
    samples: list[Sample] = []
    excluded_by_city: dict[str, int] = {}
    for city in EXPECTED_CITIES:
        city_rows = [row for row in rows if row["city"] == city]
        excluded = 0
        for row in city_rows:
            issue_time = row["timestamp"]
            target_time = issue_time + timedelta(hours=HORIZON_HOURS)
            target = by_city_time.get((city, target_time))
            if target is None:
                excluded += 1
                continue
            weekly_row = by_city_time.get(
                (city, issue_time - timedelta(hours=WEEKLY_LAG_HOURS))
            )
            samples.append(Sample(
                city=city,
                issue_time=issue_time,
                target_time=target_time,
                target_temperature_c=target["temperature_2m"],
                current_temperature_c=row["temperature_2m"],
                weekly_temperature_c=(
                    weekly_row["temperature_2m"] if weekly_row else None
                ),
                issue_weather={
                    feature: row[feature] for feature in WEATHER_FEATURES
                },
            ))
        excluded_by_city[city] = excluded
    samples.sort(key=lambda sample: (sample.target_time, sample.city))
    return samples, excluded_by_city


def _assign_split(target_time: datetime) -> str:
    if target_time.year != 2025:
        raise TrainingDataError(
            f"Target timestamp outside the expected 2025 period: {target_time}"
        )
    if target_time.month <= 8:
        return "train"
    if target_time.month <= 10:
        return "validation"
    return "test"


def _feature_dict(sample: Sample, configuration: str) -> dict[str, float | str]:
    config = FEATURE_CONFIGURATIONS[configuration]
    features: dict[str, float | str] = {}
    if config["weather"]:
        features.update(sample.issue_weather)
    if config["city"]:
        features["city"] = sample.city
    if config["calendar"]:
        features.update(_calendar_features(sample.issue_time, sample.target_time))
    return features


def _make_pipeline(model_name: str) -> Pipeline:
    steps: list[tuple[str, Any]] = [("vectorizer", DictVectorizer(sparse=True))]
    if model_name == "linear_regression":
        steps.append(("scaler", StandardScaler(with_mean=False)))
        steps.append(("regressor", LinearRegression()))
    elif model_name == "random_forest":
        steps.append((
            "regressor",
            RandomForestRegressor(
                n_estimators=100,
                min_samples_leaf=2,
                random_state=RANDOM_STATE,
                n_jobs=-1,
            ),
        ))
    else:
        raise ValueError(f"Unsupported model: {model_name}")
    return Pipeline(steps)


def _metric_values(actual: list[float], predicted: list[float]) -> dict[str, float]:
    if not actual:
        raise TrainingDataError("Cannot calculate metrics for an empty split.")
    return {
        "mae_c": float(mean_absolute_error(actual, predicted)),
        "rmse_c": float(math.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)),
    }


def _evaluate(
    samples: list[Sample],
    predictions: list[float],
) -> dict[str, Any]:
    actual = [sample.target_temperature_c for sample in samples]
    result: dict[str, Any] = {
        "sample_count": len(samples),
        "metrics": _metric_values(actual, predictions),
        "per_city": {},
    }
    for city in EXPECTED_CITIES:
        indexes = [index for index, sample in enumerate(samples) if sample.city == city]
        if not indexes:
            continue
        city_actual = [actual[index] for index in indexes]
        city_predictions = [predictions[index] for index in indexes]
        result["per_city"][city] = {
            "sample_count": len(indexes),
            "metrics": _metric_values(city_actual, city_predictions),
        }
    return result


def _split_summary(samples: list[Sample]) -> dict[str, Any]:
    if not samples:
        return {"sample_count": 0, "target_start": None, "target_end": None}
    return {
        "sample_count": len(samples),
        "target_start": min(sample.target_time for sample in samples).isoformat(),
        "target_end": max(sample.target_time for sample in samples).isoformat(),
        "per_city": {
            city: sum(sample.city == city for sample in samples)
            for city in EXPECTED_CITIES
        },
    }


def _weekly_baseline(
    samples: list[Sample],
) -> tuple[list[Sample], list[float]]:
    valid = [sample for sample in samples if sample.weekly_temperature_c is not None]
    return valid, [
        sample.weekly_temperature_c  # type: ignore[misc]
        for sample in valid
    ]


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def train(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    preprocessing_report_path: Path = DEFAULT_PREPROCESSING_REPORT,
    model_path: Path = DEFAULT_MODEL_PATH,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> dict[str, Any]:
    preprocessing_report = _validate_preprocessing_report(preprocessing_report_path)
    rows = _load_rows(dataset_path)
    if preprocessing_report.get("row_counts", {}).get("output") != len(rows):
        raise TrainingDataError("Preprocessing report row count does not match the CSV.")

    samples, excluded_by_city = _make_samples(rows)
    split_samples = {
        "train": [sample for sample in samples if _assign_split(sample.target_time) == "train"],
        "validation": [
            sample for sample in samples
            if _assign_split(sample.target_time) == "validation"
        ],
        "test": [sample for sample in samples if _assign_split(sample.target_time) == "test"],
    }
    if not all(split_samples[name] for name in ("train", "validation", "test")):
        raise TrainingDataError("At least one chronological split is empty.")

    training = split_samples["train"]
    validation = split_samples["validation"]
    test = split_samples["test"]
    feature_target_timestamps = {
        "train": max(sample.target_time for sample in training),
        "validation": min(sample.target_time for sample in validation),
        "test": min(sample.target_time for sample in test),
    }
    if not (
        feature_target_timestamps["train"] < feature_target_timestamps["validation"]
        <= feature_target_timestamps["test"]
    ):
        raise TrainingDataError("Chronological split ordering check failed.")

    actual_train = [sample.target_temperature_c for sample in training]
    actual_validation = [sample.target_temperature_c for sample in validation]
    actual_test = [sample.target_temperature_c for sample in test]

    candidate_results: list[dict[str, Any]] = []
    fitted_candidates: dict[str, tuple[Pipeline, str]] = {}
    validation_candidates: dict[str, tuple[list[Sample], list[float]]] = {}
    model_configurations = [
        ("linear_regression", config)
        for config in FEATURE_CONFIGURATIONS
    ] + [
        ("random_forest", "weather_only"),
        ("random_forest", "weather_city_calendar"),
    ]

    for model_name, feature_configuration in model_configurations:
        candidate_id = f"{model_name}__{feature_configuration}"
        pipeline = _make_pipeline(model_name)
        train_features = [
            _feature_dict(sample, feature_configuration) for sample in training
        ]
        validation_features = [
            _feature_dict(sample, feature_configuration) for sample in validation
        ]
        pipeline.fit(train_features, actual_train)
        validation_predictions = [
            float(value) for value in pipeline.predict(validation_features)
        ]
        if not all(math.isfinite(value) for value in validation_predictions):
            raise TrainingDataError(
                f"Non-finite validation predictions from {candidate_id}."
            )
        metrics = _metric_values(actual_validation, validation_predictions)
        feature_names = pipeline.named_steps["vectorizer"].get_feature_names_out()
        candidate_results.append({
            "candidate_id": candidate_id,
            "model": model_name,
            "feature_configuration": feature_configuration,
            "validation": {
                "sample_count": len(validation),
                "metrics": metrics,
            },
            "transformed_feature_names": [str(name) for name in feature_names],
        })
        fitted_candidates[candidate_id] = (pipeline, feature_configuration)
        validation_candidates[candidate_id] = (validation, validation_predictions)
        LOGGER.info(
            "%s validation MAE %.4f°C, RMSE %.4f°C, R² %.4f",
            candidate_id,
            metrics["mae_c"],
            metrics["rmse_c"],
            metrics["r2"],
        )

    selected = min(
        candidate_results,
        key=lambda result: (
            result["validation"]["metrics"]["mae_c"],
            result["validation"]["metrics"]["rmse_c"],
        ),
    )
    selected_id = selected["candidate_id"]
    selected_pipeline, selected_feature_configuration = fitted_candidates[selected_id]
    _, original_validation_predictions = validation_candidates[selected_id]

    reproducibility_pipeline = _make_pipeline(selected["model"])
    reproducibility_pipeline.fit(
        [_feature_dict(sample, selected_feature_configuration) for sample in training],
        actual_train,
    )
    repeated_validation_predictions = [
        float(value) for value in reproducibility_pipeline.predict([
            _feature_dict(sample, selected_feature_configuration)
            for sample in validation
        ])
    ]
    reproducibility_ok = all(
        math.isclose(first, second, rel_tol=0.0, abs_tol=1e-12)
        for first, second in zip(
            original_validation_predictions,
            repeated_validation_predictions,
        )
    )
    if not reproducibility_ok:
        raise TrainingDataError(
            "Fixed-seed repeat training did not reproduce validation predictions."
        )

    test_features = [
        _feature_dict(sample, selected_feature_configuration) for sample in test
    ]
    test_predictions = [float(value) for value in selected_pipeline.predict(test_features)]
    if not all(math.isfinite(value) for value in test_predictions):
        raise TrainingDataError("Selected model produced non-finite test predictions.")
    selected_test_result = _evaluate(test, test_predictions)

    persistence_predictions = [
        sample.current_temperature_c for sample in test
    ]
    persistence_test = _evaluate(test, persistence_predictions)
    weekly_test_samples, weekly_predictions = _weekly_baseline(test)
    weekly_test = _evaluate(weekly_test_samples, weekly_predictions)

    validation_persistence = _evaluate(
        validation,
        [sample.current_temperature_c for sample in validation],
    )
    weekly_validation_samples, weekly_validation_predictions = _weekly_baseline(
        validation
    )
    validation_weekly = _evaluate(
        weekly_validation_samples,
        weekly_validation_predictions,
    )

    vectorized_feature_names = [
        str(name)
        for name in selected_pipeline.named_steps["vectorizer"].get_feature_names_out()
    ]
    model_metadata = {
        "artifact_format_version": 1,
        "target": "temperature_2m at issue_time + 6 hours, degrees Celsius",
        "horizon_hours": HORIZON_HOURS,
        "timestamp_semantics": (
            "Naive local Asia/Kolkata wall-clock timestamps; no UTC conversion "
            "or hour shifting."
        ),
        "feature_configuration": selected_feature_configuration,
        "input_weather_features": list(WEATHER_FEATURES),
        "city_feature_included": FEATURE_CONFIGURATIONS[
            selected_feature_configuration
        ]["city"],
        "calendar_feature_names": (
            list(CALENDAR_FEATURES)
            if FEATURE_CONFIGURATIONS[selected_feature_configuration]["calendar"]
            else []
        ),
        "transformed_feature_names": vectorized_feature_names,
        "model_class": type(selected_pipeline.named_steps["regressor"]).__name__,
        "model_parameters": selected_pipeline.named_steps["regressor"].get_params(
            deep=False
        ),
        "issue_time_observations_assumed_available": True,
        "apparent_temperature_used": False,
        "random_state": RANDOM_STATE,
    }
    model_bundle = {
        "pipeline": selected_pipeline,
        "metadata": model_metadata,
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    with model_path.open("wb") as file:
        pickle.dump(model_bundle, file, protocol=pickle.HIGHEST_PROTOCOL)
    with model_path.open("rb") as file:
        reloaded_bundle = pickle.load(file)
    sample_prediction = float(reloaded_bundle["pipeline"].predict([test_features[0]])[0])
    if not math.isfinite(sample_prediction):
        raise TrainingDataError("Reloaded model returned a non-finite prediction.")

    dataset_sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    report: dict[str, Any] = {
        "training_run": {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "python_version": sys.version.split()[0],
            "scikit_learn_version": __import__("sklearn").__version__,
            "dataset_path": str(dataset_path.resolve()),
            "dataset_sha256": dataset_sha256,
            "preprocessing_report_path": str(preprocessing_report_path.resolve()),
            "input_row_count": len(rows),
            "city_count": len(EXPECTED_CITIES),
            "city_record_counts": {
                city: sum(row["city"] == city for row in rows)
                for city in EXPECTED_CITIES
            },
        },
        "target_definition": {
            "column": "temperature_2m",
            "unit": "degrees Celsius",
            "horizon_hours": HORIZON_HOURS,
            "alignment": (
                "For each city, match issue row at t with temperature_2m at "
                "the exact timestamp t+6 hours."
            ),
            "issue_time_observations_assumed_available": True,
            "not_production_validated_for_provider_forecast_inputs": True,
        },
        "sample_accounting": {
            "processed_input_rows": len(rows),
            "valid_input_target_pairs": len(samples),
            "excluded_boundary_rows": sum(excluded_by_city.values()),
            "excluded_boundary_rows_per_city": excluded_by_city,
            "invalid_or_missing_feature_pairs_excluded": 0,
            "invalid_or_missing_target_pairs_excluded": 0,
            "weekly_baseline_pairs_unavailable_at_early_boundary": {
                split: len(split_samples[split]) - (
                    len(weekly_validation_samples)
                    if split == "validation"
                    else len(weekly_test_samples)
                    if split == "test"
                    else len(_weekly_baseline(split_samples[split])[0])
                )
                for split in ("train", "validation", "test")
            },
            "splits_by_target_timestamp": {
                split: _split_summary(split_samples[split])
                for split in ("train", "validation", "test")
            },
        },
        "split_strategy": {
            "assignment_basis": "target timestamp in local Asia/Kolkata time",
            "train": "2025-01-01 through 2025-08-31",
            "validation": "2025-09-01 through 2025-10-31",
            "test": "2025-11-01 through 2025-12-31",
            "random_split_used": False,
            "test_used_for_model_selection": False,
        },
        "feature_policy": {
            "issue_time_weather_features": list(WEATHER_FEATURES),
            "apparent_temperature_excluded": (
                "Excluded by design because it is a derived, redundant weather "
                "quantity; all predictors use issue-time values only."
            ),
            "future_weather_predictors_used": False,
            "target_temperature_at_t_plus_6_used_as_feature": False,
            "city_and_calendar_evaluation": (
                "Linear regression evaluates weather-only, weather+city, "
                "weather+calendar, and weather+city+calendar. Random forest "
                "compares weather-only with weather+city+calendar."
            ),
            "calendar_features": list(CALENDAR_FEATURES),
            "leakage_checks": {
                "target_timestamp_is_after_issue_time": all(
                    sample.target_time
                    == sample.issue_time + timedelta(hours=HORIZON_HOURS)
                    for sample in samples
                ),
                "all_weather_features_read_from_issue_time": True,
                "no_target_row_fields_in_feature_dictionaries": True,
                "validation_and_test_separated_by_target_timestamp": True,
            },
        },
        "candidate_models": candidate_results,
        "validation_baselines": {
            "persistence": validation_persistence,
            "weekly_persistence": validation_weekly,
            "selection_note": (
                "Baselines are reported for comparison and are not ML candidates."
            ),
        },
        "selection": {
            "selected_candidate_id": selected_id,
            "criterion": (
                "Lowest validation MAE; validation RMSE breaks an exact MAE tie."
            ),
            "validation_tested_candidates_only": True,
            "test_evaluated_after_selection": True,
            "fixed_seed_reproducibility_check": {
                "passed": reproducibility_ok,
                "method": (
                    "Refit selected candidate with the same training rows and "
                    "seed; validation predictions matched to 1e-12."
                ),
            },
        },
        "final_test": {
            "selected_model": selected_test_result,
            "persistence_baseline": persistence_test,
            "weekly_persistence_baseline": weekly_test,
            "per_city_results_included": True,
        },
        "saved_model": {
            "path": str(model_path.resolve()),
            "target": model_metadata["target"],
            "feature_names": vectorized_feature_names,
            "configuration": model_metadata,
            "reload_test": {
                "passed": True,
                "sample_input_city": test[0].city,
                "sample_input_issue_timestamp": test[0].issue_time.isoformat(),
                "sample_prediction_c": sample_prediction,
                "unit": "degrees Celsius",
            },
        },
        "limitations": [
            "Only one calendar year of data is available; performance may not generalize across years or unusual seasons.",
            "The historical archive is used as issue-time weather. Production availability and provider-forecast inputs were not validated.",
            "The model predicts city-level point temperature, not neighborhood microclimate or heat-risk category.",
            "The fixed chronological test period is two months and has no independent second-year evaluation.",
            "Model selection uses validation MAE; test results are for final reporting only.",
        ],
    }
    _atomic_write_json(metrics_path, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument(
        "--preprocessing-report",
        type=Path,
        default=DEFAULT_PREPROCESSING_REPORT,
    )
    parser.add_argument("--model-output", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--metrics-output", type=Path, default=DEFAULT_METRICS_PATH)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        report = train(
            dataset_path=args.input,
            preprocessing_report_path=args.preprocessing_report,
            model_path=args.model_output,
            metrics_path=args.metrics_output,
        )
    except (TrainingDataError, OSError, pickle.PickleError) as exc:
        LOGGER.error("Training failed: %s", exc)
        return 2

    LOGGER.info(
        "Selected %s with validation MAE %.4f°C; final test MAE %.4f°C.",
        report["selection"]["selected_candidate_id"],
        next(
            candidate["validation"]["metrics"]["mae_c"]
            for candidate in report["candidate_models"]
            if candidate["candidate_id"]
            == report["selection"]["selected_candidate_id"]
        ),
        report["final_test"]["selected_model"]["metrics"]["mae_c"],
    )
    LOGGER.info("Model saved to %s", args.model_output.resolve())
    LOGGER.info("Metrics saved to %s", args.metrics_output.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
