"""LangGraph nodes for collection and persistence phases."""

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from app.orchestration.orchestrator.state import AnalysisState
from app.orchestration.repositories.analysis_persistence import (
    analysis_completed,
    persist_dependencies,
    persist_satd,
    persist_td_mart,
    stage_completed,
    stage_failed,
    stage_skipped,
    stage_started,
)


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
        count = persist_td_mart(analysis_id, trigger["repositoryId"],
                                result["csvPath"], result["through"])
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


def detect_satd(state: AnalysisState):
    trigger = state["trigger"]
    analysis_id = trigger["analysisId"]
    stage = "SATD_DETECTION"
    model_path = Path(os.getenv("SATD_MODEL_PATH", "/models/satd"))
    model_version = os.getenv("SATD_MODEL_VERSION", "codebert-satd-multiclass-v1")
    if not (model_path.is_dir() and (model_path / "config.json").is_file()
            and any((model_path / name).is_file()
                    for name in ("model.safetensors", "pytorch_model.bin"))):
        reason = f"Local SATD model assets are unavailable at {model_path}."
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
            model_path=str(model_path), model_version=model_version,
        )
        if result.get("status") != "AVAILABLE":
            raise RuntimeError(f"SATD detection returned {result.get('status', 'UNKNOWN')}")
        count = persist_satd(analysis_id, trigger["repositoryId"],
                             result.get("evidence", []), model_version)
        stage_completed(analysis_id, stage)
        return {"satd": {**result, "persistedComments": count}}
    except Exception as exc:
        stage_failed(analysis_id, stage, str(exc))
        raise


def finish_data_phases(state: AnalysisState):
    analysis_completed(state["trigger"]["analysisId"])
    return {"status": "COMPLETED"}
