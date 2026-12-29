#!/usr/bin/env python3
"""
TRACE - Adjusted Remediation Effort (ARE)

Model
    s_type = sum(n_ij) / sum(n_i)           (multi-type rows split equally)
    s_ij   = (n_ij + kappa * s_type) / (n_i + kappa)
    w_ij   = s_ij * reference_share
    (I - W) x = r
    W rows are dependent files, columns are dependency targets.

Install (Python 3.9+)
    pip install "numpy>=1.23" "pandas>=2.0" "scipy>=1.9" "SQLAlchemy>=2.0" psycopg2-binary

Run
    export TRACE_DATABASE_URL="postgresql+psycopg2://user:password@localhost:5432/trace"
    python trace_are.py --analysis-id 42 --as-of-date 2026-12-01 \
        --history-semantics incremental --confirm-full-history --dry-run

Remove --dry-run to write the four output tables.

Assumptions the schema cannot prove (check them before trusting a run)
    1. analysis_id covers the whole history of one repository.
    2. File IDs are stable across all observation dates.
    3. observation_date is the END of the observed period.
    4. The temporal view has a row for every edge and period with n_i > 0,
       including rows where n_ij = 0.
"""

import argparse
import hashlib
import json
import logging
import math
import os
import platform
import sys
import uuid
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import scipy
import sqlalchemy as sa
from scipy.sparse import csr_matrix, identity
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

LOG = logging.getLogger("trace_are")

TYPE_ALIASES = {
    "usage": "usage", "use": "usage",
    "inheritance": "inheritance", "extends": "inheritance",
    "implementation": "implementation", "implements": "implementation",
}
KAPPA_GRID = np.logspace(-4, 5, 361)
TOL = 1e-8
EPS = 1e-12
EDGE = ["from_file_id", "to_file_id"]

VIEW_COLUMNS = {
    "vw_td_mart_findings": ["analysis_id", "analysis_file_id", "total_principal"],
    "vw_dependency_weight_inputs": [
        "analysis_id", "dependency_id", "from_file_id", "to_file_id",
        "dependency_types", "reference_count", "n_i", "n_ij",
        "total_refs_into_target", "reference_share"],
    "vw_dependency_temporal_observations": [
        "analysis_id", "observation_date", "from_file_id", "to_file_id",
        "dependency_types", "n_i", "n_ij"],
}


# ---------------------------------------------------------------- validation

def parse_types(value):
    if value is None:
        raise ValueError("dependency_types cannot be NULL.")
    if isinstance(value, (list, tuple, set, np.ndarray)):
        raw = list(value)
    else:
        raw = (str(value).strip().strip("{}[]()")
               .replace("|", ",").replace(";", ",").replace("/", ",").split(","))
    parsed, unknown = set(), set()
    for item in raw:
        key = str(item).strip().strip("\"'").lower()
        if not key:
            continue
        if key in TYPE_ALIASES:
            parsed.add(TYPE_ALIASES[key])
        else:
            unknown.add(key)
    if unknown:
        raise ValueError(f"Unknown dependency types: {sorted(unknown)}")
    if not parsed:
        raise ValueError("At least one dependency type is required.")
    return tuple(sorted(parsed))


def clean(frame, numeric, source):
    """Reject NULLs, then force the listed columns to finite non-negative floats."""
    for column in frame.columns:
        if frame[column].isna().any():
            raise ValueError(f"{source}.{column} contains NULL values.")
    frame = frame.copy()
    for column in numeric:
        values = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f"{source}.{column} must be finite and non-negative.")
        frame[column] = values
    return frame


def check_counts(frame, source):
    for column in ("n_i", "n_ij"):
        if (frame[column] % 1 != 0).any():
            raise ValueError(f"{source}.{column} must contain integer counts.")
    if (frame["n_ij"] > frame["n_i"]).any():
        raise ValueError(f"{source}: n_ij cannot exceed n_i.")


# ---------------------------------------------------------------- loading

def load_inputs(engine, analysis_id):
    inspector = sa.inspect(engine)
    for name, required in VIEW_COLUMNS.items():
        if not inspector.has_table(name):
            raise ValueError(f"Required view does not exist: {name}")
        missing = set(required) - {c["name"] for c in inspector.get_columns(name)}
        if missing:
            raise ValueError(f"{name} is missing columns: {sorted(missing)}")

    options = {}
    if engine.dialect.name == "postgresql":
        options["isolation_level"] = "REPEATABLE READ"  # one consistent snapshot

    frames = []
    with engine.connect().execution_options(**options) as conn:
        for name, columns in VIEW_COLUMNS.items():
            query = sa.text(f"SELECT {', '.join(columns)} FROM {name} "
                            "WHERE analysis_id = :analysis_id")
            frame = pd.read_sql(query, conn, params={"analysis_id": analysis_id})
            if frame.empty:
                raise ValueError(f"{name} has no rows for analysis_id={analysis_id}.")
            frames.append(frame)
    return tuple(frames)


def fingerprint(frame):
    text = frame.astype(str)
    text = text.sort_values(list(text.columns)).to_csv(index=False)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------- preparation

def prepare_findings(findings):
    findings = clean(findings[["analysis_file_id", "total_principal"]],
                     ["total_principal"], "findings")
    findings["file_id"] = findings["analysis_file_id"].astype(str)
    if findings["file_id"].duplicated().any():
        raise ValueError("Duplicate analysis_file_id values.")
    return findings[["file_id", "total_principal"]].sort_values("file_id").reset_index(drop=True)


def prepare_current_edges(current, file_ids):
    edges = clean(current, ["reference_count", "n_i", "n_ij",
                            "total_refs_into_target", "reference_share"], "current")
    check_counts(edges, "current")
    for column in EDGE + ["dependency_id"]:
        edges[column] = edges[column].astype(str)
    if edges["dependency_id"].duplicated().any():
        raise ValueError("dependency_id must be unique per analysis.")
    if edges.duplicated(EDGE).any():
        raise ValueError("Duplicate directed dependency pairs detected.")
    missing = (set(edges["from_file_id"]) | set(edges["to_file_id"])) - set(file_ids)
    if missing:
        raise ValueError(f"Dependency endpoints missing from findings: {sorted(missing)[:10]}")
    if (edges["total_refs_into_target"] <= 0).any():
        raise ValueError("total_refs_into_target must be positive.")
    if (edges["reference_count"] > edges["total_refs_into_target"]).any():
        raise ValueError("reference_count cannot exceed total_refs_into_target.")
    expected = edges["reference_count"] / edges["total_refs_into_target"]
    if not np.allclose(edges["reference_share"], expected, rtol=1e-7, atol=1e-10):
        raise ValueError("reference_share does not match "
                         "reference_count / total_refs_into_target. Check the view.")
    if (edges["reference_share"] > 1 + TOL).any():
        raise ValueError("reference_share must be in [0, 1].")
    if (edges.groupby("to_file_id")["reference_share"].sum() > 1 + 1e-6).any():
        raise ValueError("reference_share sums to more than 1 for some target file. "
                         "total_refs_into_target is inconsistent with the edge rows.")
    edges["types"] = edges["dependency_types"].map(parse_types)
    return edges.sort_values("dependency_id").reset_index(drop=True)


def cumulative_to_increments(history):
    """Turn running totals into per-period counts.

    An edge's first row is its whole past. If that row appears after the first
    snapshot, it is kept as history but never scored as a new outcome.
    """
    history = history.sort_values(EDGE + ["observation_date"]).copy()
    grouped = history.groupby(EDGE, sort=False)
    first = grouped.cumcount() == 0
    for column in ("n_i", "n_ij"):
        delta = grouped[column].diff()
        history[column] = delta.where(~first, history[column])
    if (history["n_i"] < 0).any() or (history["n_ij"] < 0).any():
        raise ValueError("Cumulative counts decrease. The data is not cumulative, "
                         "or a counter was reset (rename, rewritten history).")
    if (history["n_ij"] > history["n_i"]).any():
        raise ValueError("A cumulative increment has n_ij > n_i.")
    history["scoreable"] = ~(first & (history["observation_date"]
                                      > history["observation_date"].min()))
    return history


def prepare_history(history, as_of_date, semantics):
    if semantics == "overlapping":
        raise ValueError(
            "Overlapping windows cannot be de-duplicated from aggregate counts. "
            "Rebuild the view with disjoint periods (or from commit-level data).")
    if semantics not in ("incremental", "cumulative"):
        raise ValueError(f"Unknown history semantics: {semantics}")
    history = clean(history.drop(columns="analysis_id", errors="ignore"),
                    ["n_i", "n_ij"], "history")
    check_counts(history, "history")
    history["observation_date"] = pd.to_datetime(
        history["observation_date"], errors="coerce", utc=True)
    if history["observation_date"].isna().any():
        raise ValueError("Invalid observation_date values.")
    cutoff = pd.Timestamp(datetime.combine(as_of_date, datetime.min.time()), tz="UTC")
    history = history[history["observation_date"] < cutoff].copy()
    if history.empty:
        raise ValueError("No historical observations exist before as_of_date.")
    for column in EDGE:
        history[column] = history[column].astype(str)
    history["types"] = history["dependency_types"].map(parse_types)
    if history.duplicated(["observation_date"] + EDGE).any():
        raise ValueError("Duplicate observations for the same date and edge.")
    if semantics == "cumulative":
        history = cumulative_to_increments(history)
    else:
        history["scoreable"] = True
        if (history.groupby(["observation_date", "from_file_id"])["n_i"].nunique() > 1).any():
            LOG.warning("n_i differs between edges of one source file on one date.")
    if not ((history["n_i"] > 0) & (history["n_ij"] == 0)).any():
        LOG.warning("No rows with n_ij = 0. If the view drops them, strengths are too high.")
    return history.sort_values(["observation_date"] + EDGE).reset_index(drop=True)


# ---------------------------------------------------------------- estimation

def estimate_type_rates(history):
    """Return (rates, exposure, successes) with equal fractional allocation."""
    share = 1.0 / history["types"].map(len)
    long = pd.DataFrame({
        "types": history["types"],
        "exposure": history["n_i"] * share,
        "successes": history["n_ij"] * share,
    }).explode("types")
    sums = long.groupby("types")[["exposure", "successes"]].sum()
    sums = sums[sums["exposure"] > 0]
    if sums.empty:
        raise ValueError("No positive exposure for any dependency type.")
    rates = (sums["successes"] / sums["exposure"]).to_dict()
    return rates, sums["exposure"].to_dict(), sums["successes"].to_dict()


def edge_inputs(rows, history):
    """Historical n_i, n_ij and type prior for each row, using only `history`."""
    rates = estimate_type_rates(history)[0]
    totals = history.groupby(EDGE)[["n_i", "n_ij"]].sum()
    keys = pd.MultiIndex.from_frame(rows[EDGE])
    past = totals.reindex(keys).fillna(0.0)
    unseen = set().union(*rows["types"]) - set(rates)
    if unseen:
        raise ValueError(f"Dependency types without historical exposure: {sorted(unseen)}")
    prior = np.array([np.mean([rates[t] for t in types]) for types in rows["types"]])
    return past["n_i"].to_numpy(), past["n_ij"].to_numpy(), prior


def smooth(n_i, n_ij, prior, kappa):
    return (n_ij + kappa * prior) / (n_i + kappa)


def scoring_set(history, target_dates, scheme, allow_unseen):
    """Arrays for scoring the target dates.

    static:  one fit on everything before the first target date.
    rolling: each date is predicted from everything before that date.
    """
    blocks = [target_dates] if scheme == "static" else [[d] for d in target_dates]
    parts = []
    for block in blocks:
        past = history[history["observation_date"] < block[0]]
        rows = history[history["observation_date"].isin(block)
                       & history["scoreable"] & (history["n_i"] > 0)]
        if rows.empty:
            continue
        h_i, h_ij, prior = edge_inputs(rows, past)
        if not allow_unseen and (h_i == 0).any():
            raise ValueError("A scored edge has no prior observations.")
        parts.append((h_i, h_ij, prior, rows["n_i"].to_numpy(), rows["n_ij"].to_numpy()))
    if not parts:
        raise ValueError("A scoring partition has no positive exposure.")
    return tuple(np.concatenate(column) for column in zip(*parts))


def log_loss(data, kappa):
    """Mean Bernoulli log loss per trial. kappa=inf means type prior only."""
    h_i, h_ij, prior, trials, successes = data
    p = prior if math.isinf(kappa) else smooth(h_i, h_ij, prior, kappa)
    p = np.clip(p, EPS, 1 - EPS)
    loss = -(successes * np.log(p) + (trials - successes) * np.log1p(-p))
    return float(loss.sum() / trials.sum())


def calibrate(history, scheme="static", allow_unseen=True):
    """60/20/20 split on distinct dates. The test dates never affect kappa."""
    dates = list(pd.Series(history["observation_date"].unique()).sort_values())
    n = len(dates)
    if n < 5:
        raise ValueError("At least five distinct observation dates are required.")
    train_end = max(1, int(n * 0.6))
    cal_end = min(max(train_end + 1, int(n * 0.8)), n - 1)

    cal = scoring_set(history, dates[train_end:cal_end], scheme, allow_unseen)
    losses = np.array([log_loss(cal, k) for k in KAPPA_GRID])
    best = int(np.argmin(losses))
    kappa = float(KAPPA_GRID[best])
    near = KAPPA_GRID[losses <= losses[best] * 1.001]
    if best in (0, len(KAPPA_GRID) - 1):
        LOG.warning("Selected kappa %.3g is on the edge of the grid.", kappa)

    test = scoring_set(history, dates[cal_end:], scheme, allow_unseen)
    return {
        "kappa": kappa,
        "calibration_log_loss": float(losses[best]),
        "test_log_loss": log_loss(test, kappa),
        "calibration_prior_only_loss": log_loss(cal, math.inf),
        "test_prior_only_loss": log_loss(test, math.inf),
        "kappa_within_0.1pct": [float(near.min()), float(near.max())],
        "kappa_on_grid_boundary": best in (0, len(KAPPA_GRID) - 1),
        "test_unseen_trial_share": float(test[3][test[0] == 0].sum() / test[3].sum()),
        "dates": {"train_end": str(dates[train_end - 1]),
                  "calibration_end": str(dates[cal_end - 1]),
                  "test_end": str(dates[-1])},
    }


def calculate_weights(current, history, kappa, allow_unseen=True, max_fallback_share=1.0):
    n_i, n_ij, prior = edge_inputs(current, history)
    fallback = n_i == 0
    if fallback.all():
        raise ValueError("No current edge has any history. File IDs probably differ "
                         "between the current and temporal views.")
    if fallback.any() and not allow_unseen:
        raise ValueError(f"{int(fallback.sum())} current edges have no history.")
    if fallback.mean() > max_fallback_share:
        raise ValueError(f"Prior fallback share {fallback.mean():.1%} exceeds the limit.")
    out = current.copy()
    out["historical_n_i"] = n_i
    out["historical_n_ij"] = n_ij
    out["s_type"] = prior
    out["edge_strength"] = smooth(n_i, n_ij, prior, kappa)
    out["weight"] = out["edge_strength"] * out["reference_share"]
    out["is_prior_fallback"] = fallback
    w = out["weight"].to_numpy()
    if not np.isfinite(w).all() or (w < 0).any() or (w > 1 + TOL).any():
        raise ValueError("Dependency weights must be finite and within [0, 1].")
    return out


# ---------------------------------------------------------------- linear algebra

def perron_bounds(block, max_iter=20000):
    """Lower and upper bounds on rho of an irreducible non-negative matrix."""
    x = np.ones(block.shape[0])
    low, high = 0.0, np.inf
    for _ in range(max_iter):
        y = block @ x + x                    # iterate on B + I (primitive)
        ratio = y / x
        low, high = ratio.min() - 1.0, ratio.max() - 1.0
        if high - low < 1e-10 or low >= 1.0:
            break
        x = y / y.max()
    return float(max(low, 0.0)), float(high)


def spectral_radius(W, dense_limit=500):
    """rho(W) for W >= 0: the largest rho over strongly connected components.

    Exact 0 for an acyclic graph. For large components the certified upper
    bound is returned.
    """
    if W.nnz == 0:
        return 0.0
    count, labels = connected_components(W, directed=True, connection="strong")
    order = np.argsort(labels, kind="stable")
    groups = np.split(order, np.cumsum(np.bincount(labels, minlength=count))[:-1])
    diagonal = W.diagonal()
    rho = 0.0
    for nodes in groups:
        if len(nodes) == 1:
            value = float(diagonal[nodes[0]])
        else:
            block = W[nodes][:, nodes]
            if len(nodes) <= dense_limit:
                value = float(np.max(np.abs(np.linalg.eigvals(block.toarray()))))
            else:
                low, value = perron_bounds(block)
                if low < 1.0 <= value:
                    raise RuntimeError("Cannot certify spectral radius < 1.")
        rho = max(rho, value)
    return rho


def solve_adjusted_effort(findings, edges):
    index = {f: i for i, f in enumerate(findings["file_id"])}
    size = len(index)
    W = csr_matrix(
        (edges["weight"].to_numpy(dtype=float),
         (edges["from_file_id"].map(index).to_numpy(),
          edges["to_file_id"].map(index).to_numpy())),
        shape=(size, size))
    W.eliminate_zeros()
    rho = spectral_radius(W)
    if rho >= 1 - 1e-10:
        raise ValueError(f"Spectral radius must be below 1, got {rho}.")

    system = (identity(size, format="csr") - W).tocsc()
    r = findings["total_principal"].to_numpy(dtype=float)
    x = np.atleast_1d(spsolve(system, r))
    if not np.isfinite(x).all():
        raise ValueError("Solver returned non-finite values.")

    residual = float(np.max(np.abs(system @ x - r)))
    norm_a = float(np.max(np.asarray(abs(system).sum(axis=1))))
    scale = norm_a * np.max(np.abs(x)) + np.max(np.abs(r))
    if residual > 1e-10 * max(scale, 1.0):
        raise ValueError(f"Solver residual too large: {residual}")
    slack = TOL * max(1.0, float(np.max(r)))
    if (x < -slack).any() or (x - r < -slack).any():
        raise ValueError("Solution violates x >= r >= 0.")

    result = findings.copy()
    result["adjusted_remediation_minutes"] = np.maximum(x, r)
    result["additional_effort_minutes"] = result["adjusted_remediation_minutes"] - r
    return result, rho, residual


# ---------------------------------------------------------------- pipeline

def compute(findings, current, history, as_of_date, semantics, scheme="static",
            allow_unseen=True, max_fallback_share=1.0):
    """Everything except database access."""
    hashes = {"findings": fingerprint(findings), "current": fingerprint(current),
              "history": fingerprint(history)}
    findings = prepare_findings(findings)
    current = prepare_current_edges(current, findings["file_id"])
    history = prepare_history(history, as_of_date, semantics)
    calibration = calibrate(history, scheme, allow_unseen)
    weighted = calculate_weights(current, history, calibration["kappa"],
                                 allow_unseen, max_fallback_share)

    mismatch = int((((weighted["n_i"] != weighted["historical_n_i"])
                     | (weighted["n_ij"] != weighted["historical_n_ij"]))
                    & ~weighted["is_prior_fallback"]).sum())
    if mismatch:
        LOG.warning("%d edges: current view n_i/n_ij differ from summed history "
                    "(expected if the cutoffs or definitions differ).", mismatch)

    result, rho, residual = solve_adjusted_effort(findings, weighted)
    rates, exposure, successes = estimate_type_rates(history)
    with open(__file__, "rb") as handle:
        code_hash = hashlib.sha256(handle.read()).hexdigest()
    method = {
        "split": "chronological 60/20/20 by distinct date",
        "scheme": scheme,
        "loss": "Bernoulli composite log loss per trial",
        "production_fit": "all history before as_of_date",
        "history_semantics": semantics,
        "allow_unseen_edges": allow_unseen,
        "max_fallback_share": max_fallback_share,
        "prior_fallback_share": float(weighted["is_prior_fallback"].mean()),
        "current_vs_history_count_mismatches": mismatch,
        "diagnostics": calibration,
        "input_sha256": hashes,
        "code_sha256": code_hash,
        "versions": {"python": platform.python_version(), "numpy": np.__version__,
                     "pandas": pd.__version__, "scipy": scipy.__version__,
                     "sqlalchemy": sa.__version__},
    }
    return {"calibration": calibration, "method": method, "weighted": weighted,
            "result": result, "rates": rates, "exposure": exposure,
            "successes": successes, "rho": rho, "residual": residual}


# ---------------------------------------------------------------- persistence

def output_tables():
    meta = sa.MetaData()

    def col(name, kind, key=False):
        return sa.Column(name, kind, primary_key=key, nullable=False, autoincrement=False)

    num, ident = sa.Float(precision=53), sa.String(255)

    def run(key=True):
        return col("run_id", sa.String(36), key)

    sa.Table("remediation_effort_calibration", meta,
             run(), col("analysis_id", ident), col("as_of_date", sa.Date),
             col("kappa", num), col("calibration_log_loss", num),
             col("test_log_loss", num), col("calibration_method", sa.Text),
             col("spectral_radius", num), col("solver_residual", num),
             col("edge_count", sa.Integer), col("file_count", sa.Integer),
             col("created_at", sa.DateTime(timezone=True)))
    sa.Table("remediation_type_strengths", meta,
             run(), col("analysis_id", ident),
             col("dependency_type", sa.String(40), True), col("s_type", num),
             col("source_commit_exposure", num), col("cochange_exposure", num))
    sa.Table("remediation_edge_weights", meta,
             run(), col("analysis_id", ident), col("dependency_id", ident, True),
             col("from_file_id", ident), col("to_file_id", ident),
             col("dependency_types", ident), col("reference_count", num),
             col("reference_share", num), col("historical_n_i", num),
             col("historical_n_ij", num), col("s_type", num),
             col("edge_strength", num), col("kappa", num), col("weight", num),
             col("is_prior_fallback", sa.Boolean))
    sa.Table("adjusted_remediation_results", meta,
             run(), col("analysis_id", ident), col("analysis_file_id", ident, True),
             col("total_principal", num), col("adjusted_remediation_minutes", num),
             col("additional_effort_minutes", num), col("kappa", num))
    return meta


def check_existing_tables(conn, meta):
    """Refuse to write into a table whose layout differs from what we insert."""
    inspector = sa.inspect(conn)
    for table in meta.sorted_tables:
        columns = inspector.get_columns(table.name)
        names = {c["name"] for c in columns}
        missing = set(table.columns.keys()) - names
        blocking = [c["name"] for c in columns
                    if c["name"] not in table.columns and not c["nullable"]
                    and c.get("default") is None]
        key = set(inspector.get_pk_constraint(table.name)["constrained_columns"])
        expected = {c.name for c in table.primary_key}
        if missing or blocking or key != expected:
            raise ValueError(
                f"Table {table.name} has an incompatible schema (missing={sorted(missing)}, "
                f"extra required={blocking}, primary key={sorted(key)}, "
                f"expected key={sorted(expected)}). Back it up and migrate it.")


def build_rows(run_id, analysis_id, as_of_date, out):
    base = {"run_id": run_id, "analysis_id": str(analysis_id)}
    cal, kappa = out["calibration"], out["calibration"]["kappa"]
    header = [{
        **base, "as_of_date": as_of_date, "kappa": kappa,
        "calibration_log_loss": cal["calibration_log_loss"],
        "test_log_loss": cal["test_log_loss"],
        "calibration_method": json.dumps(out["method"], sort_keys=True),
        "spectral_radius": float(out["rho"]), "solver_residual": float(out["residual"]),
        "edge_count": int(len(out["weighted"])), "file_count": int(len(out["result"])),
        "created_at": datetime.now(timezone.utc),
    }]
    types = [{
        **base, "dependency_type": name, "s_type": float(rate),
        "source_commit_exposure": float(out["exposure"][name]),
        "cochange_exposure": float(out["successes"][name]),
    } for name, rate in out["rates"].items()]
    edges = [{
        **base, "dependency_id": r.dependency_id, "from_file_id": r.from_file_id,
        "to_file_id": r.to_file_id, "dependency_types": ",".join(r.types),
        "reference_count": float(r.reference_count),
        "reference_share": float(r.reference_share),
        "historical_n_i": float(r.historical_n_i),
        "historical_n_ij": float(r.historical_n_ij),
        "s_type": float(r.s_type), "edge_strength": float(r.edge_strength),
        "kappa": kappa, "weight": float(r.weight),
        "is_prior_fallback": bool(r.is_prior_fallback),
    } for r in out["weighted"].itertuples(index=False)]
    files = [{
        **base, "analysis_file_id": r.file_id,
        "total_principal": float(r.total_principal),
        "adjusted_remediation_minutes": float(r.adjusted_remediation_minutes),
        "additional_effort_minutes": float(r.additional_effort_minutes),
        "kappa": kappa,
    } for r in out["result"].itertuples(index=False)]
    return {"remediation_effort_calibration": header,
            "remediation_type_strengths": types,
            "remediation_edge_weights": edges,
            "adjusted_remediation_results": files}


def persist(engine, rows, batch_size=1000):
    """One transaction for table creation, schema check and all inserts.

    Table creation rolls back with it on PostgreSQL; SQLite may keep empty tables.
    Existing runs are never updated or deleted.
    """
    meta = output_tables()
    with engine.begin() as conn:
        meta.create_all(conn)
        check_existing_tables(conn, meta)
        for name, records in rows.items():
            table = meta.tables[name]
            for start in range(0, len(records), batch_size):
                conn.execute(table.insert(), records[start:start + batch_size])


# ---------------------------------------------------------------- command line

def main(argv=None):
    parser = argparse.ArgumentParser(description="TRACE adjusted remediation effort")
    parser.add_argument("--database-url", default=os.getenv("TRACE_DATABASE_URL"))
    parser.add_argument("--analysis-id", required=True)
    parser.add_argument("--as-of-date", required=True, type=date.fromisoformat,
                        help="observations on or after this date (UTC) are excluded")
    parser.add_argument("--history-semantics", required=True,
                        choices=["incremental", "cumulative", "overlapping"])
    parser.add_argument("--confirm-full-history", action="store_true",
                        help="you checked that analysis_id holds the full history "
                             "and that file IDs are stable within it")
    parser.add_argument("--calibration-scheme", default="static",
                        choices=["static", "rolling"])
    parser.add_argument("--disallow-unseen-edges", action="store_true")
    parser.add_argument("--max-fallback-share", type=float, default=1.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if not args.database_url:
        parser.error("set --database-url or TRACE_DATABASE_URL")
    if not args.confirm_full_history:
        parser.error("check the history scope and file IDs, then pass --confirm-full-history")

    run_id = str(uuid.uuid4())
    try:
        engine = sa.create_engine(args.database_url)
        findings, current, history = load_inputs(engine, args.analysis_id)
        out = compute(findings, current, history, args.as_of_date,
                      args.history_semantics, args.calibration_scheme,
                      not args.disallow_unseen_edges, args.max_fallback_share)
        if not args.dry_run:
            persist(engine, build_rows(run_id, args.analysis_id, args.as_of_date, out))
    except Exception:
        LOG.exception("Run %s failed. No result rows were committed.", run_id)
        return 1

    LOG.info("%s run_id=%s", "Dry run" if args.dry_run else "Saved", run_id)
    LOG.info("%s", json.dumps(out["method"]["diagnostics"], indent=2))
    LOG.info("spectral_radius=%.6g residual=%.3g fallback_share=%.1f%%",
             out["rho"], out["residual"], 100 * out["method"]["prior_fallback_share"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
