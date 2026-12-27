"""Project-level TD Mart inputs for the measured-revision Chronos route."""

import csv
import hashlib
import json
import math
import os
import re
from datetime import date
from pathlib import Path

from app.orchestration.repositories.project_td_history import COMPONENT_COLUMNS as DEBT_COMPONENTS
from app.orchestration.repositories.project_td_history import ProjectObservation

from .router import CHRONOS_VARIANT, choose_method

MIN_HISTORY = 12
MAX_HISTORY = 90
FEATURES = (
    "sonar_ncloc", "sonar_complexity", "sonar_duplicated_blocks", "sonar_bugs",
    "sonar_code_smells", "ck_Ca", "ck_Ce",
    "git_commits_30d", "git_lines_churned_30d", "git_commits_90d", "git_lines_churned_90d",
)


class ChronosInputUnavailable(ValueError):
    """The persisted snapshot cannot supply an eligible model context."""


def shadow_enabled(repository: str) -> bool:
    configured = os.getenv("TD_CHRONOS_SHADOW_REPOSITORY", "").strip().casefold()
    return bool(configured and repository.casefold() == configured
                and choose_method(repository.rsplit("/", 1)[-1], 3) == CHRONOS_VARIANT)


def _measurement(raw):
    try:
        value = float(raw)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 3.4e38 else None


def _observation(sha, week, minutes, fields):
    return {
        "revision": sha,
        "commit_date": fields.get("commit_date"),
        "sample_week": week.isoformat(),
        "minutes": minutes,
        "features": {key: _measurement(fields.get(key)) for key in FEATURES},
    }


def chronos_project_observations(rows: list[ProjectObservation]) -> list[dict]:
    """Add covariates to the canonical pinned stock and revision sequence."""
    if rows[-1].minutes is None:
        return []
    return [_observation(row.revision, row.week, row.minutes, row.fields) for row in rows[-MAX_HISTORY:]]


def read_project_observations(path: str, through: str, origin_sha: str) -> list[dict]:
    """Read the combined export from legacy data-service runs without a pinned history."""
    through_day = date.fromisoformat(through)
    by_week = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row.get("level") != "project":
                continue
            try:
                week = date.fromisoformat(row["week"])
            except (KeyError, ValueError, TypeError):
                return []
            if week > through_day:
                continue
            if week in by_week:
                # One native project row per week is required for the run.
                return []
            by_week[week] = row
    project_ids = {row.get("project_id") for row in by_week.values()}
    if len(project_ids) != 1 or not all(project_ids):
        return []

    observations = {}
    for week, row in sorted(by_week.items()):
        sha = (row.get("sha") or "").lower()
        if sha in observations:
            continue
        parts = [_measurement(row.get(key)) for key in DEBT_COMPONENTS]
        observations[sha] = _observation(sha, week, sum(parts) if None not in parts else None, row)
        if sha == origin_sha.lower():
            return list(observations.values())[-MAX_HISTORY:]
    return []


def build_request(observations: list[dict], repository: str, origin_sha: str) -> tuple[dict, dict]:
    if not observations or observations[-1]["revision"] != origin_sha.lower():
        raise ChronosInputUnavailable("CHRONOS_ORIGIN_NOT_MEASURED")
    if len(observations) < MIN_HISTORY:
        raise ChronosInputUnavailable("CHRONOS_INSUFFICIENT_HISTORY")
    if any(row["minutes"] is None for row in observations):
        raise ChronosInputUnavailable("CHRONOS_INCOMPLETE_TARGET_HISTORY")
    features = {key: [row["features"][key] for row in observations] for key in FEATURES}
    missing = {key: values.count(None) for key, values in features.items()}
    if any(count == len(observations) for count in missing.values()):
        raise ChronosInputUnavailable("CHRONOS_FEATURE_UNAVAILABLE")
    history = {
        "repository_id": repository.rsplit("/", 1)[-1],
        "origin_sha": origin_sha.lower(),
        "origin_commit_date": observations[-1]["commit_date"],
        "history_shas": [row["revision"] for row in observations],
        "history_commit_dates": [row["commit_date"] for row in observations],
        "past_values": [row["minutes"] for row in observations],
        "past_covariates": features,
    }
    context_id = hashlib.sha256(json.dumps(history, sort_keys=True, allow_nan=False).encode()).hexdigest()
    request = {"context_id": context_id, **history}
    try:
        validate_request(request)
    except (TypeError, ValueError) as exc:
        raise ChronosInputUnavailable("CHRONOS_INVALID_OBSERVATION_HISTORY") from exc
    return request, missing


def validate_request(request: dict) -> None:
    if request.keys() != {
        "context_id", "repository_id", "origin_sha", "origin_commit_date", "history_shas",
        "history_commit_dates", "past_values", "past_covariates",
    }:
        raise ValueError("Chronos requires the exact past-only request fields")
    values = request["past_values"]
    revisions = request["history_shas"]
    dates = [date.fromisoformat(value) for value in request["history_commit_dates"]]
    if not MIN_HISTORY <= len(values) <= MAX_HISTORY or len(values) != len(revisions) or len(values) != len(dates):
        raise ValueError("Chronos history, revisions and dates must align across 12 to 90 measurements")
    if (len(set(revisions)) != len(revisions) or revisions[-1] != request["origin_sha"]
            or any(not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", sha) for sha in revisions)):
        raise ValueError("Chronos requires distinct revisions ending at the requested origin")
    if dates != sorted(dates) or dates[-1] != date.fromisoformat(request["origin_commit_date"]):
        raise ValueError("Chronos history dates must be ordered through the origin")
    if any(type(value) not in (int, float) or _measurement(value) is None for value in values):
        raise ValueError("Chronos target history must be fully observed and finite")
    features = request["past_covariates"]
    if set(features) != set(FEATURES) or any(len(series) != len(values) for series in features.values()):
        raise ValueError("Chronos requires all registered features aligned with target history")
    if any(value is not None and (type(value) not in (int, float) or _measurement(value) is None)
           for series in features.values() for value in series):
        raise ValueError("Chronos covariates must be finite or null")
