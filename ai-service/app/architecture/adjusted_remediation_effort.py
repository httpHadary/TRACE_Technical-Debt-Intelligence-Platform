#!/usr/bin/env python3
"""Calculate dependency-adjusted remediation effort from the existing TRACE database.

Inputs (environment):
  DATABASE_URL  SQLAlchemy URL, e.g. postgresql+psycopg://user:pass@host:5432/db

Required tables/views:
  analysis_files, file_sonar_metrics, vw_dependency_weight_inputs

Expected view columns:
  analysis_id, dependency_id (optional), from_file_id, to_file_id,
  dependency_types, reference_count, n_i, n_ij, total_refs_into_target, share

Outputs are persisted in the existing analysis tables:
  detailed_file_insights.base_remediation_minutes
  detailed_file_insights.adjusted_remediation_minutes
  analysis_summaries.total_adjusted_remediation
No CodeCharta execution.

Method:
  * Multi-type edges split exposure equally among their types.
  * Type strength is pooled co-change exposure / pooled source-commit exposure.
  * kappa is selected by leave-one-edge-out binomial predictive log loss over
    a logarithmic grid. This is NOT chronological validation; the input view
    contains aggregate counts rather than dated observations.
  * Edge posterior strength = (n_ij + kappa*s_type)/(n_i + kappa).
  * W[from_file, to_file] = edge_strength * dependency_share.
  * Solve (I-W) adjusted_effort = base_effort. Unstable systems are rejected;
    no arbitrary cycle cap is applied.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine


TYPE_ALIASES = {
    "usage": "usage", "use": "usage",
    "inheritance": "inheritance", "extends": "inheritance",
    "implementation": "implementation", "implements": "implementation",
}


class ArchitectureDataUnavailable(RuntimeError):
    """The analysis lacks enough graph or co-change evidence to calibrate."""


def parse_types(value: Any) -> list[str]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    if isinstance(value, (list, tuple, set)):
        raw = list(value)
    else:
        raw = str(value).replace("{", "").replace("}", "").replace("[", "").replace("]", "")
        raw = raw.replace("|", ",").replace(";", ",").replace("/", ",").split(",")
    found = []
    for item in raw:
        key = str(item).strip().lower()
        if key in TYPE_ALIASES and TYPE_ALIASES[key] not in found:
            found.append(TYPE_ALIASES[key])
    return found or ["unknown"]


def table_columns(engine: Engine, table_name: str) -> set[str]:
    insp = inspect(engine)
    if not insp.has_table(table_name):
        return set()
    return {c["name"] for c in insp.get_columns(table_name)}


def resolve_file_key(engine: Engine) -> str:
    cols = table_columns(engine, "analysis_files")
    if "analysis_file_id" in cols:
        return "analysis_file_id"
    if "file_id" in cols:
        return "file_id"
    raise RuntimeError("analysis_files must contain analysis_file_id or file_id.")


def load_inputs(engine: Engine, analysis_id: Any) -> tuple[pd.DataFrame, pd.DataFrame]:
    file_key = resolve_file_key(engine)
    sonar_cols = table_columns(engine, "file_sonar_metrics")
    if not {"analysis_file_id", "total_principal"}.issubset(sonar_cols):
        raise RuntimeError("file_sonar_metrics must contain analysis_file_id and total_principal.")
    af_cols = table_columns(engine, "analysis_files")
    if "analysis_id" not in af_cols:
        raise RuntimeError("analysis_files must contain analysis_id.")

    sonar_join = "sm.analysis_file_id = af." + file_key
    if "analysis_id" in sonar_cols:
        sonar_join += " AND sm.analysis_id = af.analysis_id"
    files_sql = text(f"""
        SELECT af.{file_key} AS file_id, COALESCE(sm.total_principal, 0) AS total_principal
        FROM analysis_files af
        LEFT JOIN file_sonar_metrics sm
          ON {sonar_join}
        WHERE af.analysis_id = :analysis_id
    """)
    files = pd.read_sql(files_sql, engine, params={"analysis_id": analysis_id})
    if files.empty:
        raise RuntimeError(f"No analysis files with total_principal found for analysis_id={analysis_id!r}.")
    if files["file_id"].duplicated().any():
        raise RuntimeError("Duplicate file IDs found after joining analysis_files to file_sonar_metrics.")
    files["total_principal"] = pd.to_numeric(files["total_principal"], errors="coerce").fillna(0.0)
    if (files["total_principal"] < 0).any():
        raise RuntimeError("total_principal contains negative values; remediation effort must be non-negative.")

    view_cols = table_columns(engine, "vw_dependency_weight_inputs")
    required = {"analysis_id", "from_file_id", "to_file_id", "dependency_types",
                "reference_count", "n_i", "n_ij", "total_refs_into_target"}
    missing = required - view_cols
    if missing:
        raise RuntimeError("vw_dependency_weight_inputs is missing required columns: " + ", ".join(sorted(missing)))
    edge_sql = text("""
        SELECT analysis_id, from_file_id, to_file_id, dependency_types,
               reference_count, n_i, n_ij, total_refs_into_target
        FROM vw_dependency_weight_inputs
        WHERE analysis_id = :analysis_id
    """)
    edges = pd.read_sql(edge_sql, engine, params={"analysis_id": analysis_id})
    if edges.empty:
        edges = pd.DataFrame(columns=["analysis_id", "from_file_id", "to_file_id", "dependency_types",
                                      "reference_count", "n_i", "n_ij", "total_refs_into_target"])
    return files, edges


def prepare_edges(edges: pd.DataFrame, file_ids: set[Any]) -> pd.DataFrame:
    if edges.empty:
        return edges.copy()
    e = edges.copy()
    for col in ["reference_count", "n_i", "n_ij", "total_refs_into_target"]:
        e[col] = pd.to_numeric(e[col], errors="coerce").fillna(0.0).astype(float)
    if (e[["reference_count", "n_i", "n_ij", "total_refs_into_target"]] < 0).any().any():
        raise RuntimeError("Dependency view contains negative counts.")
    if (e["n_ij"] > e["n_i"] + 1e-9).any():
        raise RuntimeError("vw_dependency_weight_inputs has n_ij > n_i; check the view's count definitions.")
    missing_ids = (set(e.from_file_id) | set(e.to_file_id)) - file_ids
    if missing_ids:
        sample = list(missing_ids)[:10]
        raise RuntimeError(f"Dependency view contains file IDs absent from the analysis/TD input (sample: {sample}).")
    if e.duplicated(["from_file_id", "to_file_id"]).any():
        raise RuntimeError("Expected one aggregated dependency row per directed file pair; duplicate pairs were found.")
    if (e["total_refs_into_target"] <= 0).any() and (e["reference_count"] > 0).any():
        bad = e[(e.total_refs_into_target <= 0) & (e.reference_count > 0)]
        raise RuntimeError(f"Non-positive total_refs_into_target for edges with references (rows: {len(bad)}).")
    # Recompute shares from the ERD's numerator and denominator to avoid trusting a stale derived value.
    e["share"] = np.where(e.total_refs_into_target > 0,
                           e.reference_count / e.total_refs_into_target, 0.0)
    if (e["share"] > 1.0 + 1e-8).any():
        raise RuntimeError("Computed dependency share exceeds 1; check reference counts and view aggregation.")
    e["types"] = e.dependency_types.map(parse_types)
    e["type_count"] = e.types.map(len)
    e["n_i"] = e.n_i.clip(lower=0)
    e["n_ij"] = e.n_ij.clip(lower=0)
    return e


def type_exposures(e: pd.DataFrame) -> tuple[dict[str, float], dict[str, float]]:
    denom: dict[str, float] = {}
    numer: dict[str, float] = {}
    for row in e.itertuples(index=False):
        q = 1.0 / len(row.types)
        for t in row.types:
            denom[t] = denom.get(t, 0.0) + q * float(row.n_i)
            numer[t] = numer.get(t, 0.0) + q * float(row.n_ij)
    return denom, numer


def choose_kappa(e: pd.DataFrame) -> tuple[float, float, dict[str, float], dict[str, float]]:
    """LOO predictive calibration; returns kappa, mean loss, final type rates, exposures."""
    if e.empty:
        raise RuntimeError("Cannot calibrate kappa because the dependency view contains no edges.")
    den, num = type_exposures(e)
    type_rates = {t: num[t] / den[t] for t in den if den[t] > 0}
    if not type_rates:
        raise RuntimeError("Cannot estimate s_type: no positive source-commit exposure (n_i) exists.")

    valid = []
    for idx, row in e.iterrows():
        ni, nij = float(row.n_i), float(row.n_ij)
        if ni <= 0:
            continue
        q = 1.0 / len(row.types)
        loo_rates = []
        for t in row.types:
            d = den.get(t, 0.0) - q * ni
            n = num.get(t, 0.0) - q * nij
            if d > 1e-12:
                loo_rates.append(float(np.clip(n / d, 1e-9, 1 - 1e-9)))
        if loo_rates:
            valid.append((ni, nij, float(np.mean(loo_rates))))
    if len(valid) < 2:
        raise RuntimeError(
            "Not enough independent edge exposure to calibrate kappa by leave-one-edge-out validation. "
            "Add more dependency/co-change observations or provide dated historical observations for temporal validation."
        )

    # The likelihood is evaluated on the observed co-change count for each held-out edge.
    # Fractional type allocation affects the prior rate, not the held-out edge's count.
    grid = np.logspace(-4, 5, 361)
    losses = []
    for k in grid:
        total = 0.0
        observations = 0
        for ni, nij, prior in valid:
            p = (nij + k * prior) / (ni + k)
            p = float(np.clip(p, 1e-12, 1 - 1e-12))
            total -= nij * math.log(p) + (ni - nij) * math.log1p(-p)
            observations += 1
        losses.append(total / observations)
    best = int(np.argmin(losses))
    return float(grid[best]), float(losses[best]), type_rates, den


def calculate_weights(e: pd.DataFrame, kappa: float, type_rates: dict[str, float]) -> pd.DataFrame:
    if e.empty:
        return e.copy()
    out = e.copy()
    out["s_type"] = out.types.map(lambda ts: float(np.mean([type_rates.get(t, np.nan) for t in ts])))
    if out.s_type.isna().any():
        raise RuntimeError("A dependency type has no estimable type-level strength.")
    out["edge_strength"] = np.where(
        out.n_i + kappa > 0,
        (out.n_ij + kappa * out.s_type) / (out.n_i + kappa),
        out.s_type,
    )
    out["weight"] = out.edge_strength * out.share
    if (out.weight < -1e-12).any() or (out.weight > 1 + 1e-8).any():
        raise RuntimeError("Calculated edge weights are outside [0,1].")
    return out


def solve_effort(files: pd.DataFrame, edges: pd.DataFrame) -> tuple[pd.DataFrame, float, float]:
    ids = files.file_id.tolist()
    index = {fid: i for i, fid in enumerate(ids)}
    n = len(ids)
    W = np.zeros((n, n), dtype=float)
    for row in edges.itertuples(index=False):
        # Row i is dependent/source; column j is its dependency/target.
        W[index[row.from_file_id], index[row.to_file_id]] += float(row.weight)
    rho = float(max(abs(np.linalg.eigvals(W)))) if n else 0.0
    if rho >= 1.0 - 1e-10:
        raise RuntimeError(
            f"Dependency propagation is not contractive (spectral radius={rho:.8f}). "
            "No arbitrary cycle cap was applied. Review cyclic dependencies/weights before proceeding."
        )
    A = np.eye(n) - W
    base = files.total_principal.to_numpy(dtype=float)
    adjusted = np.linalg.solve(A, base)
    residual = float(np.linalg.norm(A @ adjusted - base, ord=np.inf))
    if not np.isfinite(adjusted).all() or (adjusted < -1e-8).any():
        raise RuntimeError("The linear system produced invalid or negative adjusted effort.")
    result = files.copy()
    result["adjusted_remediation_minutes"] = np.maximum(adjusted, 0.0)
    result["additional_effort_minutes"] = result.adjusted_remediation_minutes - result.total_principal
    return result, rho, residual


def persist(engine: Engine, analysis_id: Any, result: pd.DataFrame) -> None:
    """Write the model output into the existing analysis tables."""
    with engine.begin() as conn:
        for row in result.itertuples(index=False):
            conn.execute(text("""INSERT INTO detailed_file_insights
                (analysis_file_id,analysis_id,base_remediation_minutes,adjusted_remediation_minutes)
                VALUES (:fid,:aid,:base,:adjusted)
                ON CONFLICT (analysis_file_id,analysis_id) DO UPDATE SET
                base_remediation_minutes=EXCLUDED.base_remediation_minutes,
                adjusted_remediation_minutes=EXCLUDED.adjusted_remediation_minutes"""),
                {"fid": int(row.file_id), "aid": int(analysis_id),
                 "base": float(row.total_principal),
                 "adjusted": float(row.adjusted_remediation_minutes)})
        conn.execute(text("""INSERT INTO analysis_summaries
            (analysis_id,total_adjusted_remediation,calculated_at)
            VALUES (:aid,:total,now()) ON CONFLICT (analysis_id) DO UPDATE SET
            total_adjusted_remediation=EXCLUDED.total_adjusted_remediation,calculated_at=now()"""),
            {"aid": int(analysis_id),
             "total": float(result.adjusted_remediation_minutes.sum())})


def calculate_and_persist(engine: Engine, analysis_id: Any) -> dict[str, Any]:
    files, raw_edges = load_inputs(engine, analysis_id)
    edges = prepare_edges(raw_edges, set(files.file_id))
    if edges.empty:
        raise ArchitectureDataUnavailable("No dependency edges were found for this analysis.")
    try:
        kappa, loss, type_rates, type_den = choose_kappa(edges)
    except RuntimeError as exc:
        if "no positive source-commit exposure" in str(exc) or "Not enough independent edge exposure" in str(exc):
            raise ArchitectureDataUnavailable(str(exc)) from exc
        raise
    weighted = calculate_weights(edges, kappa, type_rates)
    result, rho, residual = solve_effort(files, weighted)
    persist(engine, analysis_id, result)
    return {
        "fileCount": len(result), "dependencyEdges": len(weighted),
        "kappa": kappa, "calibrationLoss": loss,
        "spectralRadius": rho, "solverResidual": residual,
        "totalBaseMinutes": float(result.total_principal.sum()),
        "totalAdjustedMinutes": float(result.adjusted_remediation_minutes.sum()),
        "typeStrengths": type_rates,
        "sourceCommitExposure": type_den,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate and persist dependency-adjusted remediation effort.")
    parser.add_argument("--analysis-id", required=True, help="Existing analysis_id to calculate.")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL"),
                        help="SQLAlchemy connection URL; alternatively set DATABASE_URL.")
    args = parser.parse_args()
    if not args.database_url:
        parser.error("Provide --database-url or set the DATABASE_URL environment variable.")

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        summary = calculate_and_persist(engine, args.analysis_id)
        print("\nAdjusted remediation effort calculation completed.")
        print(f"analysis_id: {args.analysis_id}")
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
