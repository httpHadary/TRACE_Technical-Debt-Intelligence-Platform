#!/usr/bin/env python3
"""Calculate dependency-adjusted remediation effort from the existing TRACE database.

Inputs (environment):
  DATABASE_URL  SQLAlchemy URL, e.g. postgresql+psycopg://user:pass@host:5432/db

Required tables/views:
  analysis_files, file_sonar_metrics, vw_dependency_weight_inputs

Expected view columns:
  analysis_id, dependency_id (optional), from_file_id, to_file_id,
  dependency_types, reference_count, n_i, n_ij, total_refs_into_target, share

Outputs are persisted in these script-owned tables:
  adjusted_remediation_results
  remediation_effort_calibration
  remediation_type_strengths
  remediation_edge_weights

If detailed_file_insights exists and has compatible key columns, its
adjusted_remediation_minutes column is also updated. No CodeCharta execution.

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
from datetime import datetime, timezone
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
        SELECT af.{file_key} AS file_id, sm.total_principal
        FROM analysis_files af
        JOIN file_sonar_metrics sm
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


def ensure_output_tables(engine: Engine) -> None:
    ddl = [
        """CREATE TABLE IF NOT EXISTS remediation_effort_calibration (
            analysis_id VARCHAR(255) PRIMARY KEY,
            kappa DOUBLE PRECISION NOT NULL,
            loo_mean_binomial_log_loss DOUBLE PRECISION NOT NULL,
            calibration_method VARCHAR(120) NOT NULL,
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
    with engine.begin() as conn:
        for statement in ddl:
            conn.execute(text(statement))


def persist(engine: Engine, analysis_id: Any, result: pd.DataFrame, weighted: pd.DataFrame,
            kappa: float, loss: float, type_rates: dict[str, float], type_den: dict[str, float],
            rho: float, residual: float) -> None:
    ensure_output_tables(engine)
    aid = str(analysis_id)
    now = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        # Replace this analysis' previous calculated records atomically.
        for table in ["remediation_type_strengths", "remediation_edge_weights", "adjusted_remediation_results"]:
            conn.execute(text(f"DELETE FROM {table} WHERE analysis_id = :aid"), {"aid": aid})
        conn.execute(text("DELETE FROM remediation_effort_calibration WHERE analysis_id = :aid"), {"aid": aid})
        conn.execute(text("""INSERT INTO remediation_effort_calibration
            (analysis_id,kappa,loo_mean_binomial_log_loss,calibration_method,spectral_radius,
             solver_residual,edge_count,file_count,created_at)
            VALUES (:aid,:k,:loss,:method,:rho,:resid,:ec,:fc,:created)"""),
            {"aid": aid, "k": kappa, "loss": loss,
             "method": "leave-one-edge-out binomial predictive log loss; log-spaced grid",
             "rho": rho, "resid": residual, "ec": len(weighted), "fc": len(result), "created": now})

        for t, rate in type_rates.items():
            # Exposure and numerator are recomputed with the same fractional multi-type allocation.
            sub = weighted[weighted.types.map(lambda ts: t in ts)] if not weighted.empty else weighted
            numerator = 0.0
            for row in sub.itertuples(index=False):
                numerator += float(row.n_ij) / len(row.types)
            conn.execute(text("""INSERT INTO remediation_type_strengths
                (analysis_id,dependency_type,s_type,source_commit_exposure,cochange_exposure)
                VALUES (:aid,:t,:s,:d,:n)"""),
                {"aid": aid, "t": t, "s": rate, "d": type_den[t], "n": numerator})

        for row in weighted.itertuples(index=False):
            conn.execute(text("""INSERT INTO remediation_edge_weights
                (analysis_id,from_file_id,to_file_id,dependency_types,reference_count,n_i,n_ij,
                 dependency_share,s_type,edge_strength,kappa,weight)
                VALUES (:aid,:src,:dst,:types,:refs,:ni,:nij,:share,:st,:strength,:k,:w)"""),
                {"aid": aid, "src": str(row.from_file_id), "dst": str(row.to_file_id),
                 "types": ",".join(row.types), "refs": float(row.reference_count),
                 "ni": float(row.n_i), "nij": float(row.n_ij), "share": float(row.share),
                 "st": float(row.s_type), "strength": float(row.edge_strength), "k": kappa,
                 "w": float(row.weight)})

        for row in result.itertuples(index=False):
            conn.execute(text("""INSERT INTO adjusted_remediation_results
                (analysis_id,analysis_file_id,total_principal,adjusted_remediation_minutes,
                 additional_effort_minutes,kappa)
                VALUES (:aid,:fid,:base,:adjusted,:extra,:k)"""),
                {"aid": aid, "fid": str(row.file_id), "base": float(row.total_principal),
                 "adjusted": float(row.adjusted_remediation_minutes),
                 "extra": float(row.additional_effort_minutes), "k": kappa})

        # Best-effort update of the existing detailed_file_insights table, if compatible.
        insight_cols = table_columns(engine, "detailed_file_insights")
        if "adjusted_remediation_minutes" in insight_cols:
            key_col = "analysis_file_id" if "analysis_file_id" in insight_cols else (
                "file_id" if "file_id" in insight_cols else None)
            if key_col:
                has_analysis = "analysis_id" in insight_cols
                for row in result.itertuples(index=False):
                    params = {"fid": row.file_id, "val": float(row.adjusted_remediation_minutes)}
                    where = f"{key_col} = :fid"
                    if has_analysis:
                        where += " AND analysis_id = :aid"
                        params["aid"] = analysis_id
                    conn.execute(text(f"UPDATE detailed_file_insights SET adjusted_remediation_minutes = :val WHERE {where}"), params)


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
        files, raw_edges = load_inputs(engine, args.analysis_id)
        edges = prepare_edges(raw_edges, set(files.file_id))
        if edges.empty:
            raise RuntimeError("No dependency edges were found; cannot estimate type strengths or kappa.")
        kappa, loss, type_rates, type_den = choose_kappa(edges)
        weighted = calculate_weights(edges, kappa, type_rates)
        result, rho, residual = solve_effort(files, weighted)
        persist(engine, args.analysis_id, result, weighted, kappa, loss, type_rates, type_den, rho, residual)

        print("\nAdjusted remediation effort calculation completed.")
        print(f"analysis_id: {args.analysis_id}")
        print(f"files: {len(result)} | dependency edges: {len(weighted)}")
        print(f"kappa: {kappa:.6g} | LOO mean binomial log loss: {loss:.8f}")
        print(f"spectral radius: {rho:.8f} | solver residual: {residual:.3e}")
        print("\nEstimated type strengths:")
        for t, s in sorted(type_rates.items()):
            print(f"  {t}: {s:.6f} (source-commit exposure={type_den[t]:.3f})")
        print("\nPersisted tables:")
        print("  adjusted_remediation_results")
        print("  remediation_effort_calibration")
        print("  remediation_type_strengths")
        print("  remediation_edge_weights")
        if "adjusted_remediation_minutes" in table_columns(engine, "detailed_file_insights"):
            print("  detailed_file_insights.adjusted_remediation_minutes updated where matching rows exist")
        print("\nPreview:")
        print(result[["file_id", "total_principal", "adjusted_remediation_minutes",
                      "additional_effort_minutes"]].head(10).to_string(index=False))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
