
from typing import TypedDict, Any


class AnalysisState(TypedDict, total=False):
    # Request information
    analysis_id: str
    repository_id: str
    commit_sha: str

    # Retrieved data
    static_analysis: dict[str, Any]
    satd_data: dict[str, Any]
    architecture_data: dict[str, Any]

    # Prepared model input
    model_features: dict[str, Any]

    # Model output
    baseline_results: dict[str, Any]

    # Architecture-adjusted results
    adjusted_results: dict[str, Any]

    # Final output
    insights: dict[str, Any]

    # Execution information
    errors: list[str]
