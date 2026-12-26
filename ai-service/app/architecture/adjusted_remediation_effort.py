#!/usr/bin/env python3
"""Leakage-aware, dependency-adjusted remediation effort for TRACE.

Required database objects
-------------------------
analysis_files:
    analysis_id, analysis_file_id (or file_id)

file_sonar_metrics:
    analysis_file_id, total_principal
    Optional analysis_id

vw_dependency_weight_inputs:
    analysis_id, from_file_id, to_file_id, dependency_types,
    reference_count, total_refs_into_target

vw_dependency_temporal_observations:
    analysis_id, observation_date, from_file_id, to_file_id,
    dependency_types, n_i, n_ij

Historical observations must have non-negative integer counts and n_ij <= n_i.

Leakage controls
----------------
- --as-of-date is mandatory.
- History is restricted to the selected rolling window and dates < as-of-date.
- Dates are split chronologically: 60% fit, 20% calibration, 20% test.
- Kappa is selected using fit-period information and calibration observations.
- Test observations do not influence kappa selection.
- Production strengths are refit using all observations in the selected
  rolling window, strictly before as-of-date.

Missing-data policy
-------------------
- Missing SonarQube records, duplicate metric matches, nulls, invalid values,
  and missing current-edge history cause explicit errors.
- No missing value is silently imputed as zero.
- Historical files may be absent from the current analysis because they may
  have been deleted since the historical observation.

Sparse solver
-------------
Constructs W as SciPy CSR and solves (I-W)x=r using spsolve.
The spectral radius is checked before solving.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from datetime import date, datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, eye
from scipy.sparse.linalg import eigs, spsolve
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine


WINDOW_MONTHS = (3, 6, 12, 18)

TYPE_ALIASES = {
    "usage": "usage",
    "use": "usage",
    "inheritance": "inheritance",
    "extends": "inheritance",
    "implementation": "implementation",
    "implements": "implementation",
}


# ---------------------------------------------------------------------------
# General validation
# ---------------------------------------------------------------------------

def parse_types(value: Any) -> list[str]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        raise RuntimeError("Missing dependency_types; refusing to infer a type.")

    if isinstance(value, (list, tuple, set)):
        raw = list(value)
    else:
        raw = (
            str(value).replace("{", "").replace("}", "")
            .replace("[", "").replace("]", "")
            .replace("|", ",").replace(";", ",")
            .replace("/", ",").split(",")
        )

    found: list[str] = []
    unknown: list[str] = []

    for item in raw:
        key = str(item).strip().lower()
        if not key:
            continue
        if key not in TYPE_ALIASES:
            unknown.append(key)
        elif TYPE_ALIASES[key] not in found:
            found.append(TYPE_ALIASES[key])

    if unknown:
        raise RuntimeError(f"Unrecognized dependency type(s): {unknown}")
    if not found:
        raise RuntimeError("Empty dependency_types; refusing to use an unknown fallback.")

    return found


def table_columns(engine: Engine, table_name: str) -> set[str]:
    inspector = inspect(engine)
    if not inspector.has_table(table_name):
        return set()
    return {column["name"] for column in inspector.get_columns(table_name)}


def require_columns(
    engine: Engine, table_name: str, required: set[str]
) -> set[str]:
    columns = table_columns(engine, table_name)

    if not columns:
        raise RuntimeError(
            f"Required table/view {table_name!r} does not exist or has no columns."
        )

    missing = required - columns
    if missing:
        raise RuntimeError(
            f"{table_name} is missing required columns: "
            f"{', '.join(sorted(missing))}"
        )

    return columns


def reject_nulls(
    df: pd.DataFrame, columns: list[str], source: str
) -> None:
    for column in columns:
        if column not in df.columns:
            raise RuntimeError(f"{source} is missing expected column {column!r}.")

        count = int(df[column].isna().sum())
        if count:
            raise RuntimeError(
                f"{source}.{column} contains {count} NULL/missing value(s)."
            )


def strict_numeric(
    df: pd.DataFrame,
    columns: list[str],
    source: str,
    *,
    nonnegative: bool = True,
) -> None:
    for column in columns:
        converted = pd.to_numeric(df[column], errors="coerce")

        if converted.isna().any():
            raise RuntimeError(
                f"{source}.{column} contains missing or non-numeric values. "
                "No zero imputation was applied."
            )

        values = converted.to_numpy(dtype=np.float64)

        if not np.isfinite(values).all():
            raise RuntimeError(f"{source}.{column} contains NaN or infinite values.")

        if nonnegative and (values < 0).any():
            raise RuntimeError(f"{source}.{column} contains negative values.")

        df[column] = values


def resolve_file_key(engine: Engine) -> str:
    columns = require_columns(engine, "analysis_files", {"analysis_id"})

    if "analysis_file_id" in columns:
        return "analysis_file_id"
    if "file_id" in columns:
        return "file_id"

    raise RuntimeError(
        "analysis_files must contain analysis_file_id or file_id."
    )


# ---------------------------------------------------------------------------
# Input loading and strict SonarQube validation
# ---------------------------------------------------------------------------

def load_inputs(
    engine: Engine,
    analysis_id: Any,
    as_of_date: date,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    file_key = resolve_file_key(engine)

    af_columns = table_columns(engine, "analysis_files")
    sonar_columns = require_columns(
        engine,
        "file_sonar_metrics",
        {"analysis_file_id", "total_principal"},
    )

    # Preserve every analysis_files row. An INNER JOIN here would silently
    # discard files that do not have a matching SonarQube record.
    sonar_join = f"sm.analysis_file_id = af.{file_key}"

    if "analysis_id" in sonar_columns:
        sonar_join += " AND sm.analysis_id = af.analysis_id"

    files_sql = text(f"""
        SELECT
            af.{file_key} AS file_id,
            sm.analysis_file_id AS metric_file_id,
            sm.total_principal
        FROM analysis_files af
        LEFT JOIN file_sonar_metrics sm
            ON {sonar_join}
        WHERE af.analysis_id = :analysis_id
    """)

    files = pd.read_sql(
        files_sql,
        engine,
        params={"analysis_id": analysis_id},
    )

    if files.empty:
        raise RuntimeError(
            f"analysis_files contains no rows for analysis_id={analysis_id!r}."
        )

    # Validate analysis-file IDs before using them as graph/solver identifiers.
    reject_nulls(files, ["file_id"], "analysis_files")

    if files["file_id"].duplicated().any():
        duplicates = (
            files.loc[files["file_id"].duplicated(keep=False), "file_id"]
            .astype(str).unique().tolist()
        )
        raise RuntimeError(
            "analysis_files contains duplicate file IDs for this analysis. "
            f"Examples: {duplicates[:20]}"
        )

    # More than one matching metric row is an ambiguous join, even if the
    # duplicate rows happen to contain the same remediation value.
    duplicate_metric_mask = files["metric_file_id"].notna() & (
        files["file_id"].duplicated(keep=False)
    )

    if duplicate_metric_mask.any():
        duplicate_ids = (
            files.loc[duplicate_metric_mask, "file_id"]
            .astype(str).unique().tolist()
        )
        raise RuntimeError(
            "Multiple SonarQube metric rows matched analysis files. "
            f"Duplicate file IDs: {duplicate_ids[:30]}"
        )

    # Missing metric record and matched record with NULL total_principal
    # are different problems, so report them separately.
    missing_metric_mask = files["metric_file_id"].isna()
    null_principal_mask = (
        files["metric_file_id"].notna()
        & files["total_principal"].isna()
    )

    missing_ids = (
        files.loc[missing_metric_mask, "file_id"].astype(str).tolist()
    )
    null_principal_ids = (
        files.loc[null_principal_mask, "file_id"].astype(str).tolist()
    )

    total_files = len(files)
    matched_records = int((~missing_metric_mask).sum())

    print("\nSonarQube input validation")
    print(f"  analysis_id: {analysis_id}")
    print(f"  analysis files: {total_files}")
    print(f"  matched metric records: {matched_records}")
    print(f"  missing metric records: {len(missing_ids)}")
    print(f"  matched records with NULL total_principal: {len(null_principal_ids)}")

    if missing_ids or null_principal_ids:
        details = []
        if missing_ids:
            details.append(
                f"Missing metric records for file IDs: {missing_ids[:30]}"
            )
        if null_principal_ids:
            details.append(
                "NULL total_principal for file IDs: "
                f"{null_principal_ids[:30]}"
            )

        raise RuntimeError(
            "SonarQube validation failed. No partial file set will be used. "
            + " | ".join(details)
        )

    reject_nulls(
        files,
        ["file_id", "metric_file_id", "total_principal"],
        "analysis_files/file_sonar_metrics",
    )

    strict_numeric(
        files,
        ["total_principal"],
        "file_sonar_metrics",
    )

    if files["file_id"].astype(str).duplicated().any():
        raise RuntimeError(
            "File IDs are not unique after string normalization."
        )

    # Normalize the metric join key to the file key used by the rest of
    # the script. Keep the original file_id values for graph matching.
    files = files[["file_id", "total_principal"]].copy()

    # Current CodeCharta dependency graph.
    current_required = {
        "analysis_id",
        "from_file_id",
        "to_file_id",
        "dependency_types",
        "reference_count",
        "total_refs_into_target",
    }

    require_columns(
        engine,
        "vw_dependency_weight_inputs",
        current_required,
    )

    current_sql = text("""
        SELECT
            analysis_id,
            from_file_id,
            to_file_id,
            dependency_types,
            reference_count,
            total_refs_into_target
        FROM vw_dependency_weight_inputs
        WHERE analysis_id = :analysis_id
    """)

    current_edges = pd.read_sql(
        current_sql,
        engine,
        params={"analysis_id": analysis_id},
    )

    # Historical dependency/co-change observations.
    history_required = {
        "analysis_id",
        "observation_date",
        "from_file_id",
        "to_file_id",
        "dependency_types",
        "n_i",
        "n_ij",
    }

    require_columns(
        engine,
        "vw_dependency_temporal_observations",
        history_required,
    )

    history_sql = text("""
        SELECT
            analysis_id,
            observation_date,
            from_file_id,
            to_file_id,
            dependency_types,
            n_i,
            n_ij
        FROM vw_dependency_temporal_observations
        WHERE analysis_id = :analysis_id
    """)

    history = pd.read_sql(
        history_sql,
        engine,
        params={"analysis_id": analysis_id},
    )

    if current_edges.empty:
        raise RuntimeError(
            "Current CodeCharta dependency view contains no dependency edges."
        )

    if history.empty:
        raise RuntimeError(
            "Historical dependency/co-change view contains no observations."
        )

    reject_nulls(
        current_edges,
        [
            "analysis_id",
            "from_file_id",
            "to_file_id",
            "dependency_types",
            "reference_count",
            "total_refs_into_target",
        ],
        "vw_dependency_weight_inputs",
    )

    reject_nulls(
        history,
        [
            "analysis_id",
            "observation_date",
            "from_file_id",
            "to_file_id",
            "dependency_types",
            "n_i",
            "n_ij",
        ],
        "vw_dependency_temporal_observations",
    )

    strict_numeric(
        current_edges,
        ["reference_count", "total_refs_into_target"],
        "vw_dependency_weight_inputs",
    )

    strict_numeric(
        history,
        ["n_i", "n_ij"],
        "vw_dependency_temporal_observations",
    )

    history["observation_date"] = pd.to_datetime(
        history["observation_date"],
        errors="coerce",
        utc=True,
    )

    if history["observation_date"].isna().any():
        raise RuntimeError(
            "Historical observation_date contains invalid dates."
        )

    if (history["n_ij"] > history["n_i"]).any():
        raise RuntimeError("Historical observations contain n_ij > n_i.")

    if (
        (history["n_i"] % 1 != 0)
        | (history["n_ij"] % 1 != 0)
    ).any():
        raise RuntimeError(
            "Historical n_i and n_ij must be non-negative integer counts."
        )

    # Enforce the strict as-of boundary before any window selection.
    cutoff = pd.Timestamp(as_of_date, tz="UTC")
    history = history.loc[
        history["observation_date"] < cutoff
    ].copy()

    if history.empty:
        raise RuntimeError(
            f"No historical observations strictly before --as-of-date "
            f"{as_of_date}."
        )

    return files, current_edges, history


# ---------------------------------------------------------------------------
# Current graph and historical data preparation
# ---------------------------------------------------------------------------

def prepare_current_edges(
    edges: pd.DataFrame,
    file_ids: set[Any],
) -> pd.DataFrame:
    e = edges.copy()

    if e.duplicated(["from_file_id", "to_file_id"]).any():
        raise RuntimeError(
            "Current dependency view must contain one row per directed file pair."
        )

    missing_ids = (set(e.from_file_id) | set(e.to_file_id)) - file_ids

    if missing_ids:
        raise RuntimeError(
            "Current dependency view contains IDs absent from analysis_files "
            f"(sample: {list(missing_ids)[:20]})."
        )

    if (e["total_refs_into_target"] <= 0).any():
        raise RuntimeError(
            "total_refs_into_target must be positive for every current edge."
        )

    if (e["reference_count"] > e["total_refs_into_target"]).any():
        raise RuntimeError(
            "reference_count exceeds total_refs_into_target."
        )

    e["share"] = (
        e["reference_count"] / e["total_refs_into_target"]
    )

    if (
        (e["share"] < 0).any()
        or (e["share"] > 1.0 + 1e-8).any()
    ):
        raise RuntimeError(
            "Current dependency share is outside [0,1]."
        )

    e["types"] = e["dependency_types"].map(parse_types)

    return e


def prepare_history(history: pd.DataFrame) -> pd.DataFrame:
    h = history.copy()

    reject_nulls(
        h,
        [
            "observation_date",
            "from_file_id",
            "to_file_id",
            "n_i",
            "n_ij",
        ],
        "historical observations",
    )

    if (h["n_ij"] > h["n_i"]).any():
        raise RuntimeError("Historical observations contain n_ij > n_i.")

    if (
        (h["n_i"] % 1 != 0)
        | (h["n_ij"] % 1 != 0)
    ).any():
        raise RuntimeError(
            "Historical n_i and n_ij must be integer counts."
        )

    h["types"] = h["dependency_types"].map(parse_types)

    key = [
        "observation_date",
        "from_file_id",
        "to_file_id",
    ]

    if h.duplicated(key).any():
        raise RuntimeError(
            "Duplicate historical rows for the same date and directed edge. "
            "Aggregate them explicitly in the source view."
        )

    # Historical files may have been deleted since their observation.
    # Therefore, historical endpoints are not required to be current files.
    return h.sort_values("observation_date").reset_index(drop=True)


def select_history_window(
    history: pd.DataFrame,
    as_of_date: date,
    months: int,
) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    if months not in WINDOW_MONTHS:
        raise RuntimeError(
            f"Unsupported history window {months}; choose from {WINDOW_MONTHS}."
        )

    cutoff = pd.Timestamp(as_of_date, tz="UTC")
    start = cutoff - pd.DateOffset(months=months)

    selected = history.loc[
        (history["observation_date"] >= start)
        & (history["observation_date"] < cutoff)
    ].copy()

    if selected.empty:
        raise RuntimeError(
            f"No observations in the {months}-month window "
            f"[{start.date()}, {cutoff.date()})."
        )

    return selected, start, cutoff


# ---------------------------------------------------------------------------
# Historical type strengths and edge observations
# ---------------------------------------------------------------------------

def type_exposures(
    observations: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, float]]:
    denom: dict[str, float] = {}
    numer: dict[str, float] = {}

    for row in observations.itertuples(index=False):
        allocation = 1.0 / len(row.types)

        for dep_type in row.types:
            denom[dep_type] = (
                denom.get(dep_type, 0.0)
                + allocation * float(row.n_i)
            )
            numer[dep_type] = (
                numer.get(dep_type, 0.0)
                + allocation * float(row.n_ij)
            )

    return denom, numer


def estimate_type_rates(
    observations: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, float]]:
    denom, numer = type_exposures(observations)

    rates: dict[str, float] = {}

    for dep_type, exposure in denom.items():
        if exposure <= 0:
            raise RuntimeError(
                f"Dependency type {dep_type!r} has no positive "
                "historical source-commit exposure."
            )

        rate = numer[dep_type] / exposure

        if not (0.0 <= rate <= 1.0):
            raise RuntimeError(
                f"Invalid historical strength for {dep_type!r}."
            )

        rates[dep_type] = rate

    if not rates:
        raise RuntimeError(
            "No dependency-type strengths can be estimated."
        )

    return rates, denom


def aggregate_edge_history(
    observations: pd.DataFrame,
) -> dict[tuple[Any, Any], tuple[float, float]]:
    grouped = observations.groupby(
        ["from_file_id", "to_file_id"],
        sort=False,
    )[["n_i", "n_ij"]].sum()

    return {
        (src, dst): (float(row.n_i), float(row.n_ij))
        for (src, dst), row in grouped.iterrows()
    }


def validate_current_history_coverage(
    current_edges: pd.DataFrame,
    history: pd.DataFrame,
) -> None:
    """Fail explicitly when current graph edges lack historical evidence."""
    historical_edges = set(
        zip(history["from_file_id"], history["to_file_id"])
    )

    missing = [
        (row.from_file_id, row.to_file_id)
        for row in current_edges.itertuples(index=False)
        if (row.from_file_id, row.to_file_id) not in historical_edges
    ]

    if missing:
        print("\nCurrent dependencies without historical observations:")
        for src, dst in missing[:50]:
            print(f"  {src} -> {dst}")

        if len(missing) > 50:
            print(f"  ... and {len(missing) - 50} additional edge(s)")

        raise RuntimeError(
            f"{len(missing)} current CodeCharta edge(s) have no historical "
            "co-change observations in the selected window. "
            "No zero strength or fabricated counts were assigned."
        )


# ---------------------------------------------------------------------------
# Kappa calibration and chronological validation
# ---------------------------------------------------------------------------

def score_period(
    fit_observations: pd.DataFrame,
    score_observations: pd.DataFrame,
    kappa: float,
) -> float:
    rates, _ = estimate_type_rates(fit_observations)
    edge_counts = aggregate_edge_history(fit_observations)

    total_loss = 0.0
    total_trials = 0.0

    for row in score_observations.itertuples(index=False):
        key = (row.from_file_id, row.to_file_id)

        if key not in edge_counts:
            raise RuntimeError(
                f"No prior training history for validation/test edge {key}. "
                "Refusing to fabricate counts."
            )

        ni_hist, nij_hist = edge_counts[key]

        unknown = set(row.types) - set(rates)
        if unknown:
            raise RuntimeError(
                f"Validation/test edge {key} has dependency types without "
                f"training exposure: {sorted(unknown)}"
            )

        prior = float(np.mean([rates[t] for t in row.types]))

        probability = (
            nij_hist + kappa * prior
        ) / (
            ni_hist + kappa
        )

        probability = float(
            np.clip(probability, 1e-12, 1.0 - 1e-12)
        )

        ni_val = float(row.n_i)
        nij_val = float(row.n_ij)

        total_loss -= (
            nij_val * math.log(probability)
            + (ni_val - nij_val) * math.log1p(-probability)
        )

        total_trials += ni_val

    if total_trials <= 0:
        raise RuntimeError(
            "Calibration/test period has no positive trial exposure."
        )

    return total_loss / total_trials


def chronological_kappa(
    history: pd.DataFrame,
    *,
    min_distinct_dates: int,
    min_train_observations: int,
    min_calibration_observations: int,
    min_test_observations: int,
) -> tuple[float, float, float, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    dates = np.array(sorted(history["observation_date"].unique()))

    if len(dates) < min_distinct_dates:
        raise RuntimeError(
            f"Only {len(dates)} distinct observation dates are available; "
            f"--min-distinct-dates requires {min_distinct_dates}."
        )

    if len(dates) < 5:
        raise RuntimeError(
            "At least five distinct dates are required for a non-empty "
            "chronological 60/20/20 split."
        )

    train_end = int(math.floor(len(dates) * 0.60))
    calibration_end = int(math.floor(len(dates) * 0.80))

    # Keep all three chronological partitions non-empty.
    train_end = max(1, train_end)
    calibration_end = max(train_end + 1, calibration_end)
    calibration_end = min(calibration_end, len(dates) - 1)

    if train_end >= calibration_end:
        raise RuntimeError(
            "Not enough distinct dates for fit/calibration/test partitions."
        )

    train_dates = set(dates[:train_end])
    calibration_dates = set(dates[train_end:calibration_end])
    test_dates = set(dates[calibration_end:])

    train = history[
        history["observation_date"].isin(train_dates)
    ].copy()

    calibration = history[
        history["observation_date"].isin(calibration_dates)
    ].copy()

    test = history[
        history["observation_date"].isin(test_dates)
    ].copy()

    counts = {
        "distinct_dates": len(dates),
        "train_dates": len(train_dates),
        "calibration_dates": len(calibration_dates),
        "test_dates": len(test_dates),
        "train_observations": len(train),
        "calibration_observations": len(calibration),
        "test_observations": len(test),
    }

    requirements = {
        "training": (
            len(train),
            min_train_observations,
        ),
        "calibration": (
            len(calibration),
            min_calibration_observations,
        ),
        "test": (
            len(test),
            min_test_observations,
        ),
    }

    failures = [
        f"{name}: {actual} available, {required} required"
        for name, (actual, required) in requirements.items()
        if actual < required
    ]

    if failures:
        raise RuntimeError(
            "Chronological split does not meet minimum observation "
            "requirements: " + "; ".join(failures)
        )

    # Kappa is selected using the fit-period statistics and calibration loss.
    # Test observations are not passed to this selection loop.
    grid = np.logspace(-4, 5, 361)

    losses = [
        score_period(train, calibration, float(kappa))
        for kappa in grid
    ]

    best_index = int(np.argmin(losses))
    best_kappa = float(grid[best_index])
    calibration_loss = float(losses[best_index])

    # Test is evaluated only after kappa selection. The test period does
    # not contribute to kappa selection.
    pre_test = pd.concat(
        [train, calibration],
        ignore_index=True,
    )

    test_loss = score_period(
        pre_test,
        test,
        best_kappa,
    )

    return (
        best_kappa,
        calibration_loss,
        test_loss,
        train,
        pre_test,
        counts,
    )


# ---------------------------------------------------------------------------
# Current edge weights
# ---------------------------------------------------------------------------

def calculate_weights(
    current_edges: pd.DataFrame,
    historical_fit: pd.DataFrame,
    kappa: float,
) -> tuple[pd.DataFrame, dict[str, float], dict[str, float]]:
    type_rates, type_den = estimate_type_rates(historical_fit)
    edge_counts = aggregate_edge_history(historical_fit)

    out = current_edges.copy()
    strengths: list[float] = []

    for row in out.itertuples(index=False):
        key = (row.from_file_id, row.to_file_id)

        if key not in edge_counts:
            raise RuntimeError(
                f"Current CodeCharta edge {key} has no historical "
                "co-change observations. No fabricated counts are allowed."
            )

        unknown = set(row.types) - set(type_rates)

        if unknown:
            raise RuntimeError(
                f"Current edge {key} has dependency types without "
                f"historical exposure: {sorted(unknown)}"
            )

        ni, nij = edge_counts[key]

        type_prior = float(
            np.mean([type_rates[t] for t in row.types])
        )

        if ni + kappa <= 0:
            raise RuntimeError(
                f"Invalid posterior denominator for current edge {key}."
            )

        edge_strength = (
            nij + kappa * type_prior
        ) / (
            ni + kappa
        )

        strengths.append(float(edge_strength))

    out["s_type"] = [
        float(np.mean([type_rates[t] for t in types]))
        for types in out["types"]
    ]

    out["historical_n_i"] = [
        edge_counts[(row.from_file_id, row.to_file_id)][0]
        for row in out.itertuples(index=False)
    ]

    out["historical_n_ij"] = [
        edge_counts[(row.from_file_id, row.to_file_id)][1]
        for row in out.itertuples(index=False)
    ]

    out["edge_strength"] = strengths
    out["weight"] = out["edge_strength"] * out["share"]

    values = out[
        ["s_type", "edge_strength", "weight"]
    ].to_numpy(dtype=np.float64)

    if not np.isfinite(values).all():
        raise RuntimeError(
            "Calculated dependency weights contain non-finite values."
        )

    if (
        (out["weight"] < -1e-12).any()
        or (out["weight"] > 1.0 + 1e-8).any()
    ):
        raise RuntimeError(
            "Calculated dependency weights are outside [0,1]."
        )

    return out, type_rates, type_den


def compare_history_windows(
    current_edges: pd.DataFrame,
    history: pd.DataFrame,
    as_of_date: date,
    selected_months: int,
    *,
    min_distinct_dates: int,
    min_train_observations: int,
    min_calibration_observations: int,
    min_test_observations: int,
) -> None:
    """Compare edge-strength estimates across the supported window sizes.

    Each window receives its own chronological kappa calibration. The
    selected production window remains controlled by --history-window-months.
    Windows that cannot meet the validation or coverage requirements are
    reported as unavailable rather than being filled with fabricated values.
    """
    print("\nRolling-window comparison")
    estimates: dict[int, pd.Series] = {}

    for months in WINDOW_MONTHS:
        try:
            window_history, start, cutoff = select_history_window(
                history,
                as_of_date,
                months,
            )

            window_history = prepare_history(window_history)

            validate_current_history_coverage(
                current_edges,
                window_history,
            )

            kappa, cal_loss, test_loss, _, _, counts = chronological_kappa(
                window_history,
                min_distinct_dates=min_distinct_dates,
                min_train_observations=min_train_observations,
                min_calibration_observations=min_calibration_observations,
                min_test_observations=min_test_observations,
            )

            weighted, _, _ = calculate_weights(
                current_edges,
                window_history,
                kappa,
            )

            key = list(
                zip(weighted["from_file_id"], weighted["to_file_id"])
            )

            estimates[months] = pd.Series(
                weighted["edge_strength"].to_numpy(),
                index=pd.Index(key, dtype=object),
            )

            print(
                f"  {months:>2} months: "
                f"observations={len(window_history)}, "
                f"dates={counts['distinct_dates']}, "
                f"kappa={kappa:.6g}, "
                f"calibration_loss={cal_loss:.8f}, "
                f"test_loss={test_loss:.8f}, "
                f"range=[{start.date()}, {cutoff.date()})"
            )

        except Exception as exc:
            print(f"  {months:>2} months: unavailable ({exc})")

    if selected_months not in estimates:
        print(
            "  Selected window could not be included in the comparison. "
            "The production run will still validate it separately."
        )
        return

    selected = estimates[selected_months]

    print(
        f"\nEdge-strength differences relative to the "
        f"{selected_months}-month window:"
    )

    for months, series in estimates.items():
        if months == selected_months:
            continue

        aligned = pd.concat(
            [selected.rename("selected"), series.rename("comparison")],
            axis=1,
            join="inner",
        ).dropna()

        if aligned.empty:
            print(f"  {months} months: no common edges to compare.")
            continue

        differences = (
            aligned["comparison"] - aligned["selected"]
        ).abs()

        print(
            f"  {months:>2} months: "
            f"common_edges={len(aligned)}, "
            f"mean_absolute_difference={differences.mean():.8f}, "
            f"median_absolute_difference={differences.median():.8f}, "
            f"max_absolute_difference={differences.max():.8f}"
        )


# ---------------------------------------------------------------------------
# Sparse dependency propagation
# ---------------------------------------------------------------------------

def sparse_spectral_radius(W: csr_matrix) -> float:
    n = W.shape[0]

    if W.nnz == 0:
        return 0.0

    if n == 1:
        return abs(float(W[0, 0]))

    if n == 2:
        return float(
            np.max(np.abs(np.linalg.eigvals(W.toarray())))
        )

    try:
        value = eigs(
            W,
            k=1,
            which="LM",
            return_eigenvectors=False,
            tol=1e-8,
            maxiter=max(1000, n * 10),
        )[0]

        return float(abs(value))

    except Exception as exc:
        raise RuntimeError(
            "Sparse spectral-radius estimation failed; refusing to proceed "
            "without a stability check."
        ) from exc


def solve_effort(
    files: pd.DataFrame,
    edges: pd.DataFrame,
) -> tuple[pd.DataFrame, float, float, int, int]:
    ids = files.file_id.tolist()
    index = {file_id: i for i, file_id in enumerate(ids)}
    n = len(ids)

    if n == 0:
        raise RuntimeError("No files available for sparse solve.")

    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []

    for edge in edges.itertuples(index=False):
        rows.append(index[edge.from_file_id])
        cols.append(index[edge.to_file_id])
        data.append(float(edge.weight))

    W = csr_matrix(
        (data, (rows, cols)),
        shape=(n, n),
        dtype=np.float64,
    )

    W.sum_duplicates()
    W.eliminate_zeros()

    rho = sparse_spectral_radius(W)

    if rho >= 1.0 - 1e-10:
        raise RuntimeError(
            f"Dependency propagation is not contractive "
            f"(spectral radius={rho:.8f}). No arbitrary cycle cap was applied."
        )

    A = eye(n, format="csr", dtype=np.float64) - W
    base = files["total_principal"].to_numpy(dtype=np.float64)

    adjusted = np.asarray(
        spsolve(A, base),
        dtype=np.float64,
    )

    if adjusted.shape != base.shape or not np.isfinite(adjusted).all():
        raise RuntimeError(
            "Sparse linear solver returned invalid adjusted effort."
        )

    residual = float(
        np.linalg.norm(A @ adjusted - base, ord=np.inf)
    )

    if not np.isfinite(residual):
        raise RuntimeError("Sparse solver residual is not finite.")

    if (adjusted < -1e-8).any():
        raise RuntimeError(
            "Sparse linear system produced negative adjusted effort."
        )

    result = files.copy()

    # Clamp only tiny negative floating-point numerical errors.
    result["adjusted_remediation_minutes"] = np.maximum(
        adjusted,
        0.0,
    )

    result["additional_effort_minutes"] = (
        result["adjusted_remediation_minutes"]
        - result["total_principal"]
    )

    return result, rho, residual, int(W.nnz), int(n)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def ensure_output_tables(engine: Engine) -> None:
    ddl = [
        """CREATE TABLE IF NOT EXISTS remediation_effort_calibration (
            analysis_id VARCHAR(255) PRIMARY KEY,
            kappa DOUBLE PRECISION NOT NULL,
            loo_mean_binomial_log_loss DOUBLE PRECISION NOT NULL,
            calibration_method VARCHAR(255) NOT NULL,
            spectral_radius DOUBLE PRECISION NOT NULL,
            solver_residual DOUBLE PRECISION NOT NULL,
            edge_count INTEGER NOT NULL,
            file_count INTEGER NOT NULL,
            created_at VARCHAR(40) NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS remediation_type_strengths (
            analysis_id VARCHAR(255) NOT NULL,
            dependency_type VARCHAR(40) NOT NULL,
            s_type DOUBLE PRECISION NOT NULL,
            source_commit_exposure DOUBLE PRECISION NOT NULL,
            cochange_exposure DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (analysis_id, dependency_type)
        )""",
        """CREATE TABLE IF NOT EXISTS remediation_edge_weights (
            analysis_id VARCHAR(255) NOT NULL,
            from_file_id VARCHAR(255) NOT NULL,
            to_file_id VARCHAR(255) NOT NULL,
            dependency_types VARCHAR(255),
            reference_count DOUBLE PRECISION NOT NULL,
            n_i DOUBLE PRECISION NOT NULL,
            n_ij DOUBLE PRECISION NOT NULL,
            dependency_share DOUBLE PRECISION NOT NULL,
            s_type DOUBLE PRECISION NOT NULL,
            edge_strength DOUBLE PRECISION NOT NULL,
            kappa DOUBLE PRECISION NOT NULL,
            weight DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (analysis_id, from_file_id, to_file_id)
        )""",
        """CREATE TABLE IF NOT EXISTS adjusted_remediation_results (
            analysis_id VARCHAR(255) NOT NULL,
            analysis_file_id VARCHAR(255) NOT NULL,
            total_principal DOUBLE PRECISION NOT NULL,
            adjusted_remediation_minutes DOUBLE PRECISION NOT NULL,
            additional_effort_minutes DOUBLE PRECISION NOT NULL,
            kappa DOUBLE PRECISION NOT NULL,
            PRIMARY KEY (analysis_id, analysis_file_id)
        )""",
    ]

    with engine.begin() as connection:
        for statement in ddl:
            connection.execute(text(statement))


def persist(
    engine: Engine,
    analysis_id: Any,
    result: pd.DataFrame,
    weighted: pd.DataFrame,
    kappa: float,
    calibration_loss: float,
    test_loss: float,
    type_rates: dict[str, float],
    type_den: dict[str, float],
    rho: float,
    residual: float,
    history_window_months: int,
    window_start: pd.Timestamp,
    as_of_cutoff: pd.Timestamp,
) -> None:
    ensure_output_tables(engine)

    aid = str(analysis_id)
    created = datetime.now(timezone.utc).isoformat()

    calibration_method = (
        "chronological 60/20/20; "
        "kappa selected on calibration period; "
        f"held-out test mean binomial log loss={test_loss:.12g}; "
        f"history_window_months={history_window_months}; "
        f"window_start={window_start.isoformat()}; "
        f"as_of_exclusive={as_of_cutoff.isoformat()}; "
        "production strengths refit on all observations in selected "
        "pre-as-of window"
    )

    with engine.begin() as connection:
        for table in (
            "remediation_type_strengths",
            "remediation_edge_weights",
            "adjusted_remediation_results",
            "remediation_effort_calibration",
        ):
            connection.execute(
                text(f"DELETE FROM {table} WHERE analysis_id = :aid"),
                {"aid": aid},
            )

        connection.execute(
            text("""
                INSERT INTO remediation_effort_calibration
                (analysis_id,kappa,loo_mean_binomial_log_loss,
                 calibration_method,spectral_radius,solver_residual,
                 edge_count,file_count,created_at)
                VALUES
                (:aid,:k,:loss,:method,:rho,:resid,:ec,:fc,:created)
            """),
            {
                "aid": aid,
                "k": kappa,
                "loss": calibration_loss,
                "method": calibration_method,
                "rho": rho,
                "resid": residual,
                "ec": len(weighted),
                "fc": len(result),
                "created": created,
            },
        )

        for dep_type, rate in type_rates.items():
            denominator = type_den[dep_type]
            numerator = float(rate) * denominator

            connection.execute(
                text("""
                    INSERT INTO remediation_type_strengths
                    (analysis_id,dependency_type,s_type,
                     source_commit_exposure,cochange_exposure)
                    VALUES (:aid,:t,:s,:d,:n)
                """),
                {
                    "aid": aid,
                    "t": dep_type,
                    "s": rate,
                    "d": denominator,
                    "n": numerator,
                },
            )

        for row in weighted.itertuples(index=False):
            connection.execute(
                text("""
                    INSERT INTO remediation_edge_weights
                    (analysis_id,from_file_id,to_file_id,dependency_types,
                     reference_count,n_i,n_ij,dependency_share,s_type,
                     edge_strength,kappa,weight)
                    VALUES
                    (:aid,:src,:dst,:types,:refs,:ni,:nij,:share,:st,
                     :strength,:k,:w)
                """),
                {
                    "aid": aid,
                    "src": str(row.from_file_id),
                    "dst": str(row.to_file_id),
                    "types": ",".join(row.types),
                    "refs": float(row.reference_count),
                    "ni": float(row.historical_n_i),
                    "nij": float(row.historical_n_ij),
                    "share": float(row.share),
                    "st": float(row.s_type),
                    "strength": float(row.edge_strength),
                    "k": kappa,
                    "w": float(row.weight),
                },
            )

        for row in result.itertuples(index=False):
            connection.execute(
                text("""
                    INSERT INTO adjusted_remediation_results
                    (analysis_id,analysis_file_id,total_principal,
                     adjusted_remediation_minutes,
                     additional_effort_minutes,kappa)
                    VALUES (:aid,:fid,:base,:adjusted,:extra,:k)
                """),
                {
                    "aid": aid,
                    "fid": str(row.file_id),
                    "base": float(row.total_principal),
                    "adjusted": float(row.adjusted_remediation_minutes),
                    "extra": float(row.additional_effort_minutes),
                    "k": kappa,
                },
            )

        # Optional update of detailed_file_insights, if the target column
        # and a usable file identifier are present.
        insight_cols = table_columns(engine, "detailed_file_insights")

        if "adjusted_remediation_minutes" in insight_cols:
            key_col = (
                "analysis_file_id"
                if "analysis_file_id" in insight_cols
                else "file_id"
                if "file_id" in insight_cols
                else None
            )

            if key_col:
                has_analysis = "analysis_id" in insight_cols

                for row in result.itertuples(index=False):
                    params = {
                        "fid": row.file_id,
                        "val": float(row.adjusted_remediation_minutes),
                    }

                    where = f"{key_col} = :fid"

                    if has_analysis:
                        where += " AND analysis_id = :aid"
                        params["aid"] = analysis_id

                    connection.execute(
                        text(
                            "UPDATE detailed_file_insights "
                            "SET adjusted_remediation_minutes = :val "
                            f"WHERE {where}"
                        ),
                        params,
                    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Leakage-aware dependency-adjusted remediation effort."
        )
    )

    parser.add_argument(
        "--analysis-id",
        required=True,
    )

    parser.add_argument(
        "--as-of-date",
        required=True,
        help=(
            "YYYY-MM-DD. Only observations strictly before this date "
            "are eligible."
        ),
    )

    parser.add_argument(
        "--database-url",
        default=os.getenv("DATABASE_URL"),
        help="SQLAlchemy URL; alternatively set DATABASE_URL.",
    )

    parser.add_argument(
        "--history-window-months",
        type=int,
        choices=WINDOW_MONTHS,
        default=12,
        help="Rolling historical window: 3, 6, 12, or 18 months. Default: 12.",
    )

    parser.add_argument(
        "--compare-windows",
        action="store_true",
        help=(
            "Compare edge-strength estimates across all supported windows. "
            "The selected window is still used for production."
        ),
    )

    parser.add_argument(
        "--min-distinct-dates",
        type=int,
        default=5,
        help="Minimum distinct dates required for chronological splitting.",
    )

    parser.add_argument(
        "--min-train-observations",
        type=int,
        default=1,
        help="Minimum number of fit-period rows.",
    )

    parser.add_argument(
        "--min-calibration-observations",
        type=int,
        default=1,
        help="Minimum number of calibration-period rows.",
    )

    parser.add_argument(
        "--min-test-observations",
        type=int,
        default=1,
        help="Minimum number of test-period rows.",
    )

    args = parser.parse_args()

    if not args.database_url:
        parser.error(
            "Provide --database-url or set DATABASE_URL."
        )

    if args.min_distinct_dates < 5:
        parser.error("--min-distinct-dates must be at least 5.")

    for name in (
        "min_train_observations",
        "min_calibration_observations",
        "min_test_observations",
    ):
        if getattr(args, name) < 1:
            parser.error(f"--{name.replace('_', '-')} must be at least 1.")

    try:
        as_of = date.fromisoformat(args.as_of_date)
    except ValueError:
        parser.error("--as-of-date must use YYYY-MM-DD format.")

    engine = create_engine(
        args.database_url,
        pool_pre_ping=True,
    )

    try:
        files, current_raw, history_raw = load_inputs(
            engine,
            args.analysis_id,
            as_of,
        )

        file_ids = set(files.file_id)

        current_edges = prepare_current_edges(
            current_raw,
            file_ids,
        )

        history = prepare_history(history_raw)

        # Select the production rolling window.
        production_history, window_start, as_of_cutoff = (
            select_history_window(
                history,
                as_of,
                args.history_window_months,
            )
        )

        production_history = prepare_history(production_history)

        print("\nHistorical window")
        print(f"  selected months: {args.history_window_months}")
        print(f"  start inclusive: {window_start.isoformat()}")
        print(f"  as-of exclusive: {as_of_cutoff.isoformat()}")
        print(f"  observations: {len(production_history)}")
        print(
            "  distinct dates: "
            f"{production_history['observation_date'].nunique()}"
        )

        # Strict coverage check: current edges must have historical evidence
        # within the selected production window.
        validate_current_history_coverage(
            current_edges,
            production_history,
        )

        # Optional sensitivity comparison across 3, 6, 12, and 18 months.
        if args.compare_windows:
            compare_history_windows(
                current_edges,
                history,
                as_of,
                args.history_window_months,
                min_distinct_dates=args.min_distinct_dates,
                min_train_observations=args.min_train_observations,
                min_calibration_observations=args.min_calibration_observations,
                min_test_observations=args.min_test_observations,
            )

        # Chronological calibration and untouched test evaluation.
        (
            kappa,
            calibration_loss,
            test_loss,
            _train,
            _pre_test,
            split_counts,
        ) = chronological_kappa(
            production_history,
            min_distinct_dates=args.min_distinct_dates,
            min_train_observations=args.min_train_observations,
            min_calibration_observations=args.min_calibration_observations,
            min_test_observations=args.min_test_observations,
        )

        # Production refit: all observations in the selected rolling window,
        # strictly before the as-of date. The test period is now historical
        # information available at this production as-of date.
        weighted, type_rates, type_den = calculate_weights(
            current_edges,
            production_history,
            kappa,
        )

        result, rho, residual, nnz, n = solve_effort(
            files,
            weighted,
        )

        persist(
            engine=engine,
            analysis_id=args.analysis_id,
            result=result,
            weighted=weighted,
            kappa=kappa,
            calibration_loss=calibration_loss,
            test_loss=test_loss,
            type_rates=type_rates,
            type_den=type_den,
            rho=rho,
            residual=residual,
            history_window_months=args.history_window_months,
            window_start=window_start,
            as_of_cutoff=as_of_cutoff,
        )

        print("\nLeakage-aware adjusted remediation calculation completed.")
        print(f"analysis_id: {args.analysis_id}")
        print(f"as_of_date: {as_of.isoformat()}")
        print(f"history_window_months: {args.history_window_months}")
        print(f"history_window_start: {window_start.date()}")
        print(f"history_window_end_exclusive: {as_of_cutoff.date()}")

        print(
            f"files: {len(result)} | "
            f"current dependency edges: {len(weighted)}"
        )

        print(
            f"historical observations: {len(production_history)}"
        )

        print("\nChronological split")
        for name, value in split_counts.items():
            print(f"  {name}: {value}")

        print(f"\nkappa: {kappa:.8g}")
        print(
            "calibration mean binomial log loss: "
            f"{calibration_loss:.10f}"
        )
        print(
            "untouched chronological test mean binomial log loss: "
            f"{test_loss:.10f}"
        )

        print(
            f"\nsparse matrix: {n} x {n} | non-zero entries: {nnz}"
        )
        print(
            f"spectral radius: {rho:.10f} | "
            f"solver residual: {residual:.3e}"
        )

        print("\nProduction dependency-type strengths:")
        for dep_type, strength in sorted(type_rates.items()):
            print(
                f"  {dep_type}: {strength:.6f} "
                f"(source-commit exposure={type_den[dep_type]:.3f})"
            )

        print("\nPersisted tables:")
        print("  adjusted_remediation_results")
        print("  remediation_effort_calibration")
        print("  remediation_type_strengths")
        print("  remediation_edge_weights")

        print("\nPreview:")
        print(
            result[
                [
                    "file_id",
                    "total_principal",
                    "adjusted_remediation_minutes",
                    "additional_effort_minutes",
                ]
            ].head(10).to_string(index=False)
        )

        return 0

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
