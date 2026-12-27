"""LangGraph nodes for collection and persistence phases."""

import hashlib
import logging
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from app.benchmarks.chronos_inputs import chronos_project_observations, read_project_observations, shadow_enabled
from app.orchestration.orchestrator.state import AnalysisState
from app.orchestration.orchestrator.td_chronos import shadow_forecasts
from app.orchestration.repositories.project_td_history import pinned_project_history
from app.orchestration.repositories.analysis_persistence import (
    analysis_completed,
    load_project_td_history,
    persist_dependency_cochange,
    persist_dependencies,
    persist_file_risk,
    persist_final_assessment,  # NEW
    persist_satd,
    persist_td_forecasts,
    persist_td_mart,
    stage_completed,
    stage_failed,
    stage_skipped,
    stage_started,
)

logger = logging.getLogger(__name__)


def _data_service_post(path: str, trigger: dict):
    base = os.getenv("TRACE_DATA_SERVICE_URL", "http://data-service:8001").rstrip("/")
    body = json.dumps(trigger).encode("utf-8")
    request = Request(base + path, data=body,
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=7200) as response:
        result = json.loads(response.read())
    if result.get("status") != "COMPLETED":
        raise RuntimeError(f"Data service did not complete {path}")
    return result


def collect_td_mart(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage_started(analysis_id, "REPO_MINING")
    stage_started(analysis_id, "DATA_GATHERING")
    preprocessing_started = False
    try:
        result = _data_service_post("/internal/pipelines/td-mart", trigger)
        stage_started(analysis_id, "DATA_PREPROCESSING")
        preprocessing_started = True
        observations = None
        project_history = None
        pinned_origin = result.get("originSha")
        if pinned_origin is not None:
            if pinned_origin != trigger["commitSha"].lower():
                raise ValueError("TD Mart response identifies a different forecast origin")
            project_history = pinned_project_history(result["csvPath"], result["through"], pinned_origin)
        if shadow_enabled(trigger["repository"]):
            if project_history is None:
                observations = read_project_observations(result["csvPath"], result["through"], trigger["commitSha"])
            else:
                project_rows, _ = project_history
                observations = chronos_project_observations(project_rows)
        count = persist_td_mart(analysis_id, trigger["repositoryId"],
                                result["csvPath"], result["through"], chronos_observations=observations,
                                project_history=project_history)
        stage_completed(analysis_id, "REPO_MINING")
        stage_completed(analysis_id, "DATA_GATHERING")
        stage_completed(analysis_id, "DATA_PREPROCESSING")
        return {"td_mart": {**result, "persistedFiles": count}}
    except Exception as exc:
        stage_failed(analysis_id, "DATA_GATHERING", str(exc))
        # REPO_MINING is also part of TD mart collection; close it if its own status is still running.
        stage_failed(analysis_id, "REPO_MINING", str(exc))
        if preprocessing_started:
            stage_failed(analysis_id, "DATA_PREPROCESSING", str(exc))
        raise


def collect_dependency_graph(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage_started(analysis_id, "DEPENDENCY_GRAPH_GENERATION")
    try:
        result = _data_service_post("/internal/pipelines/codecharta", trigger)
        count = persist_dependencies(analysis_id, trigger["repositoryId"], result["csvPath"])
        stage_completed(analysis_id, "DEPENDENCY_GRAPH_GENERATION")
        return {"dependency_graph": {**result, "persistedEdges": count}}
    except Exception as exc:
        stage_failed(analysis_id, "DEPENDENCY_GRAPH_GENERATION", str(exc))
        raise


def calculate_architecture_effort(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "ARCHITECTURE_ANALYSIS"
    unavailable_exc_type = ()
    stage_started(analysis_id, stage)
    try:
        from sqlalchemy import URL, create_engine
        from app.architecture.adjusted_remediation_effort import (
            ArchitectureDataUnavailable,
            calculate_and_persist,
        )
        unavailable_exc_type = ArchitectureDataUnavailable

        repo_path = _repository_clone_path(trigger)
        if not (repo_path / ".git").exists():
            raise FileNotFoundError("The data-service Git clone is unavailable to the AI service")
        window_days = int(os.getenv("ARCHITECTURE_COCHANGE_WINDOW_DAYS", "180"))
        cochange = persist_dependency_cochange(
            analysis_id, repo_path, trigger["commitSha"], window_days)

        engine = create_engine(URL.create(
            "postgresql+psycopg",
            username=os.environ.get("DB_USER", "trace_app"),
            password=os.environ["DB_PASSWORD"],
            host=os.getenv("DB_HOST", "postgres"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "trace_db"),
        ), pool_pre_ping=True)
        try:
            result = calculate_and_persist(engine, analysis_id)
        finally:
            engine.dispose()
        stage_completed(analysis_id, stage)
        return {"architecture": {
            "status": "COMPLETED", **result,
            "cochangeFiles": cochange["files"],
            "cochangeDependencyPairs": cochange["dependencyPairs"],
            "cochangeWindowDays": cochange["windowDays"],
        }}
    except Exception as exc:
        if unavailable_exc_type and isinstance(exc, unavailable_exc_type):
            stage_skipped(analysis_id, stage, str(exc))
            return {"architecture": {"status": "UNAVAILABLE", "reason": str(exc)}}
        stage_failed(analysis_id, stage, str(exc))
        raise


def _repository_clone_path(trigger: dict) -> Path:
    """Resolve the clone created by data-service's run_from_url pipeline."""
    owner, repository = trigger["repository"].split("/", 1)
    branch = trigger["branch"]

    def slug(value):
        return re.sub(r"[^a-z0-9._-]+", "-", value.lower()).strip("-")

    branch_slug = slug(branch)
    if branch_slug != branch:
        branch_slug = f"{branch_slug}-{hashlib.sha1(branch.encode()).hexdigest()[:6]}"
    sonar_key = f"{slug(owner)}:{slug(repository)}-{branch_slug}"
    clone_name = sonar_key.replace(":", "_").replace("/", "_")
    root = Path(os.getenv("TRACE_DATA_ROOT", "/data"))
    return root / str(trigger["analysisId"]) / "work" / clone_name


def _commit_time(repo_path: Path, commit_sha: str) -> str:
    repo_path = repo_path.resolve()
    result = subprocess.run(
        ["git", "-c", f"safe.directory={repo_path}", "-C", str(repo_path),
         "show", "-s", "--format=%cI", commit_sha],
        check=True, capture_output=True, text=True, timeout=30,
    )
    committed = datetime.fromisoformat(result.stdout.strip().replace("Z", "+00:00"))
    return committed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _format_satd_reason(result: dict, *, persisted: int | None = None) -> str:
    """Build a concise, diagnostic skip reason for non-AVAILABLE SATD results."""
    status = result.get("status", "UNKNOWN")
    parts = []
    for err in result.get("errors", []):
        code = str(err.get("code", "UNKNOWN"))
        if err.get("failed_files") is not None:
            parts.append(f"{code}: {err['failed_files']} file(s) failed")
        elif err.get("type"):
            parts.append(f"{code}: {err['type']}")
        else:
            parts.append(code)
    detail = "; ".join(sorted(set(parts)))
    if not detail and result.get("reason"):
        detail = str(result["reason"])
    message = f"SATD detection returned {status}"
    if detail:
        message += f" ({detail})"
    if persisted is not None:
        message += f"; persisted {persisted} partial SATD comment(s)"
    return message


def detect_satd(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "SATD_DETECTION"
    model_path = Path(os.getenv("SATD_MODEL_PATH", "/models/satd"))
    model_version = os.getenv("SATD_MODEL_VERSION", "codebert-satd-multiclass-v1")
    hf_model_id = os.getenv(
        "SATD_HF_MODEL_ID", "ahmedamirahmed/codebert-satd-multiclass"
    ).strip()
    hf_subfolder = os.getenv(
        "SATD_HF_SUBFOLDER", "codebert_cppsatd_multiclass"
    ).strip()
    hf_revision = os.getenv("SATD_HF_REVISION", "").strip() or None

    has_local_model = (
        model_path.is_dir()
        and (model_path / "config.json").is_file()
        and (model_path / "tokenizer_config.json").is_file()
        and any((model_path / name).is_file()
                for name in ("model.safetensors", "pytorch_model.bin"))
    )
    if not has_local_model and not hf_model_id:
        reason = (
            f"Local SATD model assets are unavailable at {model_path} "
            "and SATD_HF_MODEL_ID is not configured."
        )
        stage_skipped(analysis_id, stage, reason)
        return {"satd": {"status": "NOT_CONFIGURED", "reason": reason,
                          "persistedComments": 0}}

    stage_started(analysis_id, stage)
    try:
        from app.satd.api import classify_repository_snapshot

        repo_path = _repository_clone_path(trigger)
        if not (repo_path / ".git").exists():
            raise FileNotFoundError("The data-service Git clone is unavailable to the AI service")
        result = classify_repository_snapshot(
            repo_path, repository_id=str(trigger["repositoryId"]),
            commit_sha=trigger["commitSha"],
            snapshot_time_utc=_commit_time(repo_path, trigger["commitSha"]),
            model_path=str(model_path) if has_local_model else None,
            model_version=model_version,
            hf_model_id=None if has_local_model else hf_model_id,
            hf_subfolder=None if has_local_model else hf_subfolder,
            hf_revision=None if has_local_model else hf_revision,
        )
        status = result.get("status", "UNKNOWN")
        if status == "AVAILABLE":
            count = persist_satd(analysis_id, trigger["repositoryId"],
                                 result.get("evidence", []), model_version)
            stage_completed(analysis_id, stage)
            return {"satd": {**result, "persistedComments": count}}
        if status == "PARTIAL":
            # Keep valid classified comments while marking the stage SKIPPED
            # so incomplete evidence never aborts the rest of the analysis.
            count = persist_satd(analysis_id, trigger["repositoryId"],
                                 result.get("evidence", []), model_version)
            reason = _format_satd_reason(result, persisted=count)
            logger.warning("Analysis %s SATD degraded: %s", analysis_id, reason)
            stage_skipped(analysis_id, stage, reason)
            return {"satd": {**result, "persistedComments": count}}
        if status in ("UNAVAILABLE", "NOT_CONFIGURED"):
            reason = _format_satd_reason(result)
            logger.warning("Analysis %s SATD skipped: %s", analysis_id, reason)
            stage_skipped(analysis_id, stage, reason)
            return {"satd": {**result, "persistedComments": 0}}
        raise RuntimeError(f"SATD detection returned unexpected status {status}")
    except Exception as exc:
        stage_failed(analysis_id, stage, str(exc))
        raise


def calculate_file_risk(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "RISK_CALCULATION"
    stage_started(analysis_id, stage)
    staging_dir = None
    try:
        from app.file_risk.core import build_bundle, verify_bundle

        repo_path = _repository_clone_path(trigger)
        if not (repo_path / ".git").exists():
            raise FileNotFoundError("The data-service Git clone is unavailable to the AI service")

        enabled_value = os.getenv("FILE_RISK_EXPERIMENTAL_AI", "false").strip().lower()
        if enabled_value not in {"true", "false", "1", "0", "yes", "no"}:
            raise ValueError("FILE_RISK_EXPERIMENTAL_AI must be a boolean")
        experimental_ai = enabled_value in {"true", "1", "yes"}
        model_id = os.getenv("FILE_RISK_MODEL_ID") or None
        model_revision = os.getenv("FILE_RISK_MODEL_REVISION") or None
        model_path = os.getenv("FILE_RISK_MODEL_PATH", "/models/file-risk")
        if experimental_ai and (not model_id or not model_revision):
            raise ValueError("Tesoro opt-in requires FILE_RISK_MODEL_ID and a pinned FILE_RISK_MODEL_REVISION")

        registry = Path(os.getenv("FILE_RISK_REGISTRY", "/var/lib/trace/file-risk"))
        registry.mkdir(parents=True, exist_ok=True)
        staging_root = registry / ".staging"
        staging_root.mkdir(exist_ok=True)
        staging_dir = Path(tempfile.mkdtemp(prefix=f"analysis-{analysis_id}-", dir=staging_root))
        manifest = build_bundle(
            repo_path, trigger["commitSha"], staging_dir / "bundle",
            model_id=model_id if experimental_ai else None,
            model_revision=model_revision if experimental_ai else None,
            experimental_ai=experimental_ai,
            local_model_path=model_path if experimental_ai else None,
            repository_id=trigger["repository"],
        )
        destination = registry / manifest["bundle_id"]
        if destination.exists():
            verified = verify_bundle(destination)
            if verified["manifest"]["bundle_id"] != manifest["bundle_id"]:
                raise RuntimeError("Existing file-risk bundle identity mismatch")
            shutil.rmtree(staging_dir)
            staging_dir = None
        else:
            try:
                os.rename(staging_dir / "bundle", destination)
            except OSError:
                if not destination.is_dir():
                    raise
                verified = verify_bundle(destination)
                if verified["manifest"]["bundle_id"] != manifest["bundle_id"]:
                    raise RuntimeError("Concurrent file-risk bundle identity mismatch")
            shutil.rmtree(staging_dir)
            staging_dir = None
            verified = verify_bundle(destination)

        persisted = persist_file_risk(analysis_id, trigger["repositoryId"], verified)
        counts = {}
        for record in verified["files"]:
            level = record["priority"]["level"]
            counts[level] = counts.get(level, 0) + 1
        stage_completed(analysis_id, stage)
        return {"risk_calculation": {
            "status": "COMPLETED", "bundleId": manifest["bundle_id"],
            "fileCount": len(verified["files"]), "persistedFiles": persisted,
            "priorityCounts": counts, "modelStatus": manifest["model"].get("status"),
            "bundleFilesPath": f"/api/mvp/v1/file-risk/bundles/{manifest['bundle_id']}/files",
        }}
    except Exception as exc:
        stage_failed(analysis_id, stage, str(exc))
        raise
    finally:
        if staging_dir is not None and staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)


def _td_forecast_source(history: list[dict], trigger: dict) -> dict:
    """Convert persisted native or legacy totals into the MVP forecast contract."""
    if not history:
        raise ValueError("No historical project TD observations are persisted in the database")
    if history[-1]["revision"] != trigger["commitSha"].lower():
        raise ValueError("Latest TD mart snapshot does not match the requested analysis commit")
    repository_id = str(trigger["repositoryId"])
    native = "domain_id" in history[-1]
    observations = []
    for index, row in enumerate(history):
        committed = row["commit_date"]
        if committed.tzinfo is None:
            committed = committed.replace(tzinfo=timezone.utc)
        observed = committed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        observations.append({
            "observation_id": f"analysis{row['analysis_id']}-{row['revision']}",
            "repository_id": repository_id,
            "revision": row["revision"],
            "revision_index": index,
            "observed_utc": observed,
            "domain_id": row.get("domain_id", "sonarqube-project"),
            "scope_id": "trace-project-weekly-td-mart" if native else "trace-project-td-mart",
            "components": row["components"],
        })
    return {
        "version": "persistence.observations.v1",
        "source": {
            "source_id": f"trace-analysis-{trigger['analysisId']}",
            "kind": "OPERATOR_PROVIDED",
            "description": "Project-level TD observations generated by TRACE data-service and SonarQube.",
            "permission": "The caller authorized repository analysis for this TRACE run.",
            "provenance": (
                "Versioned project observations from analysis_project_td_history, pinned to the selected Git revision."
                if native else "Legacy project totals aggregated from vw_td_mart_findings by analysis commit."
            ),
        },
        "horizons": {"revision_step": [3, 4, 12], "elapsed_day": [30, 60, 90]},
        "observations": observations,
    }


def calculate_td_forecast(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "TD_PREDICTION"
    stage_started(analysis_id, stage)
    staging = None
    try:
        from prediction.forecasting_mvp.persistence_flow import build, load_presentation

        history = load_project_td_history(analysis_id, trigger["repositoryId"], trigger["branch"])
        source = _td_forecast_source(history, trigger)
        registry = Path(os.getenv("TD_FORECAST_REGISTRY", "/var/lib/trace/td-forecasts"))
        registry.mkdir(parents=True, exist_ok=True)
        staging_root = registry / ".staging"
        staging_root.mkdir(exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f"analysis-{analysis_id}-", dir=staging_root))
        manifest = build(source, staging / "bundle")
        destination = registry / manifest["bundle_id"]
        if destination.exists():
            existing = load_presentation(destination)
            if existing["manifest"]["bundle_id"] != manifest["bundle_id"]:
                raise RuntimeError("Existing TD forecast bundle identity mismatch")
            shutil.rmtree(staging)
            staging = None
        else:
            os.rename(staging / "bundle", destination)
            shutil.rmtree(staging)
            staging = None
        bundle = load_presentation(destination)
        forecasts = [dict(row) for row in bundle["forecasts"]
                     if row["repository_id"] == str(trigger["repositoryId"])]
        project_history = bundle["history"] if "domain_id" in history[-1] else None
        shadow = shadow_forecasts(trigger, project_history=project_history)
        for row in forecasts:
            row["model_version"] = "persistence-v1"
            if row["horizon_unit"] == "revision_step" and row["horizon"] in shadow:
                row["shadow_forecast"] = shadow[row["horizon"]]
        persisted, file_forecast_count = persist_td_forecasts(
            analysis_id, trigger["repositoryId"], forecasts, "persistence-v1", manifest["bundle_id"])
        stage_completed(analysis_id, stage)
        return {"td_prediction": {
            "status": "COMPLETED", "model": "persistence", "currentAccuracy": "UNVALIDATED",
            "bundleId": manifest["bundle_id"], "forecastCount": len(forecasts),
            "persistedForecasts": persisted,
            "persistedFileForecasts": file_forecast_count,
            "forecastsPath": f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/{trigger['repositoryId']}/forecasts",
        }}
    except Exception as exc:
        stage_failed(analysis_id, stage, str(exc))
        raise
    finally:
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)



def final_assessment(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "FINAL_ASSESSMENT"

    stage_started(analysis_id, stage)

    try:
        result = persist_final_assessment(analysis_id, trigger)

        stage_completed(analysis_id, stage)
        analysis_completed(analysis_id)

        logger.info(
            "Final assessment persisted: analysis_id=%s status=%s",
            analysis_id,
            result["status"],
        )

        return {
            "final_assessment": result,
            "status": "COMPLETED",
        }

    except Exception as exc:
        logger.exception(
            "Final assessment failed for analysis_id=%s",
            analysis_id,
        )
        stage_failed(analysis_id, stage, str(exc))
        raise
