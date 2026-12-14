"""State shape for the connected explicit-input analysis result."""
from typing import Any, TypedDict


class AnalysisState(TypedDict):
    version: str
    analysis_id: str
    repository_id: str
    commit_sha: str
    status: str
    features: dict[str, Any]
    satd: dict[str, Any]
    forecast: dict[str, Any]
    architecture: dict[str, Any]
    summary: dict[str, Any]
    errors: list[dict[str, Any]]
