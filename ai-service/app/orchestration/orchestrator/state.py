"""State passed between the LangGraph analysis phases."""
from typing import Any, TypedDict


class AnalysisState(TypedDict, total=False):
    trigger: dict[str, Any]
    version: str
    analysis_id: str
    repository_id: str
    commit_sha: str
    columns: dict[str, Any]
    profile: dict[str, Any]
    observations: dict[str, Any]
    satd: dict[str, Any]
    architecture: dict[str, Any]
    features: dict[str, Any]
    forecast: dict[str, Any]
    summary: dict[str, Any]
    td_mart: dict[str, Any]
    satd: dict[str, Any]
    dependency_graph: dict[str, Any]
    risk_calculation: dict[str, Any]
    td_prediction: dict[str, Any]
    final_assessment: dict[str, Any]
    status: str
    errors: list[dict[str, Any]]
