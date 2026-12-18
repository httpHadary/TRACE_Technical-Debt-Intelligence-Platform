"""LangGraph nodes for collection and persistence phases."""

import json
import os
from urllib.request import Request, urlopen

from app.orchestration.orchestrator.state import AnalysisState
from app.orchestration.repositories.analysis_persistence import (
    analysis_completed,
    persist_dependencies,
    persist_td_mart,
    stage_completed,
    stage_failed,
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


def finish_data_phases(state: AnalysisState):
    analysis_completed(state["trigger"]["analysisId"])
    return {"status": "COMPLETED"}
